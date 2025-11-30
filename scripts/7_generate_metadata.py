#!/usr/bin/env python3
"""Generate and upload metadata.json for pipeline run.

This script generates the metadata.json file containing document information,
product status, statistics, and file locations in Firebase Storage.
"""

import sys
import os
import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_metadata_args
from utils.logging import create_run_logger
from utils.file_utils import load_json, save_json, get_file_size, FileOperationError
from utils.firebase_storage import FirebaseStorageClient, FirebaseStorageError


def extract_statistics_from_json(json_path: str) -> Dict[str, Any]:
    """
    Extract statistics from a mode's JSON export.
    
    Args:
        json_path: Path to JSON file
        
    Returns:
        Statistics dictionary
    """
    try:
        data = load_json(json_path)
        stats = data.get('statistics', {})
        
        # Add common statistics
        result = {
            'total_words': stats.get('total_words', 0),
            'total_characters': stats.get('total_characters', 0),
            'total_chunks': data.get('metadata', {}).get('total_chunks', 0)
        }
        
        return result
    except Exception:
        return {}


def extract_spqv1_statistics(json_path: str) -> Dict[str, Any]:
    """
    Extract SPQV1-specific statistics from JSON export.
    
    Args:
        json_path: Path to SPQV1 JSON file
        
    Returns:
        SPQV1 statistics dictionary
    """
    try:
        data = load_json(json_path)
        stats = data.get('statistics', {})
        
        return {
            'total_aux': stats.get('total_aux', 0),
            'filtered_aux': stats.get('filtered_aux', 0),
            'total_questions': stats.get('total_questions', 0)
        }
    except Exception:
        return {}


def generate_metadata(
    run_dir: str,
    document_id: str,
    course_id: str,
    exam_id: str,
    original_filename: str,
    modes: List[str],
    firebase_urls: Optional[Dict[str, Dict[str, str]]] = None
) -> Dict[str, Any]:
    """
    Generate metadata.json structure for a document.
    
    Args:
        run_dir: Pipeline run directory
        document_id: Document identifier
        course_id: Course identifier
        exam_id: Exam type (ia1, ia2, see)
        original_filename: Original file name
        modes: List of modes that were generated
        firebase_urls: Optional dict of Firebase URLs per mode
        
    Returns:
        Metadata dictionary
    """
    metadata = {
        'document_id': document_id,
        'course_id': course_id,
        'exam_id': exam_id,
        'original_filename': original_filename,
        'upload_timestamp': datetime.now().isoformat() + 'Z',
        'file_size_bytes': 0,
        'page_count': 0,
        'products': {},
        'pipeline_version': '1.0.0',
        'tags': []
    }
    
    # Get original file info
    input_dir = os.path.join(run_dir, 'input')
    if os.path.exists(input_dir):
        input_files = [f for f in os.listdir(input_dir) if f.lower().endswith(('.pdf', '.docx', '.pptx'))]
        if input_files:
            input_path = os.path.join(input_dir, input_files[0])
            try:
                metadata['file_size_bytes'] = get_file_size(input_path)
            except:
                pass
            
            # Try to get page count for PDF
            if input_path.lower().endswith('.pdf'):
                try:
                    import pypdf
                    with open(input_path, 'rb') as f:
                        reader = pypdf.PdfReader(f)
                        metadata['page_count'] = len(reader.pages)
                except:
                    pass
    
    # Generate product info for each mode
    for mode in modes:
        mode_dir = os.path.join(run_dir, mode, 'output')
        if not os.path.exists(mode_dir):
            continue
        
        mode_suffix = f"-{mode}"
        json_path = os.path.join(mode_dir, f"{document_id}{mode_suffix}.json")
        
        product_info = {
            'status': 'completed' if os.path.exists(json_path) else 'failed',
            'generated_at': datetime.now().isoformat() + 'Z',
            'model': 'gemini-2.0-flash-001',
            'files': {},
            'statistics': {}
        }
        
        # Add file paths/URLs
        if firebase_urls and mode in firebase_urls:
            product_info['files'] = firebase_urls[mode]
        else:
            # Use relative paths if Firebase URLs not available
            product_info['files'] = {
                'markdown': f"{mode}/{document_id}{mode_suffix}.md",
                'pdf': f"{mode}/{document_id}{mode_suffix}.pdf",
                'json': f"{mode}/{document_id}{mode_suffix}.json"
            }
            
            # Add QB files for SPQV1
            if mode == 'spqv1':
                qb_md = os.path.join(mode_dir, f"{document_id}-spqv1-qb.md")
                if os.path.exists(qb_md):
                    product_info['files']['qb_markdown'] = f"{mode}/{document_id}-spqv1-qb.md"
                    product_info['files']['qb_pdf'] = f"{mode}/{document_id}-spqv1-qb.pdf"
                    product_info['files']['qb_json'] = f"{mode}/{document_id}-spqv1-qb.json"
        
        # Extract statistics
        if os.path.exists(json_path):
            if mode == 'spqv1':
                product_info['statistics'] = extract_spqv1_statistics(json_path)
            else:
                product_info['statistics'] = extract_statistics_from_json(json_path)
        
        metadata['products'][mode] = product_info
    
    return metadata


def main():
    """Main entry point."""
    args = parse_metadata_args()
    
    # Initialize logger
    run_id = os.path.basename(args.run_dir)
    logger = create_run_logger(run_id, args.run_dir, verbose=args.verbose)
    
    try:
        logger.info("=" * 80)
        logger.info("STEP: Generate and Upload Metadata")
        logger.info("=" * 80)
        
        # Generate metadata
        logger.info(f"Generating metadata for document: {args.document_id}")
        
        firebase_urls = None
        
        # Initialize Firebase client if enabled
        firebase_client = None
        if args.enable_firebase:
            try:
                firebase_client = FirebaseStorageClient()
                logger.info("Firebase Storage enabled - will upload metadata")
                
                # Upload all outputs and get URLs
                logger.info("Uploading pipeline outputs to Firebase...")
                firebase_urls = firebase_client.upload_document_outputs(
                    args.course_id,
                    args.exam_id,
                    args.document_id,
                    args.run_dir,
                    args.modes
                )
                logger.info("✓ Outputs uploaded successfully")
                
            except FirebaseStorageError as e:
                logger.error(f"Firebase initialization failed: {e}")
                logger.warning("Continuing without Firebase integration")
        else:
            logger.info("Firebase Storage disabled - using local paths only")
        
        # Generate metadata
        metadata = generate_metadata(
            args.run_dir,
            args.document_id,
            args.course_id,
            args.exam_id,
            args.original_filename,
            args.modes,
            firebase_urls
        )
        
        # Save metadata locally
        metadata_path = os.path.join(args.run_dir, 'metadata.json')
        save_json(metadata_path, metadata)
        logger.info(f"✓ Metadata saved locally: {metadata_path}")
        
        # Upload metadata to Firebase
        if firebase_client:
            try:
                metadata_url = firebase_client.upload_metadata(
                    args.course_id,
                    args.exam_id,
                    args.document_id,
                    metadata
                )
                logger.info(f"✓ Metadata uploaded to Firebase: {metadata_url}")
            except FirebaseStorageError as e:
                logger.error(f"Failed to upload metadata to Firebase: {e}")
        
        logger.info("=" * 80)
        logger.info("Metadata generation completed successfully")
        logger.info("=" * 80)
        
        return 0
        
    except Exception as e:
        logger.error(f"Metadata generation failed: {e}", exc_info=True)
        return 1


if __name__ == '__main__':
    sys.exit(main())
