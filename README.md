# 🧾 AI Study Note Summarizer

Automated Python CLI pipeline that converts DOCX/PDF documents into structured, AI-generated study notes. The system chunks large documents, processes each chunk through Google's Gemini API, and combines the results into comprehensive Markdown and PDF summaries.

## 📋 Overview

This tool automates the creation of study notes from lecture slides, textbooks, or any educational PDF/DOCX documents. It:

1. Converts DOCX to PDF (if needed)
2. Splits large PDFs into manageable 10-page chunks
3. Uses Gemini API to generate structured Markdown summaries for each chunk
4. Combines summaries with a table of contents
5. Converts the final Markdown to a polished PDF
6. Cleans up intermediate files automatically

## 🚀 Quick Start

### Installation

```bash
# Clone or download the project
cd summarizer

# Create virtual environment (recommended)
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```

2. Add your Gemini API key to `.env`:
   ```
   GEMINI_API_KEY=your_actual_api_key_here
   ```
   
   Get your API key from [Google AI Studio](https://makersuite.google.com/app/apikey)

### Basic Usage

Process a single document:

```bash
python scripts/run_pipeline.py --input path/to/document.pdf --output-dir ./runs
```

Or with a DOCX file:

```bash
python scripts/run_pipeline.py --input path/to/document.docx --output-dir ./runs
```

## 📚 Features

### ✨ Core Features

- **Multi-format input**: Accepts both `.docx` and `.pdf` files
- **Intelligent chunking**: Splits PDFs into 10-page chunks (configurable)
- **AI-powered summarization**: Uses Gemini API for high-quality summaries
- **Automatic retry logic**: Handles transient API failures with exponential backoff
- **Resume capability**: Can resume failed runs without reprocessing
- **Structured output**: Generates both Markdown and PDF versions
- **Table of contents**: Automatically creates navigable TOC
- **Logging**: Comprehensive logs for debugging and monitoring

### 🎯 Output Format

Each summary includes:
- Section title
- 2-3 sentence overview
- Bullet points of key facts, formulas, and definitions
- Code snippets (if applicable)
- Important warnings and commonly-missed points
- "Key Takeaways" section

## 📖 Detailed Usage

### Command-Line Options

```bash
python scripts/run_pipeline.py [OPTIONS]
```

#### Required (one of):
- `--input FILE` - Input file (.docx or .pdf)
- `--resume RUN_ID` - Resume a previous run

#### Optional:
- `--output-dir DIR` - Base directory for outputs (default: `./runs`)
- `--chunk-pages N` - Pages per chunk (default: 10)
- `--model MODEL` - Gemini model (default: `gemini-2.0-flash-001`)
- `--api-key-env VAR` - Environment variable for API key (default: `GEMINI_API_KEY`)
- `--keep-intermediate` - Keep chunk files for debugging
- `--verbose` - Enable detailed logging
- `--dry-run` - Validate without executing

### Examples

#### Process with custom chunk size

```bash
python scripts/run_pipeline.py --input lecture.pdf --chunk-pages 15
```

#### Resume a failed run

```bash
python scripts/run_pipeline.py --resume run_20251029_143022
```

#### Keep intermediate files for debugging

```bash
python scripts/run_pipeline.py --input notes.docx --keep-intermediate --verbose
```

#### Use a different model

```bash
python scripts/run_pipeline.py --input textbook.pdf --model gemini-2.5-flash
```

## 📁 Project Structure

```
summarizer/
├── scripts/                      # Pipeline scripts
│   ├── run_pipeline.py          # Main orchestrator
│   ├── 1_convert_docx_to_pdf.py # DOCX → PDF conversion
│   ├── 2_chunk_pdf.py           # PDF chunking
│   ├── 3_summarize_chunk.py     # Gemini API summarization
│   ├── 4_combine_md.py          # Markdown combining
│   ├── 5_md_to_pdf.py           # Markdown → PDF conversion
│   └── 6_cleanup.py             # Intermediate file cleanup
├── utils/                        # Utility modules
│   ├── file_utils.py            # File operations
│   ├── gemini_client.py         # Gemini API wrapper
│   ├── logging.py               # Logging utilities
│   └── cli_args.py              # Argument parsing
├── runs/                         # Run outputs (created automatically)
│   └── run_YYYYMMDD_HHMMSS/     # Individual run directory
│       ├── input/               # Original input files
│       ├── chunks/              # PDF chunks (deleted after success)
│       ├── responses/           # Chunk summaries (deleted after success)
│       ├── output/              # Final outputs (preserved)
│       │   ├── document-r.md   # Combined Markdown
│       │   └── document-r.pdf  # Final PDF
│       └── logs/                # Run logs
│           └── pipeline.log
├── .env                          # API keys (not committed)
├── .env.example                  # Environment template
├── requirements.txt              # Python dependencies
└── README.md                     # This file
```

## 🔧 Individual Scripts

Each script can be run independently for testing or custom workflows:

### 1. Convert DOCX to PDF

```bash
python scripts/1_convert_docx_to_pdf.py --input input.docx --output output.pdf
```

### 2. Chunk PDF

```bash
python scripts/2_chunk_pdf.py --input input.pdf --output-dir ./chunks --chunk-pages 10
```

### 3. Summarize Chunk

```bash
python scripts/3_summarize_chunk.py --input chunk.pdf --output summary.md --api-key YOUR_KEY
```

### 4. Combine Markdown

```bash
python scripts/4_combine_md.py --input-dir ./responses --output combined.md --base-name document
```

### 5. Convert Markdown to PDF

```bash
python scripts/5_md_to_pdf.py --input input.md --output output.pdf
```

### 6. Cleanup

```bash
python scripts/6_cleanup.py --run-dir ./runs/run_ID --success
```

## ⚙️ Configuration

### Environment Variables

Set in `.env` file:

```bash
GEMINI_API_KEY=your_api_key_here
```

### Conversion Methods

The tool supports multiple conversion methods and will try them in order:

#### DOCX → PDF:
1. **docx2pdf** (Windows/Mac) - Fastest, most reliable
2. **LibreOffice** (cross-platform) - Requires LibreOffice installation

#### Markdown → PDF:
1. **pypandoc** - Requires [Pandoc](https://pandoc.org/installing.html)
2. **weasyprint** - Pure Python solution
3. **pdfkit** - Requires [wkhtmltopdf](https://wkhtmltopdf.org/downloads.html)

### Installing External Dependencies

#### Pandoc (for pypandoc):
```bash
# Windows (using Chocolatey)
choco install pandoc

# Mac
brew install pandoc

# Linux
sudo apt-get install pandoc
```

#### LibreOffice (for DOCX conversion on Linux):
```bash
# Ubuntu/Debian
sudo apt-get install libreoffice

# Fedora
sudo dnf install libreoffice

# Arch
sudo pacman -S libreoffice
```

## 🐛 Troubleshooting

### Common Issues

#### 1. API Key Not Found
```
Error: API key not provided. Set GEMINI_API_KEY environment variable
```

**Solution**: Ensure `.env` file exists with valid API key:
```bash
cp .env.example .env
# Edit .env and add your API key
```

#### 2. DOCX Conversion Fails
```
Error: All conversion methods failed
```

**Solutions**:
- Windows/Mac: Install docx2pdf: `pip install docx2pdf`
- Linux: Install LibreOffice: `sudo apt-get install libreoffice`

#### 3. PDF Conversion Fails
```
Error: All conversion methods failed
```

**Solutions**:
- Install Pandoc and pypandoc
- Or install weasyprint: `pip install weasyprint`
- Check that the markdown file is valid

#### 4. Gemini API Errors

**Rate limiting (429)**:
- The script automatically retries with exponential backoff
- If persistent, wait a few minutes before resuming

**Invalid model (404)**:
- Check model name in command line or use default

#### 5. Resume Not Working
```
Error: Run directory not found
```

**Solution**: Verify run ID exists in output directory:
```bash
ls runs/
```

### Verbose Logging

Enable detailed logging for debugging:

```bash
python scripts/run_pipeline.py --input file.pdf --verbose
```

Logs are saved to: `runs/RUN_ID/logs/pipeline.log`

## 🧪 Testing

### Test Individual Components

```bash
# Test DOCX conversion
python scripts/1_convert_docx_to_pdf.py --input test.docx --output test.pdf

# Test PDF chunking
python scripts/2_chunk_pdf.py --input test.pdf --output-dir ./test_chunks

# Test Gemini API (requires API key)
python scripts/3_summarize_chunk.py --input chunk.pdf --output summary.md
```

### Dry Run

Validate setup without executing:

```bash
python scripts/run_pipeline.py --input file.pdf --dry-run
```

## 📝 Notes

### File Naming Conventions

- **Input**: `document.pdf` or `document.docx`
- **Chunks**: `document-c1.pdf`, `document-c2.pdf`, ...
- **Responses**: `document-r1.md`, `document-r2.md`, ...
- **Final**: `document-r.md`, `document-r.pdf`

### Run Directories

Each run creates a timestamped directory:
```
runs/run_20251029_143022/
```

This allows:
- Multiple concurrent runs
- Resume capability
- Historical tracking

### Cleanup Behavior

- **On success**: Deletes chunks/ and responses/, keeps output/ and logs/
- **On failure**: Keeps everything for debugging
- **With --keep-intermediate**: Never deletes intermediate files

## 🔐 Security

- **API Keys**: Never commit `.env` file to version control
- **File Permissions**: Runs use user-level permissions
- **Uploaded Files**: Gemini API files are deleted after processing
- **Local Data**: All processing happens locally except API calls

## 🤝 Contributing

This is a self-contained project based on the PRD. To extend:

1. Add new scripts following the naming convention
2. Update `run_pipeline.py` to include new steps
3. Add tests in `tests/` directory
4. Update documentation

## 📄 License

This project is provided as-is for educational and research purposes.

## 🆘 Support

For issues:
1. Check logs in `runs/RUN_ID/logs/pipeline.log`
2. Run with `--verbose` flag
3. Try resuming with `--resume RUN_ID`
4. Review the troubleshooting section above

## 🎯 Roadmap

Potential future enhancements:
- [ ] Parallel chunk processing
- [ ] Custom prompt templates
- [ ] Image extraction from PDFs
- [ ] Multiple output formats (HTML, EPUB)
- [ ] Web interface
- [ ] Batch processing mode
- [ ] Progress bars with rich library

---

**Version**: 1.0.0  
**Author**: Vince  
**Date**: October 29, 2025
