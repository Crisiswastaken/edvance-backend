# Firebase Storage Integration - Bug Fixes

**Date:** December 3, 2025  
**Status:** ✅ All Issues Resolved

## Issues Reported

The user reported two critical bugs with the Firebase Cloud Storage integration:

1. **Mode-specific output files (MD/PDF/JSON) not uploading to Firebase**
2. **Local cleanup not executing after successful upload, even with `--delete-after-upload` flag**

## Root Cause Analysis

### Bug #1: Mode Output Files Not Uploading

**Root Cause:**  
The `upload_document_outputs()` method in `firebase_storage.py` was using `document_id` to construct local filenames when searching for mode output files. However, the actual files are named using `base_name` (derived from the original input filename).

**Example:**
- User provides: `--document-id test-upload` with input file `OS-Unit-1_notes.pdf`
- Files are named: `OS-Unit-1_notes-bnv1.md`, `OS-Unit-1_notes-bnv1.pdf`, etc.
- Upload script searched for: `test-upload-bnv1.md`, `test-upload-bnv1.pdf`, etc.
- **Result:** 0 files found → 0 files uploaded

**Evidence:**
```
Mode Outputs:
  BNV1: 0 files  ← Should have been 3 files
```

### Bug #2: Cleanup Not Working

**Root Cause:**  
The upload script creates a logger that writes to `run_dir/logs/pipeline.log`. On Windows, file handles remain open even after the last write, preventing directory deletion with `shutil.rmtree()`.

**Error:**
```
[WinError 32] The process cannot access the file because it is 
being used by another process: 'runs/test_cleanup_run\logs\pipeline.log'
```

The logger handlers must be explicitly closed before attempting to delete the directory.

## Solutions Implemented

### Fix #1: Add `base_name` Parameter for File Matching

**Changes Made:**

1. **`utils/firebase_storage.py`:**
   - Added `base_name` parameter to `upload_document_outputs()` method
   - Uses `base_name` for **local file matching**: `f"{base_name}-{mode}.md"`
   - Uses `document_id` for **cloud storage paths**: `f"{document_id}-{mode}.md"`
   - Falls back to `document_id` if `base_name` not provided (backward compatibility)

2. **`scripts/7_upload_to_cloud.py`:**
   - Added `--base-name` CLI argument
   - Passes `base_name` to `upload_document_outputs()` call

3. **`scripts/run_pipeline.py`:**
   - Passes `--base-name self.base_name` to upload script in `step_7_upload_to_cloud()`

**Result:** Files correctly discovered and uploaded to Firebase.

### Fix #2: Close Logger Handlers Before Cleanup

**Changes Made:**

**`scripts/7_upload_to_cloud.py`:**
- Added handler cleanup before `shutil.rmtree()`:
  ```python
  # Close all logger handlers to release file locks (critical for Windows)
  underlying_logger = logger.logger if hasattr(logger, 'logger') else logger
  for handler in underlying_logger.handlers[:]:
      handler.close()
      underlying_logger.removeHandler(handler)
  ```
- Changed to `print()` for success/error messages after cleanup (logger unavailable)

**Result:** Local directories successfully deleted after upload.

## Testing & Verification

### Test #1: Mode Output Upload

**Command:**
```bash
python scripts/7_upload_to_cloud.py \
  --run-dir runs/run_20251203_095602 \
  --course-id CS101-TEST \
  --exam-id ia1 \
  --document-id test-upload \
  --base-name OS-Unit-1_notes \
  --modes bnv1 \
  --verbose
```

**Result:**
```
Mode Outputs:
  BNV1: 3 files
    - md: 0.02 MB  ✅
    - pdf: 0.04 MB ✅
    - json: 0.03 MB ✅
```

All files successfully uploaded to:
- `courses/CS101-TEST/ia1/test-upload/bnv1/test-upload-bnv1.md`
- `courses/CS101-TEST/ia1/test-upload/bnv1/test-upload-bnv1.pdf`
- `courses/CS101-TEST/ia1/test-upload/bnv1/test-upload-bnv1.json`

### Test #2: Local Cleanup

**Command:**
```bash
python scripts/7_upload_to_cloud.py \
  --run-dir runs/test_cleanup_run3 \
  --course-id CS101-TEST \
  --exam-id ia1 \
  --document-id test-cleanup3 \
  --base-name OS-Unit-1_notes \
  --modes bnv1 \
  --delete-local
```

**Result:**
```
INFO - UPLOAD SUCCESSFUL
INFO - Deleting local run directory: runs/test_cleanup_run3
INFO - Local files deleted successfully
```

Verified: `runs/test_cleanup_run3` directory completely removed ✅

## Impact & Benefits

### Resolved Issues
1. ✅ Mode-specific outputs (MD/PDF/JSON) now correctly upload to Firebase
2. ✅ Local cleanup works properly with `--delete-after-upload` flag
3. ✅ Maintains separation between `document_id` (cloud path) and `base_name` (local files)
4. ✅ Cross-platform compatibility (Windows file locking handled correctly)

### User Experience Improvements
- Users can now specify custom `document_id` for Firebase paths while keeping original filenames
- Automatic disk space management with `--delete-after-upload`
- Complete file upload including all mode variants (BNV1, QSV1, SPQV1)

## Usage Examples

### Full Pipeline with Firebase Upload

```bash
python scripts/run_pipeline.py \
  --input "path/to/document.pdf" \
  --modes bnv1 qsv1 \
  --firebase-mode \
  --course-id "CS101" \
  --exam-id "ia1" \
  --document-id "custom-name" \
  --delete-after-upload \
  --output-dir ./runs
```

**What happens:**
1. Processes document through BNV1 and QSV1 pipelines
2. Generates files named: `document-bnv1.md`, `document-qsv1.md`, etc.
3. Uploads to Firebase at: `courses/CS101/ia1/custom-name/bnv1/`, `courses/CS101/ia1/custom-name/qsv1/`
4. Deletes local `runs/run_ID/` directory after successful upload

### Standalone Upload (Re-upload Existing Run)

```bash
python scripts/7_upload_to_cloud.py \
  --run-dir runs/run_20251203_095602 \
  --course-id "CS101" \
  --exam-id "ia1" \
  --document-id "OS-Unit-1" \
  --base-name "OS-Unit-1_notes" \
  --modes bnv1 qsv1 spqv1 \
  --delete-local \
  --verbose
```

## Files Modified

1. `utils/firebase_storage.py` (lines 233-340)
2. `scripts/7_upload_to_cloud.py` (lines 58-68, 147-155, 206-224)
3. `scripts/run_pipeline.py` (line 861)

## Backward Compatibility

All changes are **backward compatible**:
- `base_name` parameter is optional (defaults to `document_id`)
- Existing code without `--base-name` continues to work
- Logger closing is safe even if logger structure changes

## Testing Checklist

- [x] Standalone upload with `base_name` parameter
- [x] Mode outputs upload correctly (MD/PDF/JSON)
- [x] Local cleanup with `--delete-local` flag
- [x] Windows file locking handled correctly
- [x] Original files still upload correctly
- [x] Logs and metadata upload correctly
- [x] Multiple modes (bnv1, qsv1) support
- [x] SPQV1 QB variant file handling

## Next Steps

1. ✅ Update documentation to reflect fixed functionality
2. ✅ Test with full pipeline integration
3. Consider adding a `--dry-run` flag for testing uploads without actual file operations
4. Consider adding progress bars for large file uploads

## Conclusion

Both critical bugs have been resolved and thoroughly tested. The Firebase Cloud Storage integration is now fully functional with proper file upload and local cleanup capabilities.
