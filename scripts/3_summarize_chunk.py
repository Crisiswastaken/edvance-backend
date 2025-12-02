#!/usr/bin/env python3
"""Generate BNV1 (Better Notes Version 1) from a PDF chunk using Gemini API.

This script processes a single PDF chunk and generates detailed, improved notes
using the Gemini API with automatic retry logic.
"""

import sys
import os

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_generate_args
from utils.logging import setup_basic_logging
from utils.gemini_client import create_gemini_client, GeminiClientError
from utils.file_utils import atomic_write_text
from utils.storage_handler import create_storage_handler_from_args
import logging


def generate_bnv1_chunk(
    input_path: str,
    output_path: str,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001',
    mode: str = 'bnv1'
) -> bool:
    """
    Generate BNV1 or QSV1 from a PDF chunk using Gemini API.
    
    Args:
        input_path: Input PDF chunk path
        output_path: Output markdown file path
        api_key: Gemini API key
        model: Model name to use
        mode: Generation mode ('bnv1' or 'qsv1')
        
    Returns:
        True if successful
    """
    mode_name = "BNV1" if mode == 'bnv1' else "QSV1"
    logging.info(f"Generating {mode_name} for chunk: {input_path}")
    logging.info(f"Output: {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    try:
        # Create Gemini client
        client = create_gemini_client(api_key=api_key)
        
        # Generate content based on mode
        if mode == 'qsv1':
            content = client.generate_qsv1_chunk(input_path)
        else:
            content = client.generate_bnv1_chunk(input_path)
        
        # Write output
        atomic_write_text(output_path, content)
        
        logging.info(f"{mode_name} written to: {output_path}")
        logging.info(f"{mode_name} length: {len(content)} characters")
        
        return True
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        return False
    except Exception as e:
        logging.error(f"Failed to generate {mode_name}: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_generate_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input chunk (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    if storage.use_firebase:
        # Extract chunk index from filename (e.g., "doc-c1.pdf" -> 1)
        chunk_filename = os.path.basename(args.input)
        chunk_idx = int(chunk_filename.split('-c')[1].split('.')[0]) if '-c' in chunk_filename else 1
        remote_chunk = path_builder.chunk_file(chunk_idx)
        temp_input = storage.get_file_for_processing(remote_chunk, args.input, f"Chunk {chunk_idx}")
        input_path = temp_input
        logging.info(f"Downloaded chunk {chunk_idx} from Firebase: {remote_chunk}")
    
    try:
        # Get API key from environment variable
        api_key = os.getenv('GEMINI_API_KEY')
        
        # Generate response (local processing with Gemini API)
        success = generate_bnv1_chunk(
            input_path,
            args.output,
            api_key=api_key,
            model=args.model,
            mode=args.mode
        )
        
        # Upload response to Firebase if enabled
        if success and storage.use_firebase:
            try:
                # Extract chunk index from output filename
                output_filename = os.path.basename(args.output)
                chunk_idx = int(output_filename.split('-r')[1].split('.')[0]) if '-r' in output_filename else 1
                remote_response = path_builder.response_file(args.mode, chunk_idx, "md")
                storage.save_processed_file(args.output, remote_response, f"{args.mode.upper()} response {chunk_idx}", cleanup_local=False)
                logging.info(f"Uploaded response to Firebase: {remote_response}")
            except Exception as e:
                logging.error(f"Failed to upload response to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0 if success else 1)
    finally:
        # Cleanup temp input file
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)


if __name__ == '__main__':
    main()
