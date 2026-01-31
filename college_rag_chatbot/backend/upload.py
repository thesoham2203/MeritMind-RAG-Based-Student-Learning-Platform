"""
Upload Module for College RAG Chatbot
Handles subject management and PDF file uploads
"""

import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, BackgroundTasks, Depends
from pydantic import BaseModel

from . import models
from .ingest import ingest_document, get_index_stats
from .auth import get_current_user

# Paths
BASE_DIR = Path(__file__).parent.parent
DATA_DIR = BASE_DIR / "data" / "subjects"

# Ensure data directory exists
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Router
router = APIRouter(prefix="/api", tags=["Upload & Subjects"])


# ============== Pydantic Models ==============

class SubjectCreate(BaseModel):
    name: str
    description: Optional[str] = ""
    semester: int = 1


class SubjectResponse(BaseModel):
    id: int
    name: str
    description: Optional[str]
    semester: int = 1
    document_count: int = 0
    chunk_count: int = 0


class DocumentResponse(BaseModel):
    id: int
    filename: str
    original_filename: str
    status: str
    is_scanned: bool
    page_count: Optional[int]
    created_at: str


class UploadResponse(BaseModel):
    success: bool
    message: str
    document_id: Optional[int] = None
    filename: Optional[str] = None


class ProcessingStatus(BaseModel):
    document_id: int
    status: str
    message: str


# ============== Subject Endpoints ==============

@router.post("/subjects", response_model=SubjectResponse)
async def create_subject(
    subject: SubjectCreate,
    current_user: dict = Depends(get_current_user)
):
    """
    Create a new subject
    Admin only
    """
    # Check if subject already exists
    existing = models.get_subject_by_name(subject.name)
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Subject '{subject.name}' already exists"
        )
    
    # Validate semester (1-6 for diploma programs)
    if subject.semester < 1 or subject.semester > 6:
        raise HTTPException(
            status_code=400,
            detail="Semester must be between 1 and 6"
        )
    
    # Create subject in database
    subject_id = models.create_subject(subject.name, subject.description, subject.semester)
    
    # Create subject directory for files
    subject_dir = DATA_DIR / subject.name
    subject_dir.mkdir(parents=True, exist_ok=True)
    
    return SubjectResponse(
        id=subject_id,
        name=subject.name,
        description=subject.description,
        semester=subject.semester,
        document_count=0,
        chunk_count=0
    )


@router.get("/subjects", response_model=List[SubjectResponse])
async def list_subjects(semester: Optional[int] = None):
    """
    List all subjects with their stats
    Optionally filter by semester
    Available to all users
    """
    if semester is not None:
        subjects = models.get_subjects_by_semester(semester)
    else:
        subjects = models.get_all_subjects()
    
    result = []
    for subj in subjects:
        # Get document count
        docs = models.get_documents_by_subject(subj['id'])
        chunk_count = models.get_chunk_count_by_subject(subj['id'])
        
        result.append(SubjectResponse(
            id=subj['id'],
            name=subj['name'],
            description=subj.get('description'),
            semester=subj.get('semester', 1),
            document_count=len(docs),
            chunk_count=chunk_count
        ))
    
    return result


@router.get("/subjects/{subject_name}")
async def get_subject(subject_name: str):
    """
    Get subject details and index stats
    """
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    # Get documents
    docs = models.get_documents_by_subject(subject['id'])
    
    # Get index stats
    stats = get_index_stats(subject_name)
    
    return {
        "subject": subject,
        "documents": docs,
        "index_stats": stats
    }


@router.delete("/subjects/{subject_name}")
async def delete_subject(
    subject_name: str,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a subject and all associated data
    Admin only
    """
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    # Delete from database
    models.delete_subject(subject['id'])
    
    # Delete files
    subject_dir = DATA_DIR / subject_name
    if subject_dir.exists():
        shutil.rmtree(subject_dir)
    
    # Delete vector store
    from .ingest import get_subject_index_path
    index_dir = get_subject_index_path(subject_name)
    if index_dir.exists():
        shutil.rmtree(index_dir)
    
    return {"success": True, "message": f"Subject '{subject_name}' deleted"}


# ============== Document Upload Endpoints ==============

@router.post("/subjects/{subject_name}/upload", response_model=UploadResponse)
async def upload_document(
    subject_name: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):
    """
    Upload a PDF document to a subject
    Admin only
    
    The document will be processed in the background:
    1. Save file
    2. Detect if OCR needed
    3. Extract/OCR text
    4. Chunk and index
    """
    # Validate subject exists
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    # Validate file type
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Only PDF files are allowed"
        )
    
    # Generate unique filename
    file_uuid = str(uuid.uuid4())[:8]
    safe_filename = f"{file_uuid}_{file.filename}"
    
    # Save file
    subject_dir = DATA_DIR / subject_name
    subject_dir.mkdir(parents=True, exist_ok=True)
    file_path = subject_dir / safe_filename
    
    try:
        with open(file_path, "wb") as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {str(e)}")
    
    # Create document record
    doc_id = models.create_document(
        subject_id=subject['id'],
        filename=safe_filename,
        original_filename=file.filename,
        file_path=str(file_path),
        is_scanned=False,  # Will be determined during processing
        page_count=0
    )
    
    # Process in background
    background_tasks.add_task(
        process_document_task,
        str(file_path),
        subject_name,
        doc_id
    )
    
    return UploadResponse(
        success=True,
        message="File uploaded successfully. Processing started.",
        document_id=doc_id,
        filename=file.filename
    )


async def process_document_task(file_path: str, subject_name: str, doc_id: int):
    """
    Background task to process uploaded document
    """
    try:
        # Update status to processing
        models.update_document_status(doc_id, 'processing')
        
        # Run ingestion
        result = ingest_document(file_path, subject_name, doc_id)
        
        if result['success']:
            print(f"Document {doc_id} processed successfully: {result['chunks_created']} chunks")
        else:
            print(f"Document {doc_id} processing failed: {result['error']}")
            
    except Exception as e:
        print(f"Error processing document {doc_id}: {str(e)}")
        models.update_document_status(doc_id, 'failed')


@router.get("/subjects/{subject_name}/documents", response_model=List[DocumentResponse])
async def list_documents(subject_name: str):
    """
    List all documents for a subject
    """
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    docs = models.get_documents_by_subject(subject['id'])
    
    return [
        DocumentResponse(
            id=doc['id'],
            filename=doc['filename'],
            original_filename=doc['original_filename'],
            status=doc['status'],
            is_scanned=bool(doc['is_scanned']),
            page_count=doc['page_count'],
            created_at=str(doc['created_at'])
        )
        for doc in docs
    ]


@router.get("/documents/{doc_id}/status")
async def get_document_status(doc_id: int):
    """
    Get processing status of a document
    """
    doc = models.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    return {
        "document_id": doc_id,
        "status": doc['status'],
        "filename": doc['original_filename'],
        "is_scanned": bool(doc['is_scanned']),
        "page_count": doc['page_count']
    }


@router.get("/subjects/{subject_name}/documents/{doc_id}/chunks")
async def get_document_chunks(subject_name: str, doc_id: int):
    """
    Get all chunks for a document (for auditing/viewing)
    """
    # Validate subject exists
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    # Validate document exists
    doc = models.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Get chunks
    chunks = models.get_chunks_by_document(doc_id)
    
    return {
        "document_id": doc_id,
        "filename": doc['original_filename'],
        "chunk_count": len(chunks),
        "chunks": [
            {
                "id": chunk['id'],
                "chunk_index": chunk['chunk_index'],
                "content": chunk['content'],
                "page_number": chunk.get('page_number'),
                "source_info": chunk.get('source_info')
            }
            for chunk in chunks
        ]
    }


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: int,
    current_user: dict = Depends(get_current_user)
):
    """
    Delete a document and its chunks
    Admin only
    """
    doc = models.get_document_by_id(doc_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    
    # Delete chunks
    models.delete_chunks_by_document(doc_id)
    
    # Delete file
    if os.path.exists(doc['file_path']):
        os.remove(doc['file_path'])
    
    # Note: We would need to rebuild the FAISS index to fully remove
    # For MVP, we'll just mark as deleted
    # A full rebuild can be triggered manually if needed
    
    return {"success": True, "message": "Document deleted. Note: FAISS index may need rebuilding."}
