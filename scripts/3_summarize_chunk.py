#!/usr/bin/env python3
"""Generate BNV1 (Better Notes Version 1) from a PDF chunk using Gemini API.

This script processes a single PDF chunk and generates detailed, improved notes
using the Gemini API with automatic retry logic.
"""

import sys
import os
from pathlib import Path

# Load environment variables from .env file in project root
from dotenv import load_dotenv
# Get project root (parent of scripts directory)
project_root = Path(__file__).parent.parent
dotenv_path = project_root / '.env'
load_dotenv(dotenv_path)

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_generate_args
from utils.logging import setup_basic_logging
from utils.gemini_client import create_gemini_client, GeminiClientError
from utils.file_utils import atomic_write_text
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
    
    # Get API key from environment variable
    api_key = os.getenv('GEMINI_API_KEY')
    
    success = generate_bnv1_chunk(
        args.input,
        args.output,
        api_key=api_key,
        model=args.model,
        mode=args.mode
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
