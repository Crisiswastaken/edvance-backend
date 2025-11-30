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
        
        # Clean up NEW multi-mode structure: preprocessing/chunks/
        preprocessing_dir = os.path.join(run_dir, 'preprocessing')
        if os.path.exists(preprocessing_dir):
            chunks_dir = os.path.join(preprocessing_dir, 'chunks')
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
                
                # Remove empty chunks directory
                if not list_files(chunks_dir, '*'):
                    safe_remove_dir(chunks_dir)
                    logging.debug(f"Removed empty directory: preprocessing/chunks/")
            
            # Remove entire preprocessing directory if empty
            if not list_files(preprocessing_dir, '*'):
                safe_remove_dir(preprocessing_dir)
                logging.debug(f"Removed empty directory: preprocessing/")
        
        # Clean up OLD structure: chunks/ directory (backward compatibility)
        old_chunks_dir = os.path.join(run_dir, 'chunks')
        if os.path.exists(old_chunks_dir):
            chunk_files = list_files(old_chunks_dir, '*.pdf')
            manifest_files = list_files(old_chunks_dir, '*.json')
            
            if chunk_files or manifest_files:
                logging.info(f"Cleaning up old structure chunks directory...")
                for filepath in chunk_files + manifest_files:
                    if safe_remove(filepath):
                        removed_count += 1
                        logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            if not list_files(old_chunks_dir, '*'):
                safe_remove_dir(old_chunks_dir)
                logging.debug(f"Removed empty directory: chunks/")
        
        # Clean up NEW multi-mode responses directories: <mode>/responses/
        for mode in ['bnv1', 'qsv1', 'spqv1']:
            mode_responses_dir = os.path.join(run_dir, mode, 'responses')
            if not os.path.exists(mode_responses_dir):
                continue
            
            # List files before removal
            response_md_files = list_files(mode_responses_dir, '*.md')
            response_json_files = list_files(mode_responses_dir, '*.json')
            
            if response_md_files:
                logging.info(f"Removing {len(response_md_files)} response files from {mode}/responses/...")
                for filepath in response_md_files:
                    if safe_remove(filepath):
                        removed_count += 1
                        logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            if response_json_files:
                logging.info(f"Removing {len(response_json_files)} response JSON files from {mode}/responses/...")
                for filepath in response_json_files:
                    basename = os.path.basename(filepath)
                    # Remove chunk responses and intermediate files
                    if '-r' in basename or 'combined-aux' in basename or 'questions.json' in basename:
                        if safe_remove(filepath):
                            removed_count += 1
                            logging.debug(f"Removed: {basename}")
            
            # Remove empty responses directory
            if not list_files(mode_responses_dir, '*'):
                safe_remove_dir(mode_responses_dir)
                logging.debug(f"Removed empty directory: {mode}/responses/")
        
        # Clean up OLD structure: responses_* directories (backward compatibility)
        old_response_dirs = [
            'responses',
            'responses_bnv1',
            'responses_qsv1',
            'responses_spqv1'
        ]
        
        for dir_name in old_response_dirs:
            responses_dir = os.path.join(run_dir, dir_name)
            if not os.path.exists(responses_dir):
                continue
            
            response_files = list_files(responses_dir, '*')
            if response_files:
                logging.info(f"Cleaning up old structure {dir_name}/ directory...")
                for filepath in response_files:
                    if safe_remove(filepath):
                        removed_count += 1
                        logging.debug(f"Removed: {os.path.basename(filepath)}")
            
            if not list_files(responses_dir, '*'):
                safe_remove_dir(responses_dir)
                logging.debug(f"Removed empty directory: {dir_name}/")
        
        logging.info(f"Cleanup complete: {removed_count} files removed")
        logging.info("Kept: input/, <mode>/output/, logs/, metadata.json")
        
        return True
        
    except Exception as e:
        logging.error(f"Cleanup failed: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_cleanup_args()
    
    success = cleanup_intermediate_files(
        args.run_dir,
        args.success,
        args.keep_intermediate
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
