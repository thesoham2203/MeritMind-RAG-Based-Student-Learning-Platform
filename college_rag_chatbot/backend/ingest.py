"""
Ingestion Module for College RAG Chatbot
Handles text chunking, embedding generation, and FAISS indexing
"""

import os
import json
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import faiss

from . import models
from .ocr import extract_text_from_pdf, clean_extracted_text

# Paths
BASE_DIR = Path(__file__).parent.parent
VECTORSTORE_DIR = BASE_DIR / "vectorstore"
DATA_DIR = BASE_DIR / "data" / "subjects"

# Embedding model - lazy loaded
_embedding_model = None

# Chunking configuration - INCREASED for better context
CHUNK_SIZE = 600  # tokens (approximately) - larger chunks for better context
CHUNK_OVERLAP = 100  # tokens overlap between chunks - more overlap for continuity
CHARS_PER_TOKEN = 4  # Rough estimate for English text


def get_embedding_model():
    """
    Lazy load the sentence transformer model
    Model: all-MiniLM-L6-v2 (384 dimensions)
    """
    global _embedding_model
    if _embedding_model is None:
        from sentence_transformers import SentenceTransformer
        _embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
    return _embedding_model


def estimate_tokens(text: str) -> int:
    """Estimate number of tokens in text"""
    return len(text) // CHARS_PER_TOKEN


def chunk_text(text: str, chunk_size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[Dict[str, Any]]:
    """
    Split text into overlapping chunks
    
    Strategy:
    1. Split by paragraphs first
    2. Combine paragraphs until chunk size is reached
    3. Create overlap with previous chunk
    
    Args:
        text: Full text to chunk
        chunk_size: Target size in tokens
        overlap: Overlap size in tokens
        
    Returns:
        List of chunk dictionaries with content and metadata
    """
    # Convert token sizes to character sizes
    chunk_chars = chunk_size * CHARS_PER_TOKEN
    overlap_chars = overlap * CHARS_PER_TOKEN
    
    # Split into paragraphs
    paragraphs = text.split('\n\n')
    paragraphs = [p.strip() for p in paragraphs if p.strip()]
    
    chunks = []
    current_chunk = []
    current_length = 0
    chunk_index = 0
    
    for para in paragraphs:
        para_length = len(para)
        
        # If single paragraph exceeds chunk size, split it
        if para_length > chunk_chars:
            # Finish current chunk first
            if current_chunk:
                chunk_text = '\n\n'.join(current_chunk)
                chunks.append({
                    'index': chunk_index,
                    'content': chunk_text,
                    'char_count': len(chunk_text)
                })
                chunk_index += 1
                current_chunk = []
                current_length = 0
            
            # Split large paragraph by sentences
            sentences = para.replace('. ', '.|').split('|')
            temp_chunk = []
            temp_length = 0
            
            for sentence in sentences:
                if temp_length + len(sentence) > chunk_chars and temp_chunk:
                    chunk_text = ' '.join(temp_chunk)
                    chunks.append({
                        'index': chunk_index,
                        'content': chunk_text,
                        'char_count': len(chunk_text)
                    })
                    chunk_index += 1
                    
                    # Keep overlap
                    overlap_text = ' '.join(temp_chunk[-2:]) if len(temp_chunk) > 2 else ''
                    temp_chunk = [overlap_text] if overlap_text else []
                    temp_length = len(overlap_text)
                
                temp_chunk.append(sentence)
                temp_length += len(sentence)
            
            # Add remaining sentences to current_chunk
            if temp_chunk:
                current_chunk = temp_chunk
                current_length = temp_length
                
        elif current_length + para_length > chunk_chars:
            # Current chunk is full, save it
            chunk_text = '\n\n'.join(current_chunk)
            chunks.append({
                'index': chunk_index,
                'content': chunk_text,
                'char_count': len(chunk_text)
            })
            chunk_index += 1
            
            # Start new chunk with overlap from previous
            if overlap_chars > 0 and current_chunk:
                # Get last part of previous chunk for overlap
                overlap_content = current_chunk[-1][:overlap_chars] if current_chunk else ''
                current_chunk = [overlap_content, para] if overlap_content else [para]
                current_length = len(overlap_content) + para_length
            else:
                current_chunk = [para]
                current_length = para_length
        else:
            current_chunk.append(para)
            current_length += para_length
    
    # Don't forget the last chunk
    if current_chunk:
        chunk_text = '\n\n'.join(current_chunk)
        chunks.append({
            'index': chunk_index,
            'content': chunk_text,
            'char_count': len(chunk_text)
        })
    
    return chunks


def generate_embeddings(texts: List[str]) -> np.ndarray:
    """
    Generate embeddings for a list of texts
    
    Args:
        texts: List of text strings
        
    Returns:
        numpy array of embeddings (n_texts, 384)
    """
    model = get_embedding_model()
    embeddings = model.encode(texts, show_progress_bar=True)
    return embeddings.astype('float32')


def generate_single_embedding(text: str) -> np.ndarray:
    """Generate embedding for a single text"""
    model = get_embedding_model()
    embedding = model.encode([text])
    return embedding.astype('float32')


def get_subject_index_path(subject_name: str) -> Path:
    """Get the path to a subject's FAISS index directory"""
    return VECTORSTORE_DIR / subject_name


def load_faiss_index(subject_name: str) -> Tuple[Optional[faiss.Index], List[Dict]]:
    """
    Load FAISS index and metadata for a subject
    
    Returns:
        Tuple of (faiss_index, metadata_list) or (None, []) if not found
    """
    index_dir = get_subject_index_path(subject_name)
    index_path = index_dir / "index.faiss"
    metadata_path = index_dir / "metadata.json"
    
    if not index_path.exists():
        return None, []
    
    index = faiss.read_index(str(index_path))
    
    metadata = []
    if metadata_path.exists():
        with open(metadata_path, 'r', encoding='utf-8') as f:
            metadata = json.load(f)
    
    return index, metadata


def save_faiss_index(subject_name: str, index: faiss.Index, metadata: List[Dict]):
    """
    Save FAISS index and metadata for a subject
    """
    index_dir = get_subject_index_path(subject_name)
    index_dir.mkdir(parents=True, exist_ok=True)
    
    index_path = index_dir / "index.faiss"
    metadata_path = index_dir / "metadata.json"
    
    faiss.write_index(index, str(index_path))
    
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)


def create_or_update_index(
    subject_name: str,
    chunks: List[Dict[str, Any]],
    document_info: Dict[str, Any]
) -> int:
    """
    Create or update FAISS index for a subject
    
    Args:
        subject_name: Name of the subject
        chunks: List of chunk dictionaries
        document_info: Information about the source document
        
    Returns:
        Number of chunks indexed
    """
    if not chunks:
        return 0
    
    # Load existing index or create new one
    index, metadata = load_faiss_index(subject_name)
    
    # Get embeddings dimension (384 for all-MiniLM-L6-v2)
    embedding_dim = 384
    
    if index is None:
        # Create new index using IndexFlatL2
        index = faiss.IndexFlatL2(embedding_dim)
        metadata = []
    
    # Generate embeddings for new chunks
    texts = [chunk['content'] for chunk in chunks]
    embeddings = generate_embeddings(texts)
    
    # Add to index
    index.add(embeddings)
    
    # Update metadata
    for i, chunk in enumerate(chunks):
        metadata.append({
            'chunk_index': len(metadata),
            'content': chunk['content'],
            'source_file': document_info.get('filename', 'unknown'),
            'page_number': chunk.get('page_number'),
            'document_id': document_info.get('document_id'),
            'subject': subject_name
        })
    
    # Save index and metadata
    save_faiss_index(subject_name, index, metadata)
    
    return len(chunks)


def ingest_document(
    pdf_path: str,
    subject_name: str,
    document_id: int,
    progress_callback=None
) -> Dict[str, Any]:
    """
    Full ingestion pipeline for a PDF document
    
    Steps:
    1. Extract text (OCR if needed)
    2. Clean text
    3. Chunk text
    4. Generate embeddings
    5. Add to FAISS index
    6. Update database
    
    Args:
        pdf_path: Path to the PDF file
        subject_name: Subject name for organization
        document_id: Database ID of the document
        progress_callback: Optional callback(stage, detail)
        
    Returns:
        Dictionary with ingestion results
    """
    result = {
        'success': False,
        'document_id': document_id,
        'chunks_created': 0,
        'ocr_used': False,
        'error': None
    }
    
    try:
        # Step 1: Extract text
        if progress_callback:
            progress_callback('extracting', 'Extracting text from PDF...')
        
        text, page_count, ocr_used = extract_text_from_pdf(pdf_path)
        result['ocr_used'] = ocr_used
        
        # Step 2: Clean text
        if progress_callback:
            progress_callback('cleaning', 'Cleaning extracted text...')
        
        cleaned_text = clean_extracted_text(text)
        
        if not cleaned_text.strip():
            result['error'] = 'No text could be extracted from the document'
            return result
        
        # Step 3: Chunk text
        if progress_callback:
            progress_callback('chunking', 'Splitting text into chunks...')
        
        chunks = chunk_text(cleaned_text)
        
        # Step 4 & 5: Generate embeddings and add to index
        if progress_callback:
            progress_callback('indexing', f'Indexing {len(chunks)} chunks...')
        
        # Get document info from database
        doc = models.get_document_by_id(document_id)
        document_info = {
            'document_id': document_id,
            'filename': doc['original_filename'] if doc else 'unknown',
            'subject': subject_name
        }
        
        # Get subject info
        subject = models.get_subject_by_name(subject_name)
        if not subject:
            result['error'] = f'Subject not found: {subject_name}'
            return result
        
        # Create/update FAISS index
        chunks_indexed = create_or_update_index(subject_name, chunks, document_info)
        
        # Step 6: Save chunks to database
        for i, chunk in enumerate(chunks):
            models.create_chunk(
                document_id=document_id,
                subject_id=subject['id'],
                chunk_index=i,
                content=chunk['content'],
                page_number=chunk.get('page_number'),
                source_info=json.dumps(document_info)
            )
        
        # Update document status
        models.update_document_status(document_id, 'processed')
        
        result['success'] = True
        result['chunks_created'] = chunks_indexed
        result['page_count'] = page_count
        
        if progress_callback:
            progress_callback('complete', f'Successfully indexed {chunks_indexed} chunks')
        
    except Exception as e:
        result['error'] = str(e)
        models.update_document_status(document_id, 'failed')
        
        if progress_callback:
            progress_callback('error', str(e))
    
    return result


def search_similar_chunks(
    subject_name: str,
    query: str,
    top_k: int = 5
) -> List[Dict[str, Any]]:
    """
    Search for similar chunks in a subject's index
    
    Args:
        subject_name: Subject to search in
        query: Search query text
        top_k: Number of results to return
        
    Returns:
        List of relevant chunks with scores
    """
    # Load index
    index, metadata = load_faiss_index(subject_name)
    
    if index is None or not metadata:
        return []
    
    # Generate query embedding
    query_embedding = generate_single_embedding(query)
    
    # Search
    distances, indices = index.search(query_embedding, min(top_k, len(metadata)))
    
    # Build results
    results = []
    for i, (dist, idx) in enumerate(zip(distances[0], indices[0])):
        if idx < len(metadata):
            chunk_meta = metadata[idx]
            results.append({
                'rank': i + 1,
                'score': float(dist),
                'content': chunk_meta['content'],
                'source_file': chunk_meta.get('source_file', 'unknown'),
                'page_number': chunk_meta.get('page_number'),
                'subject': chunk_meta.get('subject', subject_name)
            })
    
    return results


def get_index_stats(subject_name: str) -> Dict[str, Any]:
    """Get statistics about a subject's index"""
    index, metadata = load_faiss_index(subject_name)
    
    if index is None:
        return {
            'exists': False,
            'total_chunks': 0,
            'documents': []
        }
    
    # Get unique documents
    documents = {}
    for chunk in metadata:
        doc_id = chunk.get('document_id')
        if doc_id not in documents:
            documents[doc_id] = {
                'document_id': doc_id,
                'filename': chunk.get('source_file', 'unknown'),
                'chunk_count': 0
            }
        documents[doc_id]['chunk_count'] += 1
    
    return {
        'exists': True,
        'total_chunks': len(metadata),
        'documents': list(documents.values())
    }


def rebuild_subject_index(subject_name: str) -> Dict[str, Any]:
    """
    Rebuild the entire index for a subject from database chunks
    Useful for recovery or reprocessing
    """
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        return {'success': False, 'error': 'Subject not found'}
    
    # Get all chunks for the subject
    chunks = models.get_chunks_by_subject(subject['id'])
    
    if not chunks:
        return {'success': False, 'error': 'No chunks found for subject'}
    
    # Create new index
    embedding_dim = 384
    index = faiss.IndexFlatL2(embedding_dim)
    metadata = []
    
    # Generate embeddings in batches
    batch_size = 100
    texts = [chunk['content'] for chunk in chunks]
    
    for i in range(0, len(texts), batch_size):
        batch = texts[i:i+batch_size]
        embeddings = generate_embeddings(batch)
        index.add(embeddings)
        
        # Add metadata
        for j, chunk in enumerate(chunks[i:i+batch_size]):
            source_info = json.loads(chunk['source_info']) if chunk.get('source_info') else {}
            metadata.append({
                'chunk_index': len(metadata),
                'content': chunk['content'],
                'source_file': source_info.get('filename', 'unknown'),
                'page_number': chunk.get('page_number'),
                'document_id': chunk.get('document_id'),
                'subject': subject_name
            })
    
    # Save index
    save_faiss_index(subject_name, index, metadata)
    
    return {
        'success': True,
        'chunks_indexed': len(chunks)
    }
