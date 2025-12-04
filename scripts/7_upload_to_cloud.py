#!/usr/bin/env python3
"""Upload pipeline outputs to Firebase Cloud Storage.

This script uploads all generated outputs (markdown, PDF, JSON) and logs
to Firebase Cloud Storage, following the structure:
  courses/<course_id>/<exam_id>/<document_id>/

After successful upload, the local run directory is optionally deleted.
"""

import sys
import os
import shutil
import json
from pathlib import Path
import argparse

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.firebase_storage import FirebaseStorageClient, FirebaseStorageError
from utils.logging import create_run_logger
from utils.file_utils import load_json


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description='Upload pipeline outputs to Firebase Cloud Storage'
    )
    
    parser.add_argument(
        '--run-dir',
        type=str,
        required=True,
        help='Run directory containing outputs to upload'
    )
    
    parser.add_argument(
        '--course-id',
        type=str,
        required=True,
        help='Course identifier (e.g., "vSimBvdinJDBwMXkUCxv" or "CS101")'
    )
    
    parser.add_argument(
        '--exam-id',
        type=str,
        required=True,
        choices=['ia1', 'ia2', 'see'],
        help='Exam identifier: ia1, ia2, or see'
    )
    
    parser.add_argument(
        '--document-id',
        type=str,
        required=True,
        help='Document identifier (e.g., "OS-Unit-1_notes")'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        help='Base filename for output files (defaults to document-id if not provided)'
    )
    
    parser.add_argument(
        '--modes',
        nargs='+',
        required=True,
        help='Modes to upload (e.g., bnv1 qsv1 spqv1)'
    )
    
    parser.add_argument(
        '--delete-local',
        action='store_true',
        help='Delete local run directory after successful upload'
    )
    
    parser.add_argument(
        '--make-public',
        action='store_true',
        help='Make uploaded files publicly accessible'
    )
    
    parser.add_argument(
        '--credentials-path',
        type=str,
        help='Path to Firebase credentials JSON (overrides env var)'
    )
    
    parser.add_argument(
        '--bucket-name',
        type=str,
        help='Firebase Storage bucket name (overrides env var)'
    )
    
    parser.add_argument(
        '--verbose',
        '-v',
        action='store_true',
        help='Enable verbose logging'
    )
    
    return parser.parse_args()


def main():
    """Main entry point."""
    args = parse_args()
    
    # Create logger
    run_id = os.path.basename(args.run_dir)
    logger = create_run_logger(run_id, args.run_dir, verbose=args.verbose)
    
    logger.info("=" * 80)
    logger.info("FIREBASE CLOUD STORAGE UPLOAD")
    logger.info("=" * 80)
    logger.info(f"Run Directory: {args.run_dir}")
    logger.info(f"Course ID: {args.course_id}")
    logger.info(f"Exam ID: {args.exam_id}")
    logger.info(f"Document ID: {args.document_id}")
    logger.info(f"Modes: {', '.join(args.modes)}")
    logger.info(f"Delete Local: {args.delete_local}")
    logger.info(f"Make Public: {args.make_public}")
    
    try:
        # Validate run directory
        if not os.path.exists(args.run_dir):
            logger.error(f"Run directory not found: {args.run_dir}")
            return 1
        
        # Initialize Firebase Storage client
        logger.info("\nInitializing Firebase Storage client...")
        try:
            client = FirebaseStorageClient(
                credentials_path=args.credentials_path,
                bucket_name=args.bucket_name
            )
            logger.info(f"Connected to bucket: {client.bucket_name}")
        except FirebaseStorageError as e:
            logger.error(f"Failed to initialize Firebase Storage: {e}")
            return 1
        
        # Upload document outputs
        logger.info("\nUploading outputs to Firebase Storage...")
        try:
            uploaded_files = client.upload_document_outputs(
                run_dir=args.run_dir,
                course_id=args.course_id,
                exam_id=args.exam_id,
                document_id=args.document_id,
                base_name=args.base_name,
                modes=args.modes,
                make_public=args.make_public
            )
            
            logger.info("\n" + "=" * 80)
            logger.info("UPLOAD SUMMARY")
            logger.info("=" * 80)
            
            # Log base path
            logger.info(f"\nCloud Storage Path: {uploaded_files['base_path']}")
            
            # Log original files
            if uploaded_files.get('original'):
                logger.info(f"\nOriginal Files: {len(uploaded_files['original'])}")
                for filename, info in uploaded_files['original'].items():
                    size_mb = info['size_bytes'] / (1024 * 1024)
                    logger.info(f"  - {filename} ({size_mb:.2f} MB)")
                    if args.verbose:
                        logger.info(f"    URL: {info['url']}")
            
            # Log mode outputs
            if uploaded_files.get('modes'):
                logger.info(f"\nMode Outputs:")
                for mode, mode_data in uploaded_files['modes'].items():
                    files = mode_data.get('files', {})
                    logger.info(f"  {mode.upper()}: {len(files)} files")
                    for file_type, info in files.items():
                        size_mb = info['size_bytes'] / (1024 * 1024)
                        logger.info(f"    - {file_type}: {size_mb:.2f} MB")
                        if args.verbose:
                            logger.info(f"      URL: {info['url']}")
            
            # Log logs
            if uploaded_files.get('logs'):
                logger.info(f"\nLogs: {len(uploaded_files['logs'])} files")
                for log_file, info in uploaded_files['logs'].items():
                    size_kb = info['size_bytes'] / 1024
                    logger.info(f"  - {log_file} ({size_kb:.1f} KB)")
            
            # Log metadata
            if uploaded_files.get('metadata'):
                logger.info(f"\nMetadata: metadata.json")
                if args.verbose:
                    logger.info(f"  URL: {uploaded_files['metadata']['url']}")
            
            logger.info("\n" + "=" * 80)
            logger.info("UPLOAD SUCCESSFUL")
            logger.info("=" * 80)
            
        except FirebaseStorageError as e:
            logger.error(f"Failed to upload outputs: {e}")
            return 1
        
        # Delete local run directory if requested
        if args.delete_local:
            logger.info(f"\nDeleting local run directory: {args.run_dir}")
            
            # Close all logger handlers to release file locks (critical for Windows)
            # The logger is a RunLogger wrapper, so access the underlying logger
            underlying_logger = logger.logger if hasattr(logger, 'logger') else logger
            for handler in underlying_logger.handlers[:]:
                handler.close()
                underlying_logger.removeHandler(handler)
            
            try:
                shutil.rmtree(args.run_dir)
                # Can't log after deleting the directory, so print to stdout
                print("INFO - Local files deleted successfully")
            except Exception as e:
                print(f"ERROR - Failed to delete local files: {e}")
                print("WARNING - Files uploaded successfully but local cleanup failed")
                return 1
        
        return 0
        
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
