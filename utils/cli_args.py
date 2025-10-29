"""CLI argument parsing utilities for pipeline scripts.

This module provides standardized argument parsing for pipeline scripts.
"""

import argparse
import os
from typing import Optional


def parse_pipeline_args():
    """
    Parse command-line arguments for the main pipeline orchestrator.
    
    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description='AI Study Note Summarizer - Main Pipeline',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Process a DOCX file
  python scripts/run_pipeline.py --input main.docx --output-dir ./runs
  
  # Process a PDF with custom chunk size
  python scripts/run_pipeline.py --input main.pdf --chunk-pages 15 --output-dir ./runs
  
  # Resume a previous run
  python scripts/run_pipeline.py --resume run_20251029_143022
  
  # Keep intermediate files for debugging
  python scripts/run_pipeline.py --input main.pdf --keep-intermediate
        """
    )
    
    # Input/Output
    parser.add_argument(
        '--input',
        type=str,
        help='Path to input file (.docx or .pdf)',
        metavar='FILE'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        default='./runs',
        help='Base directory for run outputs (default: ./runs)',
        metavar='DIR'
    )
    
    # Run control
    parser.add_argument(
        '--resume',
        type=str,
        help='Resume a previous run by run-id',
        metavar='RUN_ID'
    )
    
    parser.add_argument(
        '--chunk-pages',
        type=int,
        default=10,
        help='Number of pages per chunk (default: 10)',
        metavar='N'
    )
    
    # API configuration
    parser.add_argument(
        '--api-key-env',
        type=str,
        default='GEMINI_API_KEY',
        help='Environment variable name for Gemini API key (default: GEMINI_API_KEY)',
        metavar='VAR'
    )
    
    parser.add_argument(
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Gemini model to use (default: gemini-2.0-flash-001)',
        metavar='MODEL'
    )
    
    parser.add_argument(
        '--api-delay',
        type=float,
        default=2.0,
        help='Delay in seconds between API requests to avoid rate limits (default: 2.0)',
        metavar='SECONDS'
    )
    
    # Behavior flags
    parser.add_argument(
        '--keep-intermediate',
        action='store_true',
        help='Keep intermediate files (chunks, responses) even on success'
    )
    
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Enable verbose logging (DEBUG level)'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Perform dry run (validate inputs but don\'t execute)'
    )
    
    args = parser.parse_args()
    
    # Validation
    if not args.resume and not args.input:
        parser.error('Either --input or --resume must be specified')
    
    if args.input and not os.path.exists(args.input):
        parser.error(f'Input file not found: {args.input}')
    
    if args.chunk_pages < 1:
        parser.error('--chunk-pages must be at least 1')
    
    return args


def parse_convert_args():
    """Parse arguments for DOCX to PDF conversion script."""
    parser = argparse.ArgumentParser(
        description='Convert DOCX to PDF'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input DOCX file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output PDF file path'
    )
    
    return parser.parse_args()


def parse_chunk_args():
    """Parse arguments for PDF chunking script."""
    parser = argparse.ArgumentParser(
        description='Chunk PDF into smaller files'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF file path'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        required=True,
        help='Output directory for chunks'
    )
    
    parser.add_argument(
        '--chunk-pages',
        type=int,
        default=10,
        help='Pages per chunk (default: 10)'
    )
    
    return parser.parse_args()


def parse_summarize_args():
    """Parse arguments for chunk summarization script."""
    parser = argparse.ArgumentParser(
        description='Summarize a PDF chunk using Gemini API'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF chunk file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output markdown file path'
    )
    
    parser.add_argument(
        '--api-key',
        type=str,
        help='Gemini API key (or set GEMINI_API_KEY env var)'
    )
    
    parser.add_argument(
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Gemini model name (default: gemini-2.0-flash-001)'
    )
    
    return parser.parse_args()


def parse_combine_args():
    """Parse arguments for markdown combining script."""
    parser = argparse.ArgumentParser(
        description='Combine markdown responses into single file'
    )
    
    parser.add_argument(
        '--input-dir',
        type=str,
        required=True,
        help='Directory containing markdown response files'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output combined markdown file path'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        required=True,
        help='Base name for finding response files (e.g., "main")'
    )
    
    return parser.parse_args()


def parse_md_to_pdf_args():
    """Parse arguments for Markdown to PDF conversion script."""
    parser = argparse.ArgumentParser(
        description='Convert Markdown to PDF'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input markdown file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output PDF file path'
    )
    
    return parser.parse_args()


def parse_cleanup_args():
    """Parse arguments for cleanup script."""
    parser = argparse.ArgumentParser(
        description='Clean up intermediate files'
    )
    
    parser.add_argument(
        '--run-dir',
        type=str,
        required=True,
        help='Run directory containing intermediate files'
    )
    
    parser.add_argument(
        '--success',
        action='store_true',
        help='Pipeline succeeded (cleanup is safe)'
    )
    
    parser.add_argument(
        '--keep-intermediate',
        action='store_true',
        help='Keep intermediate files even on success'
    )
    
    return parser.parse_args()
