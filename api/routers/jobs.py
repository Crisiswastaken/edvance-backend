"""Jobs router - handles job status queries."""

from fastapi import APIRouter, HTTPException, Depends
import logging

from api.models.schemas import JobStatusResponse, ErrorResponse
# from api.middleware.firebase_auth import RequireAdmin  # Auth disabled for testing
from api.services.job_manager import job_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get(
    "/jobs/{job_id}",
    response_model=JobStatusResponse,
    summary="Get job status",
    description=(
        "Retrieve the current status and progress of a pipeline job. "
        "Poll this endpoint to track job progress from start to completion."
    ),
    responses={
        200: {"description": "Job status retrieved successfully"},
        404: {"model": ErrorResponse, "description": "Job not found"},
        401: {"model": ErrorResponse, "description": "Authentication failed"},
        403: {"model": ErrorResponse, "description": "Authorization failed (not admin)"}
    }
)
async def get_job_status(
    job_id: str
    # user: dict = RequireAdmin  # Auth disabled for testing
):
    """
    Get status of a pipeline job.
    
    **Authentication:** DISABLED FOR TESTING.
    
    **Status Values:**
    - `pending`: Job created but not yet started
    - `processing`: Pipeline currently running
    - `completed`: All modes generated successfully
    - `failed`: Pipeline encountered an error
    
    **Response varies by status:**
    - **Processing:** Includes progress information
    - **Completed:** Includes output file paths in Firebase Storage
    - **Failed:** Includes error details and log path
    """
    logger.info(f"Status query for job {job_id}")
    
    # Get job from manager
    job = job_manager.get_job(job_id)
    
    if not job:
        logger.warning(f"Job not found: {job_id}")
        raise HTTPException(
            status_code=404,
            detail={
                "error": "job_not_found",
                "message": f"No job found with ID: {job_id}",
                "job_id": job_id
            }
        )
    
    # Return job status
    return JobStatusResponse(**job)
