# Quick Reference Guide

## Installation

```bash
# Run setup script
python setup.py

# Or manual setup:
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install -r requirements.txt
cp .env.example .env
# Edit .env and add API key
```

## Basic Commands

### Process a Document
```bash
python scripts/run_pipeline.py --input document.pdf
```

### Common Options
```bash
# Custom output directory
python scripts/run_pipeline.py --input file.pdf --output-dir ./my_runs

# Different chunk size
python scripts/run_pipeline.py --input file.pdf --chunk-pages 15

# Verbose logging
python scripts/run_pipeline.py --input file.pdf --verbose

# Keep intermediate files
python scripts/run_pipeline.py --input file.pdf --keep-intermediate

# Resume failed run
python scripts/run_pipeline.py --resume run_20251029_143022
```

## File Locations

### Input
Place your `.docx` or `.pdf` files anywhere, specify with `--input`

### Output
```
runs/run_YYYYMMDD_HHMMSS/
├── output/
│   ├── document-r.md    # Final markdown
│   └── document-r.pdf   # Final PDF
└── logs/
    └── pipeline.log     # Execution log
```

## Environment Variables

### Required
```bash
GEMINI_API_KEY=your_key_here
```

Get key from: https://makersuite.google.com/app/apikey

## Troubleshooting

### Quick Checks
```bash
# Validate setup
python test_setup.py

# Run unit tests
python tests/test_utils.py

# Check logs
cat runs/RUN_ID/logs/pipeline.log
```

### Common Fixes

**Missing API key:**
```bash
# Edit .env file
echo "GEMINI_API_KEY=your_key" > .env
```

**DOCX conversion fails (Linux):**
```bash
# Install LibreOffice
sudo apt-get install libreoffice
```

**PDF conversion fails:**
```bash
# Install pandoc
# Windows: choco install pandoc
# Mac: brew install pandoc
# Linux: sudo apt-get install pandoc

# Or use weasyprint
pip install weasyprint
```

**Import errors:**
```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall
```

## Pipeline Steps

1. **Input Preparation** - Copy/convert DOCX to PDF
2. **Chunking** - Split PDF into 10-page chunks
3. **Summarization** - Process each chunk with Gemini API
4. **Combination** - Merge summaries with TOC
5. **PDF Generation** - Convert final markdown to PDF
6. **Cleanup** - Remove intermediate files (on success)

## File Naming

- Input: `document.pdf` or `document.docx`
- Chunks: `document-c1.pdf`, `document-c2.pdf`, ...
- Responses: `document-r1.md`, `document-r2.md`, ...
- Final: `document-r.md`, `document-r.pdf`

## Script Reference

### Individual Scripts

```bash
# Convert DOCX to PDF
python scripts/1_convert_docx_to_pdf.py --input file.docx --output file.pdf

# Chunk PDF
python scripts/2_chunk_pdf.py --input file.pdf --output-dir ./chunks

# Summarize chunk
python scripts/3_summarize_chunk.py --input chunk.pdf --output summary.md

# Combine markdown files
python scripts/4_combine_md.py --input-dir ./responses --output combined.md --base-name doc

# Convert markdown to PDF
python scripts/5_md_to_pdf.py --input file.md --output file.pdf

# Cleanup
python scripts/6_cleanup.py --run-dir ./runs/run_ID --success
```

## Tips

1. **Large documents**: Increase chunk size for faster processing
   ```bash
   --chunk-pages 20
   ```

2. **Debugging**: Keep intermediate files
   ```bash
   --keep-intermediate --verbose
   ```

3. **Resume**: If pipeline fails, resume from where it stopped
   ```bash
   --resume run_20251029_143022
   ```

4. **API limits**: Script auto-retries with backoff, but if rate-limited:
   - Wait a few minutes
   - Resume the run
   - Consider reducing chunk size

5. **Quality**: For better summaries, process smaller chunks (5-10 pages)

## API Usage

- ~1 API call per chunk
- Default: 10 pages/chunk
- 100-page document = ~10 API calls
- Rate limits apply (retries automatic)

## Support Files

- `README.md` - Full documentation
- `prd.md` - Original requirements
- `.env.example` - Environment template
- `requirements.txt` - Python dependencies
