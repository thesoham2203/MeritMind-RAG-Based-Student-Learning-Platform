"""
Main FastAPI Application for College RAG Chatbot
Entry point for the offline, exam-oriented academic assistant
"""

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel
from typing import Optional, List
from pathlib import Path
import json

# Import routers and modules
from .auth import router as auth_router
from .upload import router as upload_router
from .query import (
    generate_answer, 
    generate_answer_streaming, 
    check_ollama_available,
    get_sample_questions,
    explain_answer_format
)
from . import models

# Initialize database
models.init_database()

# Create FastAPI app
app = FastAPI(
    title="College RAG Chatbot",
    description="Offline, exam-oriented academic assistant for diploma engineering",
    version="1.0.0"
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allow all origins for local development
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(upload_router)

# Paths
BASE_DIR = Path(__file__).parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


# ============== Pydantic Models ==============

class QuestionRequest(BaseModel):
    subject: str
    question: str
    top_k: Optional[int] = 5


class AnswerResponse(BaseModel):
    success: bool
    answer: str
    sources: List[dict] = []
    subject: str
    question: str
    error: Optional[str] = None


# ============== Health & Status Endpoints ==============

@app.get("/")
async def root():
    """Root endpoint - serve frontend or API info"""
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {
        "name": "College RAG Chatbot API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    ollama_status = check_ollama_available()
    
    return {
        "status": "healthy",
        "database": "connected",
        "ollama": ollama_status
    }


@app.get("/api/status")
async def system_status():
    """Get complete system status"""
    ollama_status = check_ollama_available()
    subjects = models.get_all_subjects()
    
    total_docs = 0
    total_chunks = 0
    for subj in subjects:
        docs = models.get_documents_by_subject(subj['id'])
        total_docs += len(docs)
        total_chunks += models.get_chunk_count_by_subject(subj['id'])
    
    return {
        "system": "College RAG Chatbot",
        "version": "1.0.0",
        "ollama": ollama_status,
        "statistics": {
            "total_subjects": len(subjects),
            "total_documents": total_docs,
            "total_chunks": total_chunks
        },
        "subjects": [s['name'] for s in subjects]
    }


# ============== Query Endpoints ==============

@app.post("/api/query", response_model=AnswerResponse)
async def ask_question(request: QuestionRequest):
    """
    Ask a question about a subject
    
    This is the main RAG endpoint:
    1. Retrieves relevant chunks from the subject's FAISS index
    2. Sends context + question to Ollama LLM
    3. Returns structured, exam-oriented answer
    """
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    if not request.subject.strip():
        raise HTTPException(status_code=400, detail="Subject must be specified")
    
    # Check if subject exists
    subject = models.get_subject_by_name(request.subject)
    if not subject:
        raise HTTPException(status_code=404, detail=f"Subject '{request.subject}' not found")
    
    # Generate answer
    result = generate_answer(
        subject=request.subject,
        question=request.question,
        top_k=request.top_k or 5
    )
    
    return AnswerResponse(**result)


@app.post("/api/query/stream")
async def ask_question_streaming(request: QuestionRequest):
    """
    Streaming version of ask_question
    Returns server-sent events for real-time answer display
    """
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question cannot be empty")
    
    async def event_generator():
        for chunk in generate_answer_streaming(
            subject=request.subject,
            question=request.question,
            top_k=request.top_k or 5
        ):
            yield f"data: {json.dumps(chunk)}\n\n"
    
    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream"
    )


@app.get("/api/subjects/{subject_name}/sample-questions")
async def get_sample_questions_endpoint(subject_name: str, count: int = 5):
    """
    Get sample questions for a subject
    Helps students explore available content
    """
    subject = models.get_subject_by_name(subject_name)
    if not subject:
        raise HTTPException(status_code=404, detail="Subject not found")
    
    questions = get_sample_questions(subject_name, count)
    return {"subject": subject_name, "sample_questions": questions}


@app.get("/api/answer-format")
async def get_answer_format():
    """
    Get explanation of the answer format
    """
    return {"format_explanation": explain_answer_format()}


# ============== Static File Serving ==============

# Serve frontend static files
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/manifest.json")
async def serve_manifest():
    """Serve PWA manifest"""
    manifest_file = FRONTEND_DIR / "manifest.json"
    if manifest_file.exists():
        return FileResponse(manifest_file, media_type="application/manifest+json")
    raise HTTPException(status_code=404, detail="Manifest not found")


@app.get("/sw.js")
async def serve_service_worker():
    """Serve service worker from root for proper scope"""
    sw_file = FRONTEND_DIR / "sw.js"
    if sw_file.exists():
        return FileResponse(sw_file, media_type="application/javascript")
    raise HTTPException(status_code=404, detail="Service worker not found")


@app.get("/app")
async def serve_app():
    """Serve the main application"""
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    raise HTTPException(status_code=404, detail="Frontend not found")


# ============== Startup Events ==============

@app.on_event("startup")
async def startup_event():
    """
    Runs on application startup
    """
    print("=" * 50)
    print("College RAG Chatbot Starting...")
    print("=" * 50)
    
    # Initialize database
    models.init_database()
    print("✓ Database initialized")
    
    # Check Ollama status
    ollama_status = check_ollama_available()
    if ollama_status['available']:
        if ollama_status['has_model']:
            print(f"✓ Ollama ready with model: {ollama_status['model_name']}")
        else:
            print(f"⚠ Ollama running but model not found: {ollama_status['model_name']}")
            print(f"  Run: ollama pull {ollama_status['model_name']}")
    else:
        print("⚠ Ollama not available")
        print("  Make sure Ollama is installed and running")
    
    # Create default admin if needed
    admin = models.get_user_by_username("admin")
    if not admin:
        from .auth import hash_password
        models.create_user("admin", hash_password("admin123"), "admin")
        print("✓ Default admin user created (admin/admin123)")
    
    print("=" * 50)
    print("Server ready! Access at: http://localhost:8000")
    print("API docs at: http://localhost:8000/docs")
    print("=" * 50)


# ============== Error Handlers ==============

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler"""
    from fastapi.responses import JSONResponse
    return JSONResponse(
        status_code=500,
        content={
            "error": True,
            "message": str(exc),
            "path": request.url.path
        }
    )

