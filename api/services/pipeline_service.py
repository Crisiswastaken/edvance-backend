"""Pipeline execution service.

This module provides background execution of the pipeline using FastAPI BackgroundTasks.
"""

import os
import sys
import subprocess
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any

from api.services.job_manager import job_manager
from api.models.schemas import JobError, ModeOutput, ModeStatistics

logger = logging.getLogger(__name__)


class PipelineService:
    """
    Service for executing the pipeline in the background.
    """
    
    def __init__(self):
        """Initialize pipeline service."""
        # Path to run_pipeline.py
        self.pipeline_script = Path(__file__).parent.parent.parent / "scripts" / "run_pipeline.py"
        
        if not self.pipeline_script.exists():
            raise RuntimeError(f"Pipeline script not found: {self.pipeline_script}")
        
        # Python executable (use current interpreter)
        self.python_exe = sys.executable
        
        logger.info(f"PipelineService initialized with script: {self.pipeline_script}")
    
    def execute_pipeline(
        self,
        job_id: str,
        input_file_path: str,
        document_id: str,
        course_id: str,
        exam_id: str,
        modes: List[str]
    ):
        """
        Execute pipeline as background task.
        
        This method runs synchronously but is called via FastAPI BackgroundTasks
        so it doesn't block the API response.
        
        Args:
            job_id: Job identifier
            input_file_path: Path to uploaded file
            document_id: Document identifier
            course_id: Course identifier
            exam_id: Exam type
            modes: List of modes to generate
        """
        logger.info(f"Starting pipeline execution for job {job_id}")
        
        try:
            # Mark job as processing
            job_manager.set_processing(job_id)
            job_manager.update_progress(
                job_id,
                phase="preprocessing",
                percent_complete=5
            )
            
            # Build command
            modes_str = " ".join(modes)
            cmd = [
                self.python_exe,
                str(self.pipeline_script),
                "--input", input_file_path,
                "--modes", *modes,
                "--output-dir", "./runs",
                "--firebase-mode",
                "--course-id", course_id,
                "--exam-id", exam_id,
                "--document-id", document_id,
                "--delete-after-upload",  # Always delete local files after upload
                "--quiet"  # Suppress console output
            ]
            
            logger.info(f"Executing command: {' '.join(cmd)}")
            
            # Execute pipeline
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=3600  # 1 hour timeout
            )
            
            # Check result
            if result.returncode == 0:
                # Success - extract outputs from Firebase
                self._handle_success(job_id, document_id, course_id, exam_id, modes)
            else:
                # Failure - parse error
                self._handle_failure(job_id, result)
        
        except subprocess.TimeoutExpired:
            logger.error(f"Job {job_id} timed out after 1 hour")
            job_manager.set_failed(
                job_id,
                JobError(
                    type="TimeoutError",
                    message="Pipeline execution exceeded 1 hour timeout",
                    phase="mode_execution"
                )
            )
        
        except Exception as e:
            logger.error(f"Job {job_id} failed with exception: {e}", exc_info=True)
            job_manager.set_failed(
                job_id,
                JobError(
                    type=type(e).__name__,
                    message=str(e),
                    phase="mode_execution"
                )
            )
    
    def _handle_success(
        self,
        job_id: str,
        document_id: str,
        course_id: str,
        exam_id: str,
        modes: List[str]
    ):
        """
        Handle successful pipeline execution.
        
        Args:
            job_id: Job identifier
            document_id: Document identifier
            course_id: Course identifier
            exam_id: Exam type
            modes: Generated modes
        """
        logger.info(f"Job {job_id} completed successfully")
        
        # Construct Firebase Storage paths
        base_path = f"courses/{course_id}/{exam_id}/{document_id}"
        
        outputs = {}
        for mode in modes:
            mode_files = {
                "markdown": f"{base_path}/{mode}/{document_id}-{mode}.md",
                "pdf": f"{base_path}/{mode}/{document_id}-{mode}.pdf",
                "json": f"{base_path}/{mode}/{document_id}-{mode}.json"
            }
            
            # SPQV1 includes QB files
            if mode == "spqv1":
                mode_files.update({
                    "qb_markdown": f"{base_path}/{mode}/{document_id}-{mode}-qb.md",
                    "qb_pdf": f"{base_path}/{mode}/{document_id}-{mode}-qb.pdf",
                    "qb_json": f"{base_path}/{mode}/{document_id}-{mode}-qb.json"
                })
            
            outputs[mode] = ModeOutput(
                status="success",
                files=mode_files,
                statistics=ModeStatistics()  # Empty for now, can be populated later
            )
        
        metadata_path = f"{base_path}/metadata.json"
        log_path = f"{base_path}/logs/pipeline-{job_id}.log"
        
        # Update job status
        job_manager.set_completed(
            job_id,
            outputs=outputs,
            metadata_path=metadata_path,
            log_path=log_path,
            local_files_deleted=True
        )
    
    def _handle_failure(self, job_id: str, result: subprocess.CompletedProcess):
        """
        Handle failed pipeline execution.
        
        Args:
            job_id: Job identifier
            result: Subprocess result
        """
        logger.error(f"Job {job_id} failed with exit code {result.returncode}")
        
        # Try to extract error message from stderr
        error_message = result.stderr.strip() if result.stderr else "Pipeline execution failed"
        
        # Parse error type from stderr if possible
        error_type = "PipelineError"
        if "GeminiClientError" in error_message:
            error_type = "GeminiClientError"
        elif "FileOperationError" in error_message:
            error_type = "FileOperationError"
        
        job_manager.set_failed(
            job_id,
            JobError(
                type=error_type,
                message=error_message[:500],  # Limit message length
                phase="mode_execution"
            )
        )


# Global pipeline service instance
pipeline_service = PipelineService()
