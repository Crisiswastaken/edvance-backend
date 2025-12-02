#!/usr/bin/env python3
"""Chunk PDF into smaller files.

This script splits a PDF file into multiple smaller PDF files,
each containing a specified number of pages.
"""

import sys
import os
from typing import List, Tuple

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_chunk_args
from utils.logging import setup_basic_logging
from utils.file_utils import ensure_directory, save_json, get_base_name
from utils.storage_handler import create_storage_handler_from_args
import logging

try:
    from pypdf import PdfReader, PdfWriter
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False
    logging.warning("pypdf not installed. Install with: pip install pypdf")


def chunk_pdf(
    input_path: str,
    output_dir: str,
    pages_per_chunk: int = 10,
    chunk_plan_path: str = None,
    base_name_override: str = None
) -> Tuple[List[str], str]:
    """
    Chunk a PDF file into smaller PDF files.
    
    Args:
        input_path: Input PDF file path (may be temp file in Firebase mode)
        base_name_override: Override base name for output files (useful when input_path is temp file)
        output_dir: Output directory for chunks
        pages_per_chunk: Number of pages per chunk (used if chunk_plan_path is None)
        chunk_plan_path: Optional path to JSON file with semantic chunk boundaries
        
    Returns:
        Tuple of (list of chunk file paths, manifest file path)
        
    Raises:
        SystemExit: If chunking fails
    """
    if not PYPDF_AVAILABLE:
        logging.error("pypdf library not available. Install with: pip install pypdf")
        sys.exit(1)
    
    logging.info(f"Chunking PDF: {input_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        sys.exit(1)
    
    # Ensure output directory exists
    ensure_directory(output_dir)
    
    try:
        # Read input PDF
        reader = PdfReader(input_path)
        num_pages = len(reader.pages)
        
        logging.info(f"Total pages: {num_pages}")
        
        # Load chunk plan if provided
        chunk_boundaries = None
        if chunk_plan_path and os.path.exists(chunk_plan_path):
            from utils.file_utils import load_json
            chunk_plan = load_json(chunk_plan_path)
            chunk_boundaries = chunk_plan.get('chunks', [])
            logging.info(f"Using semantic chunk plan from: {chunk_plan_path}")
            logging.info(f"Plan method: {chunk_plan.get('method', 'unknown')}")
        
        # Get base name for output files
        if base_name_override:
            base_name = base_name_override
        else:
            base_name = get_base_name(input_path, include_ext=False)
        
        # Track chunk information
        chunks = []
        
        # Create chunks based on plan or fixed size
        if chunk_boundaries:
            # Use semantic boundaries from plan
            num_chunks = len(chunk_boundaries)
            logging.info(f"Creating {num_chunks} semantic chunks")
            
            for chunk_info in chunk_boundaries:
                chunk_idx = chunk_info['chunk'] - 1  # Convert to 0-indexed
                start_page = chunk_info['start'] - 1  # Convert to 0-indexed
                end_page = chunk_info['end']  # end is inclusive in plan, exclusive in our loop
                topic = chunk_info.get('topic', '')
                
                # Create chunk filename
                chunk_filename = f"{base_name}-c{chunk_idx + 1}.pdf"
                chunk_path = os.path.join(output_dir, chunk_filename)
                
                # Create writer for this chunk
                writer = PdfWriter()
                
                # Add pages to chunk
                for page_num in range(start_page, end_page):
                    writer.add_page(reader.pages[page_num])
                
                # Write chunk PDF
                with open(chunk_path, 'wb') as output_file:
                    writer.write(output_file)
                
                chunk_data = {
                    'chunk_index': chunk_idx + 1,
                    'filename': chunk_filename,
                    'path': chunk_path,
                    'start_page': start_page + 1,  # 1-indexed for humans
                    'end_page': end_page,
                    'num_pages': end_page - start_page,
                    'topic': topic
                }
                
                chunks.append(chunk_data)
                
                logging.info(
                    f"Created chunk {chunk_idx + 1}/{num_chunks}: "
                    f"{chunk_filename} (pages {start_page + 1}-{end_page}) - {topic}"
                )
        else:
            # Use fixed-size chunking
            logging.info(f"Pages per chunk: {pages_per_chunk}")
            num_chunks = (num_pages + pages_per_chunk - 1) // pages_per_chunk
            logging.info(f"Creating {num_chunks} fixed-size chunks")
            
            for chunk_idx in range(num_chunks):
                start_page = chunk_idx * pages_per_chunk
                end_page = min(start_page + pages_per_chunk, num_pages)
                
                # Create chunk filename
                chunk_filename = f"{base_name}-c{chunk_idx + 1}.pdf"
                chunk_path = os.path.join(output_dir, chunk_filename)
                
                # Create writer for this chunk
                writer = PdfWriter()
                
                # Add pages to chunk
                for page_num in range(start_page, end_page):
                    writer.add_page(reader.pages[page_num])
                
                # Write chunk PDF
                with open(chunk_path, 'wb') as output_file:
                    writer.write(output_file)
                
                chunk_data = {
                    'chunk_index': chunk_idx + 1,
                    'filename': chunk_filename,
                    'path': chunk_path,
                    'start_page': start_page + 1,  # 1-indexed for humans
                    'end_page': end_page,
                    'num_pages': end_page - start_page
                }
                
                chunks.append(chunk_data)
                
                logging.info(
                    f"Created chunk {chunk_idx + 1}/{num_chunks}: "
                    f"{chunk_filename} (pages {start_page + 1}-{end_page})"
                )
        
        # Create manifest
        manifest = {
            'input_file': input_path,
            'base_name': base_name,
            'total_pages': num_pages,
            'pages_per_chunk': pages_per_chunk,
            'num_chunks': num_chunks,
            'chunks': chunks
        }
        
        manifest_path = os.path.join(output_dir, f"{base_name}-manifest.json")
        save_json(manifest_path, manifest)
        
        logging.info(f"Manifest created: {manifest_path}")
        logging.info(f"Chunking complete: {num_chunks} chunks created")
        
        chunk_paths = [chunk['path'] for chunk in chunks]
        return chunk_paths, manifest_path
        
    except Exception as e:
        logging.error(f"Failed to chunk PDF: {e}", exc_info=True)
        sys.exit(1)


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_chunk_args()
    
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
        # Get chunk plan path (download from Firebase if needed)
        chunk_plan = getattr(args, 'chunk_plan', None)
        temp_plan = None
        if chunk_plan and storage.use_firebase:
            remote_plan = path_builder.chunk_plan_file()
            temp_plan = storage.get_file_for_processing(remote_plan, chunk_plan, "Chunk plan")
            chunk_plan = temp_plan
            logging.info(f"Downloaded chunk plan from Firebase: {remote_plan}")
        
        # Chunk PDF (local processing)
        # If using Firebase, pass original filename as base_name_override (temp file has random name)
        original_base_name = get_base_name(args.input, include_ext=False) if storage.use_firebase else None
        chunk_paths, manifest_path = chunk_pdf(input_path, args.output_dir, args.chunk_pages, chunk_plan, original_base_name)
        
        # Upload chunks and manifest to Firebase if enabled
        if storage.use_firebase:
            try:
                # Upload each chunk
                for i, chunk_path in enumerate(chunk_paths):
                    remote_chunk = path_builder.chunk_file(i + 1)
                    storage.save_processed_file(chunk_path, remote_chunk, f"Chunk {i + 1}", cleanup_local=False)
                    logging.info(f"Uploaded chunk {i + 1} to Firebase: {remote_chunk}")
                
                # Upload manifest
                remote_manifest = path_builder.chunk_manifest()
                storage.save_processed_file(manifest_path, remote_manifest, "Chunk manifest", cleanup_local=False)
                logging.info(f"Uploaded manifest to Firebase: {remote_manifest}")
            except Exception as e:
                logging.error(f"Failed to upload chunks to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0)
    finally:
        # Cleanup temp files
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)
        if temp_plan and os.path.exists(temp_plan):
            os.remove(temp_plan)


if __name__ == '__main__':
    main()
