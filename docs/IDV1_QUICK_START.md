# IDV1 (Illustration Delineation Version 1) - Quick Start Guide

## What is IDV1?

IDV1 is a new product mode in the AI Study Note Summarizer that generates **comprehensive illustrated study guides** from PDF lecture notes. Unlike BNV1/QSV1 which process text content, IDV1 focuses on **diagrams, illustrations, charts, and visual explanations**.

**IDV1 Output:** A PDF containing all diagrams from your notes with detailed, exam-ready explanations for each diagram.

---

## Key Features

- **Automatic Diagram Detection**: Uses Gemini vision API to identify educationally significant diagrams
- **High-Quality Image Extraction**: Extracts diagrams at 300 DPI for clarity
- **Exam-Focused Explanations**: Each diagram gets a structured explanation covering:
  - Overview and purpose
  - Component breakdown
  - Relationships/flow
  - Key concepts
  - Exam-relevant points
  - Common exam questions
- **Manual Mode Support**: Specify exact page numbers for scanned PDFs or when auto-detection fails

---

## Basic Usage

### Automatic Detection (Recommended)

```bash
python scripts/run_pipeline.py --input lecture_notes.pdf --mode idv1 --output-dir ./runs
```

This will:
1. Detect all diagrams in the PDF using Gemini vision
2. Extract each diagram as a PNG image
3. Generate detailed explanations for each diagram
4. Combine everything into `lecture_notes-idv1.pdf`

### Manual Page Specification

If auto-detection misses diagrams or you have a scanned PDF:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --diagram-pages "5,12,18-20" --output-dir ./runs
```

This manually specifies that diagrams are on pages 5, 12, 18, 19, and 20.

---

## Configuration Options

### Confidence Threshold

Control which diagrams are included based on detection confidence:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --min-diagram-confidence 0.85 --output-dir ./runs
```

- Default: `0.70` (70% confidence)
- Higher values = fewer but more certain diagrams
- Lower values = more diagrams but may include false positives

### Image Quality

Adjust extraction resolution:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --image-dpi 200 --output-dir ./runs
```

- Default: `300` DPI (print quality)
- `200` DPI = smaller files, still readable
- `150` DPI = minimum for simple diagrams

### API Rate Limiting

Control delay between API requests:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --api-delay 3.0 --output-dir ./runs
```

- Default: `2.0` seconds
- Increase if you hit rate limits
- Decrease if you have a paid API tier

---

## How IDV1 Works (Pipeline Architecture)

IDV1 follows a different pipeline than BNV1/QSV1/SPQV1 because it processes **diagrams** instead of **text chunks**:

### Step 1: Input Preparation
- Converts DOCX to PDF if needed
- Same as other modes

### Step 1.5: Diagram Detection
- **Automatic mode**: Uploads PDF to Gemini vision → detects all diagram pages with confidence scores
- **Manual mode**: Uses your page specification
- Outputs: `responses_idv1/<base>-diagram-manifest.json` with diagram metadata

### Step 2: Extract Diagrams
- Extracts each diagram page as PNG image using PyMuPDF
- Supports bounding-box extraction (if provided by Gemini)
- Outputs: `responses_idv1/<base>-d001.png`, `<base>-d002.png`, etc.

### Step 3: Explain Diagrams
- Uploads each diagram image to Gemini vision
- Generates structured, exam-focused explanation
- Outputs: `responses_idv1/<base>-d001.md`, `<base>-d002.md`, etc.

### Step 4: Combine into Structured Markdown
- Creates TOC with diagram titles and page numbers
- Embeds images with explanations
- Outputs: `output/<base>-idv1.md`

### Step 5: Convert to PDF
- Uses Pandoc + XeLaTeX for professional formatting
- Outputs: `output/<base>-idv1.pdf` ← **Final Product**

### Step 6: Cleanup
- Removes intermediate files (manifest, explanation markdowns)
- Keeps diagram images by default (useful for students)

---

## Output Structure

### Directory Layout

```
runs/run_20251120_143022/
├── input/
│   └── notes.pdf                           # Input file
├── responses_idv1/
│   ├── notes-diagram-manifest.json         # Diagram metadata (cleaned up)
│   ├── notes-d001.png                      # Diagram images (kept)
│   ├── notes-d001.md                       # Explanations (cleaned up)
│   ├── notes-d002.png
│   ├── notes-d002.md
│   └── ...
├── output/
│   ├── notes-idv1.md                       # Final markdown
│   └── notes-idv1.pdf                      # ← FINAL OUTPUT
└── logs/
    └── pipeline.log                        # Execution logs
```

### Final PDF Contents

```markdown
# IDV1: Illustrated Study Guide
## Lecture Notes

**Generated**: 2025-11-20 14:30
**Total Diagrams**: 12
**Source**: notes.pdf

---

## Table of Contents

1. [Process State Model (Page 5)](#d001)
2. [Memory Hierarchy (Page 12)](#d002)
...

---

## Diagram 1: Process State Model {#d001}

**Page**: 5 | **Type**: state-diagram | **Confidence**: 0.95

![Process State Model](../responses_idv1/notes-d001.png)

### Overview
This diagram illustrates the five states a process can be in...

### Components
1. **New**: Process is being created
2. **Ready**: Process is waiting to be assigned to CPU
...

### Key Exam Points
- State transitions are managed by the OS scheduler
- Only one process can be in Running state per CPU core
...

### Common Exam Questions
1. "Explain the process state model with a labeled diagram." (10 marks)
2. "Describe the transitions between process states." (5 marks)

---

## Diagram 2: Memory Hierarchy {#d002}
...
```

---

## Troubleshooting

### "No diagrams detected"

**Problem**: Gemini didn't find any diagrams in your PDF.

**Solutions**:
1. **Lower confidence threshold**: `--min-diagram-confidence 0.60`
2. **Use manual mode**: `--diagram-pages "5,12,18-20"`
3. **Check PDF**: Ensure diagrams are visible (not scanned as low-res images)

### "API rate limit exceeded"

**Problem**: Too many requests to Gemini API.

**Solutions**:
1. **Increase delay**: `--api-delay 5.0`
2. **Process fewer diagrams**: Use manual mode with specific pages
3. **Upgrade API tier**: Consider Gemini Pro for higher limits

### "Image quality is poor"

**Problem**: Extracted diagrams are blurry or pixelated.

**Solutions**:
1. **Increase DPI**: `--image-dpi 400`
2. **Check source PDF**: Ensure original PDF has high-quality diagrams
3. **Use manual bounding boxes**: Edit manifest JSON to specify precise regions

### "Explanation is incomplete"

**Problem**: Gemini didn't explain all diagram components.

**Solutions**:
1. **Check image quality**: Low-quality images may have unreadable text
2. **Add context**: If using manual mode, ensure surrounding text is visible
3. **Re-run specific diagram**: Delete explanation markdown and re-run pipeline (resumes automatically)

---

## Comparison with Other Modes

| Feature | BNV1 | QSV1 | SPQV1 | IDV1 |
|---------|------|------|-------|------|
| **Input** | Text content | Text content | Text content | Diagrams |
| **Output** | Detailed notes | Keywords | Questions | Illustrated guide |
| **Chunking** | Yes (5-12 pages) | Yes | Yes | No (per-diagram) |
| **Best For** | Comprehensive revision | Quick cramming | Exam prep | Visual learners |
| **API Calls** | 1 per chunk | 1 per chunk | 2 per chunk | 1 per diagram |
| **File Size** | Small (~500KB) | Small (~200KB) | Medium (~1MB) | Large (~5-20MB with images) |

---

## Advanced Usage

### Resume Failed Runs

If IDV1 pipeline fails mid-execution:

```bash
python scripts/run_pipeline.py --resume run_20251120_143022
```

IDV1 checks for existing outputs and skips completed steps:
- Already detected diagrams? Skips Step 1.5
- Already extracted images? Skips Step 2
- Already explained some diagrams? Skips those, continues with remaining

### Keep Intermediate Files

For debugging or manual inspection:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --keep-intermediate --output-dir ./runs
```

This preserves:
- Diagram manifest JSON
- Individual explanation markdowns
- Diagram images (kept by default anyway)

### Custom API Model

Use a different Gemini model:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --model gemini-1.5-pro-latest --output-dir ./runs
```

### Verbose Logging

See detailed execution logs:

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --verbose --output-dir ./runs
```

---

## Example Use Cases

### Scenario 1: Operating Systems Course
**Input**: 50-page PDF with 15 diagrams (state machines, memory layouts, scheduling algorithms)

```bash
python scripts/run_pipeline.py --input os_notes.pdf --mode idv1 --output-dir ./runs
```

**Output**: `os_notes-idv1.pdf` with 15 diagrams and detailed explanations (~8MB)

**Exam Prep**: Students can review each diagram with complete understanding before exam

---

### Scenario 2: Scanned Lecture Slides
**Input**: Scanned PDF where auto-detection fails

```bash
python scripts/run_pipeline.py --input slides.pdf --mode idv1 --diagram-pages "5,8,12,15-18,23" --output-dir ./runs
```

**Output**: `slides-idv1.pdf` with exactly 9 diagrams (pages 5, 8, 12, 15, 16, 17, 18, 23)

---

### Scenario 3: High-Quality Publication
**Input**: Need print-quality diagrams for study guide

```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --image-dpi 400 --min-diagram-confidence 0.90 --output-dir ./runs
```

**Output**: High-res diagrams with only highly confident detections

---

## API Cost Estimation

IDV1 uses Gemini vision API for:
1. **Diagram detection** (1 call per PDF)
2. **Diagram explanation** (1 call per diagram)

**Example Costs** (Gemini 2.0 Flash free tier):
- 50-page PDF with 15 diagrams:
  - Detection: 1 call (~50 pages = ~150,000 tokens)
  - Explanations: 15 calls (~500 tokens each = 7,500 tokens total)
  - **Total**: ~157,500 tokens
- Free tier limit: 1 million tokens/day
- **You can process ~6 PDFs per day on free tier**

**Paid Tier** (Gemini Pro):
- Higher rate limits
- Faster processing
- Better accuracy

---

## Best Practices

1. **Start with automatic detection**: Try auto-detect before manual mode
2. **Adjust confidence threshold**: Start at 0.70, adjust based on results
3. **Use manual mode for scanned PDFs**: Auto-detection struggles with low-res scans
4. **Keep intermediate files during testing**: Use `--keep-intermediate` while learning
5. **Combine with BNV1**: Use BNV1 for text content + IDV1 for diagrams = complete study guide
6. **Batch processing**: Process multiple PDFs sequentially with rate limiting

---

## Integration with Other Modes

### Complete Study Package

Generate all study materials for one PDF:

```bash
# 1. Generate detailed notes
python scripts/run_pipeline.py --input notes.pdf --mode bnv1 --output-dir ./runs

# 2. Generate quick summaries
python scripts/run_pipeline.py --input notes.pdf --mode qsv1 --output-dir ./runs

# 3. Generate exam questions
python scripts/run_pipeline.py --input notes.pdf --mode spqv1 --output-dir ./runs

# 4. Generate illustrated guide
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --output-dir ./runs
```

**Result**: 4 PDFs covering all learning needs:
- `notes-bnv1.pdf` → Comprehensive revision
- `notes-qsv1.pdf` → Quick recall
- `notes-spqv1.pdf` → Practice questions
- `notes-idv1.pdf` → Visual understanding

---

## Known Limitations

1. **Diagram detection accuracy**: ~85-90% on typical lecture notes
2. **Scanned PDF support**: Requires manual page specification
3. **Multi-page diagrams**: Each page processed separately
4. **Bounding box detection**: Limited precision, usually extracts full page
5. **API rate limits**: Free tier restricts processing speed
6. **Large PDFs**: 200+ page PDFs may hit token limits in detection step

---

## Future Enhancements (Not in V1)

- Batch diagram explanation (multiple diagrams per API call)
- Diagram comparison mode (compare/contrast related diagrams)
- Interactive HTML output (clickable diagram gallery)
- OCR integration (better support for scanned PDFs)
- Diagram tagging (auto-categorize by topic)

---

## Support

For issues or questions:
1. Check `logs/pipeline.log` for detailed error messages
2. Try `--verbose` flag for debugging output
3. Refer to main documentation: `docs/IDV1-Algo-Pipeline.md`
4. Review existing GitHub issues or create new one

---

## Summary

IDV1 is the **fourth product mode** in the AI Study Note Summarizer, specifically designed for **visual learners** who need detailed explanations of diagrams and illustrations.

**When to use IDV1**:
- ✅ Your notes have many diagrams/flowcharts/charts
- ✅ You learn better with visual explanations
- ✅ Exam questions often ask "draw and explain" diagrams
- ✅ You want to understand relationships between components

**When to use other modes**:
- BNV1: Comprehensive text-based notes
- QSV1: Quick keyword summaries for cramming
- SPQV1: Practice exam questions

**Combine all modes** for the ultimate exam preparation toolkit! 🚀
