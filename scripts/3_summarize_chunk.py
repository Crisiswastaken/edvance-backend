#!/usr/bin/env python3
"""Summarize a PDF chunk using Gemini API.

This script processes a single PDF chunk and generates a Markdown summary
using the Gemini API with automatic retry logic.
"""

import sys
import os

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_summarize_args
from utils.logging import setup_basic_logging
from utils.gemini_client import create_gemini_client, GeminiClientError
from utils.file_utils import atomic_write_text
import logging


def summarize_chunk(
    input_path: str,
    output_path: str,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """
    Summarize a PDF chunk using Gemini API.
    
    Args:
        input_path: Input PDF chunk path
        output_path: Output markdown file path
        api_key: Gemini API key
        model: Model name to use
        
    Returns:
        True if successful
    """
    logging.info(f"Summarizing chunk: {input_path}")
    logging.info(f"Output: {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    try:
        # Create Gemini client
        client = create_gemini_client(api_key=api_key)
        
        # Generate summary
        summary = client.summarize_pdf_chunk(input_path)
        
        # Write output
        atomic_write_text(output_path, summary)
        
        logging.info(f"Summary written to: {output_path}")
        logging.info(f"Summary length: {len(summary)} characters")
        
        return True
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        return False
    except Exception as e:
        logging.error(f"Failed to summarize chunk: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_summarize_args()
    
    success = summarize_chunk(
        args.input,
        args.output,
        api_key=args.api_key,
        model=args.model
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
