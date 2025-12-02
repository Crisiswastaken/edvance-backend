# Firebase Script Integration - Quick Reference

**For:** Developers implementing Firebase Storage in individual pipeline scripts  
**Date:** November 30, 2025

---

## 🎯 5-Minute Integration Guide

### Step 1: Add Imports (2 lines)
```python
from utils.storage_handler import create_storage_handler_from_args
# Keep existing imports
```

### Step 2: Update Argument Parser (4 lines)
```python
def parse_XXX_args():
    parser = argparse.ArgumentParser(...)
    # ... existing args ...
    
    # ADD THESE:
    parser.add_argument('--use-firebase', action='store_true')
    parser.add_argument('--firebase-course-id', type=str)
    parser.add_argument('--firebase-exam-id', type=str)
    parser.add_argument('--firebase-document-id', type=str)
    
    return parser.parse_args()
```

### Step 3: Initialize Storage Handler (3 lines)
```python
def main():
    args = parse_XXX_args()
    
    # ADD THIS:
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder()  # Only if Firebase mode
```

### Step 4: Wrap Input Operations (Pattern)

**Before:**
```python
# Read input file
with open(args.input, 'rb') as f:
    data = f.read()

process_data(data)
```

**After:**
```python
# Get file for processing (downloads if Firebase)
if storage.use_firebase:
    remote_path = path_builder.XXX_file(...)  # Appropriate method
    local_path = storage.get_file_for_processing(remote_path, args.input, "Input PDF")
else:
    local_path = args.input

# Process locally (unchanged!)
with open(local_path, 'rb') as f:
    data = f.read()

process_data(data)
```

### Step 5: Wrap Output Operations (Pattern)

**Before:**
```python
# Write output file
with open(args.output, 'w') as f:
    f.write(result)
```

**After:**
```python
# Write output locally first
with open(args.output, 'w') as f:
    f.write(result)

# Upload if Firebase mode
if storage.use_firebase:
    remote_path = path_builder.XXX_output(...)  # Appropriate method
    storage.save_processed_file(args.output, remote_path, "Output file", cleanup_local=True)
```

---

## 📋 Common Patterns by File Type

### PDF Files
```python
# Input
remote_path = path_builder.chunk_file(index)  # or converted_pdf(), etc.
local_path = storage.get_file_for_processing(remote_path, temp_path, "PDF chunk")

# Output
remote_path = path_builder.chunk_file(index)
storage.save_processed_file(local_output, remote_path, "PDF chunk")
```

### Markdown Files
```python
# Input
remote_path = path_builder.response_file(mode, index, extension="md")
content = storage.download_text(remote_path) if storage.use_firebase else open(local_path).read()

# Output
remote_path = path_builder.output_file(mode, f"{base}-{mode}.md")
storage.save_text(content, remote_path, local_path, "Markdown output")
```

### JSON Files
```python
# Input
remote_path = path_builder.chunk_manifest()
manifest = storage.load_json(remote_path, local_path)

# Output
remote_path = path_builder.metadata_file()
storage.save_json(data, remote_path, local_path, "Metadata")
```

---

## 🗺️ Path Builder Methods Reference

### Original & Input Files
```python
path_builder.original_file(filename)           # original/document.docx
path_builder.converted_pdf(filename)           # input/document.pdf
```

### Preprocessing
```python
path_builder.chunk_plan_file()                 # preprocessing/chunk-plan.json
path_builder.chunk_file(index)                 # preprocessing/chunks/chunk_003.pdf
path_builder.chunk_manifest()                  # preprocessing/chunks/manifest.json
path_builder.chunks_prefix()                   # preprocessing/chunks/ (for listing)
```

### Mode-Specific Responses
```python
path_builder.response_file(mode, index, ext)   # {mode}/responses/response_003.md
path_builder.aux_response_file(index)          # spqv1/responses/aux_003.json
path_builder.responses_prefix(mode)            # {mode}/responses/ (for listing)
```

### Final Outputs
```python
path_builder.output_file(mode, filename)       # {mode}/output/doc-bnv1.pdf
path_builder.output_prefix(mode)               # {mode}/output/ (for listing)
path_builder.intermediate_file(mode, filename) # {mode}/intermediate/combined-aux.json
```

### Logs & Metadata
```python
path_builder.log_file(run_id)                  # logs/pipeline-run_123.log
path_builder.metadata_file()                   # metadata.json
```

---

## ⚠️ Common Pitfalls

### 1. Forgetting to Check Firebase Mode
```python
# ❌ WRONG - Always uploads
storage.save_processed_file(local, remote, "file")

# ✅ CORRECT - Checks mode internally
storage.save_processed_file(local, remote, "file")  # Handler checks mode
```

### 2. Using path_builder in Local Mode
```python
# ❌ WRONG - path_builder is None in local mode
remote_path = path_builder.chunk_file(1)  # NullPointerError!

# ✅ CORRECT - Check mode first
if storage.use_firebase:
    remote_path = path_builder.chunk_file(1)
    storage.upload_file(local, remote)
```

### 3. Not Cleaning Up Temp Files
```python
# ❌ WRONG - Temp file leaks
local_path = storage.get_file_for_processing(remote, temp, "PDF")
process(local_path)
# Forgot to delete temp!

# ✅ CORRECT - Cleanup after use
local_path = storage.get_file_for_processing(remote, temp, "PDF")
try:
    process(local_path)
finally:
    if storage.use_firebase and os.path.exists(local_path):
        os.remove(local_path)
```

---

## 🧪 Testing Your Changes

### 1. Test Local Mode (Regression)
```bash
python scripts/XXX_script.py --input test.pdf --output out.pdf
# Should work exactly as before
```

### 2. Test Firebase Mode
```bash
python scripts/XXX_script.py --input test.pdf --output out.pdf \
  --use-firebase \
  --firebase-course-id test-course \
  --firebase-exam-id test-exam \
  --firebase-document-id test-doc
# Should upload/download from Firebase
```

### 3. Verify Firebase Storage
```
Check Firebase Console → Storage → courses/test-course/test-exam/test-doc/
Should see uploaded files in correct locations
```

---

## 📊 Script-Specific Guides

### `1_convert_to_pdf.py`
**Inputs:** None (reads from local disk)  
**Outputs:** Original file + converted PDF  
**Firebase Paths:**
- `path_builder.original_file(os.path.basename(args.input))`
- `path_builder.converted_pdf(f"{base_name}.pdf")`

### `2_chunk_pdf.py`
**Inputs:** PDF file  
**Outputs:** Multiple chunk PDFs + manifest  
**Firebase Paths:**
- Input: `path_builder.converted_pdf(filename)`
- Outputs: `path_builder.chunk_file(i)` for each chunk
- Manifest: `path_builder.chunk_manifest()`

### `3_summarize_chunk.py`
**Inputs:** Single PDF chunk  
**Outputs:** Markdown response  
**Firebase Paths:**
- Input: `path_builder.chunk_file(chunk_index)`
- Output: `path_builder.response_file(mode, chunk_index, "md")`

### `4_combine_md.py`
**Inputs:** All response markdowns for a mode  
**Outputs:** Combined markdown  
**Firebase Paths:**
- List: `path_builder.responses_prefix(mode)`
- Download each: `path_builder.response_file(mode, i, "md")`
- Output: `path_builder.output_file(mode, f"{base}-{mode}.md")`

### `6_cleanup.py`
**Inputs:** None  
**Outputs:** None (deletes files)  
**Firebase Paths:**
- Delete: `path_builder.chunks_prefix()` (all chunks)
- Delete: `path_builder.responses_prefix(mode)` (per mode)
- Keep: Everything under `output/` and `original/`

---

## 🔍 Debugging Tips

### Enable Verbose Logging
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Check What's in Firebase
```python
storage = create_storage_handler_from_args(args)
if storage.use_firebase:
    files = storage.firebase_adapter.list_files("")  # List all
    print(f"Firebase files: {files}")
```

### Test Upload/Download Cycle
```python
# Upload test file
storage.firebase_adapter.upload_text("test/file.txt", "Hello Firebase!")

# Download it back
content = storage.firebase_adapter.download_text("test/file.txt")
print(f"Downloaded: {content}")  # Should print "Hello Firebase!"

# Cleanup
storage.firebase_adapter.delete("test/file.txt")
```

---

## ✅ Integration Checklist

Before committing your changes:

- [ ] Added storage handler imports
- [ ] Updated argument parser with Firebase flags
- [ ] Initialized storage handler in main()
- [ ] Wrapped all input file reads with `get_file_for_processing()`
- [ ] Wrapped all output file writes with `save_processed_file()` or `save_text()`/`save_json()`
- [ ] Added temp file cleanup in finally blocks
- [ ] Tested in local mode (no regressions)
- [ ] Tested in Firebase mode (files appear in Firebase console)
- [ ] Verified correct Firebase Storage paths
- [ ] Updated any hardcoded path references
- [ ] Added error handling for Firebase failures

---

## 🆘 Getting Help

1. **Check the Guide:** `docs/FIREBASE_INTEGRATION_GUIDE.md`
2. **Check the Status:** `docs/FIREBASE_IMPLEMENTATION_STATUS.md`
3. **Look at Trial Implementation:** `firebase-storage-trial/pipeline/` (reference examples)
4. **Check Existing Implementation:** `utils/storage_handler.py` (see how it works)

---

**Last Updated:** November 30, 2025  
**Quick Start Time:** 5-10 minutes per script  
**Full Integration:** ~20-30 lines of code per script
