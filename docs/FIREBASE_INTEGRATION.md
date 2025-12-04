# Firebase Cloud Storage Integration

This document explains how to use the Firebase Cloud Storage integration in the AI Study Note Summarizer pipeline.

## Overview

The pipeline can automatically upload all generated outputs to Firebase Cloud Storage after successful completion. This enables:

- Centralized storage for all course materials
- Easy access from multiple devices
- Structured organization by course/exam/document
- Automatic metadata generation
- Optional local cleanup to save disk space

## Prerequisites

1. **Firebase Admin SDK**: Already installed via `requirements.txt`
2. **Firebase Credentials**: Service account JSON file (already configured)
3. **Environment Variables**: Set in `.env` file

## Configuration

### 1. Environment Setup

Your `.env` file should contain:

```bash
# Firebase Configuration
FIREBASE_CREDENTIALS_PATH=./edvance-18f1d-firebase-adminsdk-fbsvc-1f1d1f0dba.json
FIREBASE_STORAGE_BUCKET=edvance-18f1d.firebasestorage.app
ENABLE_FIREBASE_STORAGE=true
```

### 2. Verify Credentials

Ensure the Firebase service account JSON file exists at the path specified in `FIREBASE_CREDENTIALS_PATH`.

## Usage

### Basic Upload

Generate outputs and upload to Firebase:

```bash
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --firebase-mode \
  --course-id CS101 \
  --exam-id ia1
```

**Required Arguments:**
- `--firebase-mode`: Enables Firebase upload
- `--course-id`: Course identifier (e.g., "CS101", "vSimBvdinJDBwMXkUCxv")
- `--exam-id`: Exam type - must be `ia1`, `ia2`, or `see`

**Optional Arguments:**
- `--document-id`: Custom document name (defaults to input filename)
- `--delete-after-upload`: Delete local files after successful upload

### Upload with Local Cleanup

Save disk space by deleting local files after upload:

```bash
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --firebase-mode \
  --course-id CS101 \
  --exam-id ia1 \
  --delete-after-upload
```

### Standalone Upload

Upload outputs from an existing run directory:

```bash
python scripts/7_upload_to_cloud.py \
  --run-dir runs/run_20251203_092032 \
  --course-id CS101 \
  --exam-id ia1 \
  --document-id OS-Unit-1_notes \
  --modes bnv1 qsv1 spqv1
```

## Cloud Storage Structure

Files are organized in Firebase Storage as:

```
courses/
  └── <course-id>/              # e.g., "CS101" or "vSimBvdinJDBwMXkUCxv"
      └── <exam-id>/            # "ia1", "ia2", or "see"
          └── <document-id>/    # e.g., "OS-Unit-1_notes"
              ├── original/     # Original input files
              │   ├── document.pdf
              │   └── document.docx
              ├── bnv1/         # Better Notes outputs
              │   ├── document-bnv1.md
              │   ├── document-bnv1.pdf
              │   └── document-bnv1.json
              ├── qsv1/         # Quick Summaries outputs
              │   ├── document-qsv1.md
              │   ├── document-qsv1.pdf
              │   └── document-qsv1.json
              ├── spqv1/        # Question outputs
              │   ├── document-spqv1.md
              │   ├── document-spqv1.pdf
              │   ├── document-spqv1.json
              │   ├── document-spqv1-qb.md    # Question Bank
              │   ├── document-spqv1-qb.pdf
              │   └── document-spqv1-qb.json
              ├── logs/
              │   └── pipeline-<run-id>.log
              └── metadata.json
```

## Metadata Structure

Each document has a `metadata.json` file with:

```json
{
  "document_id": "OS-Unit-1_notes",
  "course_id": "CS101",
  "exam_id": "ia1",
  "upload_timestamp": "2025-12-03T09:50:06.900644",
  "original_filename": "OS-Unit-1_notes.pdf",
  "file_size_bytes": 733184,
  "page_count": 42,
  "products": {
    "bnv1": {
      "status": "completed",
      "generated_at": "2025-12-03T09:22:18.448754",
      "model": "gemini-2.0-flash-001",
      "files": {
        "md": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.md",
        "pdf": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.pdf",
        "json": "courses/CS101/ia1/OS-Unit-1_notes/bnv1/OS-Unit-1_notes-bnv1.json"
      },
      "statistics": {
        "generation_time_seconds": 79.50154,
        "total_chunks": 3
      }
    }
    // ... other modes
  },
  "pipeline_version": "1.0.0",
  "tags": []
}
```

## Upload Process

When `--firebase-mode` is enabled:

1. **Pipeline Execution**: Runs normally (prepare → chunk → generate → combine → export → convert)
2. **Cleanup**: Removes intermediate files (chunks, responses) if successful
3. **Upload Step**: 
   - Uploads original files to `original/`
   - Uploads all mode outputs (MD, PDF, JSON) to respective directories
   - Uploads pipeline logs to `logs/`
   - Generates and uploads `metadata.json`
4. **Optional Cleanup**: Deletes local run directory if `--delete-after-upload` specified

**Upload Summary Example:**
```
Cloud Storage Path: courses/CS101/ia1/OS-Unit-1_notes

Original Files: 2
  - OS-Unit-1_notes.docx (0.46 MB)
  - OS-Unit-1_notes.pdf (0.70 MB)

Mode Outputs:
  BNV1: 3 files
    - md: 0.03 MB
    - pdf: 0.05 MB
    - json: 0.04 MB
  QSV1: 3 files
    - md: 0.01 MB
    - pdf: 0.02 MB
    - json: 0.02 MB
  SPQV1: 6 files
    - md: 0.01 MB
    - qb_md: 0.02 MB
    - pdf: 0.02 MB
    - qb_pdf: 0.03 MB
    - json: 0.01 MB
    - qb_json: 0.02 MB

Logs: 1 files
  - pipeline.log (213.2 KB)

Metadata: metadata.json

UPLOAD SUCCESSFUL
```

## Error Handling

- **Firebase disabled**: If `ENABLE_FIREBASE_STORAGE=false`, upload is skipped with a warning
- **Missing credentials**: Upload fails but pipeline outputs remain available locally
- **Network errors**: Upload retries automatically (Firebase SDK handles this)
- **Upload failure**: Pipeline still succeeds; outputs available in local `runs/` directory

## Troubleshooting

### "Firebase credentials path not provided"

**Solution:** Ensure `.env` file has `FIREBASE_CREDENTIALS_PATH` set correctly:
```bash
FIREBASE_CREDENTIALS_PATH=./edvance-18f1d-firebase-adminsdk-fbsvc-1f1d1f0dba.json
```

### "Failed to initialize Firebase"

**Solution:** Verify credentials file exists and is valid JSON:
```bash
cat edvance-18f1d-firebase-adminsdk-fbsvc-1f1d1f0dba.json
```

### Upload succeeds but files not visible in Firebase Console

**Solution:** Check the correct path in Firebase Console:
- Navigate to Storage
- Look under `courses/<course-id>/<exam-id>/<document-id>/`

### "ENABLE_FIREBASE_STORAGE not enabled"

**Solution:** Set environment variable in `.env`:
```bash
ENABLE_FIREBASE_STORAGE=true
```

## Performance

**Typical Upload Times:**
- Small document (~1 MB, 3 modes): ~3 seconds
- Medium document (~5 MB, 3 modes): ~8 seconds
- Large document (~20 MB, 3 modes): ~30 seconds

**Upload sizes:**
- Original files: 0.5-2 MB per document
- BNV1 outputs: ~100-200 KB (MD + PDF + JSON)
- QSV1 outputs: ~50-100 KB (MD + PDF + JSON)
- SPQV1 outputs: ~100-300 KB (MD + PDF + JSON + QB variants)
- Logs: 50-500 KB per run

## Next Steps

After successful Firebase integration, outputs can be:
- Accessed via Firebase Console
- Downloaded programmatically via Firebase SDK
- Shared with students via signed URLs
- Integrated with REST API for automated workflows

## Support

For issues or questions:
1. Check pipeline logs in `runs/<run-id>/logs/pipeline.log`
2. Verify environment configuration in `.env`
3. Test standalone upload script first
4. Review Firebase Console for uploaded files
