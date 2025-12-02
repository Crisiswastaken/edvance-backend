#!/usr/bin/env python3
"""Clean up intermediate files after pipeline completion.

This script removes chunk PDFs and response markdown files if the
pipeline completed successfully, or keeps them for debugging if failed.
"""

import sys
import os
from typing import List

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_cleanup_args
from utils.logging import setup_basic_logging
from utils.file_utils import list_files, safe_remove, safe_remove_dir
from utils.storage_handler import create_storage_handler_from_args
import logging


def cleanup_intermediate_files(
    run_dir: str,
    success: bool,
    keep_intermediate: bool = False
) -> bool:
    """
    Clean up intermediate files from a pipeline run.
    
    Args:
        run_dir: Run directory containing intermediate files
        success: Whether pipeline completed successfully
        keep_intermediate: If True, keep files even on success
        
    Returns:
        True if cleanup successful (or skipped appropriately)
    """
    logging.info(f"Cleanup for run directory: {run_dir}")
    logging.info(f"Pipeline success: {success}")
    logging.info(f"Keep intermediate: {keep_intermediate}")
    
    if not os.path.exists(run_dir):
        logging.error(f"Run directory not found: {run_dir}")
        return False
    
    # Determine if we should clean up
    if not success:
        logging.info("Pipeline failed - keeping intermediate files for debugging")
        return True
    
    if keep_intermediate:
        logging.info("--keep-intermediate flag set - preserving intermediate files")
        return True
    
    # Pipeline succeeded and we should clean up
    logging.info("Cleaning up intermediate files...")
    
    try:
        removed_count = 0
        
        # Clean up chunks directory
        chunks_dir = os.path.join(run_dir, 'chunks')
        if os.path.exists(chunks_dir):
            # List files before removal
            chunk_files = list_files(chunks_dir, '*.pdf')
            manifest_files = list_files(chunks_dir, '*.json')
            
            logging.info(f"Removing {len(chunk_files)} chunk PDF files...")
            for filepath in chunk_files:
                if safe_remove(filepath):
                    removed_count += 1
                    logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            logging.info(f"Removing {len(manifest_files)} manifest files...")
            for filepath in manifest_files:
                if safe_remove(filepath):
                    removed_count += 1
                    logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            # Remove empty directory
            if not list_files(chunks_dir, '*'):
                safe_remove_dir(chunks_dir)
                logging.debug(f"Removed empty directory: chunks/")
        
        # Clean up responses directories (all modes)
        response_dirs = [
            'responses',  # Legacy directory
            'responses_bnv1',
            'responses_qsv1',
            'responses_spqv1'
        ]
        
        for dir_name in response_dirs:
            responses_dir = os.path.join(run_dir, dir_name)
            if not os.path.exists(responses_dir):
                continue
            
            # List files before removal
            response_md_files = list_files(responses_dir, '*.md')
            response_json_files = list_files(responses_dir, '*.json')
            
            # Remove markdown response files
            if response_md_files:
                logging.info(f"Removing {len(response_md_files)} response markdown files from {dir_name}/...")
                for filepath in response_md_files:
                    if safe_remove(filepath):
                        removed_count += 1
                        logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            # Remove JSON response files (SPQV1 intermediate files)
            if response_json_files:
                logging.info(f"Removing {len(response_json_files)} response JSON files from {dir_name}/...")
                for filepath in response_json_files:
                    # Keep final output files, only remove intermediate files
                    basename = os.path.basename(filepath)
                    # Remove chunk responses (e.g., doc-r1.json, doc-r2.json)
                    # and intermediate files (doc-combined-aux.json, doc-questions.json)
                    if '-r' in basename or 'combined-aux' in basename or 'questions.json' in basename:
                        if safe_remove(filepath):
                            removed_count += 1
                            logging.debug(f"Removed: {basename}")
            
            # Remove empty directory
            if not list_files(responses_dir, '*'):
                safe_remove_dir(responses_dir)
                logging.debug(f"Removed empty directory: {dir_name}/")
        
        logging.info(f"Cleanup complete: {removed_count} files removed")
        logging.info("Kept: input/, output/, logs/")
        
        return True
        
    except Exception as e:
        logging.error(f"Cleanup failed: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_cleanup_args()
    
    # Clean up local files
    success = cleanup_intermediate_files(
        args.run_dir,
        args.success,
        args.keep_intermediate
    )
    
    # Clean up Firebase files if enabled
    if success:
        storage = create_storage_handler_from_args(args)
        path_builder = storage.get_path_builder() if storage.use_firebase else None
        
        if storage.use_firebase and args.success and not args.keep_intermediate:
            logging.info("Cleaning up Firebase intermediate files...")
            
            try:
                removed_count = 0
                
                # Delete all chunks
                chunks_prefix = path_builder.chunks_prefix()
                chunk_files = storage.firebase_adapter.list_files(chunks_prefix)
                logging.info(f"Deleting {len(chunk_files)} chunks from Firebase...")
                for chunk_file in chunk_files:
                    storage.firebase_adapter.delete(chunk_file)
                    removed_count += 1
                    logging.debug(f"Deleted: {chunk_file}")
                
                # Delete responses for all modes
                for mode in ['bnv1', 'qsv1', 'spqv1']:
                    responses_prefix = path_builder.responses_prefix(mode)
                    response_files = storage.firebase_adapter.list_files(responses_prefix)
                    if response_files:
                        logging.info(f"Deleting {len(response_files)} {mode.upper()} responses from Firebase...")
                        for response_file in response_files:
                            storage.firebase_adapter.delete(response_file)
                            removed_count += 1
                            logging.debug(f"Deleted: {response_file}")
                
                logging.info(f"Firebase cleanup complete: {removed_count} files deleted")
                logging.info("Kept: original/, input/, output/, logs/, metadata.json")
                
            except Exception as e:
                logging.error(f"Firebase cleanup failed: {e}", exc_info=True)
                # Don't fail the entire cleanup if Firebase cleanup fails
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
