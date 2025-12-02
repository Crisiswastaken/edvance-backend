# Firebase Storage Migration Guide

**Document Version:** 1.0  
**Date:** November 30, 2025  
**Status:** Implementation Complete - Core Infrastructure Ready

---

## 🎯 Overview

This guide documents the complete Firebase Storage integration for the AI Study Note Summarizer pipeline. The integration allows the pipeline to store all files (intermediate and final) in Firebase Storage buckets instead of local disk, enabling deployment on cloud servers like EC2.

---

## ✅ Completed Infrastructure

### 1. Firebase Core Utilities (`utils/`)

**Files Created:**
- ✅ `firebase_storage_client.py` - Complete Firebase Storage client with retry logic
- ✅ `firebase_path_builder.py` - Path construction following production structure
- ✅ `firebase_adapter.py` - Adapter layer matching existing file_utils API
- ✅ `storage_handler.py` - Unified storage handler for transparent Firebase/local switching

**Key Features:**
- Exponential backoff retry (3 attempts: 1s, 4s, 10s)
- In-memory file operations
- Upload/download for files, bytes, strings, JSON
- Batch delete operations
- Blob existence checking and metadata retrieval

### 2. Configuration System

**Files Updated:**
- ✅ `.env.example` - Added Firebase configuration variables
- ✅ `utils/cli_args.py` - Added `--use-firebase` and related flags
- ✅ `requirements.txt` - Added firebase-admin>=6.4.0, google-cloud-storage>=2.14.0

**Configuration Variables:**
```bash
USE_FIREBASE_STORAGE=false  # Set to 'true' to enable
FIREBASE_CREDENTIALS_PATH=./firebase-credentials.json
FIREBASE_BUCKET_NAME=your-bucket.firebasestorage.app
FIREBASE_COURSE_ID=default-course
FIREBASE_EXAM_ID=default-exam
FIREBASE_DOCUMENT_ID=default-document
```

**CLI Flags:**
```bash
--use-firebase                      # Enable Firebase mode
--firebase-course-id <id>           # Override FIREBASE_COURSE_ID
--firebase-exam-id <id>             # Override FIREBASE_EXAM_ID
--firebase-document-id <id>         # Override FIREBASE_DOCUMENT_ID
```

### 3. Main Orchestrator Integration

**File Updated:**
- ✅ `scripts/run_pipeline.py`

**Changes:**
- Imports `PipelineStorageHandler` and `create_storage_handler_from_args`
- Initializes storage handler in `__init__`
- Logs Firebase mode status when enabled
- Passes Firebase flags to all subprocess script calls via `_run_script()`

---

## 📦 Firebase Storage Structure

```
courses/{course_id}/{exam_id}/{document_id}/
├── original/                          # Original uploaded files
│   └── {filename}.{ext}
├── input/                             # Converted PDFs
│   └── {base_name}.pdf
├── preprocessing/                     # Shared preprocessing artifacts
│   ├── chunk-plan.json               # Semantic chunk boundaries
│   └── chunks/                        # PDF chunks (shared across modes)
│       ├── {base}-c1.pdf
│       ├── {base}-c2.pdf
│       └── {base}-manifest.json
├── bnv1/                             # BNV1 mode outputs
│   ├── responses/                     # Chunk responses
│   │   ├── {base}-r1.md
│   │   └── {base}-r2.md
│   └── output/                        # Final outputs
│       ├── {base}-bnv1.md
│       ├── {base}-bnv1.pdf
│       └── {base}-bnv1.json
├── qsv1/                             # QSV1 mode outputs
│   ├── responses/
│   └── output/
├── spqv1/                            # SPQV1 mode outputs
│   ├── responses/                     # JSON AUX responses
│   ├── intermediate/                  # Combined/filtered AUX
│   └── output/
├── logs/                             # Pipeline logs
│   └── pipeline-{run_id}.log
└── metadata.json                     # Document-level metadata
```

---

## 🔧 Script Integration Pattern

Each pipeline script needs to follow this pattern for Firebase integration:

### Standard Integration Template

```python
#!/usr/bin/env python3
"""Script description."""

import sys
import os
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.storage_handler import create_storage_handler_from_args
from utils.cli_args import parse_XXX_args  # Appropriate parser

def main():
    args = parse_XXX_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder()
    
    try:
        # STEP 1: Get input file for processing
        if storage.use_firebase:
            # Download from Firebase
            remote_path = path_builder.XXX_path(...)
            local_path = storage.get_file_for_processing(
                remote_path, 
                args.input,  # Local temp path
                file_type="description"
            )
        else:
            local_path = args.input
        
        # STEP 2: Process locally (existing logic unchanged)
        result = process_file(local_path)
        
        # STEP 3: Save output
        if storage.use_firebase:
            remote_output = path_builder.XXX_output_path(...)
            storage.save_processed_file(
                local_path=args.output,
                remote_path=remote_output,
                file_type="description",
                cleanup_local=True
            )
        # else: File already at correct local path
        
        # STEP 4: Cleanup temp files
        if storage.use_firebase and local_path != args.input:
            os.remove(local_path)
        
        return 0
        
    except Exception as e:
        logging.error(f"Failed: {e}")
        return 1

if __name__ == '__main__':
    sys.exit(main())
```

### CLI Args Update Pattern

Each script's arg parser needs Firebase flags. Add to existing parsers:

```python
def parse_XXX_args():
    parser = argparse.ArgumentParser(...)
    
    # ... existing arguments ...
    
    # Firebase flags (add to all parsers)
    parser.add_argument('--use-firebase', action='store_true')
    parser.add_argument('--firebase-course-id', type=str)
    parser.add_argument('--firebase-exam-id', type=str)
    parser.add_argument('--firebase-document-id', type=str)
    
    return parser.parse_args()
```

---

## 📝 Script-by-Script Implementation Guide

### Step 1: Convert to PDF (`1_convert_to_pdf.py`)

**Firebase Operations:**
1. Upload original file to `original/{filename}`
2. Convert locally (DOCX/PPTX → PDF)
3. Upload converted PDF to `input/{base_name}.pdf`
4. Create/update `metadata.json`

**Remote Paths:**
```python
path_builder.original_file(filename)
path_builder.converted_pdf(f"{base_name}.pdf")
path_builder.metadata_file()
```

**Implementation Status:** ⏳ Pending

---

### Step 1.5: Plan Chunks (`1.5_plan_chunks.py`)

**Firebase Operations:**
1. Download PDF from `input/{base_name}.pdf` to temp
2. Generate chunk plan locally
3. Upload plan to `preprocessing/chunk-plan.json`

**Remote Paths:**
```python
path_builder.converted_pdf(f"{base_name}.pdf")
path_builder.chunk_plan_file()
```

**Implementation Status:** ⏳ Pending

---

### Step 2: Chunk PDF (`2_chunk_pdf.py`)

**Firebase Operations:**
1. Download PDF from Firebase to temp
2. Download chunk plan from Firebase
3. Create chunks locally
4. Upload each chunk to `preprocessing/chunks/chunk_XXX.pdf`
5. Upload manifest to `preprocessing/chunks/manifest.json`

**Remote Paths:**
```python
path_builder.converted_pdf(filename)
path_builder.chunk_plan_file()
path_builder.chunk_file(index, extension="pdf")
path_builder.chunk_manifest()
```

**Implementation Status:** ⏳ Pending

---

### Step 3: Summarize Chunk (`3_summarize_chunk.py`)

**Firebase Operations:**
1. Download chunk from `preprocessing/chunks/chunk_XXX.pdf`
2. Process with Gemini locally
3. Upload response to `{mode}/responses/response_XXX.md`

**Remote Paths:**
```python
path_builder.chunk_file(index)
path_builder.response_file(mode, index, extension="md")
```

**Implementation Status:** ⏳ Pending

---

### Step 3 (SPQV1): Generate AUX (`3_generate_spqv1_aux.py`)

**Firebase Operations:**
1. Download chunk from Firebase
2. Extract AUX with Gemini
3. Upload JSON response to `spqv1/responses/aux_XXX.json`

**Remote Paths:**
```python
path_builder.chunk_file(index)
path_builder.aux_response_file(index)
```

**Implementation Status:** ⏳ Pending

---

### Step 4: Combine Markdown (`4_combine_md.py`)

**Firebase Operations:**
1. List/download all response files for mode
2. Combine locally
3. Upload combined markdown to `{mode}/output/{base}-{mode}.md`

**Remote Paths:**
```python
path_builder.responses_prefix(mode)  # List
path_builder.response_file(mode, index)  # Download each
path_builder.output_file(mode, f"{base}-{mode}.md")  # Upload
```

**Implementation Status:** ⏳ Pending

---

### Step 4 (SPQV1): Generate Questions (`4_generate_spqv1_questions.py`)

**Firebase Operations:**
1. Download all AUX JSON files
2. Combine and filter
3. Generate questions
4. Upload to `spqv1/output/` and `spqv1/intermediate/`

**Remote Paths:**
```python
path_builder.responses_prefix("spqv1")
path_builder.intermediate_file("spqv1", filename)
path_builder.output_file("spqv1", filename)
```

**Implementation Status:** ⏳ Pending

---

### Step 4.5 (SPQV1): Generate QB (`4.5_generate_spqv1_qb.py`)

**Firebase Operations:**
1. Download questions JSON
2. Generate question bank variants
3. Upload to `spqv1/output/`

**Remote Paths:**
```python
path_builder.output_file("spqv1", f"{base}-spqv1.json")
path_builder.output_file("spqv1", f"{base}-spqv1-qb.md")
```

**Implementation Status:** ⏳ Pending

---

### Step 5: Export JSON (`5.5_export_json.py`)

**Firebase Operations:**
1. Download markdown from Firebase
2. Parse and generate JSON structure
3. Upload JSON to `{mode}/output/{base}-{mode}.json`

**Remote Paths:**
```python
path_builder.output_file(mode, f"{base}-{mode}.md")
path_builder.output_file(mode, f"{base}-{mode}.json")
```

**Implementation Status:** ⏳ Pending

---

### Step 5.5: Convert to PDF (`5_md_to_pdf.py`)

**Firebase Operations:**
1. Download markdown from Firebase
2. Convert to PDF locally (Pandoc/weasyprint)
3. Upload PDF to `{mode}/output/{base}-{mode}.pdf`

**Remote Paths:**
```python
path_builder.output_file(mode, f"{base}-{mode}.md")
path_builder.output_file(mode, f"{base}-{mode}.pdf")
```

**Implementation Status:** ⏳ Pending

---

### Step 6: Cleanup (`6_cleanup.py`)

**Firebase Operations:**
1. Delete `preprocessing/chunks/*` (all chunks)
2. Delete `{mode}/responses/*` for all modes
3. Preserve `original/`, `input/`, `{mode}/output/`, `logs/`
4. Update metadata with cleanup status

**Remote Paths:**
```python
path_builder.chunks_prefix()  # Delete all
path_builder.responses_prefix(mode)  # Delete per mode
path_builder.metadata_file()  # Update
```

**Implementation Status:** ⏳ Pending

---

## 🚀 Usage Examples

### Local Storage (Default)
```bash
python scripts/run_pipeline.py --input document.pdf --modes all
```

### Firebase Storage
```bash
# Using environment variables
export USE_FIREBASE_STORAGE=true
export FIREBASE_COURSE_ID=CS101
export FIREBASE_EXAM_ID=midterm
export FIREBASE_DOCUMENT_ID=chapter3-notes

python scripts/run_pipeline.py --input document.pdf --modes all

# Using CLI flags
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --use-firebase \
  --firebase-course-id CS101 \
  --firebase-exam-id midterm \
  --firebase-document-id chapter3-notes
```

---

## 🔍 Testing Checklist

### Pre-Testing Setup
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Set up Firebase credentials JSON file
- [ ] Configure `.env` with Firebase settings
- [ ] Verify Firebase Storage bucket is accessible

### Local Mode Testing (Regression)
- [ ] Test BNV1 generation
- [ ] Test QSV1 generation
- [ ] Test SPQV1 generation
- [ ] Test multi-mode execution
- [ ] Test resume capability
- [ ] Verify cleanup works

### Firebase Mode Testing
- [ ] Test Step 1: File upload and conversion
- [ ] Test Step 1.5: Chunk planning
- [ ] Test Step 2: Chunking and upload
- [ ] Test Step 3: BNV1/QSV1 generation
- [ ] Test Step 3: SPQV1 AUX extraction
- [ ] Test Step 4: Output combination
- [ ] Test Step 5: JSON export
- [ ] Test Step 5.5: PDF conversion
- [ ] Test Step 6: Cleanup
- [ ] Verify Firebase Storage structure
- [ ] Test resume capability with Firebase

### Integration Testing
- [ ] End-to-end pipeline with small PDF
- [ ] End-to-end with large PDF (100+ pages)
- [ ] Test with DOCX input
- [ ] Test with PowerPoint input
- [ ] Test mode-specific outputs
- [ ] Test error recovery and cleanup

---

## 🛠️ Troubleshooting

### Firebase Authentication Errors
```
Error: Failed to initialize Firebase
Solution: Check FIREBASE_CREDENTIALS_PATH points to valid JSON
```

### Bucket Not Found
```
Error: Bucket 'xyz' not found
Solution: Verify FIREBASE_BUCKET_NAME matches your Firebase project
```

### Permission Denied
```
Error: Permission denied when uploading
Solution: Ensure service account has Storage Object Admin role
```

### Rate Limiting
```
Error: 429 Too Many Requests
Solution: Automatic retry handles this. Increase delay_between_chunks if persistent.
```

---

## 📊 Performance Considerations

### Firebase vs Local Storage

**Local Storage:**
- ✅ Faster I/O (no network latency)
- ✅ No API rate limits
- ❌ Not scalable for cloud deployment
- ❌ Limited to single machine

**Firebase Storage:**
- ✅ Scalable across multiple servers
- ✅ Persistent storage (survives EC2 termination)
- ✅ Accessible from anywhere
- ❌ Network latency (~100-500ms per operation)
- ❌ API rate limits (handled by retry logic)

**Recommended:**
- Development: Local storage
- Production: Firebase storage

---

## 🔐 Security Best Practices

1. **Never commit credentials** - Add `firebase-credentials.json` to `.gitignore`
2. **Use environment variables** - Store sensitive config in `.env`
3. **Limit service account permissions** - Only grant necessary Firebase roles
4. **Rotate credentials periodically** - Update service account keys quarterly
5. **Enable Firebase security rules** - Restrict access to authenticated requests only

---

## 📚 Reference Documentation

- Firebase Admin SDK: https://firebase.google.com/docs/admin/setup
- Cloud Storage: https://firebase.google.com/docs/storage
- Python SDK: https://firebase.google.com/docs/reference/admin/python
- Pricing: https://firebase.google.com/pricing

---

## 🎓 Next Steps

### For Development

1. Complete script implementations following the patterns above
2. Add comprehensive error handling for network failures
3. Implement progress tracking for Firebase operations
4. Add unit tests for storage_handler module

### For Production

1. Set up Firebase project and enable Storage
2. Create service account with appropriate permissions
3. Configure CI/CD to deploy with Firebase credentials
4. Set up monitoring for Firebase API usage
5. Implement cost tracking and alerts

---

**Last Updated:** November 30, 2025  
**Version:** 1.0  
**Status:** Core infrastructure complete, script integration in progress
