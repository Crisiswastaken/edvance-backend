"""Pydantic models for API request/response validation."""

from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Any
from datetime import datetime
from enum import Enum


class ExamType(str, Enum):
    """Valid exam types."""
    IA1 = "ia1"
    IA2 = "ia2"
    SEE = "see"


class JobStatus(str, Enum):
    """Job status enumeration."""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class JobPhase(str, Enum):
    """Job execution phase."""
    PREPROCESSING = "preprocessing"
    MODE_EXECUTION = "mode_execution"
    UPLOADING = "uploading"
    COMPLETED = "completed"


class UploadDocumentRequest(BaseModel):
    """Request model for document upload."""
    
    course_id: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Course identifier (e.g., CS101 or Firebase course ID)"
    )
    
    exam_id: ExamType = Field(
        ...,
        description="Exam type: ia1, ia2, or see"
    )
    
    document_id: Optional[str] = Field(
        None,
        max_length=200,
        description="Custom document identifier (defaults to filename)"
    )
    
    modes: Optional[str] = Field(
        "all",
        description="Comma-separated modes: 'bnv1,qsv1,spqv1' or 'all' (default: all)"
    )
    
    @validator('modes')
    def validate_modes(cls, v):
        """Validate modes format."""
        if v == "all":
            return v
        
        valid_modes = {'bnv1', 'qsv1', 'spqv1'}
        provided_modes = set(mode.strip() for mode in v.split(','))
        
        invalid_modes = provided_modes - valid_modes
        if invalid_modes:
            raise ValueError(
                f"Invalid modes: {invalid_modes}. "
                f"Valid options: bnv1, qsv1, spqv1, all"
            )
        
        return v


class UploadDocumentResponse(BaseModel):
    """Response model for successful document upload."""
    
    status: str = Field(
        "accepted",
        description="Request status"
    )
    
    job_id: str = Field(
        ...,
        description="Unique job identifier"
    )
    
    document_id: str = Field(
        ...,
        description="Document identifier"
    )
    
    course_id: str = Field(
        ...,
        description="Course identifier"
    )
    
    exam_id: str = Field(
        ...,
        description="Exam type"
    )
    
    modes: List[str] = Field(
        ...,
        description="Modes to be generated"
    )
    
    estimated_duration_seconds: int = Field(
        ...,
        description="Estimated job duration in seconds"
    )
    
    status_url: str = Field(
        ...,
        description="Endpoint to check job status"
    )
    
    firebase_storage_path: str = Field(
        ...,
        description="Base path in Firebase Storage"
    )
    
    log_url: Optional[str] = Field(
        None,
        description="Firebase Storage URL for pipeline logs (available after completion)"
    )
    
    created_at: datetime = Field(
        ...,
        description="Job creation timestamp"
    )
    
    message: str = Field(
        ...,
        description="Human-readable status message"
    )


class JobProgress(BaseModel):
    """Job progress information."""
    
    phase: JobPhase = Field(
        ...,
        description="Current execution phase"
    )
    
    current_mode: Optional[str] = Field(
        None,
        description="Mode currently being processed"
    )
    
    current_step: Optional[str] = Field(
        None,
        description="Current processing step"
    )
    
    current_chunk: Optional[int] = Field(
        None,
        description="Current chunk number"
    )
    
    total_chunks: Optional[int] = Field(
        None,
        description="Total number of chunks"
    )
    
    percent_complete: int = Field(
        ...,
        ge=0,
        le=100,
        description="Overall completion percentage"
    )
    
    completed_modes: List[str] = Field(
        default_factory=list,
        description="Modes that have completed successfully"
    )
    
    failed_modes: List[str] = Field(
        default_factory=list,
        description="Modes that failed"
    )


class ModeStatistics(BaseModel):
    """Statistics for a mode's generation."""
    
    generation_time_seconds: Optional[float] = None
    total_chunks: Optional[int] = None
    total_questions: Optional[int] = None
    total_aux: Optional[int] = None
    filtered_aux: Optional[int] = None


class ModeOutput(BaseModel):
    """Output files for a specific mode."""
    
    status: str = Field(
        ...,
        description="Mode status: success, failed, not_started"
    )
    
    files: Optional[Dict[str, str]] = Field(
        None,
        description="Map of file type to Firebase Storage path"
    )
    
    statistics: Optional[ModeStatistics] = Field(
        None,
        description="Generation statistics"
    )


class JobError(BaseModel):
    """Job error information."""
    
    type: str = Field(
        ...,
        description="Exception type"
    )
    
    message: str = Field(
        ...,
        description="Error message"
    )
    
    phase: Optional[str] = Field(
        None,
        description="Phase where error occurred"
    )
    
    failed_mode: Optional[str] = Field(
        None,
        description="Mode that failed"
    )
    
    failed_step: Optional[str] = Field(
        None,
        description="Step that failed"
    )
    
    failed_chunk: Optional[int] = Field(
        None,
        description="Chunk number that failed"
    )


class JobStatusResponse(BaseModel):
    """Response model for job status query."""
    
    job_id: str = Field(
        ...,
        description="Job identifier"
    )
    
    status: JobStatus = Field(
        ...,
        description="Current job status"
    )
    
    document_id: str
    course_id: str
    exam_id: str
    modes: List[str]
    
    progress: Optional[JobProgress] = Field(
        None,
        description="Progress information (only for processing jobs)"
    )
    
    outputs: Optional[Dict[str, ModeOutput]] = Field(
        None,
        description="Output files by mode (only for completed jobs)"
    )
    
    partial_outputs: Optional[Dict[str, ModeOutput]] = Field(
        None,
        description="Partial outputs for failed jobs"
    )
    
    metadata_path: Optional[str] = Field(
        None,
        description="Firebase Storage path to metadata.json"
    )
    
    log_path: Optional[str] = Field(
        None,
        description="Firebase Storage path to pipeline log"
    )
    
    error: Optional[JobError] = Field(
        None,
        description="Error information (only for failed jobs)"
    )
    
    started_at: datetime = Field(
        ...,
        description="Job start timestamp"
    )
    
    updated_at: Optional[datetime] = Field(
        None,
        description="Last update timestamp"
    )
    
    completed_at: Optional[datetime] = Field(
        None,
        description="Completion timestamp"
    )
    
    failed_at: Optional[datetime] = Field(
        None,
        description="Failure timestamp"
    )
    
    duration_seconds: Optional[int] = Field(
        None,
        description="Job duration in seconds"
    )
    
    estimated_completion_at: Optional[datetime] = Field(
        None,
        description="Estimated completion time (for processing jobs)"
    )
    
    local_files_deleted: bool = Field(
        False,
        description="Whether local files were deleted after upload"
    )


class ErrorResponse(BaseModel):
    """Standard error response format."""
    
    error: str = Field(
        ...,
        description="Error code"
    )
    
    message: str = Field(
        ...,
        description="Human-readable error message"
    )
    
    details: Optional[Dict[str, Any]] = Field(
        None,
        description="Additional error context"
    )
