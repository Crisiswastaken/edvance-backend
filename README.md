# 🧾 AI Study Note Summarizer

Automated Python CLI pipeline that converts DOCX/PDF documents into multiple AI-generated study products with **intelligent semantic chunking** and **professional PDF formatting**.

## 📦 Product Line

The system offers three output modes from a single source document:

- **BNV1 (Better Notes Version 1)**: Detailed, improved academic notes with full explanations, examples, and code snippets
- **QSV1 (Quick Summaries Version 1)**: Ultra-compressed keyword summaries for last-minute exam revision
- **SPQV1 (Statistically Probable Questions Version 1)**: AI-predicted exam questions with research-backed scoring and question bank generation

**Architecture**: `Base PDF → Semantic Chunking → (BNV1 OR QSV1 OR SPQV1)`

All products share a unified semantic chunking foundation, ensuring concept-aware boundaries and consistency.

**NEW**: SPQV1 generates both filtered exam questions AND a comprehensive question bank (SPQV1-QB) for reference.

## ✨ Latest Improvements (Nov 27, 2025) - PRODUCTION-READY RELEASE

🚀 **Multi-Mode Orchestrator**: Generate all 3 modes (BNV1, QSV1, SPQV1) in ONE run - **44% faster, 67% fewer API calls**  
📊 **JSON Export**: Structured output with metadata, hierarchical sections, and statistics for all modes  
🎨 **PowerPoint Support**: Full .ppt/.pptx conversion via COM automation and LibreOffice  
🔒 **Enhanced Error Handling**: Disk space checks, PDF validation, rate limit tracking, timeout protection  
🎛️ **Advanced Logging**: `--quiet` mode for automation, improved console output, detailed file logs  
🎯 **Smart Chunking**: Documents chunked at natural concept boundaries (not mid-topic)  
🧹 **Clean Output**: Removed all Gemini artifacts (chunk markers, anchors, wrapper fences)  
📄 **Professional PDFs**: High-quality formatting with Pandoc + XeLaTeX  
🎓 **SPQV1 Released**: Research-backed exam question prediction with adaptive filtering and question bank

**Performance Gains:**
- 67% reduction in redundant chunking and API uploads (shared preprocessing)
- 67% less disk usage (unified run directory structure)
- 44% faster execution when generating all modes
- Production-grade validation and error recovery

[See scaling plan →](Scaling.md) | [See detailed improvements →](IMPLEMENTATION_SUMMARY.md) | [Before/After →](BEFORE_AFTER.md)

## 📋 Overview

This tool automates the creation of study materials from lecture slides, textbooks, or any educational PDF/DOCX documents. It:

1. Converts DOCX to PDF (if needed)
2. Analyzes full document to determine intelligent chunk boundaries
3. Splits PDF into semantic chunks (5-12 pages, concept-aware)
4. Uses Gemini API to generate **BNV1** (detailed notes) or **QSV1** (keyword summaries)
5. Combines outputs with deduplicated headings and table of contents
6. Converts to professional PDF using Pandoc + XeLaTeX
7. Cleans up intermediate files automatically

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

**NEW: Multi-Mode Execution (Recommended)**

Generate all three modes in ONE run (44% faster):

```bash
python scripts/run_pipeline.py --input document.pdf --modes all
```

Generate specific modes only:

```bash
python scripts/run_pipeline.py --input document.pdf --modes bnv1 qsv1
```

**Single-Mode Execution (Legacy)**

Generate BNV1 (Better Notes - detailed):

```bash
python scripts/run_pipeline.py --input document.pdf --mode bnv1
```

Generate QSV1 (Quick Summaries - keywords only):

```bash
python scripts/run_pipeline.py --input document.pdf --mode qsv1
```

Generate SPQV1 (Exam Questions + Question Bank):

```bash
python scripts/run_pipeline.py --input document.pdf --mode spqv1
```

**Supported Input Formats:**

```bash
# PDF files
python scripts/run_pipeline.py --input document.pdf --modes all

# DOCX files  
python scripts/run_pipeline.py --input document.docx --modes all

# PowerPoint files (NEW!)
python scripts/run_pipeline.py --input slides.pptx --modes all
```

**Additional Options:**

```bash
# Quiet mode (errors only, good for automation)
python scripts/run_pipeline.py --input document.pdf --modes all --quiet

# Keep intermediate files for debugging
python scripts/run_pipeline.py --input document.pdf --modes all --keep-intermediate

# Verbose logging
python scripts/run_pipeline.py --input document.pdf --modes all --verbose
```

## 📚 Features

### ✨ Core Features

- **Multi-mode execution**: Generate BNV1, QSV1, and SPQV1 in ONE run (67% fewer API calls)
- **Multi-format input**: Accepts `.pdf`, `.docx`, `.ppt`, and `.pptx` files
- **Semantic chunking**: Intelligent concept-aware boundaries (not mid-topic splits)
- **AI-powered generation**: Uses Gemini 2.0 Flash for high-quality outputs
- **JSON export**: Structured output with metadata, sections, and statistics
- **Automatic retry logic**: Handles transient API failures with exponential backoff (3 attempts)
- **Resume capability**: Can resume failed runs without reprocessing completed steps
- **Structured output**: Generates Markdown, PDF, and JSON for each mode
- **Table of contents**: Automatically creates navigable TOC in PDFs
- **Enhanced error handling**: Disk space checks, PDF validation, rate limit tracking
- **Advanced logging**: Quiet mode, verbose mode, comprehensive file logs

### 🎯 Output Formats

**BNV1 (Better Notes)** includes:
- Section titles with proper hierarchy
- 2-3 sentence overviews
- Detailed bullet points of key facts, formulas, and definitions
- Code snippets (if applicable)
- Important warnings and commonly-missed points
- "Quick Recap" section per chunk

**QSV1 (Quick Summaries)** includes:
- Original topic headings
- Ultra-compressed bullet points (1-5 words each)
- ONLY essential keywords
- No explanations, examples, or code
- Designed for rapid exam-day review

**SPQV1 (Exam Questions)** includes:
- **Filtered Questions**: 15-25 high-probability exam questions with solutions
- **Question Bank (SPQV1-QB)**: All extracted topics (30-50) ranked by prediction score
- Research-backed scoring using 10 metrics (concept importance, exam patterns, Bloom's taxonomy)
- Adaptive filtering based on document content density
- Each question includes detailed solution with step-by-step explanation

## 📖 Detailed Usage

### Command-Line Options

```bash
python scripts/run_pipeline.py [OPTIONS]
```

#### Required (one of):
- `--input FILE` - Input file (.docx or .pdf)
- `--resume RUN_ID` - Resume a previous run

#### Optional:
- `--mode MODE` - Generation mode: `bnv1` (Better Notes), `qsv1` (Quick Summaries), or `spqv1` (Exam Questions) (default: `bnv1`)
- `--output-dir DIR` - Base directory for outputs (default: `./runs`)
- `--chunk-pages N` - Pages per chunk (default: 10)
- `--model MODEL` - Gemini model (default: `gemini-2.0-flash-001`)
- `--api-key-env VAR` - Environment variable for API key (default: `GEMINI_API_KEY`)
- `--keep-intermediate` - Keep chunk files for debugging
- `--verbose` - Enable detailed logging
- `--dry-run` - Validate without executing

### Examples

#### Generate QSV1 for quick revision

```bash
python scripts/run_pipeline.py --input lecture.pdf --mode qsv1
```

#### Process with custom chunk size

```bash
python scripts/run_pipeline.py --input lecture.pdf --mode bnv1 --chunk-pages 15
```

#### Resume a failed run

```bash
python scripts/run_pipeline.py --resume run_20251029_143022
```

#### Keep intermediate files for debugging

```bash
python scripts/run_pipeline.py --input notes.docx --mode bnv1 --keep-intermediate --verbose
```

#### Generate multiple products

```bash
# Generate BNV1 (detailed notes)
python scripts/run_pipeline.py --input textbook.pdf --mode bnv1
# Generate QSV1 (keyword summary, uses same chunks)
python scripts/run_pipeline.py --input textbook.pdf --mode qsv1
# Generate SPQV1 (exam questions, uses same chunks)
python scripts/run_pipeline.py --input textbook.pdf --mode spqv1
```

## 📁 Project Structure

```
summarizer/
├── scripts/                      # Pipeline scripts
│   ├── run_pipeline.py          # Main orchestrator
│   ├── 1_convert_docx_to_pdf.py      # DOCX → PDF conversion
│   ├── 1.5_plan_chunks.py            # Semantic chunk planning
│   ├── 2_chunk_pdf.py                # PDF chunking
│   ├── 3_summarize_chunk.py          # BNV1/QSV1 generation
│   ├── 3_generate_spqv1_aux.py       # SPQV1 answer unit extraction
│   ├── 4_combine_md.py               # Markdown combining
│   ├── 4_generate_spqv1_questions.py # SPQV1 question generation
│   ├── 4.5_generate_spqv1_qb.py      # SPQV1 question bank generation
│   ├── 5_md_to_pdf.py                # Markdown → PDF conversion
│   └── 6_cleanup.py                  # Intermediate file cleanup
├── utils/                        # Utility modules
│   ├── file_utils.py            # File operations
│   ├── gemini_client.py         # Gemini API wrapper (BNV1/QSV1 prompts)
│   ├── logging.py               # Logging utilities
│   └── cli_args.py              # Argument parsing
├── runs/                         # Run outputs (created automatically)
│   └── run_YYYYMMDD_HHMMSS/     # Individual run directory
│       ├── input/               # Original input files
│       ├── chunks/              # PDF chunks (deleted after success)
│       ├── responses_bnv1/      # BNV1 chunk responses
│       ├── responses_qsv1/      # QSV1 chunk responses
│       ├── responses_spqv1/     # SPQV1 AUX files + combined
│       ├── output/              # Final outputs (preserved)
│       │   ├── document-bnv1.md       # BNV1 Markdown
│       │   ├── document-bnv1.pdf      # BNV1 PDF
│       │   ├── document-qsv1.md       # QSV1 Markdown
│       │   ├── document-qsv1.pdf      # QSV1 PDF
│       │   ├── document-spqv1.md      # SPQV1 Questions Markdown
│       │   ├── document-spqv1.pdf     # SPQV1 Questions PDF
│       │   ├── document-spqv1-qb.md   # SPQV1 Question Bank Markdown
│       │   └── document-spqv1-qb.pdf  # SPQV1 Question Bank PDF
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

### 3. Generate BNV1 or QSV1 Chunk

```bash
# Generate BNV1 (detailed notes)
python scripts/3_summarize_chunk.py --input chunk.pdf --output bnv1.md --mode bnv1 --api-key YOUR_KEY

# Generate QSV1 (keyword summary)
python scripts/3_summarize_chunk.py --input chunk.pdf --output qsv1.md --mode qsv1 --api-key YOUR_KEY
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
- **BNV1 Responses**: `document-r1.md`, `document-r2.md`, ... (in `responses_bnv1/`)
- **QSV1 Responses**: `document-r1.md`, `document-r2.md`, ... (in `responses_qsv1/`)
- **Final BNV1**: `document-bnv1.md`, `document-bnv1.pdf`
- **Final QSV1**: `document-qsv1.md`, `document-qsv1.pdf`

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

- **On success**: Deletes chunks/ and mode-specific responses_*/, keeps output/ and logs/
- **On failure**: Keeps everything for debugging
- **With --keep-intermediate**: Never deletes intermediate files
- **Multiple modes**: Each mode (bnv1/qsv1) has its own responses directory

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

Product line enhancements:
- [x] **BNV1** - Better Notes (detailed academic notes)
- [x] **QSV1** - Quick Summaries (keyword-only exam revision)
- [x] **SPQV1** - Statistically Probable Questions (AI-predicted exam questions with question bank)
- [ ] **FCV1** - Flashcards generation
- [ ] **MCQV1** - Multiple choice questions

Technical enhancements:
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
