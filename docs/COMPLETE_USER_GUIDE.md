# 📘 AI Study Note Summarizer - Complete User Guide

**Version:** 2.0.0  
**Last Updated:** December 3, 2025  
**Status:** Production-Ready

---

## 📑 Table of Contents

1. [Overview](#overview)
2. [Product Modes](#product-modes)
3. [Installation & Setup](#installation--setup)
4. [Command-Line Interface](#command-line-interface)
5. [Usage Examples](#usage-examples)
6. [Firebase Cloud Storage Integration](#firebase-cloud-storage-integration)
7. [Output Structure](#output-structure)
8. [Advanced Features](#advanced-features)
9. [Troubleshooting](#troubleshooting)
10. [API Reference](#api-reference)

---

## Overview

The AI Study Note Summarizer is a production-grade Python pipeline that transforms educational documents (PDF, DOCX, PPT/PPTX) into multiple AI-generated study products. The system uses intelligent semantic chunking and Google's Gemini 2.0 Flash API to generate high-quality outputs optimized for exam preparation.

### Key Features

- ✅ **Multi-mode execution**: Generate 3+ products in ONE run (67% API reduction)
- ✅ **Semantic chunking**: Concept-aware boundaries using AI analysis
- ✅ **Professional PDFs**: XeLaTeX formatting via Pandoc
- ✅ **Firebase Storage**: Cloud upload with automatic cleanup
- ✅ **Resume capability**: Fault-tolerant with state persistence
- ✅ **JSON export**: Structured metadata and statistics
- ✅ **Cross-platform**: Windows, macOS, Linux support

### Architecture

```
Input Document (.pdf/.docx/.ppt/.pptx)
    ↓
Semantic Chunk Planning (AI-powered)
    ↓
PDF Chunking (5-12 pages per chunk, concept-aware)
    ↓
Parallel Mode Generation
    ├── BNV1: Detailed Academic Notes
    ├── QSV1: Ultra-Compressed Summaries
    └── SPQV1: Exam Questions + Question Bank
    ↓
Output Generation (MD, PDF, JSON)
    ↓
Optional: Firebase Upload + Local Cleanup
```

---

## Product Modes

### BNV1 (Better Notes Version 1)

**Purpose:** Comprehensive academic notes for deep understanding

**Output Format:**
- Detailed explanations with full context
- Code snippets and formulas preserved
- Examples and diagrams explained
- Section-based hierarchy with TOC
- "Quick Recap" at the end of each chunk

**Use Cases:**
- Initial exam preparation
- Understanding complex topics
- Creating comprehensive study materials
- Long-form revision sessions

**Content Structure:**
```markdown
# Document Title

## Table of Contents
1. Topic 1
2. Topic 2
...

---

## Topic 1: Operating System Fundamentals

### Definition
An operating system (OS) is system software that manages computer hardware...

### Key Components
- **Process Management**: Controls program execution...
- **Memory Management**: Allocates and deallocates memory...

### Example
```python
# Process scheduling example
def round_robin(processes, quantum):
    queue = deque(processes)
    ...
```

### Quick Recap
- OS manages hardware and software resources
- Key functions: process, memory, file management
- Scheduling algorithms optimize CPU utilization
```

**File Outputs:**
- `document-bnv1.md` - Markdown source
- `document-bnv1.pdf` - Professional PDF
- `document-bnv1.json` - Structured JSON with metadata

**Typical Size:** 60-80% of original document length

---

### QSV1 (Quick Summaries Version 1)

**Purpose:** Ultra-compressed keyword summaries for rapid recall

**Output Format:**
- Keyword-only bullet points (1-5 words per point)
- Micro-explanations (under 15 words)
- NO examples, code, or detailed explanations
- Preserves original topic structure

**Use Cases:**
- Last-minute exam cramming
- Quick topic review before tests
- Memory triggers for known material
- Flash-card creation source

**Content Structure:**
```markdown
## Operating System Fundamentals

- OS Definition — system software managing hardware/software
- Process Management — controls program execution and scheduling
- Memory Management — allocates/deallocates RAM efficiently
- File Systems — organizes and stores data on disk
- CPU Scheduling — determines which process runs next
- Deadlock — circular wait for resources, requires prevention
```

**File Outputs:**
- `document-qsv1.md` - Markdown source
- `document-qsv1.pdf` - Professional PDF
- `document-qsv1.json` - Structured JSON with metadata

**Typical Size:** 15-25% of original document length

---

### SPQV1 (Statistically Probable Questions Version 1)

**Purpose:** AI-predicted exam questions with research-backed scoring

**Output Format:**
- **Filtered Questions (15-25)**: High-probability exam questions
- **Question Bank (30-50)**: All extracted topics with scores
- Detailed solutions with step-by-step explanations
- 10-mark and 5-mark questions
- Alternate phrasings for each question

**Use Cases:**
- Exam prediction and preparation
- Practice question generation
- Topic prioritization for revision
- Identifying high-value study areas

**Scoring Metrics (10 dimensions, 0-1 scale):**

1. **concept_weight**: How fundamental/core the concept is
2. **content_density**: Information richness required for answer
3. **dependency_weight**: Prerequisite for other topics
4. **diagram_relevance**: Visual explanation importance
5. **explanation_length_score**: Expected answer complexity
6. **past_paper_signal**: Historical exam frequency
7. **stability_score**: How canonical/standard the topic is
8. **fanout_score**: Enables understanding of other topics
9. **instructor_emphasis_score**: Attention in source material
10. **bloom_taxonomy_level**: Cognitive level (remember → create)

**Content Structure:**

*Filtered Questions (`document-spqv1.md`):*
```markdown
# Statistically Probable Exam Questions

## Q001: Process State Model [10 marks]
**Question:** Explain the Process State Model with a labeled diagram.

**Solution:**
The process state model represents different states...

**Alternate Phrasings:**
- Describe the different states of a process and transitions
- Explain how processes move between states in an OS

**Prediction Metrics:**
- Concept Importance: 0.92
- Exam Friendliness: 0.86
- Composite Score: 0.87
```

*Question Bank (`document-spqv1-qb.md`):*
```markdown
# SPQV1 Question Bank - All Topics Ranked

## Topic T001: Process State Model
**Composite Score:** 0.87 (HIGH PRIORITY)

### Detailed Metrics:
- Concept Weight: 0.92
- Content Density: 0.88
- Past Paper Signal: 0.85
...

### Recommended Questions:
1. [10m] Explain the Process State Model...
2. [5m] List and define the five process states
```

**File Outputs:**
- `document-spqv1.md` - Filtered questions (15-25)
- `document-spqv1.pdf` - Filtered questions PDF
- `document-spqv1-qb.md` - Full question bank (30-50 topics)
- `document-spqv1-qb.pdf` - Question bank PDF
- `document-spqv1.json` - All topics with full metrics

**Typical Output:**
- Filtered: 15-25 high-confidence questions
- Question Bank: 30-50 ranked topics

---

## Installation & Setup

### System Requirements

- **Python:** 3.8 or higher
- **Operating System:** Windows 10+, macOS 10.15+, or Linux (Ubuntu 20.04+)
- **RAM:** 4 GB minimum, 8 GB recommended
- **Disk Space:** 500 MB for dependencies, 1-2 GB per document processed
- **Internet:** Required for Gemini API calls

### Step 1: Clone Repository

```bash
git clone https://github.com/yourusername/summarizer.git
cd summarizer
```

### Step 2: Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate
```

### Step 3: Install Dependencies

```bash
# Install Python packages
pip install -r requirements.txt
```

**Core Dependencies:**
- `google-generativeai>=0.3.0` - Gemini API client
- `pypdf>=3.17.0` - PDF manipulation
- `python-dotenv>=1.0.0` - Environment variables
- `pypandoc>=1.12` - Markdown to PDF conversion
- `firebase-admin>=7.1.0` - Firebase Storage (optional)

**Platform-Specific:**
- Windows/Mac: `docx2pdf` (DOCX conversion)
- Linux: LibreOffice via subprocess

### Step 4: Get Gemini API Key

1. Visit [Google AI Studio](https://makersuite.google.com/app/apikey)
2. Click "Create API Key"
3. Copy the generated key

### Step 5: Configure Environment

```bash
# Copy template
cp .env.example .env

# Edit .env file
nano .env
```

**Required Configuration:**
```bash
# Gemini API (REQUIRED)
GEMINI_API_KEY=your_actual_api_key_here

# Firebase Storage (OPTIONAL - for cloud upload)
ENABLE_FIREBASE_STORAGE=false
FIREBASE_CREDENTIALS_PATH=./path/to/credentials.json
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app
```

### Step 6: Install External Tools (Optional)

**For Best PDF Quality (Recommended):**

Install Pandoc + XeLaTeX:

```bash
# Windows (using Chocolatey)
choco install pandoc miktex

# macOS
brew install pandoc
brew install --cask mactex

# Linux (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install pandoc texlive-xetex texlive-fonts-recommended
```

**For DOCX Conversion (Linux only):**

```bash
# Ubuntu/Debian
sudo apt-get install libreoffice

# Fedora
sudo dnf install libreoffice

# Arch
sudo pacman -S libreoffice
```

### Step 7: Verify Installation

```bash
# Test API key
python -c "import os; from dotenv import load_dotenv; load_dotenv(); print('API Key:', os.getenv('GEMINI_API_KEY')[:10] + '...')"

# Test imports
python -c "import google.generativeai as genai; from pypdf import PdfReader; print('All dependencies OK!')"

# Dry run
python scripts/run_pipeline.py --input sample.pdf --dry-run
```

---

## Command-Line Interface

### Main Pipeline Command

```bash
python scripts/run_pipeline.py [OPTIONS]
```

### Required Arguments (One Required)

| Argument | Type | Description |
|----------|------|-------------|
| `--input FILE` | Path | Input document (.pdf, .docx, .ppt, .pptx) |
| `--resume RUN_ID` | String | Resume interrupted run by ID |

### Mode Selection

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--modes MODE [MODE ...]` | List | `['bnv1', 'qsv1', 'spqv1']` | Space-separated modes to generate |
| `--mode MODE` | String | `'bnv1'` | *(Deprecated)* Single mode (use --modes) |

**Valid Modes:**
- `bnv1` - Better Notes Version 1
- `qsv1` - Quick Summaries Version 1
- `spqv1` - Statistically Probable Questions Version 1
- `all` - Generate all three modes (equivalent to `--modes bnv1 qsv1 spqv1`)

### Output Configuration

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--output-dir DIR` | Path | `./runs` | Base directory for all runs |
| `--chunk-pages N` | Integer | `10` | Pages per chunk (used as fallback for semantic chunking) |

### API Configuration

| Argument | Type | Default | Description |
|----------|------|---------|-------------|
| `--model MODEL` | String | `gemini-2.0-flash-001` | Gemini model to use |
| `--api-key-env VAR` | String | `GEMINI_API_KEY` | Environment variable containing API key |
| `--api-delay SECONDS` | Float | `2.0` | Delay between API requests (rate limiting) |

**Available Models:**
- `gemini-2.0-flash-001` - Fast, cost-effective (recommended)
- `gemini-1.5-flash` - Previous generation
- `gemini-1.5-pro` - Higher quality, slower

### Logging & Debugging

| Argument | Type | Description |
|----------|------|-------------|
| `--verbose` / `-v` | Flag | Enable DEBUG-level logging |
| `--quiet` / `-q` | Flag | Suppress all output except errors |
| `--progress` | Flag | *(Future)* Show progress bars |

### Behavior Flags

| Argument | Type | Description |
|----------|------|-------------|
| `--keep-intermediate` | Flag | Preserve chunks and responses after success |
| `--dry-run` | Flag | Validate inputs without executing |

### Firebase Storage Integration

| Argument | Type | Required | Description |
|----------|------|----------|-------------|
| `--firebase-mode` | Flag | - | Enable Firebase upload after completion |
| `--course-id ID` | String | Yes (if --firebase-mode) | Course identifier |
| `--exam-id ID` | Choice | Yes (if --firebase-mode) | Exam type: `ia1`, `ia2`, or `see` |
| `--document-id ID` | String | No | Document identifier (defaults to filename) |
| `--delete-after-upload` | Flag | - | Delete local files after successful upload |

**Firebase Path Structure:**
```
courses/<course-id>/<exam-id>/<document-id>/
├── original/          (input files)
├── bnv1/             (BNV1 outputs)
├── qsv1/             (QSV1 outputs)
├── spqv1/            (SPQV1 outputs)
├── logs/             (pipeline logs)
└── metadata.json     (run information)
```

### Individual Script Arguments

Each pipeline step can be run independently. See [API Reference](#api-reference) for details.

---

## Usage Examples

### Basic Examples

#### 1. Generate All Modes (Recommended)

```bash
python scripts/run_pipeline.py \
  --input "Operating Systems Notes.pdf" \
  --modes all
```

**Output:**
- `runs/run_20251203_143022/bnv1/output/Operating_Systems_Notes-bnv1.{md,pdf,json}`
- `runs/run_20251203_143022/qsv1/output/Operating_Systems_Notes-qsv1.{md,pdf,json}`
- `runs/run_20251203_143022/spqv1/output/Operating_Systems_Notes-spqv1.{md,pdf,json}`
- `runs/run_20251203_143022/spqv1/output/Operating_Systems_Notes-spqv1-qb.{md,pdf,json}`

#### 2. Generate Specific Modes

```bash
# Only BNV1 and QSV1
python scripts/run_pipeline.py \
  --input lecture.pdf \
  --modes bnv1 qsv1

# Only SPQV1
python scripts/run_pipeline.py \
  --input exam_prep.pdf \
  --modes spqv1
```

#### 3. Process DOCX File

```bash
python scripts/run_pipeline.py \
  --input "Chapter 3 Notes.docx" \
  --modes all
```

#### 4. Process PowerPoint

```bash
python scripts/run_pipeline.py \
  --input "Lecture Slides.pptx" \
  --modes bnv1
```

### Advanced Examples

#### 5. Custom Chunk Size

```bash
# Larger chunks (better for dense material)
python scripts/run_pipeline.py \
  --input textbook.pdf \
  --modes all \
  --chunk-pages 15

# Smaller chunks (better for fragmented content)
python scripts/run_pipeline.py \
  --input slides.pdf \
  --modes all \
  --chunk-pages 5
```

#### 6. Quiet Mode (For Automation)

```bash
# Only errors printed to console
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --quiet

# Capture exit code
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --quiet
echo "Exit code: $?"
```

#### 7. Keep Intermediate Files

```bash
# Preserve chunks and responses for inspection
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --keep-intermediate \
  --verbose
```

#### 8. Resume Failed Run

```bash
# Pipeline interrupted? Resume from last successful step
python scripts/run_pipeline.py \
  --resume run_20251203_143022

# Check what failed
cat runs/run_20251203_143022/pipeline_state.json
```

#### 9. Custom Model

```bash
# Use Gemini Pro for higher quality
python scripts/run_pipeline.py \
  --input complex_topic.pdf \
  --modes bnv1 \
  --model gemini-1.5-pro
```

#### 10. Firebase Upload with Cleanup

```bash
python scripts/run_pipeline.py \
  --input "OS-Unit-1.pdf" \
  --modes all \
  --firebase-mode \
  --course-id "CS301" \
  --exam-id "ia1" \
  --document-id "os-unit-1-notes" \
  --delete-after-upload
```

**What happens:**
1. Processes document through all modes
2. Uploads all outputs to Firebase Storage at:
   - `courses/CS301/ia1/os-unit-1-notes/bnv1/`
   - `courses/CS301/ia1/os-unit-1-notes/qsv1/`
   - `courses/CS301/ia1/os-unit-1-notes/spqv1/`
3. Deletes local `runs/run_*/` directory after successful upload

### Batch Processing Examples

#### 11. Process Multiple Files

```bash
# Bash script
for file in *.pdf; do
  echo "Processing $file..."
  python scripts/run_pipeline.py \
    --input "$file" \
    --modes all \
    --quiet
done
```

#### 12. Scheduled Processing (cron)

```bash
# Add to crontab (runs daily at 2 AM)
0 2 * * * cd /path/to/summarizer && \
  source venv/bin/activate && \
  python scripts/run_pipeline.py \
    --input /path/to/daily_lecture.pdf \
    --modes all \
    --firebase-mode \
    --course-id "CS101" \
    --exam-id "ia1" \
    --delete-after-upload >> logs/cron.log 2>&1
```

### Troubleshooting Examples

#### 13. Dry Run (Validate Setup)

```bash
python scripts/run_pipeline.py \
  --input test.pdf \
  --modes all \
  --dry-run

# Expected output:
# ✓ Input file exists
# ✓ API key configured
# ✓ Output directory writable
# ✓ Pandoc available
# ✓ All checks passed (dry run complete)
```

#### 14. Verbose Debugging

```bash
python scripts/run_pipeline.py \
  --input problematic.pdf \
  --modes bnv1 \
  --verbose \
  --keep-intermediate

# Then inspect logs
cat runs/run_*/logs/pipeline.log | grep ERROR
```

---

## Firebase Cloud Storage Integration

### Setup

1. **Create Firebase Project:**
   - Visit [Firebase Console](https://console.firebase.google.com/)
   - Create new project or use existing
   - Enable Cloud Storage

2. **Generate Service Account:**
   - Project Settings → Service Accounts
   - Generate new private key (JSON)
   - Save as `firebase-credentials.json` in project root

3. **Configure .env:**
```bash
ENABLE_FIREBASE_STORAGE=true
FIREBASE_CREDENTIALS_PATH=./firebase-credentials.json
FIREBASE_STORAGE_BUCKET=your-project.firebasestorage.app
```

### Usage

#### Upload During Pipeline Run

```bash
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --firebase-mode \
  --course-id "CS101" \
  --exam-id "ia1" \
  --document-id "custom-name"
```

#### Standalone Upload (Re-upload Existing Run)

```bash
python scripts/7_upload_to_cloud.py \
  --run-dir runs/run_20251203_143022 \
  --course-id "CS101" \
  --exam-id "ia1" \
  --document-id "os-notes" \
  --base-name "Operating_Systems_Notes" \
  --modes bnv1 qsv1 spqv1 \
  --verbose
```

### Cloud Storage Structure

```
courses/
└── CS101/                          (course_id)
    ├── ia1/                        (exam_id: Internal Assessment 1)
    │   └── os-unit-1/              (document_id)
    │       ├── original/
    │       │   ├── OS-Unit-1.pdf
    │       │   └── OS-Unit-1.docx
    │       ├── bnv1/
    │       │   ├── os-unit-1-bnv1.md
    │       │   ├── os-unit-1-bnv1.pdf
    │       │   └── os-unit-1-bnv1.json
    │       ├── qsv1/
    │       │   ├── os-unit-1-qsv1.md
    │       │   ├── os-unit-1-qsv1.pdf
    │       │   └── os-unit-1-qsv1.json
    │       ├── spqv1/
    │       │   ├── os-unit-1-spqv1.md
    │       │   ├── os-unit-1-spqv1.pdf
    │       │   ├── os-unit-1-spqv1.json
    │       │   ├── os-unit-1-spqv1-qb.md
    │       │   ├── os-unit-1-spqv1-qb.pdf
    │       │   └── os-unit-1-spqv1-qb.json
    │       ├── logs/
    │       │   └── pipeline-run_20251203_143022.log
    │       └── metadata.json
    ├── ia2/                        (Internal Assessment 2)
    └── see/                        (Semester End Exam)
```

### Firebase CLI Arguments

| Argument | Required | Description |
|----------|----------|-------------|
| `--run-dir DIR` | Yes | Local run directory to upload |
| `--course-id ID` | Yes | Course identifier (e.g., "CS101", "MATH201") |
| `--exam-id ID` | Yes | Exam type: `ia1`, `ia2`, or `see` |
| `--document-id ID` | Yes | Document identifier (used in cloud paths) |
| `--base-name NAME` | No | Local filename base (defaults to document-id) |
| `--modes MODE [...]` | Yes | Modes to upload (e.g., bnv1 qsv1 spqv1) |
| `--delete-local` | No | Delete local directory after upload |
| `--make-public` | No | Make uploaded files publicly accessible |
| `--verbose` / `-v` | No | Enable detailed logging |

### Metadata Generated

Each upload creates a `metadata.json` with:

```json
{
  "document_id": "os-unit-1",
  "course_id": "CS101",
  "exam_id": "ia1",
  "upload_timestamp": "2025-12-03T14:30:22.123456",
  "products": {
    "bnv1": {
      "status": "completed",
      "generated_at": "2025-12-03T14:28:15.789012",
      "model": "gemini-2.0-flash-001",
      "files": {
        "md": {
          "cloud_path": "courses/CS101/ia1/os-unit-1/bnv1/os-unit-1-bnv1.md",
          "url": "https://storage.googleapis.com/...",
          "size_bytes": 28450
        },
        "pdf": {...},
        "json": {...}
      },
      "statistics": {
        "generation_time_seconds": 45.2,
        "total_chunks": 3,
        "total_sections": 12
      }
    },
    "qsv1": {...},
    "spqv1": {...}
  },
  "original_filename": "Operating Systems Notes.pdf",
  "file_size_bytes": 1245789,
  "page_count": 35,
  "pipeline_version": "2.0.0",
  "tags": []
}
```

---

## Output Structure

### Run Directory Layout

```
runs/
└── run_20251203_143022/           # Timestamped run ID
    ├── input/                     # Original input files (preserved)
    │   ├── document.pdf
    │   └── document.docx
    ├── preprocessing/             # Preprocessing outputs
    │   └── chunks/                # PDF chunks (deleted on success)
    │       ├── document-c1.pdf
    │       ├── document-c2.pdf
    │       ├── document-c3.pdf
    │       ├── document-manifest.json
    │       └── document-chunk-plan.json
    ├── bnv1/                      # BNV1 mode outputs
    │   ├── responses/             # Per-chunk responses (deleted on success)
    │   │   ├── document-r1.md
    │   │   ├── document-r2.md
    │   │   └── document-r3.md
    │   └── output/                # Final outputs (preserved)
    │       ├── document-bnv1.md
    │       ├── document-bnv1.pdf
    │       └── document-bnv1.json
    ├── qsv1/                      # QSV1 mode outputs
    │   ├── responses/
    │   └── output/
    │       ├── document-qsv1.md
    │       ├── document-qsv1.pdf
    │       └── document-qsv1.json
    ├── spqv1/                     # SPQV1 mode outputs
    │   ├── responses/             # AUX files + combined
    │   │   ├── document-aux-c1.json
    │   │   ├── document-aux-c2.json
    │   │   ├── document-aux-c3.json
    │   │   └── document-aux-combined.json
    │   └── output/
    │       ├── document-spqv1.md        # Filtered questions
    │       ├── document-spqv1.pdf
    │       ├── document-spqv1.json
    │       ├── document-spqv1-qb.md     # Full question bank
    │       ├── document-spqv1-qb.pdf
    │       └── document-spqv1-qb.json
    ├── logs/                      # Execution logs (preserved)
    │   └── pipeline.log
    ├── metadata.json              # Run metadata
    └── pipeline_state.json        # State for resume
```

### File Naming Conventions

| Pattern | Description | Example |
|---------|-------------|---------|
| `{base}-c{N}.pdf` | PDF chunks | `lecture-c1.pdf` |
| `{base}-r{N}.md` | Mode responses | `lecture-r2.md` |
| `{base}-{mode}.md` | Final markdown | `lecture-bnv1.md` |
| `{base}-{mode}.pdf` | Final PDF | `lecture-qsv1.pdf` |
| `{base}-{mode}.json` | Structured JSON | `lecture-spqv1.json` |
| `{base}-{mode}-qb.{ext}` | SPQV1 question bank | `lecture-spqv1-qb.pdf` |

### JSON Structure

All modes generate structured JSON:

```json
{
  "metadata": {
    "document_title": "Operating Systems Notes",
    "mode": "bnv1",
    "generation_model": "gemini-2.0-flash-001",
    "generation_timestamp": "2025-12-03T14:30:22.123456",
    "chunk_count": 3,
    "total_sections": 12,
    "word_count": 8450
  },
  "sections": [
    {
      "id": "section-1",
      "title": "Process Management",
      "level": 2,
      "content": "Detailed markdown content...",
      "subsections": [...]
    }
  ],
  "statistics": {
    "generation_time_seconds": 45.2,
    "tokens_used": 12500,
    "api_calls": 3
  }
}
```

---

## Advanced Features

### Semantic Chunking

The pipeline uses AI-powered semantic analysis to determine chunk boundaries:

**Step 1: Document Analysis**
```bash
# Automatic (part of pipeline)
python scripts/1.5_plan_chunks.py \
  --input document.pdf \
  --output chunk-plan.json \
  --fallback-pages 10
```

**Chunk Plan Format:**
```json
{
  "method": "semantic",
  "total_pages": 35,
  "suggested_chunks": [
    {
      "chunk_id": 1,
      "start_page": 1,
      "end_page": 7,
      "topic": "Introduction & Process Concepts",
      "rationale": "Self-contained foundational unit"
    },
    {
      "chunk_id": 2,
      "start_page": 8,
      "end_page": 15,
      "topic": "CPU Scheduling Algorithms",
      "rationale": "Complete algorithmic coverage"
    }
  ]
}
```

**Benefits:**
- No mid-topic splits
- Better context preservation
- Improved AI generation quality
- More coherent final output

### Resume Capability

The pipeline tracks state for fault tolerance:

**View State:**
```bash
cat runs/run_20251203_143022/pipeline_state.json
```

**State File:**
```json
{
  "prepare_input": {
    "status": "SUCCESS",
    "input_file": "./runs/run_20251203_143022/input/document.pdf",
    "base_name": "document"
  },
  "plan_chunks": {
    "status": "SUCCESS",
    "num_chunks": 3
  },
  "chunk_pdf": {
    "status": "SUCCESS",
    "num_chunks": 3
  },
  "generate_bnv1_chunks": {
    "status": "IN_PROGRESS",
    "successful": 2,
    "failed": 0
  }
}
```

**Resume:**
```bash
python scripts/run_pipeline.py --resume run_20251203_143022
```

### Multi-Mode Optimization

When generating multiple modes, the pipeline shares preprocessing:

**Performance Gains:**
```
Single Mode:    Input → Prep → BNV1 → Output
                (100 seconds total)

Multi-Mode:     Input → Prep → BNV1 →┐
                               QSV1  ├→ Output
                               SPQV1 ┘
                (165 seconds total for 3 modes)
                
Savings: 67% reduction in prep overhead
         44% faster than 3 separate runs
```

### Error Handling

The pipeline includes comprehensive error handling:

**Automatic Retry (API Failures):**
- 3 attempts with exponential backoff (1s, 4s, 10s)
- Handles rate limiting (429 errors)
- Transient network errors

**Validation:**
- Disk space checks before starting
- PDF integrity validation
- API key verification
- Output directory permissions

**Recovery:**
- State preservation on failure
- Partial progress saved
- Resume from last successful step

---

## Troubleshooting

### Common Issues

#### 1. API Key Errors

**Error:**
```
Error: API key not provided. Set GEMINI_API_KEY environment variable
```

**Solutions:**
```bash
# Check .env exists
ls -la .env

# Verify key is set
python -c "import os; from dotenv import load_dotenv; load_dotenv(); print(os.getenv('GEMINI_API_KEY'))"

# Regenerate key at https://makersuite.google.com/app/apikey
```

#### 2. Rate Limiting

**Error:**
```
Error 429: Resource exhausted (quota)
```

**Solutions:**
```bash
# Increase delay between requests
python scripts/run_pipeline.py \
  --input document.pdf \
  --modes all \
  --api-delay 5.0

# Resume after waiting
python scripts/run_pipeline.py --resume run_ID
```

#### 3. PDF Conversion Failures

**Error:**
```
Error: All conversion methods failed
```

**Solutions:**
```bash
# Install Pandoc (best quality)
# Windows
choco install pandoc

# macOS
brew install pandoc

# Linux
sudo apt-get install pandoc texlive-xetex

# Or use alternative converters
pip install weasyprint  # Pure Python fallback
```

#### 4. DOCX Conversion Failures (Linux)

**Error:**
```
Error: docx2pdf not available (Windows/Mac only)
```

**Solution:**
```bash
# Install LibreOffice
sudo apt-get install libreoffice

# Verify installation
libreoffice --version
```

#### 5. Out of Memory

**Error:**
```
MemoryError: Cannot allocate memory
```

**Solutions:**
```bash
# Reduce chunk size
python scripts/run_pipeline.py \
  --input large_document.pdf \
  --modes bnv1 \
  --chunk-pages 5

# Process one mode at a time
python scripts/run_pipeline.py --input document.pdf --modes bnv1
python scripts/run_pipeline.py --input document.pdf --modes qsv1
```

#### 6. Firebase Upload Failures

**Error:**
```
ERROR - Failed to delete local files: [WinError 32] The process cannot 
access the file because it is being used by another process
```

**Solution:**
- This was fixed in v2.0.0
- Update to latest version
- Logger handlers now closed before cleanup

#### 7. Resume Not Working

**Error:**
```
Error: Run directory not found: runs/run_20251203_143022
```

**Solutions:**
```bash
# List available runs
ls -lt runs/ | head -10

# Verify correct run ID
cat runs/run_*/pipeline_state.json

# Use full path if needed
python scripts/run_pipeline.py --resume ./runs/run_20251203_143022
```

### Debug Workflows

#### Full Debug Mode

```bash
python scripts/run_pipeline.py \
  --input problematic.pdf \
  --modes bnv1 \
  --verbose \
  --keep-intermediate

# Inspect logs
cat runs/run_*/logs/pipeline.log

# Check state
cat runs/run_*/pipeline_state.json

# Verify chunks
ls -lh runs/run_*/preprocessing/chunks/

# Check responses
ls -lh runs/run_*/bnv1/responses/
```

#### API Testing

```bash
# Test single chunk
python scripts/3_summarize_chunk.py \
  --input test-chunk.pdf \
  --output test-output.md \
  --mode bnv1

# Verify API key works
python -c "
import google.generativeai as genai
import os
from dotenv import load_dotenv
load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
print('Models:', [m.name for m in genai.list_models()])
"
```

#### Component Testing

```bash
# Test DOCX conversion
python scripts/1_convert_docx_to_pdf.py \
  --input test.docx \
  --output test.pdf

# Test PDF chunking
python scripts/2_chunk_pdf.py \
  --input test.pdf \
  --output-dir ./test-chunks \
  --chunk-pages 5

# Test Markdown combination
python scripts/4_combine_md.py \
  --input-dir ./responses \
  --output combined.md \
  --base-name test

# Test PDF generation
python scripts/5_md_to_pdf.py \
  --input test.md \
  --output test.pdf
```

---

## API Reference

### Individual Scripts

Each pipeline step can be executed independently:

#### 1. DOCX/PPT to PDF Conversion

**Script:** `scripts/1_convert_docx_to_pdf.py`

```bash
python scripts/1_convert_docx_to_pdf.py --input INPUT --output OUTPUT
```

**Arguments:**
- `--input FILE` *(required)* - Input file (.docx, .ppt, .pptx)
- `--output FILE` *(required)* - Output PDF path

**Methods Tried (in order):**
1. `docx2pdf` (Windows/Mac)
2. LibreOffice subprocess (Linux)

**Exit Codes:**
- `0` - Success
- `1` - Conversion failed

---

#### 1.5. Semantic Chunk Planning

**Script:** `scripts/1.5_plan_chunks.py`

```bash
python scripts/1.5_plan_chunks.py --input INPUT --output OUTPUT [OPTIONS]
```

**Arguments:**
- `--input FILE` *(required)* - Input PDF
- `--output FILE` *(required)* - Output JSON plan
- `--fallback-pages N` *(default: 10)* - Pages per chunk if AI fails

**Output Format:**
```json
{
  "method": "semantic",
  "total_pages": 35,
  "suggested_chunks": [
    {"chunk_id": 1, "start_page": 1, "end_page": 7, "topic": "..."}
  ]
}
```

---

#### 2. PDF Chunking

**Script:** `scripts/2_chunk_pdf.py`

```bash
python scripts/2_chunk_pdf.py --input INPUT --output-dir DIR [OPTIONS]
```

**Arguments:**
- `--input FILE` *(required)* - Input PDF
- `--output-dir DIR` *(required)* - Output directory for chunks
- `--chunk-pages N` *(default: 10)* - Pages per chunk (if no plan)
- `--chunk-plan FILE` - JSON plan from semantic analysis

**Outputs:**
- `{base}-c1.pdf`, `{base}-c2.pdf`, ...
- `{base}-manifest.json` (chunk metadata)

---

#### 3. BNV1/QSV1 Generation

**Script:** `scripts/3_summarize_chunk.py`

```bash
python scripts/3_summarize_chunk.py --input INPUT --output OUTPUT [OPTIONS]
```

**Arguments:**
- `--input FILE` *(required)* - Input PDF chunk
- `--output FILE` *(required)* - Output markdown
- `--model MODEL` *(default: gemini-2.0-flash-001)* - Gemini model
- `--mode MODE` *(default: bnv1)* - Generation mode: `bnv1`, `qsv1`, or `spqv1`

**Environment:**
- Requires `GEMINI_API_KEY` in environment

---

#### 3. SPQV1 AUX Extraction

**Script:** `scripts/3_generate_spqv1_aux.py`

```bash
python scripts/3_generate_spqv1_aux.py --input INPUT --output OUTPUT [OPTIONS]
```

**Arguments:**
- `--input FILE` *(required)* - Input PDF chunk
- `--output FILE` *(required)* - Output JSON (AUX)
- `--chunk-index N` *(required)* - Chunk number
- `--total-chunks N` *(required)* - Total chunks in document

**Output:** JSON with topics and 10-metric scoring

---

#### 4. Markdown Combining

**Script:** `scripts/4_combine_md.py`

```bash
python scripts/4_combine_md.py --input-dir DIR --output OUTPUT --base-name NAME
```

**Arguments:**
- `--input-dir DIR` *(required)* - Directory with response files
- `--output FILE` *(required)* - Output combined markdown
- `--base-name NAME` *(required)* - Base filename pattern

**Features:**
- Generates table of contents
- Deduplicates headings
- Removes Gemini artifacts

---

#### 4. SPQV1 Question Generation

**Script:** `scripts/4_generate_spqv1_questions.py`

```bash
python scripts/4_generate_spqv1_questions.py --aux-combined FILE --output OUTPUT [OPTIONS]
```

**Arguments:**
- `--aux-combined FILE` *(required)* - Combined AUX JSON
- `--output FILE` *(required)* - Output questions markdown
- `--target-questions N` *(default: 20)* - Target question count
- `--min-composite-score SCORE` *(default: 0.65)* - Minimum score threshold

---

#### 4.5. SPQV1 Question Bank Generation

**Script:** `scripts/4.5_generate_spqv1_qb.py`

```bash
python scripts/4.5_generate_spqv1_qb.py --aux-combined FILE --output OUTPUT
```

**Arguments:**
- `--aux-combined FILE` *(required)* - Combined AUX JSON
- `--output FILE` *(required)* - Output question bank markdown

**Output:** All topics ranked with full metrics

---

#### 4.5. JSON Export

**Script:** `scripts/4.5_export_json.py`

```bash
python scripts/4.5_export_json.py --input INPUT --output OUTPUT [OPTIONS]
```

**Arguments:**
- `--input FILE` *(required)* - Input markdown file
- `--output FILE` *(required)* - Output JSON file
- `--mode MODE` *(required)* - Mode: bnv1, qsv1, or spqv1
- `--manifest FILE` - Chunk manifest (for statistics)

---

#### 5. Markdown to PDF

**Script:** `scripts/5_md_to_pdf.py`

```bash
python scripts/5_md_to_pdf.py --input INPUT --output OUTPUT
```

**Arguments:**
- `--input FILE` *(required)* - Input markdown
- `--output FILE` *(required)* - Output PDF

**Methods Tried (in order):**
1. `pypandoc` + Pandoc + XeLaTeX (best quality)
2. `weasyprint` (pure Python)
3. `pdfkit` + wkhtmltopdf

---

#### 6. Cleanup

**Script:** `scripts/6_cleanup.py`

```bash
python scripts/6_cleanup.py --run-dir DIR [OPTIONS]
```

**Arguments:**
- `--run-dir DIR` *(required)* - Run directory to clean
- `--success` - Pipeline succeeded (safe to delete)
- `--keep-intermediate` - Keep files even on success

**Deletes (on success):**
- `preprocessing/chunks/`
- `{mode}/responses/` for all modes

**Preserves:**
- `input/`
- `{mode}/output/` for all modes
- `logs/`
- `metadata.json`
- `pipeline_state.json`

---

#### 7. Firebase Upload

**Script:** `scripts/7_upload_to_cloud.py`

```bash
python scripts/7_upload_to_cloud.py --run-dir DIR --course-id ID --exam-id ID --document-id ID --base-name NAME --modes MODE [MODE ...]  [OPTIONS]
```

**Arguments:**
- `--run-dir DIR` *(required)* - Run directory to upload
- `--course-id ID` *(required)* - Course identifier
- `--exam-id ID` *(required)* - Exam: ia1, ia2, see
- `--document-id ID` *(required)* - Document identifier (cloud paths)
- `--base-name NAME` - Local filename base
- `--modes MODE [...]` *(required)* - Modes to upload
- `--delete-local` - Delete local files after upload
- `--make-public` - Make files publicly accessible
- `--verbose` / `-v` - Detailed logging

**Environment:**
- Requires Firebase configuration in `.env`

---

### Exit Codes

All scripts follow standard exit code conventions:

| Code | Meaning |
|------|---------|
| `0` | Success |
| `1` | General error |
| `2` | Invalid arguments |
| `3` | File not found |
| `4` | API error |
| `5` | Conversion error |

---

## Appendix

### Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GEMINI_API_KEY` | Yes | - | Google Gemini API key |
| `ENABLE_FIREBASE_STORAGE` | No | `false` | Enable Firebase upload |
| `FIREBASE_CREDENTIALS_PATH` | No | - | Path to Firebase JSON credentials |
| `FIREBASE_STORAGE_BUCKET` | No | - | Firebase storage bucket name |

### File Size Estimates

**Input:** 50-page PDF (5 MB)

**Outputs:**
- BNV1 MD: ~150 KB
- BNV1 PDF: ~300 KB
- QSV1 MD: ~40 KB
- QSV1 PDF: ~80 KB
- SPQV1 MD: ~200 KB
- SPQV1 PDF: ~400 KB
- SPQV1-QB MD: ~300 KB
- SPQV1-QB PDF: ~600 KB
- JSON files: ~100 KB each
- Logs: ~50 KB

**Total:** ~2.5 MB for all modes

### Processing Time Estimates

**50-page PDF, 5 chunks:**

| Mode | Time (seconds) |
|------|----------------|
| Input Prep | 10 |
| Semantic Planning | 15 |
| Chunking | 5 |
| BNV1 Generation | 60 (12s/chunk) |
| QSV1 Generation | 40 (8s/chunk) |
| SPQV1 Generation | 80 (16s/chunk) |
| Combining | 5 |
| PDF Conversion | 10 |
| Cleanup | 2 |
| **Total (All Modes)** | **227 seconds (~4 min)** |

**Multi-mode vs Sequential:**
- All modes together: ~227s
- Three separate runs: ~405s (3 × 135s)
- **Savings: 44%**

### Model Comparison

| Model | Speed | Quality | Cost | Best For |
|-------|-------|---------|------|----------|
| gemini-2.0-flash-001 | ⭐⭐⭐ | ⭐⭐⭐ | $ | General use (recommended) |
| gemini-1.5-flash | ⭐⭐ | ⭐⭐ | $ | Budget |
| gemini-1.5-pro | ⭐ | ⭐⭐⭐⭐ | $$$ | Complex material |

### Support Resources

- **Documentation:** `docs/` directory
- **Issues:** GitHub Issues
- **Logs:** `runs/run_*/logs/pipeline.log`
- **State:** `runs/run_*/pipeline_state.json`

---

**End of Complete User Guide**

*For developer documentation, see [DEV_REFERENCE.md](DEV_REFERENCE.md)*  
*For API integration, see [FIREBASE_INTEGRATION.md](FIREBASE_INTEGRATION.md)*  
*For troubleshooting, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md) (if exists)*
