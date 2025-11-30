# Firebase Storage - Quick Reference

## Setup (One-time)

```bash
# 1. Install dependencies
pip install firebase-admin

# 2. Get credentials from Firebase Console
#    Project Settings → Service Accounts → Generate New Private Key

# 3. Configure environment
cp .env.example .env
# Edit .env:
FIREBASE_CREDENTIALS_PATH=./firebase-credentials.json
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app
ENABLE_FIREBASE_STORAGE=true
DEFAULT_COURSE_ID=CS101
DEFAULT_EXAM_ID=ia1
```

## Usage

### Enable Firebase for a Run

```bash
python scripts/run_pipeline.py \
  --input lecture.pdf \
  --modes all \
  --enable-firebase \
  --course-id CS101 \
  --exam-id ia1 \
  --document-id lecture-1
```

### Use Local Storage Only (Default)

```bash
python scripts/run_pipeline.py \
  --input lecture.pdf \
  --modes all
```

## Storage Structure

```
courses/<course-id>/<exam-id>/<document-id>/
  ├── original/               # Original file
  ├── bnv1/                  # Better Notes outputs
  ├── qsv1/                  # Quick Summaries outputs
  ├── spqv1/                 # SPQV1 outputs
  ├── logs/                  # Pipeline logs
  └── metadata.json          # Document metadata
```

## Python API

### Initialize Client

```python
from utils.firebase_storage import FirebaseStorageClient
from dotenv import load_dotenv

load_dotenv()
client = FirebaseStorageClient()
```

### Upload File

```python
# Upload with public URL
url = client.upload_file(
    local_path='output.pdf',
    cloud_path='courses/CS101/ia1/doc/bnv1/doc-bnv1.pdf',
    make_public=True
)
```

### Download File

```python
client.download_file(
    cloud_path='courses/CS101/ia1/doc/bnv1/doc-bnv1.pdf',
    local_path='./downloaded.pdf'
)
```

### Upload Document Outputs

```python
# Upload all outputs for a document
urls = client.upload_document_outputs(
    course_id='CS101',
    exam_id='ia1',
    document_id='doc',
    run_dir='./runs/run_20251128_120000',
    modes=['bnv1', 'qsv1']
)
```

### Clean Up Files

```python
# Delete intermediate files only
count = client.cleanup_preprocessing_files(
    course_id='CS101',
    exam_id='ia1',
    document_id='doc'
)

# Delete entire document
count = client.delete_document(
    course_id='CS101',
    exam_id='ia1',
    document_id='doc'
)
```

## Troubleshooting

### Test Connection

```bash
python -c "
from utils.firebase_storage import FirebaseStorageClient
from dotenv import load_dotenv
load_dotenv()
try:
    client = FirebaseStorageClient()
    print('✓ Connected to:', client.bucket.name)
except Exception as e:
    print('✗ Error:', e)
"
```

### Check Configuration

```bash
python -c "
import os
from dotenv import load_dotenv
load_dotenv()
print('Credentials:', os.getenv('FIREBASE_CREDENTIALS_PATH'))
print('Bucket:', os.getenv('FIREBASE_STORAGE_BUCKET'))
print('Enabled:', os.getenv('ENABLE_FIREBASE_STORAGE'))
"
```

### View Logs

```bash
# Check pipeline log for Firebase operations
tail -f runs/run_YYYYMMDD_HHMMSS/logs/pipeline.log | grep -i firebase
```

## Common Issues

| Issue | Solution |
|-------|----------|
| "Firebase not enabled" | Set `--enable-firebase` or `ENABLE_FIREBASE_STORAGE=true` |
| "Credentials not found" | Check `FIREBASE_CREDENTIALS_PATH` points to valid JSON |
| "Upload failed" | Check Firebase Storage Rules and service account permissions |
| "Files not in console" | Check logs, run with `--verbose`, verify network |

## Environment Variables

| Variable | Required | Default | Example |
|----------|----------|---------|---------|
| `FIREBASE_CREDENTIALS_PATH` | Yes* | `./firebase-credentials.json` | `./firebase-creds.json` |
| `FIREBASE_STORAGE_BUCKET` | Yes* | - | `project.firebasestorage.app` |
| `ENABLE_FIREBASE_STORAGE` | No | `false` | `true` |
| `DEFAULT_COURSE_ID` | No | `default_course` | `CS101` |
| `DEFAULT_EXAM_ID` | No | `general` | `ia1` |

\* Required only if Firebase is enabled

## CLI Arguments

| Argument | Type | Description |
|----------|------|-------------|
| `--enable-firebase` | Flag | Enable Firebase Storage |
| `--course-id <id>` | String | Course identifier |
| `--exam-id <id>` | String | Exam type (ia1/ia2/see) |
| `--document-id <id>` | String | Document identifier |

## Links

- **Setup Guide:** `docs/FIREBASE_SETUP.md`
- **Implementation Details:** `docs/FIREBASE_IMPLEMENTATION.md`
- **Main Documentation:** `docs/Scaling.md`
- **Firebase Console:** https://console.firebase.google.com/
