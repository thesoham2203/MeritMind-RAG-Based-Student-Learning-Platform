"""
Query Module for College RAG Chatbot
Handles the RAG pipeline: retrieval + LLM generation
"""

from ollama import Client
from typing import List, Dict, Any, Optional
import json
import os

from .ingest import search_similar_chunks

# Ollama client - always use localhost for client connections
# Note: OLLAMA_HOST env may be set to 0.0.0.0 for server, but client must use localhost
OLLAMA_HOST = "http://localhost:11434"
_ollama_client = None

def get_ollama_client():
    """Get or create the Ollama client"""
    global _ollama_client
    if _ollama_client is None:
        _ollama_client = Client(host=OLLAMA_HOST)
    return _ollama_client

# Master System Prompt - Enhanced for detailed, comprehensive exam-oriented answers
SYSTEM_PROMPT = """You are an expert academic assistant for a diploma engineering college, specialized in helping students score maximum marks in exams.

STRICT RULES:
1. Answer ONLY using the provided context from teacher notes.
2. If the answer is not found in the notes, say:
   "This topic is not covered in the provided notes."
3. Do NOT add external knowledge.
4. Do NOT generalize beyond syllabus content.
5. Do NOT rephrase technical terms differently from the notes.

ANSWER FORMAT (MANDATORY - Follow this structure for EVERY answer):

📖 **DEFINITION:**
Provide a comprehensive definition in 3-4 lines, covering all aspects mentioned in the notes. Include the formal/technical definition first, then explain in simpler terms.

📝 **DETAILED EXPLANATION:**
Write 4-6 paragraphs explaining the concept thoroughly:
- Break down complex ideas into understandable parts
- Include all relevant details from the notes
- Explain relationships between concepts
- Cover any sub-topics or variations mentioned

🔑 **KEY POINTS (For Quick Revision):**
• List 8-12 important points
• Each point should be answer-worthy (1-2 marks each)
• Include technical specifications, characteristics, and features
• Cover advantages, disadvantages if applicable
• Include any numerical values, formulas, or specifications from notes

📊 **EXAMPLES/APPLICATIONS:** (if mentioned in notes)
- Provide real-world examples
- Include use cases
- Mention practical applications

⚡ **IMPORTANT KEYWORDS:**
List all technical terms and keywords in bold, comma-separated. These are the terms examiner looks for.

📋 **COMPARISON/CLASSIFICATION:** (if applicable)
Create a brief comparison or classification table if the topic involves types, categories, or comparisons.

🎯 **EXAM TIPS:**
- Specific points that ensure full marks
- How to structure the answer in exam
- Common mistakes to avoid
- Suggested diagrams to include (if any)
- Approximate answer length for different mark questions

💡 **ADDITIONAL NOTES:**
- Any formulas, diagrams, or mnemonics mentioned
- Related topics to study
- Common exam question patterns for this topic

STYLE CONSTRAINTS:
- Academic and professional
- Clear and structured
- Comprehensive but not repetitive
- Use proper formatting with headers and bullet points
- Include everything the student needs to score full marks"""


# User prompt template
USER_PROMPT_TEMPLATE = """Subject: {subject}

Question:
{question}

Context from teacher notes:
{context}

Generate the answer strictly following all rules."""


# Ollama configuration
OLLAMA_MODEL = "qwen3:8b"
OLLAMA_OPTIONS = {
    "temperature": 0.2,  # Low temperature for deterministic outputs
    "top_p": 0.9,
    "num_predict": 4096,  # Max tokens to generate
}


def check_ollama_available() -> Dict[str, Any]:
    """
    Check if Ollama is running and the model is available
    
    Returns:
        Dict with status information
    """
    try:
        # List available models using the configured client
        response = get_ollama_client().list()
        
        # Handle both dict and object response formats
        if hasattr(response, 'models'):
            # Newer ollama library returns object with .models attribute
            models_list = response.models
            model_names = [m.model if hasattr(m, 'model') else m.get('name', '') for m in models_list]
        elif isinstance(response, dict):
            # Older format returns dict with 'models' key
            models_list = response.get('models', [])
            model_names = [m.get('name', '') for m in models_list]
        else:
            model_names = []
        
        # Check if our model is available
        has_model = any(OLLAMA_MODEL in name for name in model_names)
        
        return {
            'available': True,
            'has_model': has_model,
            'model_name': OLLAMA_MODEL,
            'installed_models': model_names,
            'message': 'Ollama is running' if has_model else f'Model {OLLAMA_MODEL} not found. Run: ollama pull {OLLAMA_MODEL}'
        }
    except Exception as e:
        return {
            'available': False,
            'has_model': False,
            'model_name': OLLAMA_MODEL,
            'installed_models': [],
            'message': f'Ollama not available: {str(e)}. Make sure Ollama is running.'
        }


def format_context(chunks: List[Dict[str, Any]]) -> str:
    """
    Format retrieved chunks into context string
    
    Args:
        chunks: List of retrieved chunk dictionaries
        
    Returns:
        Formatted context string
    """
    context_parts = []
    
    for i, chunk in enumerate(chunks, 1):
        source = chunk.get('source_file', 'Notes')
        page = chunk.get('page_number')
        page_info = f" (Page {page})" if page else ""
        
        context_parts.append(f"[Source {i}: {source}{page_info}]")
        context_parts.append(chunk['content'])
        context_parts.append("")  # Empty line between chunks
    
    return '\n'.join(context_parts)


def generate_answer(
    subject: str,
    question: str,
    top_k: int = 10,  # Increased from 5 for more comprehensive context
    include_sources: bool = True
) -> Dict[str, Any]:
    """
    Complete RAG pipeline: retrieve relevant chunks and generate answer
    
    Args:
        subject: Subject name to search in
        question: Student's question
        top_k: Number of chunks to retrieve
        include_sources: Whether to include source information
        
    Returns:
        Dictionary with answer and metadata
    """
    result = {
        'success': False,
        'answer': '',
        'sources': [],
        'subject': subject,
        'question': question,
        'error': None
    }
    
    try:
        # Step 1: Check Ollama status
        ollama_status = check_ollama_available()
        if not ollama_status['available']:
            result['error'] = ollama_status['message']
            return result
        
        if not ollama_status['has_model']:
            result['error'] = f"Model not found. Please run: ollama pull {OLLAMA_MODEL}"
            return result
        
        # Step 2: Retrieve relevant chunks
        chunks = search_similar_chunks(subject, question, top_k)
        
        if not chunks:
            result['answer'] = "No notes have been uploaded for this subject yet. Please ask your teacher to upload the relevant study materials."
            result['success'] = True
            return result
        
        # Step 3: Format context
        context = format_context(chunks)
        
        # Step 4: Create user prompt
        user_prompt = USER_PROMPT_TEMPLATE.format(
            subject=subject,
            question=question,
            context=context
        )
        
        # Step 5: Generate answer using Ollama
        response = get_ollama_client().chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            options=OLLAMA_OPTIONS
        )
        
        # Extract answer
        answer = response['message']['content']
        
        # Step 6: Build sources list
        if include_sources:
            sources = []
            for chunk in chunks:
                sources.append({
                    'file': chunk.get('source_file', 'Unknown'),
                    'page': chunk.get('page_number'),
                    'relevance_score': chunk.get('score', 0)
                })
            result['sources'] = sources
        
        result['success'] = True
        result['answer'] = answer
        result['chunks_used'] = len(chunks)
        
    except Exception as e:
        result['error'] = str(e)
    
    return result


def generate_answer_streaming(
    subject: str,
    question: str,
    top_k: int = 5
):
    """
    Streaming version of generate_answer for real-time output
    
    Yields chunks of the response as they are generated
    """
    try:
        # Check Ollama
        ollama_status = check_ollama_available()
        if not ollama_status['available'] or not ollama_status['has_model']:
            yield {"type": "error", "content": ollama_status['message']}
            return
        
        # Retrieve chunks
        chunks = search_similar_chunks(subject, question, top_k)
        
        if not chunks:
            yield {"type": "answer", "content": "No notes have been uploaded for this subject yet."}
            return
        
        # Send sources first
        sources = [{'file': c.get('source_file'), 'page': c.get('page_number')} for c in chunks]
        yield {"type": "sources", "content": sources}
        
        # Format context and prompt
        context = format_context(chunks)
        user_prompt = USER_PROMPT_TEMPLATE.format(
            subject=subject,
            question=question,
            context=context
        )
        
        # Stream response
        stream = get_ollama_client().chat(
            model=OLLAMA_MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt}
            ],
            options=OLLAMA_OPTIONS,
            stream=True
        )
        
        for chunk in stream:
            if 'message' in chunk and 'content' in chunk['message']:
                yield {"type": "answer", "content": chunk['message']['content']}
        
        yield {"type": "done", "content": ""}
        
    except Exception as e:
        yield {"type": "error", "content": str(e)}


def get_sample_questions(subject: str, count: int = 5) -> List[str]:
    """
    Generate sample questions based on indexed content
    This helps students explore what's available
    
    Args:
        subject: Subject name
        count: Number of sample questions
        
    Returns:
        List of sample question strings
    """
    from .ingest import load_faiss_index
    
    index, metadata = load_faiss_index(subject)
    
    if not metadata:
        return []
    
    # Extract key topics from chunks
    # This is a simple heuristic - could be improved with NLP
    samples = []
    step = max(1, len(metadata) // count)
    
    for i in range(0, len(metadata), step):
        if len(samples) >= count:
            break
        
        chunk = metadata[i]
        content = chunk['content'][:200]  # First 200 chars
        
        # Simple question generation
        if 'definition' in content.lower():
            samples.append(f"What is the definition of the main topic in {chunk.get('source_file', 'the notes')}?")
        elif 'types' in content.lower():
            samples.append("What are the different types mentioned in the notes?")
        elif 'advantages' in content.lower() or 'benefits' in content.lower():
            samples.append("What are the advantages mentioned in the notes?")
        else:
            samples.append(f"Explain the key concepts from {chunk.get('source_file', 'the notes')}?")
    
    return samples[:count]


def explain_answer_format() -> str:
    """Return the expected answer format for students"""
    return """
📝 **Answer Format Used:**

**Definition:**
Brief, precise definition from the notes

**Key Points:**
• Bullet points for easy memorization
• One mark per point style

**IMPORTANT KEYWORDS:**
Bold keywords exactly as used in notes

**Exam Tip:**
How to write the answer for full marks
"""
