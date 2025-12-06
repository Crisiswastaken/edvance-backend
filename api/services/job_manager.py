"""Job state management service.

This module provides in-memory job state tracking. In production, this can be
replaced with Redis or Firestore for distributed state management.
"""

import time
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from collections import defaultdict
import logging
import threading

from api.models.schemas import (
    JobStatus,
    JobStatusResponse,
    JobProgress,
    JobPhase,
    ModeOutput,
    JobError
)

logger = logging.getLogger(__name__)


class JobManager:
    """
    Manages job state tracking and updates.
    
    Uses an in-memory dictionary for simplicity. In production, replace with:
    - Redis for distributed caching
    - Firestore for persistent storage
    """
    
    def __init__(self):
        """Initialize job manager with in-memory storage."""
        self._jobs: Dict[str, Dict] = {}
        self._lock = threading.Lock()
        logger.info("JobManager initialized (in-memory mode)")
    
    def create_job(
        self,
        job_id: str,
        document_id: str,
        course_id: str,
        exam_id: str,
        modes: List[str]
    ) -> Dict:
        """
        Create a new job entry.
        
        Args:
            job_id: Unique job identifier
            document_id: Document identifier
            course_id: Course identifier
            exam_id: Exam type
            modes: List of modes to generate
            
        Returns:
            Job state dictionary
        """
        with self._lock:
            job_state = {
                "job_id": job_id,
                "status": JobStatus.PENDING,
                "document_id": document_id,
                "course_id": course_id,
                "exam_id": exam_id,
                "modes": modes,
                "progress": {
                    "phase": JobPhase.PREPROCESSING,
                    "current_mode": None,
                    "current_step": None,
                    "current_chunk": None,
                    "total_chunks": None,
                    "percent_complete": 0,
                    "completed_modes": [],
                    "failed_modes": []
                },
                "outputs": {},
                "partial_outputs": {},
                "metadata_path": None,
                "log_path": None,
                "error": None,
                "started_at": datetime.now(),
                "updated_at": datetime.now(),
                "completed_at": None,
                "failed_at": None,
                "duration_seconds": None,
                "estimated_completion_at": None,
                "local_files_deleted": False
            }
            
            self._jobs[job_id] = job_state
            logger.info(f"Created job {job_id}")
            
            return job_state
    
    def get_job(self, job_id: str) -> Optional[Dict]:
        """
        Get job state by ID.
        
        Args:
            job_id: Job identifier
            
        Returns:
            Job state dictionary or None if not found
        """
        with self._lock:
            return self._jobs.get(job_id)
    
    def update_job(self, job_id: str, updates: Dict) -> bool:
        """
        Update job state.
        
        Args:
            job_id: Job identifier
            updates: Dictionary of fields to update
            
        Returns:
            True if job exists and was updated
        """
        with self._lock:
            if job_id not in self._jobs:
                logger.warning(f"Attempted to update non-existent job: {job_id}")
                return False
            
            job = self._jobs[job_id]
            job.update(updates)
            job["updated_at"] = datetime.now()
            
            logger.debug(f"Updated job {job_id}: {list(updates.keys())}")
            return True
    
    def update_progress(
        self,
        job_id: str,
        phase: Optional[str] = None,
        current_mode: Optional[str] = None,
        current_step: Optional[str] = None,
        current_chunk: Optional[int] = None,
        total_chunks: Optional[int] = None,
        percent_complete: Optional[int] = None,
        completed_modes: Optional[List[str]] = None,
        failed_modes: Optional[List[str]] = None
    ) -> bool:
        """
        Update job progress information.
        
        Args:
            job_id: Job identifier
            phase: Current execution phase
            current_mode: Mode being processed
            current_step: Current step
            current_chunk: Current chunk number
            total_chunks: Total chunks
            percent_complete: Overall completion percentage
            completed_modes: List of completed modes
            failed_modes: List of failed modes
            
        Returns:
            True if updated successfully
        """
        with self._lock:
            if job_id not in self._jobs:
                return False
            
            progress = self._jobs[job_id]["progress"]
            
            if phase is not None:
                progress["phase"] = phase
            if current_mode is not None:
                progress["current_mode"] = current_mode
            if current_step is not None:
                progress["current_step"] = current_step
            if current_chunk is not None:
                progress["current_chunk"] = current_chunk
            if total_chunks is not None:
                progress["total_chunks"] = total_chunks
            if percent_complete is not None:
                progress["percent_complete"] = percent_complete
            if completed_modes is not None:
                progress["completed_modes"] = completed_modes
            if failed_modes is not None:
                progress["failed_modes"] = failed_modes
            
            self._jobs[job_id]["updated_at"] = datetime.now()
            
            return True
    
    def set_processing(self, job_id: str) -> bool:
        """
        Mark job as processing.
        
        Args:
            job_id: Job identifier
            
        Returns:
            True if updated successfully
        """
        return self.update_job(job_id, {
            "status": JobStatus.PROCESSING
        })
    
    def set_completed(
        self,
        job_id: str,
        outputs: Dict[str, ModeOutput],
        metadata_path: str,
        log_path: str,
        local_files_deleted: bool = True
    ) -> bool:
        """
        Mark job as completed.
        
        Args:
            job_id: Job identifier
            outputs: Generated outputs by mode
            metadata_path: Firebase Storage path to metadata
            log_path: Firebase Storage path to log file
            local_files_deleted: Whether local files were deleted
            
        Returns:
            True if updated successfully
        """
        with self._lock:
            if job_id not in self._jobs:
                return False
            
            job = self._jobs[job_id]
            completed_at = datetime.now()
            duration = (completed_at - job["started_at"]).total_seconds()
            
            job.update({
                "status": JobStatus.COMPLETED,
                "outputs": outputs,
                "metadata_path": metadata_path,
                "log_path": log_path,
                "completed_at": completed_at,
                "duration_seconds": int(duration),
                "local_files_deleted": local_files_deleted,
                "updated_at": completed_at
            })
            
            logger.info(f"Job {job_id} completed in {duration:.1f}s")
            return True
    
    def set_failed(
        self,
        job_id: str,
        error: JobError,
        partial_outputs: Optional[Dict[str, ModeOutput]] = None,
        log_path: Optional[str] = None
    ) -> bool:
        """
        Mark job as failed.
        
        Args:
            job_id: Job identifier
            error: Error information
            partial_outputs: Partially completed outputs
            log_path: Firebase Storage path to log file
            
        Returns:
            True if updated successfully
        """
        with self._lock:
            if job_id not in self._jobs:
                return False
            
            job = self._jobs[job_id]
            failed_at = datetime.now()
            duration = (failed_at - job["started_at"]).total_seconds()
            
            job.update({
                "status": JobStatus.FAILED,
                "error": error.dict() if hasattr(error, 'dict') else error,
                "partial_outputs": partial_outputs or {},
                "log_path": log_path,
                "failed_at": failed_at,
                "duration_seconds": int(duration),
                "updated_at": failed_at
            })
            
            logger.error(f"Job {job_id} failed after {duration:.1f}s: {error}")
            return True
    
    def cleanup_old_jobs(self, max_age_hours: int = 24):
        """
        Clean up jobs older than specified age.
        
        Args:
            max_age_hours: Maximum age in hours
        """
        with self._lock:
            cutoff_time = datetime.now() - timedelta(hours=max_age_hours)
            
            jobs_to_remove = [
                job_id for job_id, job in self._jobs.items()
                if job["started_at"] < cutoff_time
            ]
            
            for job_id in jobs_to_remove:
                del self._jobs[job_id]
            
            if jobs_to_remove:
                logger.info(
                    f"Cleaned up {len(jobs_to_remove)} jobs older than {max_age_hours}h"
                )


# Global job manager instance
job_manager = JobManager()
