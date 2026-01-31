"""
Database Models for College RAG Chatbot
Using SQLite for simplicity and offline operation
"""

import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Any
from pathlib import Path

# Database path
DB_PATH = Path(__file__).parent / "db.sqlite"


def get_connection() -> sqlite3.Connection:
    """Get database connection with row factory"""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_database():
    """Initialize database with all required tables"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Users table (for admin authentication)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT DEFAULT 'admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Subjects table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT,
            semester INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # Add semester column if it doesn't exist (for existing databases)
    try:
        cursor.execute("ALTER TABLE subjects ADD COLUMN semester INTEGER DEFAULT 1")
    except:
        pass  # Column already exists
    
    # Documents table (uploaded PDFs)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            original_filename TEXT NOT NULL,
            file_path TEXT NOT NULL,
            is_scanned BOOLEAN DEFAULT FALSE,
            page_count INTEGER,
            status TEXT DEFAULT 'pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            processed_at TIMESTAMP,
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)
    
    # Chunks table (processed text chunks)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER NOT NULL,
            subject_id INTEGER NOT NULL,
            chunk_index INTEGER NOT NULL,
            content TEXT NOT NULL,
            page_number INTEGER,
            source_info TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (document_id) REFERENCES documents(id),
            FOREIGN KEY (subject_id) REFERENCES subjects(id)
        )
    """)
    
    conn.commit()
    conn.close()
    print("Database initialized successfully!")


# ============== User Operations ==============

def create_user(username: str, password_hash: str, role: str = "admin") -> int:
    """Create a new user"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
        (username, password_hash, role)
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return user_id


def get_user_by_username(username: str) -> Optional[Dict[str, Any]]:
    """Get user by username"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM users WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


# ============== Subject Operations ==============

def create_subject(name: str, description: str = "", semester: int = 1) -> int:
    """Create a new subject"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO subjects (name, description, semester) VALUES (?, ?, ?)",
        (name, description, semester)
    )
    conn.commit()
    subject_id = cursor.lastrowid
    conn.close()
    return subject_id


def get_all_subjects() -> List[Dict[str, Any]]:
    """Get all subjects ordered by semester then name"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects ORDER BY semester, name")
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_subjects_by_semester(semester: int) -> List[Dict[str, Any]]:
    """Get subjects for a specific semester"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects WHERE semester = ? ORDER BY name", (semester,))
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_subject_by_name(name: str) -> Optional[Dict[str, Any]]:
    """Get subject by name"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects WHERE name = ?", (name,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def get_subject_by_id(subject_id: int) -> Optional[Dict[str, Any]]:
    """Get subject by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subjects WHERE id = ?", (subject_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_subject(subject_id: int) -> bool:
    """Delete a subject and all associated data"""
    conn = get_connection()
    cursor = conn.cursor()
    # Delete chunks first
    cursor.execute("DELETE FROM chunks WHERE subject_id = ?", (subject_id,))
    # Delete documents
    cursor.execute("DELETE FROM documents WHERE subject_id = ?", (subject_id,))
    # Delete subject
    cursor.execute("DELETE FROM subjects WHERE id = ?", (subject_id,))
    conn.commit()
    affected = cursor.rowcount
    conn.close()
    return affected > 0


# ============== Document Operations ==============

def create_document(
    subject_id: int,
    filename: str,
    original_filename: str,
    file_path: str,
    is_scanned: bool = False,
    page_count: int = 0
) -> int:
    """Create a new document record"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO documents 
           (subject_id, filename, original_filename, file_path, is_scanned, page_count, status) 
           VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
        (subject_id, filename, original_filename, file_path, is_scanned, page_count)
    )
    conn.commit()
    doc_id = cursor.lastrowid
    conn.close()
    return doc_id


def update_document_status(doc_id: int, status: str):
    """Update document processing status"""
    conn = get_connection()
    cursor = conn.cursor()
    if status == "processed":
        cursor.execute(
            "UPDATE documents SET status = ?, processed_at = ? WHERE id = ?",
            (status, datetime.now(), doc_id)
        )
    else:
        cursor.execute(
            "UPDATE documents SET status = ? WHERE id = ?",
            (status, doc_id)
        )
    conn.commit()
    conn.close()


def get_documents_by_subject(subject_id: int) -> List[Dict[str, Any]]:
    """Get all documents for a subject"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM documents WHERE subject_id = ? ORDER BY created_at DESC",
        (subject_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_document_by_id(doc_id: int) -> Optional[Dict[str, Any]]:
    """Get document by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


# ============== Chunk Operations ==============

def create_chunk(
    document_id: int,
    subject_id: int,
    chunk_index: int,
    content: str,
    page_number: int = None,
    source_info: str = None
) -> int:
    """Create a new chunk record"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        """INSERT INTO chunks 
           (document_id, subject_id, chunk_index, content, page_number, source_info) 
           VALUES (?, ?, ?, ?, ?, ?)""",
        (document_id, subject_id, chunk_index, content, page_number, source_info)
    )
    conn.commit()
    chunk_id = cursor.lastrowid
    conn.close()
    return chunk_id


def get_chunks_by_subject(subject_id: int) -> List[Dict[str, Any]]:
    """Get all chunks for a subject"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM chunks WHERE subject_id = ? ORDER BY document_id, chunk_index",
        (subject_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_chunk_by_id(chunk_id: int) -> Optional[Dict[str, Any]]:
    """Get chunk by ID"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM chunks WHERE id = ?", (chunk_id,))
    row = cursor.fetchone()
    conn.close()
    return dict(row) if row else None


def delete_chunks_by_document(document_id: int):
    """Delete all chunks for a document"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))
    conn.commit()
    conn.close()


def get_chunks_by_document(document_id: int) -> List[Dict[str, Any]]:
    """Get all chunks for a document"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute(
        "SELECT * FROM chunks WHERE document_id = ? ORDER BY chunk_index",
        (document_id,)
    )
    rows = cursor.fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_chunk_count_by_subject(subject_id: int) -> int:
    """Get count of chunks for a subject"""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT COUNT(*) FROM chunks WHERE subject_id = ?", (subject_id,))
    count = cursor.fetchone()[0]
    conn.close()
    return count


# Initialize database on module import
if not DB_PATH.exists():
    init_database()
