# REST API Documentation
## AI Study Note Summarizer - FastAPI Implementation

**Version:** 1.0.0  
**Last Updated:** December 4, 2025  
**Status:** Implementation Ready

---

## Table of Contents

1. [Overview](#overview)
2. [Architecture](#architecture)
3. [Authentication](#authentication)
4. [Core Endpoints](#core-endpoints)
5. [Request/Response Schemas](#requestresponse-schemas)
6. [Error Handling](#error-handling)
7. [Rate Limiting](#rate-limiting)
8. [Deployment Guide](#deployment-guide)

---

## Overview

The REST API provides a simple, secure interface for triggering the AI Study Note Summarizer pipeline and retrieving results. It follows a **cost-effective, lightweight architecture** designed for initial deployment and easy scaling.

**Key Features:**
- 🔒 Firebase Authentication with admin role verification
- 📁 Automatic Firebase Cloud Storage upload
- 🔄 Background task processing (no external queue needed)
- 📊 Real-time job status tracking
- 🗑️ Automatic cleanup of local intermediate files
- 📖 Auto-generated API documentation (Swagger UI)

**Design Principles:**
- **Simplicity First:** Single core endpoint for document processing
- **Cost-Effective:** EC2 local storage for temp files, Firebase for finals
- **Secure:** Firebase Auth integration with role-based access control
- **Scalable:** Ready to add Redis/Celery when traffic increases

---

## Architecture

### Technology Stack

**Web Framework:** FastAPI
- Async/await support for long-running operations
- Automatic OpenAPI (Swagger) documentation
- Built-in data validation with Pydantic
- FastAPI BackgroundTasks for job processing

**Storage Strategy:**
- **Temporary Files:** EC2 local storage (`/tmp` or EBS volume)
- **Final Outputs:** Firebase Cloud Storage
- **Job State:** In-memory dictionary (production: Redis/Firestore)

**Authentication:**
- **Frontend:** Firebase Authentication (handles user login)
- **Backend:** Firebase Admin SDK (verifies ID tokens, checks admin role)

**Deployment:**
- **Instance Type:** AWS EC2 t3.medium (2 vCPU, 4GB RAM)
- **Process Manager:** systemd or supervisord
- **WSGI Server:** Uvicorn (with Gunicorn for production)
- **Reverse Proxy:** Nginx (optional, recommended for SSL/TLS)

### Request Flow

```
┌─────────────┐
│   Frontend  │
│  (React/Vue)│
└──────┬──────┘
       │ 1. User uploads document
       │    + Firebase ID token
       ▼
┌─────────────┐
│   FastAPI   │──────────────┐
│   Server    │              │ 2. Verify Firebase token
│             │◄─────────────┘    Check admin role
└──────┬──────┘
       │ 3. Start background task
       │
       ▼
┌─────────────────────────┐
│  run_pipeline.py        │
│  (Background Task)      │
│  ┌─────────────────────┐│
│  │ 1. Input prep       ││
│  │ 2. Semantic chunking││
│  │ 3. Gemini API calls ││
│  │ 4. Generate outputs ││
│  │ 5. Upload to Firebase│
│  │ 6. Delete local files│
│  └─────────────────────┘│
└───────────┬─────────────┘
            │
            ▼
    ┌───────────────┐
    │   Firebase    │
    │Cloud Storage  │
    └───────────────┘
```

---

## Authentication

### Firebase Authentication Integration

The API uses **Firebase ID tokens** for authentication. All requests must include a valid token in the `Authorization` header.

#### Prerequisites

1. **Frontend Setup:**
   - Implement Firebase Authentication (email/password, Google, etc.)
   - Obtain user's ID token after successful login
   - Include token in API requests

2. **Backend Setup:**
   - Initialize Firebase Admin SDK with service account
   - Verify incoming ID tokens
   - Check custom claims for "admin" role

#### Token Verification Flow

**1. Frontend obtains token:**
```javascript
// After user logs in via Firebase Auth
import { getAuth } from "firebase/auth";

const auth = getAuth();
const user = auth.currentUser;

if (user) {
  const idToken = await user.getIdToken();
  // Use this token in API requests
}
```

**2. API verifies token:**
```python
from firebase_admin import auth
from fastapi import HTTPException, Header

async def verify_admin_token(authorization: str = Header(None)):
    """
    Verify Firebase ID token and check for admin role.
    
    Raises:
        HTTPException: 401 if token invalid, 403 if not admin
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authorization token")
    
    token = authorization.split("Bearer ")[1]
    
    try:
        # Verify token with Firebase
        decoded_token = auth.verify_id_token(token)
        
        # Extract user info
        uid = decoded_token['uid']
        email = decoded_token.get('email')
        custom_claims = decoded_token.get('custom_claims', {})
        
        # Verify admin role
        if custom_claims.get('role') != 'admin':
            raise HTTPException(
                status_code=403,
                detail={
                    "error": "authorization_failed",
                    "message": "User does not have admin role",
                    "user_id": uid
                }
            )
        
        return {"uid": uid, "email": email}
        
    except Exception as e:
        raise HTTPException(
            status_code=401,
            detail={
                "error": "authentication_failed",
                "message": str(e)
            }
        )
```

#### Setting Admin Role

**Option 1: Firebase Console**
1. Go to Firebase Console → Authentication → Users
2. Select user
3. Click "Set custom claims"
4. Add: `{"role": "admin"}`

**Option 2: Admin Script**
```python
from firebase_admin import auth

# Set admin role for specific user
auth.set_custom_user_claims('USER_UID_HERE', {'role': 'admin'})
print("Admin role set successfully")
```

**Option 3: Bulk Admin Script**
```python
import firebase_admin
from firebase_admin import auth

# Initialize Firebase Admin
cred = firebase_admin.credentials.Certificate('path/to/serviceAccount.json')
firebase_admin.initialize_app(cred)

# List of admin emails
admin_emails = [
    "admin1@example.com",
    "admin2@example.com"
]

for email in admin_emails:
    try:
        user = auth.get_user_by_email(email)
        auth.set_custom_user_claims(user.uid, {'role': 'admin'})
        print(f"✓ Set admin role for {email}")
    except Exception as e:
        print(f"✗ Failed for {email}: {e}")
```

---

## Core Endpoints

### 1. Upload Document and Generate Products

**Endpoint:** `POST /api/v1/documents/upload`

**Description:** Upload a document (PDF, DOCX, PPT, etc.) and trigger the AI pipeline to generate BNV1 (Better Notes), QSV1 (Quick Summaries), and/or SPQV1 (Statistically Probable Questions). The pipeline runs in the background, automatically uploads all outputs to Firebase Cloud Storage, and deletes local intermediate files.

**Authentication:** Required (Admin role)

**Request:**
```http
POST /api/v1/documents/upload HTTP/1.1
Host: api.example.com
Authorization: Bearer <firebase_id_token>
Content-Type: multipart/form-data; boundary=----WebKitFormBoundary

------WebKitFormBoundary
Content-Disposition: form-data; name="file"; filename="OS-Unit-1.pdf"
Content-Type: application/pdf

<binary file data>
------WebKitFormBoundary
Content-Disposition: form-data; name="course_id"

CS101
------WebKitFormBoundary
Content-Disposition: form-data; name="exam_id"

ia1
------WebKitFormBoundary
Content-Disposition: form-data; name="modes"

all
------WebKitFormBoundary--
```

**Form Parameters:**

| Parameter | Type | Required | Description | Example |
|-----------|------|----------|-------------|---------|
| `file` | File | ✅ Yes | Document file | OS-Unit-1.pdf |
| `course_id` | String | ✅ Yes | Course identifier | `CS101` or `vSimBvdinJDBwMXkUCxv` |
| `exam_id` | String | ✅ Yes | Exam type | `ia1`, `ia2`, or `see` |
| `document_id` | String | ❌ No | Custom document name (defaults to filename) | `OS-Unit-1_notes` |
| `modes` | String | ❌ No | Comma-separated modes or 'all' (default: 'all') | `bnv1,qsv1` or `all` |

**Validation Rules:**
- **file:**
  - Allowed formats: `.pdf`, `.docx`, `.doc`, `.pptx`, `.ppt`
  - Max size: 50 MB (configurable)
  - Max pages: 500 (enforced after PDF conversion)
- **course_id:** Non-empty, alphanumeric + hyphens/underscores
- **exam_id:** Must be exactly one of: `ia1`, `ia2`, `see`
- **document_id:** Optional, defaults to filename without extension
- **modes:** 
  - Valid options: `bnv1`, `qsv1`, `spqv1`, `all`
  - Multiple modes: `bnv1,qsv1` (comma-separated, no spaces)
  - Default: `all` (generates all three modes)

**Response (202 Accepted):**
```json
{
  "status": "accepted",
  "job_id": "job_20251204_103045",
  "document_id": "OS-Unit-1_notes",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "estimated_duration_seconds": 300,
  "status_url": "/api/v1/jobs/job_20251204_103045",
  "firebase_storage_path": "courses/CS101/ia1/OS-Unit-1_notes",
  "log_url": null,
  "created_at": "2025-12-04T10:30:45Z",
  "message": "Pipeline job started successfully. Poll status_url for progress updates."
}
```

**Response Fields:**
- `job_id`: Unique identifier for this pipeline job (format: `job_YYYYMMDD_HHMMSS`)
- `status_url`: Endpoint to query job status (see Get Job Status endpoint)
- `firebase_storage_path`: Base path in Firebase Storage where outputs will be stored
- `log_url`: Firebase Storage URL for pipeline logs (populated after completion)
- `estimated_duration_seconds`: Rough time estimate
  - Small docs (1-20 pages): ~60-120 seconds
  - Medium docs (20-100 pages): ~120-300 seconds
  - Large docs (100-500 pages): ~300-600 seconds

**Error Responses:**

**400 Bad Request - Invalid File Format:**
```json
{
  "error": "validation_error",
  "message": "Invalid file format. Supported formats: .pdf, .docx, .doc, .pptx, .ppt",
  "details": {
    "field": "file",
    "received_extension": ".txt",
    "allowed_extensions": [".pdf", ".docx", ".doc", ".pptx", ".ppt"]
  }
}
```

**400 Bad Request - Missing Required Field:**
```json
{
  "error": "validation_error",
  "message": "Missing required field: course_id",
  "details": {
    "field": "course_id",
    "required": true
  }
}
```

**400 Bad Request - Invalid Exam ID:**
```json
{
  "error": "validation_error",
  "message": "Invalid exam_id. Must be one of: ia1, ia2, see",
  "details": {
    "field": "exam_id",
    "received": "midterm",
    "allowed_values": ["ia1", "ia2", "see"]
  }
}
```

**401 Unauthorized - Missing/Invalid Token:**
```json
{
  "error": "authentication_failed",
  "message": "Invalid or expired Firebase ID token",
  "details": {
    "hint": "Ensure the Authorization header contains a valid Firebase ID token"
  }
}
```

**403 Forbidden - Not Admin:**
```json
{
  "error": "authorization_failed",
  "message": "User does not have admin role",
  "details": {
    "user_id": "user_abc123",
    "email": "user@example.com",
    "required_role": "admin",
    "user_roles": []
  }
}
```

**413 Payload Too Large - File Size:**
```json
{
  "error": "file_too_large",
  "message": "File size exceeds maximum allowed size of 50 MB",
  "details": {
    "file_size_bytes": 78643200,
    "file_size_mb": 75.0,
    "max_size_mb": 50
  }
}
```

**413 Payload Too Large - Page Count:**
```json
{
  "error": "document_too_long",
  "message": "Document exceeds maximum page count of 500 pages",
  "details": {
    "page_count": 650,
    "max_pages": 500
  }
}
```

**500 Internal Server Error:**
```json
{
  "error": "server_error",
  "message": "Failed to start pipeline job",
  "details": {
    "exception_type": "PipelineError",
    "trace_id": "trace_xyz789",
    "timestamp": "2025-12-04T10:30:45Z"
  }
}
```

---

### 2. Get Job Status

**Endpoint:** `GET /api/v1/jobs/{job_id}`

**Description:** Retrieve the current status and progress of a pipeline job. Poll this endpoint to track job progress from start to completion.

**Authentication:** Required (Admin role)

**Request:**
```http
GET /api/v1/jobs/job_20251204_103045 HTTP/1.1
Host: api.example.com
Authorization: Bearer <firebase_id_token>
```

**Response (200 OK) - Processing:**
```json
{
  "job_id": "job_20251204_103045",
  "status": "processing",
  "document_id": "OS-Unit-1_notes",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "progress": {
    "phase": "mode_execution",
    "current_mode": "bnv1",
    "current_step": "chunk_processing",
    "current_chunk": 3,
    "total_chunks": 5,
    "percent_complete": 40,
    "completed_modes": [],
    "failed_modes": []
  },
  "started_at": "2025-12-04T10:30:45Z",
  "updated_at": "2025-12-04T10:33:12Z",
  "estimated_completion_at": "2025-12-04T10:38:45Z"
}
```

**Progress Phases:**
- `preprocessing`: Converting input, planning chunks, chunking PDF
- `mode_execution`: Generating notes/summaries/questions for each mode
- `uploading`: Uploading outputs to Firebase Storage
- `completed`: All modes finished successfully
- `failed`: Pipeline encountered an error

**Response (200 OK) - Completed:**
```json
{
  "job_id": "job_20251204_103045",
  "status": "completed",
  "document_id": "OS-Unit-1_notes",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "outputs": {
    "bnv1": {
      "status": "success",
      "files": {
        "markdown": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.md",
        "pdf": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.pdf",
        "json": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.json"
      },
      "statistics": {
        "generation_time_seconds": 92.5,
        "total_chunks": 5
      }
    },
    "qsv1": {
      "status": "success",
      "files": {
        "markdown": "courses/CS101/ia1/OS-Unit-1_notes/qsv1/OS-Unit-1_notes-qsv1.md",
        "pdf": "courses/CS101/ia1/OS-Unit-1_notes/qsv1/OS-Unit-1_notes-qsv1.pdf",
        "json": "courses/CS101/ia1/OS-Unit-1_notes/qsv1/OS-Unit-1_notes-qsv1.json"
      },
      "statistics": {
        "generation_time_seconds": 78.3,
        "total_chunks": 5
      }
    },
    "spqv1": {
      "status": "success",
      "files": {
        "markdown": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1.md",
        "pdf": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1.pdf",
        "json": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1.json",
        "qb_markdown": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1-qb.md",
        "qb_pdf": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1-qb.pdf",
        "qb_json": "courses/CS101/ia1/OS-Unit-1_notes/spqv1/OS-Unit-1_notes-spqv1-qb.json"
      },
      "statistics": {
        "generation_time_seconds": 184.7,
        "total_questions": 78,
        "total_aux": 234,
        "filtered_aux": 156
      }
    }
  },
  "metadata_path": "courses/CS101/ia1/OS-Unit-1_notes/metadata.json",
  "log_path": "courses/CS101/ia1/OS-Unit-1_notes/logs/pipeline-job_20251204_103045.log",
  "started_at": "2025-12-04T10:30:45Z",
  "completed_at": "2025-12-04T10:35:20Z",
  "duration_seconds": 275,
  "local_files_deleted": true
}
```

**Response (200 OK) - Failed:**
```json
{
  "job_id": "job_20251204_103045",
  "status": "failed",
  "document_id": "OS-Unit-1_notes",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "error": {
    "type": "GeminiClientError",
    "message": "Gemini API rate limit exceeded. Retry after 60 seconds.",
    "phase": "mode_execution",
    "failed_mode": "bnv1",
    "failed_step": "chunk_processing",
    "failed_chunk": 3
  },
  "partial_outputs": {
    "bnv1": {
      "status": "failed",
      "completed_chunks": 2
    },
    "qsv1": {
      "status": "not_started"
    },
    "spqv1": {
      "status": "not_started"
    }
  },
  "log_path": "courses/CS101/ia1/OS-Unit-1_notes/logs/pipeline-job_20251204_103045.log",
  "started_at": "2025-12-04T10:30:45Z",
  "failed_at": "2025-12-04T10:33:15Z",
  "duration_seconds": 150
}
```

**Error Responses:**

**404 Not Found - Job Does Not Exist:**
```json
{
  "error": "job_not_found",
  "message": "No job found with ID: job_20251204_103045",
  "job_id": "job_20251204_103045"
}
```

**401/403 - Authentication/Authorization Errors:**
Same as Upload Document endpoint

---

## Request/Response Schemas

### Pydantic Models

**Upload Request:**
```python
from pydantic import BaseModel, Field
from typing import List, Optional
from fastapi import UploadFile

class UploadDocumentRequest(BaseModel):
    """Request model for document upload."""
    course_id: str = Field(..., min_length=1, max_length=100)
    exam_id: str = Field(..., pattern="^(ia1|ia2|see)$")
    document_id: Optional[str] = Field(None, max_length=200)
    modes: Optional[str] = Field("all", description="Comma-separated: bnv1,qsv1,spqv1 or 'all'")
```

**Job Status Response:**
```python
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime
from enum import Enum

class JobStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

class JobProgress(BaseModel):
    phase: str
    current_mode: Optional[str] = None
    current_step: Optional[str] = None
    current_chunk: Optional[int] = None
    total_chunks: Optional[int] = None
    percent_complete: int
    completed_modes: List[str] = []
    failed_modes: List[str] = []

class ModeOutput(BaseModel):
    status: str
    files: Dict[str, str]
    statistics: Optional[Dict[str, any]] = None

class JobStatusResponse(BaseModel):
    job_id: str
    status: JobStatus
    document_id: str
    course_id: str
    exam_id: str
    modes: List[str]
    progress: Optional[JobProgress] = None
    outputs: Optional[Dict[str, ModeOutput]] = None
    metadata_path: Optional[str] = None
    log_path: Optional[str] = None
    error: Optional[Dict[str, any]] = None
    started_at: datetime
    updated_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    failed_at: Optional[datetime] = None
    duration_seconds: Optional[int] = None
    estimated_completion_at: Optional[datetime] = None
    local_files_deleted: bool = False
```

---

## Error Handling

### Standard Error Response Format

All error responses follow this structure:

```json
{
  "error": "error_code",
  "message": "Human-readable error description",
  "details": {
    "field": "specific_field",
    "additional": "context"
  }
}
```

### Error Codes

| Code | HTTP Status | Description |
|------|-------------|-------------|
| `validation_error` | 400 | Invalid input parameters |
| `file_too_large` | 413 | File exceeds size limit |
| `document_too_long` | 413 | Document exceeds page limit |
| `authentication_failed` | 401 | Invalid or expired Firebase token |
| `authorization_failed` | 403 | User lacks admin role |
| `job_not_found` | 404 | Job ID does not exist |
| `rate_limit_exceeded` | 429 | Too many requests |
| `server_error` | 500 | Internal server error |
| `pipeline_error` | 500 | Pipeline execution failed |

### Exception Handling Strategy

```python
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import logging

app = FastAPI()
logger = logging.getLogger(__name__)

@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    """Handle HTTP exceptions with consistent format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": getattr(exc, "error_code", "http_error"),
            "message": exc.detail,
            "details": getattr(exc, "details", None)
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle unexpected exceptions."""
    logger.error(f"Unexpected error: {exc}", exc_info=True)
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "server_error",
            "message": "An unexpected error occurred",
            "details": {
                "type": type(exc).__name__,
                "trace_id": str(uuid.uuid4())
            }
        }
    )
```

---

## Rate Limiting

### Strategy

**Implementation:** In-memory rate limiting with sliding window algorithm

**Limits (Per User UID):**
- **Uploads:** 10 per hour
- **Status Checks:** 100 per hour

**Expandable:** Use Redis for distributed rate limiting in production

### Implementation Example

```python
from fastapi import HTTPException, Depends
from datetime import datetime, timedelta
from collections import defaultdict
import asyncio

# In-memory rate limit tracker
rate_limits = defaultdict(lambda: {"uploads": [], "status_checks": []})

async def check_rate_limit(user_id: str, endpoint_type: str):
    """
    Check if user has exceeded rate limit.
    
    Args:
        user_id: Firebase user UID
        endpoint_type: 'uploads' or 'status_checks'
    
    Raises:
        HTTPException: 429 if rate limit exceeded
    """
    now = datetime.now()
    window = timedelta(hours=1)
    
    # Get user's request history
    requests = rate_limits[user_id][endpoint_type]
    
    # Remove requests outside time window
    requests[:] = [req for req in requests if now - req < window]
    
    # Check limits
    limits = {"uploads": 10, "status_checks": 100}
    if len(requests) >= limits[endpoint_type]:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "rate_limit_exceeded",
                "message": f"Rate limit exceeded for {endpoint_type}",
                "details": {
                    "limit": limits[endpoint_type],
                    "window_hours": 1,
                    "retry_after_seconds": int((requests[0] + window - now).total_seconds())
                }
            }
        )
    
    # Add current request
    requests.append(now)
```

---

## Deployment Guide

### Prerequisites

1. **AWS EC2 Instance**
   - Type: t3.medium (2 vCPU, 4GB RAM) or t3a.medium (cheaper, AMD)
   - OS: Ubuntu 22.04 LTS
   - Storage: 30-50 GB EBS (SSD)
   - Security Group: Open port 80 (HTTP) and 443 (HTTPS)

2. **Firebase Setup**
   - Service account JSON file
   - Firebase Storage bucket
   - Firebase Authentication enabled

3. **Gemini API Key**
   - Valid Google Gemini API key

### Installation Steps

**1. Connect to EC2 and Update System:**
```bash
ssh -i your-key.pem ubuntu@your-ec2-ip

sudo apt update && sudo apt upgrade -y
```

**2. Install System Dependencies:**
```bash
# Python and build tools
sudo apt install -y python3.11 python3.11-venv python3-pip git

# PDF processing tools
sudo apt install -y pandoc texlive-xetex texlive-fonts-recommended

# LibreOffice (for DOCX/PPT conversion)
sudo apt install -y libreoffice
```

**3. Clone Repository:**
```bash
cd /opt
sudo git clone https://github.com/your-org/summarizer.git
cd summarizer
sudo chown -R ubuntu:ubuntu /opt/summarizer
```

**4. Create Virtual Environment:**
```bash
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

**5. Configure Environment:**
```bash
# Copy environment template
cp .env.template .env

# Edit with your credentials
nano .env
```

**.env File:**
```bash
# Gemini API
GEMINI_API_KEY=your_gemini_api_key_here

# Firebase
FIREBASE_CREDENTIALS_PATH=/opt/summarizer/service-account.json
FIREBASE_STORAGE_BUCKET=your-app.firebasestorage.app
ENABLE_FIREBASE_STORAGE=true

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=2
```

**6. Upload Firebase Credentials:**
```bash
# From your local machine
scp -i your-key.pem service-account.json ubuntu@your-ec2-ip:/opt/summarizer/
```

**7. Create systemd Service:**
```bash
sudo nano /etc/systemd/system/summarizer-api.service
```

```ini
[Unit]
Description=AI Study Note Summarizer API
After=network.target

[Service]
Type=simple
User=ubuntu
WorkingDirectory=/opt/summarizer
Environment="PATH=/opt/summarizer/venv/bin"
ExecStart=/opt/summarizer/venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 2
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**8. Start Service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable summarizer-api
sudo systemctl start summarizer-api
sudo systemctl status summarizer-api
```

**9. Install and Configure Nginx (Optional but Recommended):**
```bash
sudo apt install -y nginx

sudo nano /etc/nginx/sites-available/summarizer-api
```

```nginx
server {
    listen 80;
    server_name your-domain.com;

    client_max_body_size 60M;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 3600s;
        proxy_connect_timeout 3600s;
        proxy_send_timeout 3600s;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/summarizer-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

**10. Install SSL Certificate (Let's Encrypt):**
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

### Monitoring

**Check API Logs:**
```bash
sudo journalctl -u summarizer-api -f
```

**Check Nginx Logs:**
```bash
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

**Health Check Endpoint:**
```bash
curl http://localhost:8000/health
```

---

## Testing

### Using cURL

**Upload Document:**
```bash
curl -X POST "http://your-domain.com/api/v1/documents/upload" \
  -H "Authorization: Bearer YOUR_FIREBASE_ID_TOKEN" \
  -F "file=@test-document.pdf" \
  -F "course_id=CS101" \
  -F "exam_id=ia1" \
  -F "modes=all"
```

**Get Job Status:**
```bash
curl -X GET "http://your-domain.com/api/v1/jobs/job_20251204_103045" \
  -H "Authorization: Bearer YOUR_FIREBASE_ID_TOKEN"
```

### Using Python

```python
import requests

# Get Firebase ID token (from frontend)
id_token = "your_firebase_id_token"

# Upload document
with open("test-document.pdf", "rb") as f:
    response = requests.post(
        "http://your-domain.com/api/v1/documents/upload",
        headers={"Authorization": f"Bearer {id_token}"},
        files={"file": f},
        data={
            "course_id": "CS101",
            "exam_id": "ia1",
            "modes": "all"
        }
    )

print(response.json())

# Check job status
job_id = response.json()["job_id"]
status_response = requests.get(
    f"http://your-domain.com/api/v1/jobs/{job_id}",
    headers={"Authorization": f"Bearer {id_token}"}
)

print(status_response.json())
```

---

## API Documentation (Swagger UI)

FastAPI automatically generates interactive API documentation.

**Access:**
- Swagger UI: `http://your-domain.com/docs`
- ReDoc: `http://your-domain.com/redoc`
- OpenAPI JSON: `http://your-domain.com/openapi.json`

---

**End of API Documentation**
