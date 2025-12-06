"""FastAPI main application for AI Study Note Summarizer.

This module provides the main FastAPI application with endpoints for:
- Document upload and pipeline trigger
- Job status tracking
"""

import os
import sys
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging
from dotenv import load_dotenv

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Load environment variables from .env file
load_dotenv()

from api.routers import documents, jobs
from api.middleware.firebase_auth import init_firebase_admin

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    
    Initializes Firebase Admin SDK on startup and performs cleanup on shutdown.
    """
    # Startup
    logger.info("Starting AI Study Note Summarizer API...")
    
    # Firebase Auth disabled for testing
    # try:
    #     init_firebase_admin()
    #     logger.info("Firebase Admin SDK initialized successfully")
    # except Exception as e:
    #     logger.error(f"Failed to initialize Firebase Admin SDK: {e}")
    #     raise
    
    logger.info("API startup complete (Auth disabled for testing)")
    
    yield
    
    # Shutdown
    logger.info("Shutting down API...")


# Create FastAPI application
app = FastAPI(
    title="AI Study Note Summarizer API",
    description=(
        "REST API for generating AI-powered study notes, quick summaries, "
        "and statistically probable questions from PDF/DOCX/PPT documents."
    ),
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # React dev server
        "http://localhost:5173",  # Vite dev server
        # Add production origins here
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(documents.router, prefix="/api/v1", tags=["Documents"])
app.include_router(jobs.router, prefix="/api/v1", tags=["Jobs"])


@app.get("/", tags=["Root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": "AI Study Note Summarizer API",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "endpoints": {
            "upload_document": "POST /api/v1/documents/upload",
            "get_job_status": "GET /api/v1/jobs/{job_id}"
        }
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint for monitoring."""
    return {
        "status": "healthy",
        "version": "1.0.0"
    }


if __name__ == "__main__":
    import uvicorn
    
    # Get configuration from environment
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    workers = int(os.getenv("API_WORKERS", "2"))
    
    uvicorn.run(
        "api.main:app",
        host=host,
        port=port,
        reload=True,  # Disable in production
        log_level="info"
    )
