# Developer Quick Reference

## Testing the New Features

### Test Semantic Chunk Planning

```bash
# Test with a sample PDF
python scripts/1.5_plan_chunks.py \
  --input sample.pdf \
  --output test-plan.json \
  --verbose

# View the plan
cat test-plan.json | python -m json.tool
```

Expected output:
```json
{
  "chunks": [
    {
      "chunk": 1,
      "start": 1,
      "end": 8,
      "topic": "Introduction & Basics"
    }
  ],
  "total_pages": 42,
  "method": "semantic",
  "source": "gemini-api"
}
```

### Test Markdown Cleaning

```python
from utils.file_utils import clean_markdown

dirty_md = """```md
<a id="chunk-1"></a>

## Chunk 1

# Real Content

Some text here.
```"""

clean_md = clean_markdown(dirty_md)
print(clean_md)
# Output: "# Real Content\n\nSome text here.\n"
```

### Test Dynamic Chunking

```bash
# First create a chunk plan
python scripts/1.5_plan_chunks.py \
  --input test.pdf \
  --output plan.json

# Then use it for chunking
python scripts/2_chunk_pdf.py \
  --input test.pdf \
  --output-dir ./chunks \
  --chunk-plan plan.json
```

### Test Full Pipeline

```bash
# With verbose logging
python scripts/run_pipeline.py \
  --input document.pdf \
  --output-dir ./test-runs \
  --verbose

# Check the output
ls -la test-runs/run_*/output/
cat test-runs/run_*/output/*-r.md | head -50
```

## Key Functions & Classes

### GeminiClient (`utils/gemini_client.py`)

```python
from utils.gemini_client import GeminiClient

# Initialize
client = GeminiClient(api_key='your-key', logger=logger)

# Upload and get semantic boundaries
uploaded_file = client.upload_file('document.pdf')
response = client.client.models.generate_content(
    model='gemini-2.0-flash-001',
    contents=[SEMANTIC_PLANNING_PROMPT, uploaded_file]
)

# Summarize a chunk (clean output)
summary = client.summarize_pdf_chunk('chunk.pdf')
```

### Markdown Cleaning (`utils/file_utils.py`)

```python
from utils.file_utils import clean_markdown

# Clean Gemini output
raw_markdown = read_file('response.md')
clean_markdown = clean_markdown(raw_markdown)
save_file('clean-response.md', clean_markdown)
```

### Semantic Planning (`scripts/1.5_plan_chunks.py`)

```python
from scripts.plan_chunks import plan_semantic_chunks

success = plan_semantic_chunks(
    pdf_path='input.pdf',
    output_path='plan.json',
    api_key='your-key',
    fallback_pages=10
)
```

## Important Patterns

### Error Handling with Fallback

```python
try:
    # Try semantic planning
    chunks = get_semantic_chunks(pdf, api_key)
except Exception as e:
    logger.warning(f"Semantic planning failed: {e}")
    logger.info("Falling back to fixed-size chunking")
    chunks = create_fallback_chunks(total_pages, 10)
```

### Cleaning Pattern

```python
# Always clean before combining
for response_file in response_files:
    raw_content = read_file(response_file)
    clean_content = clean_markdown(raw_content)
    cleaned_files.append(clean_content)

# Combine cleaned content
combined = '\n\n---\n\n'.join(cleaned_files)

# Final cleanup pass
final_output = clean_markdown(combined)
```

### Resume-Aware Processing

```python
# Check if step already completed
if self.args.resume and self.state.get('plan_chunks', {}).get('status') == 'SUCCESS':
    logger.info("Step already completed, skipping")
    self.chunk_plan_file = self.state['plan_chunks']['chunk_plan']
else:
    # Execute step
    if not self.step_1_5_plan_chunks():
        return False
```

## Debugging Tips

### Enable Verbose Logging

```bash
python scripts/run_pipeline.py --input test.pdf --verbose
```

### Keep Intermediate Files

```bash
python scripts/run_pipeline.py --input test.pdf --keep-intermediate
```

### Inspect State

```bash
cat runs/run_*/pipeline_state.json | python -m json.tool
```

### Check Chunk Plan

```bash
# View semantic boundaries
cat runs/run_*/chunks/*-chunk-plan.json | python -m json.tool

# See fallback reason if used
jq '.method, .reason' runs/run_*/chunks/*-chunk-plan.json
```

### Validate Markdown Cleaning

```bash
# Check for artifacts in output
grep -i "chunk" runs/run_*/output/*-r.md
grep "<a id=" runs/run_*/output/*-r.md
grep "^```md" runs/run_*/output/*-r.md
```

### Test PDF Quality

```bash
# Convert and open
python scripts/5_md_to_pdf.py \
  --input test.md \
  --output test.pdf

# Check PDF properties
pdfinfo test.pdf
```

## Common Issues & Solutions

### "Import fitz could not be resolved"

```bash
pip install PyMuPDF
```

### "Pandoc not installed"

```bash
# Windows
choco install pandoc

# Mac
brew install pandoc

# Linux
sudo apt-get install pandoc
```

### "XeLaTeX not found"

```bash
# Linux
sudo apt-get install texlive-xetex

# Mac
brew install --cask mactex

# Windows
# Install MiKTeX from https://miktex.org/
```

### Semantic Planning Returns Fallback

Check logs for reason:
```bash
grep "fallback" runs/run_*/logs/pipeline.log
```

Common causes:
- API key not set
- Network issues
- Invalid JSON response from Gemini
- PDF too large

### Chunks Still Have Artifacts

Ensure you're using the latest version of `clean_markdown()`:

```python
# Test cleaning function
from utils.file_utils import clean_markdown

test_input = '<a id="chunk-1"></a>\n## Chunk 1\n# Real Content'
result = clean_markdown(test_input)
print(result)  # Should be: "# Real Content\n"
```

## File Locations

### Input/Output

```
runs/run_YYYYMMDD_HHMMSS/
  input/
    document.pdf              # Prepared input
  chunks/
    document-chunk-plan.json  # Semantic boundaries (NEW)
    document-manifest.json    # Chunk metadata
    document-c1.pdf           # Chunk 1
    document-c2.pdf           # Chunk 2
  responses/
    document-r1.md            # Cleaned summary 1
    document-r2.md            # Cleaned summary 2
  output/
    document-r.md             # Combined Markdown
    document-r.pdf            # Final PDF
  logs/
    pipeline.log              # Full execution log
  pipeline_state.json         # Resume checkpoint
```

### State File Structure

```json
{
  "prepare_input": {
    "status": "SUCCESS",
    "input_file": "...",
    "base_name": "..."
  },
  "plan_chunks": {
    "status": "SUCCESS",
    "chunk_plan": "...",
    "num_chunks": 4,
    "method": "semantic"
  },
  "chunk_pdf": {
    "status": "SUCCESS",
    "manifest": "...",
    "num_chunks": 4
  }
}
```

## Performance Profiling

### Time Each Step

```bash
time python scripts/1.5_plan_chunks.py --input test.pdf --output plan.json
time python scripts/2_chunk_pdf.py --input test.pdf --output-dir chunks --chunk-plan plan.json
time python scripts/5_md_to_pdf.py --input test.md --output test.pdf
```

### Monitor API Calls

Add this to `gemini_client.py` for debugging:

```python
import time

class GeminiClient:
    def __init__(self, ...):
        ...
        self.api_call_count = 0
        self.total_api_time = 0
    
    def _retry_with_backoff(self, ...):
        self.api_call_count += 1
        start = time.time()
        result = ...
        self.total_api_time += time.time() - start
        return result
```

## Code Style & Conventions

### Naming

- Scripts: `N_descriptive_name.py` (numbered)
- Utilities: `descriptive_name.py`
- Files: `base-name-suffix.ext` (hyphenated)
  - Chunks: `doc-c1.pdf`
  - Responses: `doc-r1.md`
  - Plans: `doc-chunk-plan.json`

### Logging

```python
logger.log_step("Step Name", "START")
logger.info("Regular message")
logger.warning("Non-fatal issue")
logger.error("Error message", exc_info=True)
logger.log_step("Step Name", "SUCCESS")
```

### Error Handling

```python
try:
    result = risky_operation()
except SpecificError as e:
    logger.error(f"Operation failed: {e}", exc_info=True)
    raise PipelineError(f"Step failed: {e}")
```

### State Updates

```python
self._update_state('step_name', 'SUCCESS', 
                  key1=value1,
                  key2=value2)
```

## Testing Checklist

Before committing changes:

- [ ] Test semantic planning with real PDF
- [ ] Test fallback when API unavailable
- [ ] Verify Markdown cleaning removes all artifacts
- [ ] Check PDF quality (no cutoff text)
- [ ] Test resume capability
- [ ] Run full pipeline end-to-end
- [ ] Verify backward compatibility (old runs still work)
- [ ] Check error messages are helpful
- [ ] Ensure graceful degradation works

## CI/CD Integration (Future)

```yaml
# .github/workflows/test.yml
name: Test Pipeline

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      
      - name: Install dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y pandoc texlive-xetex
          pip install -r requirements.txt
      
      - name: Run tests
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
        run: |
          python -m pytest tests/
          python check_environment.py
```

## Documentation

- **Architecture**: `.github/copilot-instructions.md`
- **Changes**: `IMPLEMENTATION_SUMMARY.md`
- **Comparison**: `BEFORE_AFTER.md`
- **Setup**: `INSTALLATION.md`
- **This file**: `DEV_REFERENCE.md`

---

**Pro Tip**: Always test with `--verbose` and `--keep-intermediate` during development!
