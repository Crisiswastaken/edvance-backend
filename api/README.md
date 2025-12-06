# AI Study Note Summarizer - REST API

**Version:** 1.0.0  
**Status:** Production Ready

---

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Environment

Create `.env` file:

```bash
# Gemini API
GEMINI_API_KEY=your_gemini_api_key

# Firebase
FIREBASE_CREDENTIALS_PATH=./service-account.json
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app
ENABLE_FIREBASE_STORAGE=true

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
API_WORKERS=2
```

### 3. Set Admin Users

```bash
python scripts/set_admin_role.py set 
```

### 4. Start API Server

**Development:**
```bash
python api/main.py
```

**Production:**
```bash
uvicorn api.main:app --host 0.0.0.0 --port 8000 --workers 2
```

### 5. Access API Documentation

- **Swagger UI:** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

---

## API Endpoints

### Upload Document

**Endpoint:** `POST /api/v1/documents/upload`

**Description:** Upload a document and trigger pipeline generation.

**Authentication:** Required (Admin role)

**Request:**
```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -H "Authorization: Bearer YOUR_FIREBASE_ID_TOKEN" \
  -F "file=@document.pdf" \
  -F "course_id=CS101" \
  -F "exam_id=ia1" \
  -F "modes=all"
```

**Response:**
```json
{
  "status": "accepted",
  "job_id": "job_20251204_103045",
  "document_id": "document",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "estimated_duration_seconds": 300,
  "status_url": "/api/v1/jobs/job_20251204_103045",
  "firebase_storage_path": "courses/CS101/ia1/document",
  "created_at": "2025-12-04T10:30:45Z",
  "message": "Pipeline job started successfully..."
}
```

### Get Job Status

**Endpoint:** `GET /api/v1/jobs/{job_id}`

**Request:**
```bash
curl -X GET "http://localhost:8000/api/v1/jobs/job_20251204_103045" \
  -H "Authorization: Bearer YOUR_FIREBASE_ID_TOKEN"
```

**Response (Completed):**
```json
{
  "job_id": "job_20251204_103045",
  "status": "completed",
  "document_id": "document",
  "course_id": "CS101",
  "exam_id": "ia1",
  "modes": ["bnv1", "qsv1", "spqv1"],
  "outputs": {
    "bnv1": {
      "status": "success",
      "files": {
        "markdown": "courses/CS101/ia1/document/bnv1/document-bnv1.md",
        "pdf": "courses/CS101/ia1/document/bnv1/document-bnv1.pdf",
        "json": "courses/CS101/ia1/document/bnv1/document-bnv1.json"
      }
    },
    ...
  },
  "metadata_path": "courses/CS101/ia1/document/metadata.json",
  "log_path": "courses/CS101/ia1/document/logs/pipeline-job_20251204_103045.log",
  "started_at": "2025-12-04T10:30:45Z",
  "completed_at": "2025-12-04T10:35:20Z",
  "duration_seconds": 275
}
```

---

## Authentication

### Firebase ID Token

All requests must include a valid Firebase ID token in the `Authorization` header:

```
Authorization: Bearer <firebase_id_token>
```

### Admin Role Required

Users must have the `admin` custom claim in Firebase Authentication.

**Set admin role:**
```bash
python scripts/set_admin_role.py set user@example.com
```

**Remove admin role:**
```bash
python scripts/set_admin_role.py remove user@example.com
```

**Check role:**
```bash
python scripts/set_admin_role.py check user@example.com
```

---

## Project Structure

```
api/
├── __init__.py
├── main.py                     # FastAPI application
├── middleware/
│   ├── __init__.py
│   └── firebase_auth.py        # Firebase authentication
├── models/
│   ├── __init__.py
│   └── schemas.py              # Pydantic models
├── routers/
│   ├── __init__.py
│   ├── documents.py            # Document upload endpoint
│   └── jobs.py                 # Job status endpoint
└── services/
    ├── __init__.py
    ├── job_manager.py          # Job state management
    └── pipeline_service.py     # Pipeline execution
```

---

## Testing

### Manual Testing with cURL

**1. Get Firebase ID Token:**

Use Firebase Auth REST API or frontend. For testing, you can use a test script:

```python
# test_get_token.py
import firebase_admin
from firebase_admin import credentials, auth

cred = credentials.Certificate('service-account.json')
firebase_admin.initialize_app(cred)

# Get custom token for user
uid = "test_user_uid"
custom_token = auth.create_custom_token(uid)
print(custom_token.decode())
```

**2. Test Upload:**

```bash
curl -X POST "http://localhost:8000/api/v1/documents/upload" \
  -H "Authorization: Bearer $TOKEN" \
  -F "file=@test.pdf" \
  -F "course_id=CS101" \
  -F "exam_id=ia1" \
  -F "modes=bnv1,qsv1"
```

**3. Test Status:**

```bash
curl -X GET "http://localhost:8000/api/v1/jobs/job_20251204_103045" \
  -H "Authorization: Bearer $TOKEN"
```

### Automated Testing

Create `tests/test_api.py`:

```python
import pytest
from fastapi.testclient import TestClient
from api.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_upload_without_auth():
    response = client.post("/api/v1/documents/upload")
    assert response.status_code == 401

# Add more tests...
```

Run tests:
```bash
pytest tests/test_api.py
```

---

## Deployment

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.template .env
# Edit .env with your credentials

# Set admin users
python scripts/set_admin_role.py set admin@example.com

# Start server
python api/main.py
```

### Production (EC2)

See `docs/API_DOCUMENTATION.md` for complete deployment guide.

**Quick Steps:**

1. **Install system dependencies:**
```bash
sudo apt update
sudo apt install -y python3.11 python3.11-venv
sudo apt install -y pandoc texlive-xetex libreoffice
```

2. **Clone and setup:**
```bash
cd /opt
sudo git clone https://github.com/your-org/summarizer.git
cd summarizer
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

3. **Configure environment:**
```bash
cp .env.template .env
nano .env  # Add credentials
```

4. **Create systemd service:**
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

5. **Start service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable summarizer-api
sudo systemctl start summarizer-api
sudo systemctl status summarizer-api
```

6. **Set up Nginx (optional):**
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
        proxy_read_timeout 3600s;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/summarizer-api /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

7. **Set up SSL (Let's Encrypt):**
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain.com
```

---

## Monitoring

**Check API logs:**
```bash
sudo journalctl -u summarizer-api -f
```

**Check Nginx logs:**
```bash
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log
```

**Health check:**
```bash
curl http://localhost:8000/health
```

---

## Troubleshooting

### "Firebase Admin SDK not initialized"

**Solution:**
- Check `FIREBASE_CREDENTIALS_PATH` in `.env`
- Verify service account file exists
- Check file permissions

### "User does not have admin role"

**Solution:**
```bash
python scripts/set_admin_role.py set user@example.com
```

### "Pipeline execution failed"

**Solution:**
- Check Gemini API key is valid
- Verify Firebase Storage is enabled
- Check disk space
- Review logs: `sudo journalctl -u summarizer-api`

### Port 8000 already in use

**Solution:**
```bash
# Find process using port
sudo lsof -i :8000

# Kill process
sudo kill -9 <PID>

# Or change port in .env
API_PORT=8001
```

---

## Documentation

- **API Documentation:** `docs/API_DOCUMENTATION.md`
- **Firebase Auth Guide:** `docs/FIREBASE_AUTH_INTEGRATION.md`
- **Scaling Guide:** `docs/Scaling.md`
- **Pipeline Reference:** `docs/DEV_REFERENCE.md`

---

## Support

For issues and questions:
- Check logs: `sudo journalctl -u summarizer-api -f`
- Review documentation in `docs/`
- Test with Swagger UI: `http://your-domain/docs`

---

**End of API README**
