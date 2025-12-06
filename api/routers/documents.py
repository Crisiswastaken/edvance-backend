"""Documents router - handles document upload and pipeline trigger."""

import os
import tempfile
import uuid
from datetime import datetime
from pathlib import Path
from typing import List
from fastapi import APIRouter, UploadFile, File, Form, HTTPException, BackgroundTasks, Depends
import logging

from api.models.schemas import (
    UploadDocumentResponse,
    ExamType,
    ErrorResponse
)
# from api.middleware.firebase_auth import RequireAdmin  # Auth disabled for testing
from api.services.job_manager import job_manager
from api.services.pipeline_service import pipeline_service

logger = logging.getLogger(__name__)

router = APIRouter()

# Allowed file extensions
ALLOWED_EXTENSIONS = {'.pdf', '.docx', '.doc', '.pptx', '.ppt'}

# File size limit (50MB in bytes)
MAX_FILE_SIZE = 50 * 1024 * 1024


def validate_file(file: UploadFile) -> str:
    """
    Validate uploaded file.
    
    Args:
        file: Uploaded file
        
    Returns:
        File extension
        
    Raises:
        HTTPException: If validation fails
    """
    # Check if file provided
    if not file:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "validation_error",
                "message": "No file provided",
                "details": {"field": "file"}
            }
        )
    
    # Get file extension
    file_ext = Path(file.filename).suffix.lower()
    
    # Check extension
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "validation_error",
                "message": f"Invalid file format. Supported formats: {', '.join(ALLOWED_EXTENSIONS)}",
                "details": {
                    "field": "file",
                    "received_extension": file_ext,
                    "allowed_extensions": list(ALLOWED_EXTENSIONS)
                }
            }
        )
    
    return file_ext


async def save_uploaded_file(file: UploadFile) -> str:
    """
    Save uploaded file to temporary location.
    
    Args:
        file: Uploaded file
        
    Returns:
        Path to saved file
        
    Raises:
        HTTPException: If file too large or save fails
    """
    try:
        # Create temp directory if needed
        temp_dir = Path(tempfile.gettempdir()) / "summarizer-api-uploads"
        temp_dir.mkdir(exist_ok=True)
        
        # Generate unique filename
        file_ext = Path(file.filename).suffix
        temp_file = temp_dir / f"{uuid.uuid4()}{file_ext}"
        
        # Save file with size checking
        total_size = 0
        with open(temp_file, 'wb') as f:
            while chunk := await file.read(8192):  # 8KB chunks
                total_size += len(chunk)
                
                if total_size > MAX_FILE_SIZE:
                    # Clean up partial file
                    temp_file.unlink(missing_ok=True)
                    
                    raise HTTPException(
                        status_code=413,
                        detail={
                            "error": "file_too_large",
                            "message": f"File size exceeds maximum allowed size of {MAX_FILE_SIZE / (1024*1024):.0f} MB",
                            "details": {
                                "file_size_bytes": total_size,
                                "file_size_mb": total_size / (1024*1024),
                                "max_size_mb": MAX_FILE_SIZE / (1024*1024)
                            }
                        }
                    )
                
                f.write(chunk)
        
        logger.info(f"Saved uploaded file: {temp_file} ({total_size / (1024*1024):.2f} MB)")
        return str(temp_file)
    
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to save uploaded file: {e}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail={
                "error": "server_error",
                "message": f"Failed to save uploaded file: {str(e)}"
            }
        )


def parse_modes(modes_str: str) -> List[str]:
    """
    Parse modes string into list.
    
    Args:
        modes_str: Comma-separated modes or 'all'
        
    Returns:
        List of mode names
        
    Raises:
        HTTPException: If invalid modes
    """
    if modes_str == "all":
        return ["bnv1", "qsv1", "spqv1"]
    
    valid_modes = {'bnv1', 'qsv1', 'spqv1'}
    modes = [mode.strip() for mode in modes_str.split(',')]
    
    invalid_modes = set(modes) - valid_modes
    if invalid_modes:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "validation_error",
                "message": f"Invalid modes: {', '.join(invalid_modes)}. Valid options: bnv1, qsv1, spqv1, all",
                "details": {
                    "field": "modes",
                    "invalid_modes": list(invalid_modes),
                    "valid_modes": list(valid_modes)
                }
            }
        )
    
    # Remove duplicates while preserving order
    unique_modes = []
    for mode in modes:
        if mode not in unique_modes:
            unique_modes.append(mode)
    
    return unique_modes


def estimate_duration(file_size_mb: float, num_modes: int) -> int:
    """
    Estimate pipeline duration based on file size and modes.
    
    Args:
        file_size_mb: File size in MB
        num_modes: Number of modes to generate
        
    Returns:
        Estimated duration in seconds
    """
    # Rough estimates:
    # - Small docs (1-5MB): ~60s per mode
    # - Medium docs (5-20MB): ~120s per mode
    # - Large docs (20-50MB): ~300s per mode
    
    if file_size_mb <= 5:
        base_time = 60
    elif file_size_mb <= 20:
        base_time = 120
    else:
        base_time = 300
    
    # Preprocessing adds ~30s
    # Each mode adds base_time
    return 30 + (base_time * num_modes)


@router.post(
    "/documents/upload",
    response_model=UploadDocumentResponse,
    status_code=202,
    summary="Upload document and trigger pipeline",
    description=(
        "Upload a document (PDF, DOCX, PPT, etc.) and trigger AI pipeline generation. "
        "The pipeline runs in the background and automatically uploads outputs to Firebase Storage."
    ),
    responses={
        202: {"description": "Document accepted and pipeline started"},
        400: {"model": ErrorResponse, "description": "Invalid request"},
        401: {"model": ErrorResponse, "description": "Authentication failed"},
        403: {"model": ErrorResponse, "description": "Authorization failed (not admin)"},
        413: {"model": ErrorResponse, "description": "File too large"},
        500: {"model": ErrorResponse, "description": "Server error"}
    }
)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(..., description="Document file"),
    course_id: str = Form(..., description="Course identifier"),
    exam_id: ExamType = Form(..., description="Exam type: ia1, ia2, or see"),
    document_id: str = Form(None, description="Custom document ID (optional, defaults to filename)"),
    modes: str = Form("all", description="Modes to generate: 'bnv1,qsv1,spqv1' or 'all'")
    # user: dict = RequireAdmin  # Auth disabled for testing
):
    """
    Upload a document and trigger pipeline generation.
    
    **Authentication:** DISABLED FOR TESTING.
    
    **Process:**
    1. Validates file format and size
    2. Saves file temporarily
    3. Creates job entry
    4. Starts pipeline in background
    5. Returns immediately with job ID
    
    **Poll `/api/v1/jobs/{job_id}` for status updates.**
    """
    logger.info(f"Upload request: {file.filename}")
    
    # Validate file
    file_ext = validate_file(file)
    
    # Set document_id to filename if not provided
    if not document_id:
        document_id = Path(file.filename).stem
    
    # Parse modes
    modes_list = parse_modes(modes)
    
    # Save uploaded file
    temp_file_path = await save_uploaded_file(file)
    
    # Generate job ID
    job_id = f"job_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Calculate file size for estimation
    file_size_mb = Path(temp_file_path).stat().st_size / (1024 * 1024)
    estimated_duration = estimate_duration(file_size_mb, len(modes_list))
    
    # Create job entry
    job_manager.create_job(
        job_id=job_id,
        document_id=document_id,
        course_id=course_id,
        exam_id=exam_id.value,
        modes=modes_list
    )
    
    # Start pipeline in background
    background_tasks.add_task(
        pipeline_service.execute_pipeline,
        job_id=job_id,
        input_file_path=temp_file_path,
        document_id=document_id,
        course_id=course_id,
        exam_id=exam_id.value,
        modes=modes_list
    )
    
    logger.info(
        f"Started job {job_id}: {document_id} "
        f"(modes: {', '.join(modes_list)})"
    )
    
    # Return response
    return UploadDocumentResponse(
        status="accepted",
        job_id=job_id,
        document_id=document_id,
        course_id=course_id,
        exam_id=exam_id.value,
        modes=modes_list,
        estimated_duration_seconds=estimated_duration,
        status_url=f"/api/v1/jobs/{job_id}",
        firebase_storage_path=f"courses/{course_id}/{exam_id.value}/{document_id}",
        log_url=None,
        created_at=datetime.now(),
        message="Pipeline job started successfully. Poll status_url for progress updates."
    )
