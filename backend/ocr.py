"""
OCR Module for College RAG Chatbot
Handles OCR processing for scanned PDFs using PaddleOCR
"""

import os
import fitz  # PyMuPDF
from pathlib import Path
from typing import List, Tuple, Optional
import tempfile

# PaddleOCR imports - will be initialized lazily
_ocr_instance = None


def get_ocr():
    """
    Lazy initialization of PaddleOCR
    This ensures models are only loaded when needed
    """
    global _ocr_instance
    if _ocr_instance is None:
        # Disable model source check to avoid network connectivity issues
        os.environ['DISABLE_MODEL_SOURCE_CHECK'] = 'True'
        
        from paddleocr import PaddleOCR
        # Initialize PaddleOCR with minimal parameters for PaddleOCR v3
        # Note: use_angle_cls is not supported in v3, angle classification is automatic
        _ocr_instance = PaddleOCR(lang='en')
    return _ocr_instance


def pdf_page_to_image(pdf_path: str, page_num: int, dpi: int = 300) -> str:
    """
    Convert a PDF page to an image file
    
    Args:
        pdf_path: Path to the PDF file
        page_num: Page number (0-indexed)
        dpi: Resolution for the image
        
    Returns:
        Path to the temporary image file
    """
    doc = fitz.open(pdf_path)
    page = doc.load_page(page_num)
    
    # Create high-resolution image
    mat = fitz.Matrix(dpi / 72, dpi / 72)
    pix = page.get_pixmap(matrix=mat)
    
    # Save to temporary file
    temp_path = tempfile.mktemp(suffix='.png')
    pix.save(temp_path)
    
    doc.close()
    return temp_path


def ocr_image(image_path: str) -> str:
    """
    Perform OCR on a single image
    
    Args:
        image_path: Path to the image file
        
    Returns:
        Extracted text from the image
    """
    ocr = get_ocr()
    lines = []
    
    try:
        # PaddleOCR v3 uses predict() method
        result = ocr.predict(image_path)
        
        # Debug: print result structure
        print(f"OCR result type: {type(result)}")
        
        if result is None:
            return ""
        
        # Parse the result based on its structure
        if isinstance(result, dict):
            # Check for 'rec_texts' key (common in new API)
            if 'rec_texts' in result:
                texts = result.get('rec_texts', [])
                if isinstance(texts, list):
                    lines.extend([str(t) for t in texts if t])
            # Check for 'result' key
            elif 'result' in result:
                res = result['result']
                if isinstance(res, list):
                    for item in res:
                        if isinstance(item, dict) and 'rec_text' in item:
                            lines.append(item['rec_text'])
        elif isinstance(result, list):
            # Handle list of results
            for item in result:
                if isinstance(item, dict):
                    if 'rec_texts' in item:
                        texts = item.get('rec_texts', [])
                        lines.extend([str(t) for t in texts if t])
                    elif 'rec_text' in item:
                        lines.append(item['rec_text'])
                elif isinstance(item, list):
                    # Nested list structure
                    for subitem in item:
                        if isinstance(subitem, dict):
                            if 'rec_text' in subitem:
                                lines.append(subitem['rec_text'])
                            elif 'text' in subitem:
                                lines.append(subitem['text'])
                        elif isinstance(subitem, (list, tuple)) and len(subitem) >= 2:
                            # Old format: [[box, (text, confidence)], ...]
                            text_part = subitem[1]
                            if isinstance(text_part, (list, tuple)):
                                lines.append(str(text_part[0]))
                            else:
                                lines.append(str(text_part))
        
        if not lines:
            print(f"No text extracted. Result structure: {result}")
            
    except Exception as e:
        print(f"OCR Error: {e}")
        import traceback
        traceback.print_exc()
        return ""
    
    return '\n'.join(lines)


def ocr_pdf(pdf_path: str, progress_callback=None, max_workers: int = 4) -> Tuple[str, int]:
    """
    Perform OCR on an entire PDF file using multithreading for speed
    
    Args:
        pdf_path: Path to the PDF file
        progress_callback: Optional callback function(current_page, total_pages)
        max_workers: Maximum number of parallel OCR threads (default: 4)
        
    Returns:
        Tuple of (extracted_text, page_count)
    """
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import threading
    
    doc = fitz.open(pdf_path)
    page_count = len(doc)
    doc.close()
    
    # Dictionary to store results with page numbers as keys (for ordering)
    page_results = {}
    completed_count = [0]  # Use list for mutable counter in closure
    lock = threading.Lock()
    
    def process_page(page_num: int) -> Tuple[int, str]:
        """Process a single page - runs in thread"""
        image_path = None
        try:
            # Convert page to image
            image_path = pdf_page_to_image(pdf_path, page_num)
            
            # Perform OCR
            page_text = ocr_image(image_path)
            
            return page_num, page_text
        except Exception as e:
            print(f"Error processing page {page_num + 1}: {e}")
            return page_num, ""
        finally:
            # Clean up temporary image
            if image_path and os.path.exists(image_path):
                try:
                    os.remove(image_path)
                except:
                    pass
    
    # Determine optimal number of workers based on CPU cores
    import multiprocessing
    cpu_count = multiprocessing.cpu_count()
    # Use fewer workers to avoid memory issues with large models
    optimal_workers = min(max_workers, cpu_count, max(1, cpu_count // 2))
    
    print(f"Processing {page_count} pages with {optimal_workers} parallel workers...")
    
    # Process pages in parallel
    with ThreadPoolExecutor(max_workers=optimal_workers) as executor:
        # Submit all pages for processing
        future_to_page = {
            executor.submit(process_page, page_num): page_num 
            for page_num in range(page_count)
        }
        
        # Collect results as they complete
        for future in as_completed(future_to_page):
            page_num, page_text = future.result()
            page_results[page_num] = page_text
            
            # Update progress
            with lock:
                completed_count[0] += 1
                if progress_callback:
                    progress_callback(completed_count[0], page_count)
                print(f"OCR completed: {completed_count[0]}/{page_count} pages")
    
    # Assemble results in order
    all_text = []
    for page_num in range(page_count):
        all_text.append(f"\n--- Page {page_num + 1} ---\n")
        all_text.append(page_results.get(page_num, ""))
    
    print(f"OCR complete! Processed {page_count} pages.")
    return '\n'.join(all_text), page_count


def is_scanned_pdf(pdf_path: str, sample_pages: int = 3) -> bool:
    """
    Detect if a PDF is scanned (image-based) or text-based
    
    Strategy: Check if extracted text from sample pages is minimal
    compared to the page count. Scanned PDFs typically have very
    little or no extractable text.
    
    Args:
        pdf_path: Path to the PDF file
        sample_pages: Number of pages to sample
        
    Returns:
        True if the PDF appears to be scanned/image-based
    """
    doc = fitz.open(pdf_path)
    page_count = len(doc)
    
    # Sample pages evenly distributed
    pages_to_check = min(sample_pages, page_count)
    step = max(1, page_count // pages_to_check)
    
    total_text_length = 0
    
    for i in range(0, page_count, step):
        if i >= page_count:
            break
        page = doc.load_page(i)
        text = page.get_text()
        total_text_length += len(text.strip())
        
        # Early exit if we find substantial text
        if total_text_length > 500:
            doc.close()
            return False
    
    doc.close()
    
    # If average text per page is less than 100 characters, likely scanned
    avg_text_per_page = total_text_length / pages_to_check
    return avg_text_per_page < 100


def extract_text_from_pdf(pdf_path: str) -> Tuple[str, int, bool]:
    """
    Extract text from a PDF file
    Automatically detects if OCR is needed
    
    Args:
        pdf_path: Path to the PDF file
        
    Returns:
        Tuple of (extracted_text, page_count, was_ocr_used)
    """
    # Check if PDF is scanned
    is_scanned = is_scanned_pdf(pdf_path)
    
    if is_scanned:
        # Use OCR for scanned documents
        text, page_count = ocr_pdf(pdf_path)
        return text, page_count, True
    else:
        # Extract text directly using PyMuPDF
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        
        all_text = []
        for page_num in range(page_count):
            page = doc.load_page(page_num)
            text = page.get_text()
            
            # Add page marker
            all_text.append(f"\n--- Page {page_num + 1} ---\n")
            all_text.append(text)
        
        doc.close()
        return '\n'.join(all_text), page_count, False


def clean_extracted_text(text: str) -> str:
    """
    Clean extracted text by removing noise
    
    Removes:
    - Excessive whitespace
    - Page numbers (standalone numbers)
    - Common headers/footers
    - Unicode artifacts
    
    Args:
        text: Raw extracted text
        
    Returns:
        Cleaned text
    """
    import re
    
    lines = text.split('\n')
    cleaned_lines = []
    
    for line in lines:
        line = line.strip()
        
        # Skip empty lines
        if not line:
            continue
        
        # Skip standalone page numbers
        if re.match(r'^[\d\s\-–—]+$', line):
            continue
        
        # Skip very short lines that are likely artifacts
        if len(line) < 3 and not line.isalpha():
            continue
        
        # Skip common headers/footers patterns
        skip_patterns = [
            r'^page\s+\d+',
            r'^\d+\s*$',
            r'^chapter\s+\d+\s*$',
            r'^unit\s+\d+\s*$',
            r'^www\.',
            r'^\[.*\]$',  # Reference markers
        ]
        
        should_skip = False
        for pattern in skip_patterns:
            if re.match(pattern, line.lower()):
                should_skip = True
                break
        
        if should_skip:
            continue
        
        # Clean up the line
        # Remove multiple spaces
        line = re.sub(r'\s+', ' ', line)
        
        # Remove Unicode artifacts
        line = line.encode('ascii', 'ignore').decode('ascii')
        
        if line:
            cleaned_lines.append(line)
    
    return '\n'.join(cleaned_lines)


def get_pdf_page_count(pdf_path: str) -> int:
    """Get the number of pages in a PDF"""
    doc = fitz.open(pdf_path)
    count = len(doc)
    doc.close()
    return count
