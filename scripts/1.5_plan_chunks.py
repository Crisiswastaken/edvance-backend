#!/usr/bin/env python3
"""Intelligent Semantic Chunk Planning.

This script uploads the full PDF to Gemini API and requests intelligent
chunk boundaries based on concept/topic structure, avoiding cuts in the
middle of concepts.
"""

import sys
import os
import json

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_plan_chunks_args
from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write_text, save_json
from utils.gemini_client import GeminiClient
from utils.storage_handler import create_storage_handler_from_args
import logging

try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logging.warning("PyMuPDF not installed. Install with: pip install PyMuPDF")


SEMANTIC_PLANNING_PROMPT = """You are a document analyst. I will attach a multi-page PDF (lecture notes). Return a JSON array of chunks that partition the document by concept boundaries. Each chunk object must contain: {"chunk": int, "start": int, "end": int, "topic": "short title"}.

Constraints:
- Use page numbers starting at 1.
- Each chunk must be ≥ 5 pages and ≤ 12 pages.
- Do not split a concept across chunks — place boundaries at natural concept/topic borders (section headings, complete examples, end of algorithms, etc.).
- Try to make chunks as large as possible (prefer larger chunks up to 12 pages) while not cutting concepts.
- If a single concept exceeds 12 pages, allow that chunk to exceed 12 but mark it with "oversize": true.

Return only valid JSON, nothing else. Example:
[
  {"chunk":1,"start":1,"end":7,"topic":"Intro & OS Basics"},
  {"chunk":2,"start":8,"end":18,"topic":"Process & Memory Management"}
]"""


def get_pdf_page_count(pdf_path: str) -> int:
    """
    Get the number of pages in a PDF file.
    
    Args:
        pdf_path: Path to PDF file
        
    Returns:
        Number of pages
    """
    if not PYMUPDF_AVAILABLE:
        logging.error("PyMuPDF library not available. Install with: pip install PyMuPDF")
        sys.exit(1)
    
    try:
        doc = fitz.open(pdf_path)
        page_count = len(doc)
        doc.close()
        return page_count
    except Exception as e:
        logging.error(f"Failed to read PDF: {e}", exc_info=True)
        sys.exit(1)


def create_fallback_chunks(total_pages: int, pages_per_chunk: int = 10) -> list:
    """
    Create simple fallback chunk boundaries based on fixed page ranges.
    
    Args:
        total_pages: Total number of pages in PDF
        pages_per_chunk: Number of pages per chunk
        
    Returns:
        List of chunk dictionaries
    """
    chunks = []
    chunk_num = 1
    
    for start in range(1, total_pages + 1, pages_per_chunk):
        end = min(start + pages_per_chunk - 1, total_pages)
        chunks.append({
            "chunk": chunk_num,
            "start": start,
            "end": end,
            "topic": f"Pages {start}-{end}",
            "fallback": True
        })
        chunk_num += 1
    
    return chunks


def validate_and_fix_chunks(chunks: list, total_pages: int) -> list:
    """
    Validate and fix chunk boundaries to ensure correctness.
    
    Args:
        chunks: List of chunk dictionaries from Gemini
        total_pages: Total number of pages in PDF
        
    Returns:
        Validated and fixed list of chunks
    """
    if not chunks:
        return []
    
    # Sort by start page
    chunks = sorted(chunks, key=lambda x: x.get('start', 0))
    
    # Renumber chunks sequentially
    for i, chunk in enumerate(chunks, start=1):
        chunk['chunk'] = i
    
    # Validate constraints
    validated_chunks = []
    last_end = 0
    
    for chunk in chunks:
        start = chunk.get('start', 0)
        end = chunk.get('end', 0)
        
        # Skip invalid chunks
        if start <= 0 or end <= 0 or start > end or start > total_pages:
            logging.warning(f"Skipping invalid chunk: {chunk}")
            continue
        
        # Fix gaps - if there's a gap, include it in the previous chunk or create a filler
        if start > last_end + 1:
            logging.warning(f"Gap detected between page {last_end} and {start}")
            if validated_chunks:
                # Extend previous chunk to cover gap
                validated_chunks[-1]['end'] = start - 1
                validated_chunks[-1]['topic'] += " (extended)"
        
        # Fix overlaps
        if start <= last_end:
            logging.warning(f"Overlap detected at page {start}")
            start = last_end + 1
            chunk['start'] = start
        
        # Cap end at total_pages
        if end > total_pages:
            end = total_pages
            chunk['end'] = end
        
        validated_chunks.append(chunk)
        last_end = end
    
    # Ensure we cover all pages to the end
    if validated_chunks and validated_chunks[-1]['end'] < total_pages:
        validated_chunks[-1]['end'] = total_pages
        validated_chunks[-1]['topic'] += " (extended to end)"
    
    return validated_chunks


def plan_semantic_chunks(
    pdf_path: str,
    output_path: str,
    api_key: str = None,
    fallback_pages: int = 10
) -> bool:
    """
    Plan intelligent chunk boundaries using Gemini API.
    
    Args:
        pdf_path: Path to input PDF
        output_path: Path to output JSON file with chunk plan
        api_key: Gemini API key
        fallback_pages: Pages per chunk for fallback heuristic
        
    Returns:
        True if successful
    """
    logging.info(f"Planning semantic chunks for: {pdf_path}")
    
    # Validate input
    if not os.path.exists(pdf_path):
        logging.error(f"Input file not found: {pdf_path}")
        return False
    
    # Get page count
    total_pages = get_pdf_page_count(pdf_path)
    logging.info(f"Total pages: {total_pages}")
    
    # Initialize Gemini client
    try:
        client = GeminiClient(
            api_key=api_key,
            model='gemini-2.0-flash-001',
            logger=logging.getLogger()
        )
    except Exception as e:
        logging.warning(f"Failed to initialize Gemini client: {e}")
        logging.info("Using fallback chunking strategy")
        chunks = create_fallback_chunks(total_pages, fallback_pages)
        save_json(output_path, {'chunks': chunks, 'total_pages': total_pages, 'method': 'fallback'})
        return True
    
    # Upload PDF and get semantic boundaries
    try:
        logging.info("Uploading full PDF to Gemini for semantic analysis...")
        uploaded_file = client.upload_file(pdf_path)
        
        logging.info("Requesting semantic chunk boundaries...")
        
        # Generate content with planning prompt
        response = client.client.models.generate_content(
            model=client.model,
            contents=[SEMANTIC_PLANNING_PROMPT, uploaded_file]
        )
        
        response_text = response.text if hasattr(response, 'text') else str(response)
        logging.debug(f"Gemini response: {response_text}")
        
        # Clean up uploaded file
        try:
            client.delete_file(uploaded_file.name if hasattr(uploaded_file, 'name') else str(uploaded_file))
        except:
            pass
        
        # Parse JSON response
        try:
            # Try to extract JSON from response (in case there's extra text)
            json_start = response_text.find('[')
            json_end = response_text.rfind(']') + 1
            
            if json_start >= 0 and json_end > json_start:
                json_str = response_text[json_start:json_end]
                chunks = json.loads(json_str)
            else:
                raise ValueError("No JSON array found in response")
            
            if not isinstance(chunks, list):
                raise ValueError("Response is not a JSON array")
            
            logging.info(f"Received {len(chunks)} semantic chunks from Gemini")
            
            # Validate and fix chunks
            chunks = validate_and_fix_chunks(chunks, total_pages)
            
            if not chunks:
                raise ValueError("No valid chunks after validation")
            
            logging.info(f"Validated {len(chunks)} chunks")
            
            # Log chunk boundaries
            for chunk in chunks:
                logging.info(
                    f"  Chunk {chunk['chunk']}: Pages {chunk['start']}-{chunk['end']} "
                    f"({chunk['end'] - chunk['start'] + 1} pages) - {chunk.get('topic', 'Untitled')}"
                )
            
            # Save chunk plan
            chunk_plan = {
                'chunks': chunks,
                'total_pages': total_pages,
                'method': 'semantic',
                'source': 'gemini-api'
            }
            save_json(output_path, chunk_plan)
            
            logging.info(f"Chunk plan saved to: {output_path}")
            return True
            
        except (json.JSONDecodeError, ValueError) as e:
            logging.warning(f"Failed to parse Gemini response as JSON: {e}")
            logging.info("Falling back to heuristic chunking")
            chunks = create_fallback_chunks(total_pages, fallback_pages)
            chunk_plan = {
                'chunks': chunks,
                'total_pages': total_pages,
                'method': 'fallback',
                'reason': f'json_parse_error: {str(e)}'
            }
            save_json(output_path, chunk_plan)
            return True
            
    except Exception as e:
        logging.error(f"Failed to get semantic chunks from Gemini: {e}", exc_info=True)
        logging.info("Falling back to heuristic chunking")
        chunks = create_fallback_chunks(total_pages, fallback_pages)
        chunk_plan = {
            'chunks': chunks,
            'total_pages': total_pages,
            'method': 'fallback',
            'reason': f'api_error: {str(e)}'
        }
        save_json(output_path, chunk_plan)
        return True


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_plan_chunks_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input PDF (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    if storage.use_firebase:
        pdf_filename = os.path.basename(args.input)
        remote_pdf = path_builder.converted_pdf(pdf_filename)
        temp_input = storage.get_file_for_processing(remote_pdf, args.input, "Input PDF")
        input_path = temp_input
        logging.info(f"Downloaded input PDF from Firebase: {remote_pdf}")
    
    try:
        # Get API key from environment variable
        api_key = os.getenv('GEMINI_API_KEY')
        
        # Plan chunks (local processing with Gemini API)
        success = plan_semantic_chunks(
            input_path,
            args.output,
            api_key,
            args.fallback_pages
        )
        
        # Upload chunk plan to Firebase if enabled
        if success and storage.use_firebase:
            try:
                remote_plan = path_builder.chunk_plan_file()
                storage.save_processed_file(args.output, remote_plan, "Chunk plan", cleanup_local=False)
                logging.info(f"Uploaded chunk plan to Firebase: {remote_plan}")
            except Exception as e:
                logging.error(f"Failed to upload chunk plan to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0 if success else 1)
    finally:
        # Cleanup temp input file
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)


if __name__ == '__main__':
    main()
