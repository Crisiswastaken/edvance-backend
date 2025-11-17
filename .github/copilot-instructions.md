# AI Study Note Summarizer - Agent Instructions

## Project Architecture

This is a **sequential pipeline orchestrator** that converts PDF/DOCX documents into multiple AI-generated study products. The pipeline follows a strict 7-step process, where each step must complete successfully before the next begins.

**Product Line Architecture:**
`Base PDF → Semantic Chunking → (BNV1 OR QSV1 OR SPQV1)`

**Supported Modes:**
- **BNV1 (Better Notes Version 1)**: Detailed, improved academic notes
- **QSV1 (Quick Summaries Version 1)**: Ultra-compressed keyword summaries  
- **SPQV1 (Statistically Probable Questions Version 1)**: *(Placeholder)* Future exam question generation

**Pipeline Flow:**
1. DOCX → PDF conversion (if needed)
2. **Semantic Chunk Planning** → Upload full PDF to Gemini to determine intelligent chunk boundaries
3. PDF → Dynamic semantic chunks (5-12 pages each, concept-aware)
4. Each chunk → Gemini API → **BNV1 or QSV1** (mode-dependent)
5. All responses → Combined Markdown with TOC (cleaned, deduplicated)
6. Markdown → Final PDF (via Pandoc + XeLaTeX)
7. Cleanup intermediate files (only on success)

**Critical Design Principle:** Intermediate files (chunks, responses) are **only deleted after successful completion** to enable debugging and resume capability.

**Key Features:**
- **Intelligent chunking**: Uses Gemini to analyze document structure and create chunks at natural concept boundaries
- **Multi-mode generation**: Same chunks, different outputs (BNV1 for detailed notes, QSV1 for keywords)
- **Clean output**: Removes Gemini artifacts (anchors, chunk markers, wrapper code fences)
- **High-quality PDF**: Uses Pandoc with XeLaTeX for professional formatting

## Key Components

### Orchestrator (`scripts/run_pipeline.py`)
- Creates timestamped `run_YYYYMMDD_HHMMSS/` directories for each execution
- Supports `--mode` flag for BNV1/QSV1 selection
- Creates separate response directories: `responses_bnv1/`, `responses_qsv1/`, `responses_spqv1/`
- Maintains state in `pipeline_state.json` for resume capability
- Executes 7 numbered scripts sequentially via subprocess calls
- Rate-limits API requests (2s delay between chunks by default)
- Includes semantic chunk planning step before actual chunking

### Individual Scripts (Atomic Operations)
Each script in `scripts/` is independently executable with `--help` and follows this pattern:
- Takes explicit input/output paths (no implicit discovery)
- Returns exit code 0 for success, non-zero for failure
- Logs to both console and file via `utils/logging.py`

**Naming Convention:** Files use mode-specific suffixes:
- `doc-c1.pdf`, `doc-c2.pdf` = chunks (shared across modes)
- `doc-r1.md`, `doc-r2.md` = responses (in mode-specific directories)
- `doc-bnv1.md`, `doc-bnv1.pdf` = BNV1 final outputs
- `doc-qsv1.md`, `doc-qsv1.pdf` = QSV1 final outputs

### Utilities (`utils/`)
- **`gemini_client.py`**: Wraps Gemini API with exponential backoff retry (3 attempts: 1s, 4s, 10s). Updated prompt for clean Markdown-only outputs
- **`file_utils.py`**: Atomic file operations via temp files + rename (Unix uses fcntl locking). Includes `clean_markdown()` function to remove Gemini artifacts
- **`logging.py`**: Creates separate logger instances per run with file + console handlers
- **`cli_args.py`**: Argparse configurations for each script

## Critical Workflows

### Running the Pipeline
```bash
# Generate BNV1 (Better Notes - detailed)
python scripts/run_pipeline.py --input document.pdf --mode bnv1 --output-dir ./runs

# Generate QSV1 (Quick Summaries - keywords)
python scripts/run_pipeline.py --input document.pdf --mode qsv1 --output-dir ./runs
```

**Required Environment Variable:** `GEMINI_API_KEY` (loaded via `python-dotenv` from `.env`)

### Resuming Failed Runs
The orchestrator checks for existing output files before each step. To resume:
```bash
python scripts/run_pipeline.py --resume run_20251029_143022
```

Resume works because:
- `pipeline_state.json` tracks completed steps
- `3_summarize_chunk.py` skips existing `*-r{N}.md` files
- Chunks/responses preserved on failure

### Testing Individual Steps
Each script is standalone:
```bash
python scripts/2_chunk_pdf.py --input test.pdf --output-dir ./chunks --chunk-pages 10
python scripts/3_summarize_chunk.py --input chunk.pdf --output bnv1.md --mode bnv1 --api-key $KEY
python scripts/3_summarize_chunk.py --input chunk.pdf --output qsv1.md --mode qsv1 --api-key $KEY
```

## Code Conventions

### Error Handling
- Use custom exceptions: `PipelineError`, `FileOperationError`, `GeminiClientError`
- Log full stack traces with `exc_info=True`
- Exit codes: 0 = success, 1 = failure (enforced in all scripts)

### File Operations
Always use `utils/file_utils.py` for atomic operations:
```python
from utils.file_utils import atomic_write, safe_copy, ensure_directory
atomic_write(filepath, content, mode='wb')  # Uses temp file + rename
```

Never write directly to final paths - use temp files to avoid partial writes.

### Logging Pattern
```python
from utils.logging import create_run_logger
logger = create_run_logger(run_id, run_dir, verbose=True)
logger.log_step("Step Name", "START")  # Special step markers
logger.info("Regular message")
logger.log_step("Step Name", "SUCCESS")  # or "FAILED"
```

### API Rate Limiting
Gemini API calls include:
- 2-second delay between chunks (configurable)
- Exponential backoff on failures (1s → 4s → 10s)
- Request delay of 0.5s within `GeminiClient`

**Important:** Don't parallelize chunk processing - rate limits are tight on free tier.

## Configuration & Dependencies

### Multi-Platform Conversion Support
The codebase tries multiple conversion methods and falls back gracefully:

**DOCX → PDF:**
1. `docx2pdf` (Windows/Mac only - via `sys_platform` check in requirements.txt)
2. LibreOffice subprocess (Linux - must be installed separately)

**Markdown → PDF:**
1. `pypandoc` (requires external Pandoc installation)
2. `markdown` + `weasyprint` (pure Python)
3. `pdfkit` (requires wkhtmltopdf installation)

Each script tries methods in order until one succeeds.

### State Persistence
`runs/run_ID/pipeline_state.json` stores:
```json
{
  "input_preparation": {"status": "SUCCESS", "input_file": "..."},
  "chunk_pdf": {"status": "SUCCESS", "num_chunks": 5},
  "summarize_chunks": {"status": "IN_PROGRESS", "successful": 3, "failed": 0}
}
```

## Common Patterns

### Adding New Pipeline Steps
1. Create `scripts/N_descriptive_name.py` with `main()` and argparse
2. Add execution in `run_pipeline.py` as `def step_N_descriptive_name(self)`
3. Update state tracking with `self._update_state('step_name', 'SUCCESS')`
4. Add cleanup logic in `6_cleanup.py` if it creates intermediate files

### Debugging Failed Runs
1. Check `runs/run_ID/logs/pipeline.log` for full stack traces
2. Inspect `pipeline_state.json` to see which step failed
3. Test failed step individually with verbose logging: `--verbose`
4. Use `--keep-intermediate` to prevent cleanup of successful runs

### Extending for New Document Types
- Add new conversion script following `1_convert_docx_to_pdf.py` pattern
- Update `run_pipeline.py` step_1 to detect file extension and route accordingly
- All subsequent steps work with PDF, so no changes needed

### Gemini API Integration

### Prompt Engineering
The system has two prompts:

**BNV1 Prompt** (`GeminiClient.DEFAULT_BNV1_PROMPT`):
- Detailed academic notes with full explanations
- Markdown output with `##` heading hierarchy
- Coverage of definitions, formulas, code snippets
- `## Quick Recap` section at end of each chunk
- Instruction to fill gaps with search (but not hallucinate)

**QSV1 Prompt** (`GeminiClient.DEFAULT_QSV1_PROMPT`):
- Ultra-compressed keyword-only summaries
- 1-5 words per bullet point
- No explanations, examples, or code
- Original topic headings preserved
- Designed for rapid exam-day review

**Modifying prompts:** Edit `gemini_client.py` or pass custom prompt to `generate_bnv1_chunk()` or `generate_qsv1_chunk()`.

### File Upload Pattern
```python
client = GeminiClient(api_key=os.getenv('GEMINI_API_KEY'), model='gemini-2.0-flash-001')

# Generate BNV1
bnv1_content = client.generate_bnv1_chunk('chunk.pdf')

# Generate QSV1
qsv1_content = client.generate_qsv1_chunk('chunk.pdf')
```

The client handles:
- Uploading PDF to Gemini's file API
- Waiting for file to be active
- Sending generation request with mode-specific prompt
- Cleaning up uploaded file after response

## Troubleshooting Common Issues

**"API key not provided":** Ensure `.env` exists with `GEMINI_API_KEY=...`

**"pypdf not installed":** Pipeline requires `pypdf` - check `requirements.txt` installation

**Rate limit errors (429):** Automatic retry handles this. If persistent, increase `delay_between_chunks` in orchestrator.

**Chunks not being cleaned up:** This is intentional on failure. Only runs marked `success` in `6_cleanup.py` delete intermediate files.

**Resume not working:** Verify `run_ID` exists in `runs/` directory and `pipeline_state.json` is valid JSON.
