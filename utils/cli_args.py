"""CLI argument parsing utilities for pipeline scripts.

This module provides standardized argument parsing for pipeline scripts.
"""

import argparse
import os
from typing import Optional


def add_firebase_arguments(parser: argparse.ArgumentParser) -> None:
    """
    Add Firebase Storage arguments to an argument parser.
    
    Args:
        parser: ArgumentParser instance to add Firebase arguments to
    """
    parser.add_argument(
        '--use-firebase',
        action='store_true',
        help='Use Firebase Storage for all file operations'
    )
    
    parser.add_argument(
        '--firebase-course-id',
        type=str,
        help='Firebase course ID'
    )
    
    parser.add_argument(
        '--firebase-exam-id',
        type=str,
        help='Firebase exam ID'
    )
    
    parser.add_argument(
        '--firebase-document-id',
        type=str,
        help='Firebase document ID'
    )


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
        help='Path to input file (.pdf, .docx, .ppt, or .pptx)',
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
    
    # Pipeline mode (multi-mode support)
    parser.add_argument(
        '--modes',
        nargs='+',
        choices=['bnv1', 'qsv1', 'spqv1', 'all'],
        help='Generation modes (space-separated). Use "all" for all modes. Example: --modes bnv1 qsv1'
    )
    
    # Backward compatibility - single mode (deprecated)
    parser.add_argument(
        '--mode',
        type=str,
        choices=['bnv1', 'qsv1', 'spqv1'],
        help='(Deprecated) Use --modes instead. Single mode to generate (default: bnv1)'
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
        '--quiet',
        '-q',
        action='store_true',
        help='Quiet mode - suppress console output except errors'
    )
    
    parser.add_argument(
        '--progress',
        action='store_true',
        help='Show progress bars for long-running operations'
    )
    
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Perform dry run (validate inputs but don\'t execute)'
    )
    
    # Firebase Storage options
    parser.add_argument(
        '--use-firebase',
        action='store_true',
        help='Use Firebase Storage for all file operations (requires Firebase configuration)'
    )
    
    parser.add_argument(
        '--firebase-course-id',
        type=str,
        help='Firebase course ID (overrides env variable)'
    )
    
    parser.add_argument(
        '--firebase-exam-id',
        type=str,
        help='Firebase exam ID (overrides env variable)'
    )
    
    parser.add_argument(
        '--firebase-document-id',
        type=str,
        help='Firebase document ID (overrides env variable)'
    )
    
    args = parser.parse_args()
    
    # Handle modes backward compatibility
    if args.mode and not args.modes:
        # Old style: single --mode flag
        args.modes = [args.mode]
    elif not args.modes:
        # No mode specified, default to all
        args.modes = ['bnv1', 'qsv1', 'spqv1']
    elif 'all' in args.modes:
        # Expand 'all' to all modes
        args.modes = ['bnv1', 'qsv1', 'spqv1']
    
    # Remove duplicates and maintain order
    seen = set()
    unique_modes = []
    for mode in args.modes:
        if mode not in seen:
            seen.add(mode)
            unique_modes.append(mode)
    args.modes = unique_modes
    
    # For backward compatibility, set single mode if only one specified
    if len(args.modes) == 1:
        args.mode = args.modes[0]
    else:
        args.mode = args.modes[0]  # Default to first mode for legacy code
    
    # Validation
    if not args.resume and not args.input:
        parser.error('Either --input or --resume must be specified')
    
    if args.input and not os.path.exists(args.input):
        parser.error(f'Input file not found: {args.input}')
    
    if args.chunk_pages < 1:
        parser.error('--chunk-pages must be at least 1')
    
    # Firebase validation - check if enabled via env or flag
    use_firebase_env = os.getenv('USE_FIREBASE_STORAGE', 'false').lower() == 'true'
    if args.use_firebase or use_firebase_env:
        args.use_firebase = True
        
        # Get Firebase config from env or CLI args
        args.firebase_course_id = args.firebase_course_id or os.getenv('FIREBASE_COURSE_ID')
        args.firebase_exam_id = args.firebase_exam_id or os.getenv('FIREBASE_EXAM_ID')
        args.firebase_document_id = args.firebase_document_id or os.getenv('FIREBASE_DOCUMENT_ID')
        
        if not args.firebase_course_id:
            parser.error('Firebase course ID required when using Firebase Storage (--firebase-course-id or FIREBASE_COURSE_ID env)')
        if not args.firebase_exam_id:
            parser.error('Firebase exam ID required when using Firebase Storage (--firebase-exam-id or FIREBASE_EXAM_ID env)')
        if not args.firebase_document_id:
            parser.error('Firebase document ID required when using Firebase Storage (--firebase-document-id or FIREBASE_DOCUMENT_ID env)')
    else:
        args.use_firebase = False
    
    return args


def parse_convert_args():
    """Parse arguments for DOCX/PowerPoint to PDF conversion script."""
    parser = argparse.ArgumentParser(
        description='Convert DOCX or PowerPoint to PDF'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input file path (.docx, .ppt, .pptx)'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output PDF file path'
    )
    
    add_firebase_arguments(parser)
    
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
    
    add_firebase_arguments(parser)
    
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
    
    add_firebase_arguments(parser)
    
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
    
    add_firebase_arguments(parser)
    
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
    
    add_firebase_arguments(parser)
    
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
    
    add_firebase_arguments(parser)
    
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
        '--fallback-pages',
        type=int,
        default=10,
        help='Pages per chunk for fallback heuristic (default: 10)'
    )
    
    add_firebase_arguments(parser)
    
    return parser.parse_args()
