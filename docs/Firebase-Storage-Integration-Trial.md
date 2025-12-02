# 📘 Firebase-Based Remote Storage Integration Trial

**Purpose:** Validate remote storage-based pipeline execution using Firebase Storage before integrating into the main Summarizer pipeline. This mini-project replicates the production pipeline flow without AI calls or local disk storage, ensuring seamless future deployment to stateless EC2 environments.

---

## 🎯 Project Objectives

### Primary Goals
1. **Validate Remote Storage Operations**: Test Firebase Storage as the single source of truth for all file operations
2. **Simulate Production Pipeline Flow**: Mirror the exact directory structure and operational logic of the main pipeline
3. **Enable Stateless Execution**: Ensure pipeline can run without persistent local storage (EC2-ready)
4. **Test Idempotency**: Validate resumable operations and crash recovery
5. **Performance Benchmarking**: Measure Firebase read/write performance for chunk-based processing

### Secondary Goals
- Establish Firebase Storage client patterns for main pipeline integration
- Create reusable utilities for remote file operations
- Document edge cases and failure modes
- Build foundation for multi-mode orchestration in cloud environment

---

## 🚫 Explicit Non-Goals

- ❌ No Gemini API calls or AI processing (use mock text transformations)
- ❌ No semantic chunking (use fixed-size text chunking)
- ❌ No DOCX/PPTX conversion (use plain text or pre-converted PDF)
- ❌ No local filesystem writes (except ephemeral in-memory buffers)
- ❌ No complex PDF parsing (basic text extraction only)
- ❌ No authentication/authorization (focus on storage operations)

---

## 🏗️ Architecture Overview

### System Flow
```
┌─────────────────┐
│ User Input      │ → Local .txt or .pdf file
│ (Original File) │
└────────┬────────┘
         │
         ↓
┌─────────────────────────────────────────────────────────────┐
│ PHASE 1: PREPROCESSING (Shared - Runs Once)                 │
├─────────────────────────────────────────────────────────────┤
│ Step 1: Upload Original File                                │
│   → Firebase: courses/{cid}/{eid}/{did}/original/           │
│                                                              │
│ Step 2: In-Memory Chunking                                  │
│   → Download original → Split into text chunks → BytesIO    │
│                                                              │
│ Step 3: Upload Chunks                                       │
│   → Firebase: .../preprocessing/chunks/chunk_NNN.txt        │
│   → Update metadata.json: stage="chunks_uploaded"           │
└─────────────────────────────────────────────────────────────┘
         │
         ↓
┌─────────────────────────────────────────────────────────────┐
│ PHASE 2: MODE EXECUTION (Simulated - Sequential per Mode)  │
├─────────────────────────────────────────────────────────────┤
│ For Each Mode (mock_bnv1, mock_qsv1, mock_spqv1):          │
│                                                              │
│ Step 4: Download & Process Chunks                           │
│   → Download each chunk from Firebase                       │
│   → Apply mock transformation (e.g., uppercase, prefix)     │
│   → Upload to .../[mode]/responses/response_NNN.txt         │
│   → Update metadata: stage="[mode]_processed"               │
│                                                              │
│ Step 5: Compile Final Output                                │
│   → Download all processed chunks                           │
│   → Concatenate in order (in-memory)                        │
│   → Upload to .../[mode]/output/final-[mode].txt            │
│   → Update metadata: stage="[mode]_completed"               │
└─────────────────────────────────────────────────────────────┘
         │
         ↓
┌─────────────────────────────────────────────────────────────┐
│ PHASE 3: CLEANUP                                            │
├─────────────────────────────────────────────────────────────┤
│ Step 6: Delete Intermediate Files                           │
│   → Delete .../preprocessing/chunks/*                       │
│   → Delete .../[mode]/responses/* for all modes             │
│   → Preserve original/ and [mode]/output/ directories       │
│   → Update metadata: stage="cleaned"                        │
└─────────────────────────────────────────────────────────────┘
         │
         ↓
    ✅ SUCCESS
```

### Firebase Storage Path Structure

**IMPORTANT**: Must exactly match main pipeline's multi-mode directory structure (see `Scaling.md` Section 5):

```
courses/
└── {course-id}/              # Example: "test-course-001"
    └── {exam-id}/            # Example: "trial-run"
        └── {document-id}/    # Example: "sample-doc"
            ├── original/
            │   └── {filename}.{ext}       # Original uploaded file
            │
            ├── preprocessing/             # NEW: Shared preprocessing artifacts
            │   └── chunks/
            │       ├── chunk_001.txt      # Text chunks (not PDF for simplicity)
            │       ├── chunk_002.txt
            │       └── chunk_manifest.json
            │
            ├── mock_bnv1/                 # Simulated BNV1 mode
            │   ├── responses/
            │   │   ├── response_001.txt
            │   │   └── response_002.txt
            │   └── output/
            │       └── final-mock_bnv1.txt
            │
            ├── mock_qsv1/                 # Simulated QSV1 mode
            │   ├── responses/
            │   └── output/
            │       └── final-mock_qsv1.txt
            │
            ├── mock_spqv1/                # Simulated SPQV1 mode
            │   ├── responses/
            │   └── output/
            │       └── final-mock_spqv1.txt
            │
            └── metadata.json              # Pipeline state tracking
```

**Key Design Notes:**
- `preprocessing/chunks/` is shared across all modes (mirrors main pipeline optimization)
- Each mode has isolated `responses/` and `output/` directories
- All paths use forward slashes for Firebase compatibility
- No local directories created (100% remote storage)

---

## 📋 Functional Requirements

### 6.1 Upload Original File

**Input:**
- Local file path (`.txt` or `.pdf`)
- `course_id` (string)
- `exam_id` (string)
- `document_id` (string, auto-generated UUID if not provided)

**Process:**
```python
# Pseudocode
with open(local_path, 'rb') as f:
    file_bytes = f.read()
    
firebase_path = f"courses/{cid}/{eid}/{did}/original/{filename}"
firebase_client.upload_from_bytes(firebase_path, file_bytes)
```

**Output:**
- File stored at: `original/{filename}.{ext}`
- `metadata.json` created with:
  ```json
  {
    "document_id": "sample-doc",
    "course_id": "test-course-001",
    "exam_id": "trial-run",
    "original_filename": "sample.txt",
    "file_size_bytes": 12345,
    "upload_timestamp": "2025-11-30T10:00:00Z",
    "stage": "uploaded",
    "modes_requested": ["mock_bnv1", "mock_qsv1", "mock_spqv1"]
  }
  ```

**Idempotency:** If file already exists at `original/{filename}`, skip upload and log warning.

---

### 6.2 In-Memory Chunking

**Input:**
- Original file bytes from Firebase (downloaded to memory)
- `chunk_size_chars` (int, default: 1000 characters for text files)

**Process:**
```python
# Download original file
original_bytes = firebase_client.download_to_bytes(original_path)
original_text = original_bytes.decode('utf-8')

# Split into chunks (simple text chunking)
chunks = []
for i in range(0, len(original_text), chunk_size_chars):
    chunk_text = original_text[i:i + chunk_size_chars]
    chunks.append({
        'chunk_index': len(chunks) + 1,
        'content': chunk_text,
        'start_char': i,
        'end_char': i + len(chunk_text)
    })

# Create manifest
manifest = {
    'total_chunks': len(chunks),
    'chunk_size_chars': chunk_size_chars,
    'chunks': [{'chunk_index': c['chunk_index'], 
                'start_char': c['start_char'], 
                'end_char': c['end_char']} 
               for c in chunks]
}
```

**Output:**
- In-memory list of chunk dictionaries
- Manifest dictionary for upload

**No Local Storage:** All operations in-memory using Python `BytesIO` or string buffers.

---

### 6.3 Upload Chunks to Firebase

**Input:**
- List of chunk dictionaries (from Step 6.2)
- Chunk manifest

**Process:**
```python
# Upload chunks
for chunk in chunks:
    chunk_filename = f"chunk_{chunk['chunk_index']:03d}.txt"
    chunk_path = f"courses/{cid}/{eid}/{did}/preprocessing/chunks/{chunk_filename}"
    
    chunk_bytes = chunk['content'].encode('utf-8')
    firebase_client.upload_from_bytes(chunk_path, chunk_bytes)

# Upload manifest
manifest_path = f"courses/{cid}/{eid}/{did}/preprocessing/chunks/chunk_manifest.json"
firebase_client.upload_json(manifest_path, manifest)
```

**Output:**
- Files stored at: `preprocessing/chunks/chunk_NNN.txt` (N = 001, 002, ...)
- Manifest at: `preprocessing/chunks/chunk_manifest.json`
- `metadata.json` updated:
  ```json
  {
    "stage": "chunks_uploaded",
    "preprocessing": {
      "total_chunks": 5,
      "chunk_method": "fixed_text",
      "chunks_uploaded_at": "2025-11-30T10:01:00Z"
    }
  }
  ```

**Idempotency:** Check if `chunk_manifest.json` exists before re-chunking. Skip if already present.

---

### 6.4 Download Chunks & Apply Mock Processing

**Input:**
- Chunk manifest from Firebase
- Target mode (e.g., `"mock_bnv1"`)

**Process:**
```python
# Download manifest
manifest = firebase_client.download_json(manifest_path)

for chunk_info in manifest['chunks']:
    chunk_idx = chunk_info['chunk_index']
    chunk_path = f".../preprocessing/chunks/chunk_{chunk_idx:03d}.txt"
    
    # Download chunk
    chunk_bytes = firebase_client.download_to_bytes(chunk_path)
    chunk_text = chunk_bytes.decode('utf-8')
    
    # Apply mock transformation (mode-specific)
    if mode == 'mock_bnv1':
        processed_text = f"[BNV1 PROCESSED]\n{chunk_text.upper()}\n[END BNV1]"
    elif mode == 'mock_qsv1':
        processed_text = f"[QSV1 KEYWORDS]\n{extract_keywords(chunk_text)}\n[END QSV1]"
    elif mode == 'mock_spqv1':
        processed_text = f"[SPQV1 QUESTIONS]\nQ: Mock question from chunk {chunk_idx}?\n[END SPQV1]"
    
    # Upload processed chunk
    response_filename = f"response_{chunk_idx:03d}.txt"
    response_path = f".../{{mode}}/responses/{response_filename}"
    firebase_client.upload_from_string(response_path, processed_text)
```

**Mock Transformations:**
- **mock_bnv1**: Convert text to uppercase, add wrapper headers
- **mock_qsv1**: Extract first word of each sentence (keyword simulation)
- **mock_spqv1**: Generate template question from chunk index

**Output:**
- Files stored at: `{mode}/responses/response_NNN.txt`
- `metadata.json` updated:
  ```json
  {
    "modes": {
      "mock_bnv1": {
        "status": "processed",
        "chunks_processed": 5,
        "processed_at": "2025-11-30T10:02:00Z"
      }
    }
  }
  ```

**Idempotency:** Skip chunks where `response_NNN.txt` already exists.

---

### 6.5 Compile Final Output

**Input:**
- Mode name (e.g., `"mock_bnv1"`)
- Chunk manifest

**Process:**
```python
# Download all processed chunks
responses = []
for chunk_info in manifest['chunks']:
    chunk_idx = chunk_info['chunk_index']
    response_path = f".../{{mode}}/responses/response_{chunk_idx:03d}.txt"
    
    response_bytes = firebase_client.download_to_bytes(response_path)
    responses.append(response_bytes.decode('utf-8'))

# Compile in-memory
final_text = "\n\n---\n\n".join(responses)
final_text = f"# FINAL OUTPUT - {mode.upper()}\n\n{final_text}"

# Upload final output
output_filename = f"final-{mode}.txt"
output_path = f".../{{mode}}/output/{output_filename}"
firebase_client.upload_from_string(output_path, final_text)
```

**Output:**
- File stored at: `{mode}/output/final-{mode}.txt`
- `metadata.json` updated:
  ```json
  {
    "modes": {
      "mock_bnv1": {
        "status": "completed",
        "output_file": "final-mock_bnv1.txt",
        "output_size_bytes": 54321,
        "completed_at": "2025-11-30T10:03:00Z"
      }
    }
  }
  ```

**Idempotency:** Skip if `final-{mode}.txt` already exists.

---

### 6.6 Cleanup Intermediate Files

**Input:**
- Document path in Firebase
- List of completed modes

**Process:**
```python
# Delete preprocessing chunks
chunks_to_delete = firebase_client.list_blobs(f".../preprocessing/chunks/chunk_*.txt")
for blob in chunks_to_delete:
    firebase_client.delete_blob(blob)

# Delete mode-specific responses
for mode in completed_modes:
    responses_to_delete = firebase_client.list_blobs(f".../{{mode}}/responses/response_*.txt")
    for blob in responses_to_delete:
        firebase_client.delete_blob(blob)

# Preserve original/ and {mode}/output/ directories
```

**Output:**
- Deleted directories: `preprocessing/chunks/*`, `{mode}/responses/*`
- Preserved: `original/*`, `{mode}/output/*`, `metadata.json`
- `metadata.json` updated:
  ```json
  {
    "stage": "cleaned",
    "cleanup_completed_at": "2025-11-30T10:04:00Z"
  }
  ```

---

## 🗂️ Project Structure

```
firebase_storage_trial/          # New mini-project directory
├── README.md                    # Setup instructions and usage guide
├── requirements.txt             # Python dependencies
├── .env.example                 # Environment variable template
├── config.json                  # Configuration (chunk size, mode list, etc.)
│
├── firebase/                    # Firebase Storage client utilities
│   ├── __init__.py
│   ├── storage_client.py        # FirebaseStorageClient class
│   └── path_builder.py          # Path construction helpers
│
├── utils/                       # Shared utilities (adapted from main pipeline)
│   ├── __init__.py
│   ├── logging.py               # Logging setup (reuse from main)
│   ├── json_utils.py            # JSON read/write for metadata
│   └── text_chunking.py         # Simple fixed-size text chunking
│
├── pipeline/                    # Pipeline step scripts
│   ├── __init__.py
│   ├── step1_upload_original.py
│   ├── step2_chunk_and_upload.py
│   ├── step3_process_chunks.py  # Per-mode processing
│   ├── step4_compile_output.py  # Per-mode compilation
│   └── step5_cleanup.py
│
├── orchestrator.py              # Main pipeline orchestrator (like run_pipeline.py)
└── test_data/                   # Sample input files
    ├── sample.txt               # Small text file for testing
    └── sample_large.txt         # Larger file (10KB+) for performance testing
```

### Key Files Explained

#### `firebase/storage_client.py`
```python
class FirebaseStorageClient:
    """
    Wrapper for Firebase Storage operations.
    
    Methods:
    - upload_from_bytes(path, bytes) → None
    - upload_from_string(path, text) → None
    - upload_json(path, data) → None
    - download_to_bytes(path) → bytes
    - download_to_string(path) → str
    - download_json(path) → dict
    - list_blobs(prefix) → list[str]
    - delete_blob(path) → None
    - blob_exists(path) → bool
    """
```

**Implementation Notes:**
- Use `firebase_admin.storage.bucket()` for bucket access
- All operations should use `BytesIO` or `StringIO` for in-memory handling
- Include retry logic for transient failures (3 retries with exponential backoff)
- Log all upload/download operations with file sizes

#### `firebase/path_builder.py`
```python
class FirebasePathBuilder:
    """
    Construct Firebase Storage paths following production structure.
    
    Example:
        builder = FirebasePathBuilder("test-course", "trial", "doc-001")
        
        builder.original_file("sample.txt")
        # → "courses/test-course/trial/doc-001/original/sample.txt"
        
        builder.chunk_file(3)
        # → "courses/test-course/trial/doc-001/preprocessing/chunks/chunk_003.txt"
        
        builder.response_file("mock_bnv1", 3)
        # → "courses/test-course/trial/doc-001/mock_bnv1/responses/response_003.txt"
    """
```

#### `orchestrator.py`
Main pipeline coordinator, structured like `scripts/run_pipeline.py`:

```python
class TrialPipeline:
    def __init__(self, course_id, exam_id, document_id, modes):
        self.course_id = course_id
        self.exam_id = exam_id
        self.document_id = document_id
        self.modes = modes  # ['mock_bnv1', 'mock_qsv1', 'mock_spqv1']
        
        self.firebase_client = FirebaseStorageClient()
        self.path_builder = FirebasePathBuilder(course_id, exam_id, document_id)
        self.metadata = {}
    
    def run(self, input_file_path):
        # Phase 1: Preprocessing
        self.step_1_upload_original(input_file_path)
        self.step_2_chunk_and_upload()
        
        # Phase 2: Mode execution (sequential)
        for mode in self.modes:
            self.step_3_process_chunks(mode)
            self.step_4_compile_output(mode)
        
        # Phase 3: Cleanup
        self.step_5_cleanup()
        
        return self.metadata
```

---

## 🔧 Configuration File (`config.json`)

```json
{
  "chunk_size_chars": 1000,
  "modes": ["mock_bnv1", "mock_qsv1", "mock_spqv1"],
  "firebase": {
    "bucket_name": "edvance-18f1d.firebasestorage.app",
    "credentials_path": "../edvance-18f1d-firebase-adminsdk-fbsvc-1f1d1f0dba.json"
  },
  "test_data": {
    "course_id": "trial-course-001",
    "exam_id": "trial-run-20251130",
    "document_id": "sample-doc-001"
  },
  "performance": {
    "retry_attempts": 3,
    "retry_base_delay_seconds": 1.0,
    "chunk_processing_delay_seconds": 0.5
  },
  "cleanup": {
    "delete_intermediate_on_success": true,
    "preserve_original": true,
    "preserve_final_outputs": true
  }
}
```

---

## 📦 Dependencies (`requirements.txt`)

```python
# Core dependencies (reuse from main pipeline)
python-dotenv>=1.0.0

# Firebase Admin SDK for Cloud Storage
firebase-admin>=6.4.0

# Optional: for better console output
tqdm>=4.66.0
rich>=13.7.0
```

**No Additional Dependencies Required:**
- No PDF processing (using plain text)
- No Gemini API (mock processing only)
- No Markdown conversion (text output only)

---

## 🧪 Testing & Validation

### Test Cases

#### Test 1: Single Mode Execution
```bash
python orchestrator.py \
  --input test_data/sample.txt \
  --course-id trial-course-001 \
  --exam-id trial-run \
  --document-id test-single-mode \
  --modes mock_bnv1
```

**Expected Result:**
- ✅ Original file uploaded to Firebase
- ✅ 5-10 chunks created and uploaded
- ✅ 5-10 processed responses uploaded
- ✅ 1 final output file created
- ✅ Intermediate chunks deleted
- ✅ `metadata.json` shows `stage: "cleaned"`

#### Test 2: Multi-Mode Execution
```bash
python orchestrator.py \
  --input test_data/sample.txt \
  --course-id trial-course-001 \
  --exam-id trial-run \
  --document-id test-multi-mode \
  --modes mock_bnv1 mock_qsv1 mock_spqv1
```

**Expected Result:**
- ✅ Preprocessing runs once (shared chunks)
- ✅ Each mode produces separate `responses/` and `output/` directories
- ✅ 3 final output files (one per mode)
- ✅ Cleanup preserves all final outputs

#### Test 3: Resume Capability (Simulated Crash)
```bash
# First run (manually interrupt after chunking)
python orchestrator.py --input test_data/sample.txt ... &
sleep 5
kill $!  # Simulate crash

# Resume run
python orchestrator.py --input test_data/sample.txt ... --resume
```

**Expected Result:**
- ✅ Detects existing chunks, skips re-chunking
- ✅ Continues from interrupted step
- ✅ No duplicate uploads

#### Test 4: Performance Benchmarking
```bash
python orchestrator.py \
  --input test_data/sample_large.txt \
  --modes mock_bnv1 \
  --benchmark
```

**Metrics to Collect:**
- Total execution time
- Time per chunk upload
- Time per chunk download
- Memory peak usage (should be < 200MB)
- Number of Firebase API calls

---

## ✅ Success Criteria

### Functional Requirements Met
- ✅ All files stored in Firebase Storage (no local persistence)
- ✅ Pipeline executes without local disk writes (except logs)
- ✅ Multi-mode execution shares preprocessing artifacts
- ✅ Idempotency: Pipeline can be safely re-run without side effects
- ✅ Cleanup deletes intermediate files, preserves final outputs

### Performance Requirements Met
- ✅ Memory usage stays below 200MB during execution
- ✅ Pipeline completes in reasonable time (< 2 minutes for 10KB file)
- ✅ Firebase operations handle transient failures gracefully (retries)

### Integration Readiness
- ✅ Directory structure matches main pipeline's multi-mode design
- ✅ Metadata schema compatible with production `pipeline_state.json`
- ✅ Firebase client utilities ready for main pipeline integration
- ✅ Logging follows main pipeline conventions

---

## 🔄 Integration Path to Main Pipeline

### Phase 1: Standalone Trial (This Project)
- ✅ Build and test Firebase Storage client
- ✅ Validate remote-only pipeline execution
- ✅ Benchmark performance and identify bottlenecks

### Phase 2: Main Pipeline Adapter Layer (Week 1-2)
**File:** `utils/firebase_storage.py` (in main pipeline)

```python
class FirebaseStorageAdapter:
    """
    Adapter to use Firebase Storage in place of local file_utils.
    
    Drop-in replacement for:
    - atomic_write() → upload_from_bytes()
    - safe_copy() → download + upload
    - load_json() → download_json()
    - save_json() → upload_json()
    """
```

**Changes Required:**
1. Add `--use-firebase` flag to `run_pipeline.py`
2. Replace `file_utils` calls with `FirebaseStorageAdapter` when flag is set
3. Update `2_chunk_pdf.py` to upload chunks directly to Firebase
4. Update `3_summarize_chunk.py` to download chunks from Firebase before API calls
5. Update `4_combine_md.py` to download responses from Firebase

### Phase 3: Full Cloud Deployment (Week 3-4)
- Deploy main pipeline to EC2 with Firebase-only mode
- Remove local storage dependencies entirely
- Add API endpoints (FastAPI) for pipeline triggering
- Integrate with authentication and quota management

---

## 📖 Implementation Checklist

### Week 1: Core Infrastructure
- [ ] Set up `firebase_storage_trial/` project directory
- [ ] Implement `FirebaseStorageClient` with all methods
- [ ] Implement `FirebasePathBuilder` for path construction
- [ ] Create sample test data files
- [ ] Write unit tests for Firebase client

### Week 2: Pipeline Steps
- [ ] Implement `step1_upload_original.py`
- [ ] Implement `step2_chunk_and_upload.py` (in-memory chunking)
- [ ] Implement `step3_process_chunks.py` (mock transformations)
- [ ] Implement `step4_compile_output.py` (in-memory compilation)
- [ ] Implement `step5_cleanup.py` (remote deletion)

### Week 3: Orchestration & Testing
- [ ] Build `orchestrator.py` with multi-mode support
- [ ] Add resume capability and state tracking
- [ ] Run Test Cases 1-4 (see Testing section)
- [ ] Performance benchmarking and optimization
- [ ] Document findings and edge cases

### Week 4: Integration Preparation
- [ ] Create `FirebaseStorageAdapter` for main pipeline
- [ ] Update main pipeline documentation with Firebase integration steps
- [ ] Code review and finalization
- [ ] Merge trial learnings into main pipeline roadmap

---

## 🎓 Key Learnings Expected

1. **Performance Insights:**
   - How does Firebase Storage latency compare to local file I/O?
   - Optimal chunk size for remote operations
   - Memory management patterns for in-memory processing

2. **Error Handling:**
   - Common Firebase API failure modes
   - Retry strategies for network issues
   - Idempotency patterns for crash recovery

3. **Architecture Validation:**
   - Confirm multi-mode shared preprocessing design
   - Validate path structure and naming conventions
   - Identify any main pipeline refactoring needs

4. **Deployment Readiness:**
   - EC2 t2.micro suitability for stateless execution
   - Required environment variables and credentials management
   - Monitoring and logging requirements for production

---

## 📚 References

- **Main Pipeline Documentation:** `docs/DEV_REFERENCE.md`, `.github/copilot-instructions.md`
- **Scaling Plan:** `docs/Scaling.md` (Section 5: Cloud Storage Integration)
- **Firebase Admin SDK:** [firebase.google.com/docs/admin/setup](https://firebase.google.com/docs/admin/setup)
- **Google Cloud Storage Python Client:** [googleapis.dev/python/storage/latest](https://googleapis.dev/python/storage/latest/index.html)

---

## ❓ FAQ

**Q: Why use text files instead of PDFs for chunking?**  
A: Simplifies implementation and removes dependency on `pypdf`. Text chunking is sufficient to validate Firebase operations.

**Q: Can this run on my local machine?**  
A: Yes! The trial is designed to run locally first, but with zero local disk persistence (only logs).

**Q: How do I get Firebase credentials?**  
A: Use the existing `edvance-18f1d-firebase-adminsdk-fbsvc-1f1d1f0dba.json` file in the main project root.

**Q: What if Firebase rate limits are hit?**  
A: Implement exponential backoff with retries (similar to Gemini API client). See `utils/gemini_client.py` for reference.

**Q: Will this replace local storage entirely?**  
A: Not immediately. The trial validates the approach; main pipeline will support both local and Firebase modes via `--use-firebase` flag.

---

**Status:** 🚧 Ready for Implementation  
**Last Updated:** November 30, 2025  
**Next Action:** Begin Week 1 tasks (Core Infrastructure)
