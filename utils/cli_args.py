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
    
    # Pipeline mode
    parser.add_argument(
        '--mode',
        type=str,
        choices=['bnv1', 'qsv1', 'spqv1', 'idv1'],
        default='bnv1',
        help='Generation mode: bnv1 (Better Notes), qsv1 (Quick Summaries), spqv1 (Statistically Probable Questions), or idv1 (Illustration Delineation) (default: bnv1)'
    )
    
    # IDV1-specific arguments
    parser.add_argument(
        '--diagram-pages',
        type=str,
        help='Manual page specification for diagrams (e.g., "5,12,18-20"). Used only in IDV1 mode for manual diagram detection instead of Gemini vision API.'
    )
    
    parser.add_argument(
        '--min-diagram-confidence',
        type=float,
        default=0.70,
        help='Minimum confidence score for automatic diagram detection in IDV1 mode (default: 0.70). Only diagrams with confidence >= this threshold are included.'
    )
    
    parser.add_argument(
        '--image-dpi',
        type=int,
        default=300,
        help='DPI for diagram image extraction in IDV1 mode (default: 300). Higher DPI produces better quality but larger files.'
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
        help='Pages per chunk (default: 10, used if --chunk-plan not provided)'
    )
    
    parser.add_argument(
        '--chunk-plan',
        type=str,
        help='Path to JSON file with semantic chunk boundaries'
    )
    
    return parser.parse_args()


def parse_generate_args():
    """Parse arguments for chunk generation script (BNV1/QSV1)."""
    parser = argparse.ArgumentParser(
        description='Generate BNV1 or QSV1 from a PDF chunk using Gemini API'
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
    
    parser.add_argument(
        '--mode',
        type=str,
        choices=['bnv1', 'qsv1', 'spqv1'],
        default='bnv1',
        help='Generation mode: bnv1 (Better Notes), qsv1 (Quick Summaries), or spqv1 (Statistically Probable Questions) (default: bnv1)'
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


def parse_plan_chunks_args():
    """Parse arguments for semantic chunk planning script."""
    parser = argparse.ArgumentParser(
        description='Plan intelligent chunk boundaries using Gemini API'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output JSON file path for chunk plan'
    )
    
    parser.add_argument(
        '--api-key',
        type=str,
        help='Gemini API key (or set GEMINI_API_KEY env var)'
    )
    
    parser.add_argument(
        '--fallback-pages',
        type=int,
        default=10,
        help='Pages per chunk for fallback heuristic (default: 10)'
    )
    
    return parser.parse_args()
