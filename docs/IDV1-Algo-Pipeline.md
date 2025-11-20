# IDV1 (Illustration Delineation Version 1) — Polished Algorithm & Pipeline Specification

**Goal:** From a base PDF, produce a *comprehensive illustrated study guide* containing all diagrams/illustrations with detailed exam-ready explanations (IDV1). We do this by: (A) identifying all diagram-containing pages in the PDF, (B) extracting each illustration as an individual image, (C) generating detailed explanations for each illustration via Gemini's multimodal capabilities, and (D) compiling illustrations with their explanations into a structured PDF output — all while leveraging Gemini's vision API for best extraction fidelity.

**Integration Note:** IDV1 integrates into the existing pipeline as `--mode idv1`, following the same 7-step architecture as BNV1, QSV1, and SPQV1 modes. Unlike other modes, IDV1 does NOT use semantic chunking (since diagrams are discrete entities), but still follows the standardized pipeline structure for consistency.

---

## IDV1 Pipeline Architecture

**IDV1 follows the existing 7-step pipeline:**

1. **Step 1**: DOCX → PDF conversion (if needed) — *same as BNV1/QSV1/SPQV1*
2. **Step 1.5**: Diagram detection via Gemini vision — *IDV1-specific: analyzes full PDF to locate diagram pages*
3. **Step 2**: Extract diagram pages as individual images — *IDV1-specific: converts pages to PNG/JPEG*
4. **Step 3**: Generate explanations for each diagram — *Send each image to Gemini with exam-focused prompt → Save as `<base>-d{N}.md` in `responses_idv1/`*
5. **Step 4**: Combine diagrams with explanations — *Create structured markdown with embedded images*
6. **Step 5**: Convert final markdown to `<base>-idv1.pdf` — *uses existing conversion*
7. **Step 6**: Cleanup intermediate files (only on success) — *same as BNV1/QSV1/SPQV1*

**Key Difference:** IDV1 processes the *full PDF at once* to detect diagrams (no chunking needed), then extracts and explains each diagram individually. This is fundamentally different from text-processing modes (BNV1/QSV1) and question-generation modes (SPQV1).

---

## High-level constraints / design decisions

* **No semantic chunking**: Diagrams are discrete visual entities; we analyze the full PDF in Step 1.5 to identify diagram pages, then process each diagram independently
* **Multimodal API usage**: Send diagram images directly to Gemini's vision model for analysis (not PDF chunks)
* **Exam-focused explanations:** Each explanation should enable students to: (1) understand the diagram's purpose, (2) label all components, (3) explain relationships/flows, and (4) answer exam questions about the diagram
* **No hallucination policy:** Explanations must be based ONLY on visible elements in the diagram. If context is needed (e.g., "What is this diagram showing?"), Gemini can infer from diagram text/labels but cannot add unsupported facts
* **Preserve diagram quality**: Extract diagrams at high resolution (minimum 300 DPI) to ensure readability in final PDF
* **Automatic vs Manual detection**: Use Gemini vision API to detect diagrams automatically, with fallback to manual page range specification via CLI flag
* **Consistent with codebase**: Follow existing patterns from `gemini_client.py` (exponential backoff retry, file upload, cleanup), `run_pipeline.py` (state tracking, mode-based routing), and `file_utils.py` (atomic writes, JSON handling)

---

## Data models (JSON schemas)

### 1) Diagram Manifest — JSON returned from diagram detection (Step 1.5)

**Filename**: `responses_idv1/<base>-diagram-manifest.json`

```json
{
  "source_pdf": "document.pdf",
  "total_pages": 50,
  "total_diagrams": 12,
  "detection_method": "gemini-vision",
  "diagrams": [
    {
      "diagram_id": "D001",
      "page_number": 5,
      "page_range": "5-5",
      "title": "Process State Model",
      "diagram_type": "state-diagram",
      "confidence": 0.95,
      "bounding_box": {
        "x": 100,
        "y": 200,
        "width": 400,
        "height": 300
      },
      "context": {
        "preceding_heading": "2.3 Process Management",
        "surrounding_text": "A process transitions between states..."
      }
    },
    {
      "diagram_id": "D002",
      "page_number": 12,
      "page_range": "12-12",
      "title": "Memory Hierarchy",
      "diagram_type": "flowchart",
      "confidence": 0.92,
      "bounding_box": null,
      "context": {
        "preceding_heading": "3.1 Memory Organization",
        "surrounding_text": "The memory hierarchy consists of..."
      }
    }
  ]
}
```

**Note**: Each diagram entry contains metadata extracted by Gemini vision API. If bounding box detection fails, extract the full page.

### 2) Diagram Explanation Response (Step 3 output)

**Filename**: `responses_idv1/<base>-d{N}.md` (e.g., `document-d1.md`, `document-d2.md`)

```markdown
## Process State Model

**Diagram Type**: State Diagram  
**Source**: Page 5

### Overview
This diagram illustrates the five states a process can be in during its lifecycle and the transitions between these states.

### Components
1. **New**: Process is being created
2. **Ready**: Process is waiting to be assigned to CPU
3. **Running**: Instructions are being executed
4. **Waiting**: Process is waiting for I/O or event
5. **Terminated**: Process has finished execution

### Transitions
- **New → Ready**: Admitted (process created and added to ready queue)
- **Ready → Running**: Scheduler dispatch (CPU allocated)
- **Running → Ready**: Interrupt (time slice expired)
- **Running → Waiting**: I/O or event wait
- **Waiting → Ready**: I/O or event completion
- **Running → Terminated**: Exit (process completes)

### Key Exam Points
- State transitions are managed by the OS scheduler
- Only one process can be in Running state per CPU core
- Context switching occurs during state transitions
- Waiting state is used for blocking operations

### Common Exam Questions
1. "Explain the process state model with a labeled diagram." (10 marks)
2. "Describe the transitions between process states." (5 marks)
3. "What triggers a transition from Running to Waiting state?" (5 marks)
```

### 3) Combined Output Structure (Step 4 output)

**Filename**: `output/<base>-idv1.md` (final markdown, converted to PDF in Step 5)

```markdown
# IDV1: Illustrated Study Guide
## Document Title

**Generated**: 2025-11-20 14:30  
**Total Diagrams**: 12  
**Source**: document.pdf

---

## Table of Contents

1. [Process State Model (Page 5)](#d001)
2. [Memory Hierarchy (Page 12)](#d002)
...

---

## Diagram 1: Process State Model {#d001}

![Process State Model](../responses_idv1/document-d1.png)

### Explanation

[Full explanation from document-d1.md]

---

## Diagram 2: Memory Hierarchy {#d002}

![Memory Hierarchy](../responses_idv1/document-d2.png)

### Explanation

[Full explanation from document-d2.md]

---
```

---

## Step-by-step pipeline (detailed)

### Step 0 — Inputs & environment setup

**Command Line Interface:**
```bash
python scripts/run_pipeline.py --input document.pdf --mode idv1 --output-dir ./runs
```

**CLI Arguments (from `cli_args.py`):**
* `--mode idv1` — Required to activate IDV1 mode
* `--input` — Input PDF or DOCX file
* `--output-dir` — Base directory for run outputs (default: `./runs`)
* `--model` — Gemini model to use (default: `gemini-2.0-flash-001`)
* `--api-delay` — Delay between API requests (default: 2.0s)
* `--keep-intermediate` — Keep intermediate files even on success
* `--verbose` — Enable verbose logging
* `--diagram-pages` — (Optional) Manual page ranges for diagrams (e.g., "5,12,18-20")
* `--min-diagram-confidence` — (Optional) Minimum confidence score for auto-detection (default: 0.70)
* `--image-dpi` — (Optional) DPI for diagram extraction (default: 300)

**Environment Variables:**
* `GEMINI_API_KEY` — Required, loaded via `python-dotenv` from `.env` file

**Run Folder Layout** (`runs/<run_id>/`):
```
runs/run_20251120_143022/
├── input/                          # Step 1 output
│   └── document.pdf
├── responses_idv1/                 # Step 1.5, 2, 3 outputs
│   ├── document-diagram-manifest.json  # Step 1.5: detected diagrams
│   ├── document-d1.png             # Step 2: extracted diagram image
│   ├── document-d1.md              # Step 3: explanation
│   ├── document-d2.png
│   ├── document-d2.md
│   └── ...
├── output/                         # Step 4 & 5 final outputs
│   ├── document-idv1.md            # Final markdown
│   └── document-idv1.pdf           # Final PDF
└── logs/
    └── pipeline.log
```

**Note**: IDV1 does NOT use `chunks/` directory since diagrams are processed individually, not as chunks.

---

### Step 1 — Prepare Input (DOCX → PDF conversion if needed)

**Implementation**: Use existing `step_1_prepare_input()` from `run_pipeline.py` — *identical to BNV1/QSV1/SPQV1*

**Action:** 
1. Copy input file to `runs/<run_id>/input/`
2. If DOCX, convert to PDF using `scripts/1_convert_docx_to_pdf.py`
3. Update state: `prepare_input` → `SUCCESS`

**State Tracking:** `pipeline_state.json`
```json
{
  "prepare_input": {
    "status": "SUCCESS",
    "input_file": "runs/.../input/document.pdf",
    "base_name": "document"
  }
}
```

---

### Step 1.5 — Detect Diagrams using Gemini Vision API

**Implementation**: New `step_1_5_detect_diagrams()` in `run_pipeline.py` + new script `scripts/1.5_detect_diagrams.py`

**Action:** 
1. Upload full PDF to Gemini vision API
2. Request diagram page detection with confidence scores
3. Save manifest to `responses_idv1/<base>-diagram-manifest.json`
4. If manual page ranges provided via `--diagram-pages`, skip auto-detection

**Script:** `scripts/1.5_detect_diagrams.py`
```python
def detect_diagrams_in_pdf(
    input_path: str,
    output_path: str,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001',
    manual_pages: str = None,
    min_confidence: float = 0.70
) -> bool:
    """Detect diagram pages in PDF using Gemini vision or manual specification."""
    
    if manual_pages:
        # Manual mode: parse page ranges and create manifest
        diagram_list = parse_page_ranges(manual_pages)
        manifest = create_manual_manifest(input_path, diagram_list)
        save_json(output_path, manifest)
        return True
    
    # Auto-detection mode: use Gemini vision API
    client = GeminiClient(api_key=api_key, model=model, logger=logging.getLogger())
    
    # Generate diagram manifest
    manifest_content = client.detect_diagrams_in_pdf(input_path)
    
    # Parse and validate JSON
    manifest = json.loads(manifest_content)
    
    # Filter by confidence threshold
    manifest['diagrams'] = [
        d for d in manifest['diagrams'] 
        if d.get('confidence', 0) >= min_confidence
    ]
    manifest['total_diagrams'] = len(manifest['diagrams'])
    
    # Save atomically
    save_json(output_path, manifest)
    
    return True
```

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_IDV1_DETECTION_PROMPT = """You are a diagram detection specialist analyzing lecture notes.

Your task: Identify ALL pages in this PDF that contain diagrams, illustrations, charts, graphs, flowcharts, or visual explanations.

For each diagram found, return a JSON object with:
- diagram_id: unique ID (e.g., "D001", "D002")
- page_number: page number where diagram appears (1-indexed)
- page_range: same as page_number for single-page diagrams (e.g., "5-5")
- title: inferred diagram title from surrounding text or diagram caption (3-10 words)
- diagram_type: classify as one of ["flowchart", "state-diagram", "block-diagram", "graph", "chart", "table", "architecture", "timeline", "tree", "network", "other"]
- confidence: how confident are you this is a meaningful diagram? [0.0-1.0]
- bounding_box: if you can detect precise coordinates, provide {x, y, width, height} in pixels; otherwise null
- context: {
    "preceding_heading": the section/subsection heading before the diagram,
    "surrounding_text": brief excerpt (1-2 sentences) of text surrounding the diagram
  }

Return ONLY valid JSON with this structure:
{
  "source_pdf": "{{pdf_filename}}",
  "total_pages": {{total_pages}},
  "total_diagrams": {{count}},
  "detection_method": "gemini-vision",
  "diagrams": [
    {
      "diagram_id": "D001",
      "page_number": 5,
      "page_range": "5-5",
      "title": "Process State Model",
      "diagram_type": "state-diagram",
      "confidence": 0.95,
      "bounding_box": null,
      "context": {
        "preceding_heading": "2.3 Process Management",
        "surrounding_text": "A process transitions between five states..."
      }
    }
  ]
}

Detection Guidelines:
- Include ONLY diagrams that are educationally significant (not decorative images or screenshots)
- Confidence >= 0.90: Clear, labeled diagram with educational value
- Confidence 0.70-0.89: Diagram present but may be simple/small
- Confidence < 0.70: Questionable or decorative image (still include, will be filtered)
- If a diagram spans multiple pages, list each page separately
- DO NOT include: page headers, logos, photo portraits, purely decorative elements
- DO include: all flowcharts, state machines, architecture diagrams, graphs, tables with visual structure
"""

def detect_diagrams_in_pdf(
    self,
    pdf_path: str,
    prompt: Optional[str] = None
) -> str:
    """Detect diagrams in PDF using Gemini vision API."""
    prompt = prompt or self.DEFAULT_IDV1_DETECTION_PROMPT
    
    # Get PDF metadata
    pdf_filename = os.path.basename(pdf_path)
    
    # Count pages using PyMuPDF
    import fitz  # PyMuPDF
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    doc.close()
    
    # Fill in template variables
    prompt = prompt.replace('{{pdf_filename}}', pdf_filename)
    prompt = prompt.replace('{{total_pages}}', str(total_pages))
    prompt = prompt.replace('{{count}}', 'unknown')  # Will be filled by Gemini
    
    # Upload PDF and generate
    uploaded_file = self.upload_file(pdf_path)
    
    self._log_info(f"Detecting diagrams in {pdf_path} ({total_pages} pages)")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            # Placeholder for development
            return type('Response', (), {
                'text': '{"source_pdf": "' + pdf_filename + '", "total_pages": ' + str(total_pages) + ', "total_diagrams": 0, "diagrams": []}'
            })()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[prompt, uploaded_file]
        )
    
    response = self._retry_with_backoff(_generate, "Detect diagrams in PDF")
    content = response.text if hasattr(response, 'text') else str(response)
    
    # Cleanup
    if self.request_delay > 0:
        time.sleep(self.request_delay)
    
    try:
        if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
            self.delete_file(uploaded_file.name)
    except Exception as e:
        self._log_warning(f"Failed to delete uploaded file: {e}")
    
    return content
```

**Output:** `responses_idv1/<base>-diagram-manifest.json`

**State Tracking:**
```json
{
  "detect_diagrams": {
    "status": "SUCCESS",
    "manifest": "runs/.../responses_idv1/document-diagram-manifest.json",
    "total_diagrams": 12,
    "detection_method": "gemini-vision"
  }
}
```

**Fallback Strategy:** If Gemini vision detection fails or returns empty, fall back to extracting ALL pages as diagrams (user can manually filter later).

---

### Step 2 — Extract Diagrams as Individual Images

**Implementation**: New `step_2_extract_diagram_images()` in `run_pipeline.py` + new script `scripts/2_extract_diagrams.py`

**Action:** For each diagram in manifest, extract the page as a high-resolution image.

**Script:** `scripts/2_extract_diagrams.py`
```python
def extract_diagram_images(
    input_path: str,
    manifest_path: str,
    output_dir: str,
    dpi: int = 300
) -> bool:
    """Extract diagram pages as PNG images using PyMuPDF."""
    import fitz  # PyMuPDF
    
    # Load manifest
    manifest = load_json(manifest_path)
    
    # Open PDF
    doc = fitz.open(input_path)
    
    base_name = get_base_name(input_path)
    
    for diagram in manifest['diagrams']:
        diagram_id = diagram['diagram_id']
        page_num = diagram['page_number'] - 1  # PyMuPDF uses 0-indexed pages
        
        # Get page
        page = doc.load_page(page_num)
        
        # Extract as image
        if diagram.get('bounding_box'):
            # Extract specific region (if bounding box provided)
            bbox = diagram['bounding_box']
            rect = fitz.Rect(bbox['x'], bbox['y'], 
                           bbox['x'] + bbox['width'], 
                           bbox['y'] + bbox['height'])
            pix = page.get_pixmap(clip=rect, dpi=dpi)
        else:
            # Extract full page
            pix = page.get_pixmap(dpi=dpi)
        
        # Save as PNG
        output_file = os.path.join(output_dir, f"{base_name}-{diagram_id.lower()}.png")
        pix.save(output_file)
        
        logger.info(f"Extracted {diagram_id}: {output_file}")
    
    doc.close()
    return True
```

**Output:** `responses_idv1/<base>-d1.png`, `<base>-d2.png`, etc.

**State Tracking:**
```json
{
  "extract_diagrams": {
    "status": "SUCCESS",
    "total_extracted": 12,
    "output_dir": "runs/.../responses_idv1/"
  }
}
```

**Alternative Libraries:**
- **PyMuPDF (fitz)**: Recommended, already in requirements.txt, high-quality rendering
- **pdf2image**: Alternative, requires Poppler installation
- **Pillow + pypdf**: Fallback for simpler extraction

---

### Step 3 — Generate Explanations for Each Diagram

**Implementation**: New `step_3_explain_diagrams()` in `run_pipeline.py` + new script `scripts/3_explain_diagram.py`

**Action:** For each diagram image, upload to Gemini vision API and request detailed exam-focused explanation.

**Script:** `scripts/3_explain_diagram.py`
```python
def explain_diagram(
    image_path: str,
    output_path: str,
    diagram_info: dict,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """Generate explanation for a diagram image using Gemini vision."""
    client = GeminiClient(api_key=api_key, model=model, logger=logging.getLogger())
    
    # Generate explanation
    explanation = client.explain_diagram_image(image_path, diagram_info)
    
    # Save atomically
    atomic_write(output_path, explanation, mode='w')
    
    return True
```

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_IDV1_EXPLANATION_PROMPT = """You are an academic tutor helping a university student understand a diagram from their lecture notes.

I will attach a diagram image. Your task: Generate a comprehensive, exam-ready explanation.

**Output Structure** (Markdown format):

## {{diagram_title}}

**Diagram Type**: {{diagram_type}}  
**Source**: Page {{page_number}}

### Overview
[1-2 sentence summary of what this diagram shows]

### Components
[List and explain each labeled component, box, node, or element]
1. **Component Name**: Description
2. **Component Name**: Description
...

### Relationships/Flow
[Explain connections, arrows, transitions, or relationships between components]
- **Connection**: Description
...

### Key Concepts
[Explain the underlying theory or concept this diagram illustrates]

### Exam-Relevant Points
[List facts/details students must know for exams]
- Point 1
- Point 2
...

### Common Exam Questions
[List 2-4 typical exam questions this diagram would answer]
1. "Question text" (X marks)
2. "Question text" (X marks)

---

**Important Rules:**
1. Base explanation ONLY on visible elements in the diagram
2. Use terminology consistent with academic standards
3. If diagram text is unclear, describe what you can see and indicate uncertainty
4. For flowcharts: explain decision points and flow direction
5. For state diagrams: explain states and transitions
6. For architecture diagrams: explain layers/components and interactions
7. Keep language clear and exam-appropriate
8. Include enough detail to answer 5-mark and 10-mark questions

**Context from document:**
- Preceding heading: {{preceding_heading}}
- Surrounding text: {{surrounding_text}}

Return ONLY Markdown content following the structure above.
"""

def explain_diagram_image(
    self,
    image_path: str,
    diagram_info: dict,
    prompt: Optional[str] = None
) -> str:
    """Generate exam-focused explanation for a diagram image."""
    prompt = prompt or self.DEFAULT_IDV1_EXPLANATION_PROMPT
    
    # Fill in template variables
    prompt = prompt.replace('{{diagram_title}}', diagram_info.get('title', 'Diagram'))
    prompt = prompt.replace('{{diagram_type}}', diagram_info.get('diagram_type', 'Unknown'))
    prompt = prompt.replace('{{page_number}}', str(diagram_info.get('page_number', 'N/A')))
    prompt = prompt.replace('{{preceding_heading}}', diagram_info.get('context', {}).get('preceding_heading', 'N/A'))
    prompt = prompt.replace('{{surrounding_text}}', diagram_info.get('context', {}).get('surrounding_text', 'N/A'))
    
    # Upload image
    uploaded_file = self.upload_file(image_path)
    
    self._log_info(f"Generating explanation for diagram: {diagram_info.get('diagram_id', 'unknown')}")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            # Placeholder
            return type('Response', (), {
                'text': f"## {diagram_info.get('title', 'Diagram')}\n\n[Explanation placeholder]"
            })()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[prompt, uploaded_file]
        )
    
    response = self._retry_with_backoff(_generate, f"Explain diagram {diagram_info.get('diagram_id', 'unknown')}")
    content = response.text if hasattr(response, 'text') else str(response)
    
    # Cleanup
    if self.request_delay > 0:
        time.sleep(self.request_delay)
    
    try:
        if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
            self.delete_file(uploaded_file.name)
    except Exception as e:
        self._log_warning(f"Failed to delete uploaded file: {e}")
    
    return content
```

**Output:** `responses_idv1/<base>-d1.md`, `<base>-d2.md`, etc.

**State Tracking:**
```json
{
  "explain_diagrams": {
    "status": "SUCCESS",
    "mode": "idv1",
    "total_diagrams": 12,
    "successful": 12,
    "failed": 0
  }
}
```

**Validation:** Each markdown file must exist and contain valid markdown. Retry up to 3 times with exponential backoff on failure.

---

### Step 4 — Combine Diagrams with Explanations into Structured Markdown

**Implementation**: New `step_4_combine_idv1()` in `run_pipeline.py` + new script `scripts/4_combine_idv1.py`

**Action:** Create final markdown document with embedded diagram images and their explanations.

**Script:** `scripts/4_combine_idv1.py`
```python
def combine_diagrams_and_explanations(
    manifest_path: str,
    responses_dir: str,
    output_path: str,
    base_name: str
) -> bool:
    """Combine diagrams and explanations into structured markdown."""
    from datetime import datetime
    
    # Load manifest
    manifest = load_json(manifest_path)
    
    # Sort diagrams by page number
    diagrams = sorted(manifest['diagrams'], key=lambda d: d['page_number'])
    
    # Build markdown
    md_lines = [
        "# IDV1: Illustrated Study Guide",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**Total Diagrams**: {len(diagrams)}",
        f"**Source**: {manifest['source_pdf']}\n",
        "---\n",
        "## Table of Contents\n"
    ]
    
    # TOC
    for i, diagram in enumerate(diagrams, 1):
        diagram_id = diagram['diagram_id'].lower()
        title = diagram['title']
        page = diagram['page_number']
        md_lines.append(f"{i}. [{title} (Page {page})](##{diagram_id})")
    
    md_lines.append("\n---\n")
    
    # Diagrams with explanations
    for i, diagram in enumerate(diagrams, 1):
        diagram_id = diagram['diagram_id']
        diagram_id_lower = diagram_id.lower()
        
        # Image path (relative to output directory)
        image_file = f"{base_name}-{diagram_id_lower}.png"
        image_path = os.path.join(responses_dir, image_file)
        
        # Explanation path
        explanation_file = f"{base_name}-{diagram_id_lower}.md"
        explanation_path = os.path.join(responses_dir, explanation_file)
        
        # Add section
        md_lines.append(f"\n## Diagram {i}: {diagram['title']} {{#{diagram_id_lower}}}\n")
        md_lines.append(f"**Page**: {diagram['page_number']} | **Type**: {diagram['diagram_type']} | **Confidence**: {diagram['confidence']:.2f}\n")
        
        # Embed image (use relative path for pandoc conversion)
        relative_image_path = os.path.relpath(image_path, os.path.dirname(output_path))
        md_lines.append(f"![{diagram['title']}]({relative_image_path})\n")
        
        # Add explanation
        if os.path.exists(explanation_path):
            explanation_content = read_file_text(explanation_path)
            # Remove duplicate title if present
            explanation_content = remove_duplicate_heading(explanation_content, diagram['title'])
            md_lines.append(explanation_content)
        else:
            md_lines.append("*[Explanation not available]*\n")
        
        md_lines.append("\n---\n")
    
    # Write final markdown
    final_markdown = "\n".join(md_lines)
    atomic_write(output_path, final_markdown, mode='w')
    
    return True
```

**Output:** `output/<base>-idv1.md`

**State Tracking:**
```json
{
  "combine_idv1": {
    "status": "SUCCESS",
    "mode": "idv1",
    "total_diagrams": 12,
    "output_file": "runs/.../output/document-idv1.md"
  }
}
```

---

### Step 5 — Convert Markdown to PDF

**Implementation**: Use existing `step_5_convert_to_pdf()` from `run_pipeline.py` — *identical to BNV1/QSV1/SPQV1*

**Action:**
1. Execute `scripts/5_md_to_pdf.py`
2. Input: `output/<base>-idv1.md`
3. Output: `output/<base>-idv1.pdf`
4. Uses Pandoc + XeLaTeX for professional formatting (falls back to other methods if unavailable)

**Important:** Pandoc must be able to resolve relative image paths. Ensure images are accessible from markdown file location.

**State Tracking:**
```json
{
  "convert_idv1_to_pdf": {
    "status": "SUCCESS",
    "mode": "idv1",
    "output_file": "runs/.../output/document-idv1.pdf"
  }
}
```

---

### Step 6 — Cleanup Intermediate Files

**Implementation**: Use existing `step_6_cleanup()` from `run_pipeline.py` — *modified for IDV1*

**Action:**
1. Execute `scripts/6_cleanup.py`
2. If `success=True` and not `--keep-intermediate`:
   - Delete intermediate files in `responses_idv1/`:
     * `<base>-diagram-manifest.json`
     * `<base>-d*.md` (explanation markdown files)
   - Keep diagram images and final outputs:
     * `<base>-d*.png` (may be useful for students)
     * `output/<base>-idv1.md`
     * `output/<base>-idv1.pdf`
3. If `success=False`, keep ALL intermediate files for debugging

**Alternative Cleanup Strategy:** Keep diagram images in `responses_idv1/` since they're small and students may want to access individual diagrams separately.

**State Tracking:**
```json
{
  "cleanup": {
    "status": "SUCCESS"
  }
}
```

---

## Safety & Anti-Hallucination Rules (Hard Guards)

* **All explanations must be based on visible diagram elements:** Explanations can ONLY reference components, labels, arrows, and relationships actually visible in the diagram. No adding facts not derivable from the image.
* **Context usage is advisory only:** Context from surrounding text (preceding heading, nearby paragraphs) can help interpret the diagram's purpose, but cannot add new factual content not in the diagram.
* **Confidence filtering:** Only process diagrams with confidence >= min_confidence threshold (default 0.70). Low-confidence detections are logged but skipped.
* **Image quality validation:** If extracted image is corrupted or unreadable (file size < 1KB), log error and skip diagram.
* **Log everything:** All API calls, retries, and decisions are logged to `logs/pipeline.log` with run-id for full auditability (consistent with existing logging pattern).
* **Validation at every step:** JSON parsing failures trigger retries (up to 3 attempts with exponential backoff, consistent with `GeminiClient` behavior).

---

## Implementation Notes & Edge Cases

### Diagram Detection Challenges
* **Multi-page diagrams:** If a diagram spans multiple pages, detect each page separately and note in explanation that it's part of a larger diagram.
* **Small diagrams:** If confidence < 0.70, diagram may be too small/simple. Include in manifest but flag for manual review.
* **False positives:** Page headers, logos, decorative images may be detected. Use confidence filtering and diagram_type classification to reduce noise.
* **Bounding box limitations:** Gemini may not always return precise bounding boxes. Fall back to full-page extraction (works fine for most lecture notes).

### Image Extraction Best Practices
* **DPI selection:** 300 DPI is standard for print quality. Lower DPI (150-200) acceptable for simple diagrams to reduce file size.
* **Format choice:** PNG for diagrams with transparency or text; JPEG for photos (but lecture diagrams are usually PNG-friendly).
* **Color vs Grayscale:** Extract in color to preserve color-coding in diagrams (important for flowcharts, state diagrams).

### Fallback Strategies
* **If diagram detection fails completely:** Fall back to extracting all pages and manually filtering later.
* **If explanation generation fails for a diagram:** Log error, skip diagram, continue with remaining diagrams (don't fail entire pipeline).
* **If Pandoc conversion fails with images:** Fall back to weasyprint (may have image sizing issues) or provide markdown-only output.

### Performance Considerations
* **Rate limiting:** Use existing `--api-delay` flag (default 2.0s) between diagram explanation requests to avoid Gemini API rate limits.
* **Parallel processing:** NOT RECOMMENDED — rate limits are tight on free tier. Process diagrams sequentially (consistent with BNV1/QSV1/SPQV1).
* **Large PDFs:** Diagram detection on 200+ page PDFs may hit API token limits. Consider splitting into sections or using manual page range specification.

### Future Enhancements (out of scope for v1)
* **Batch diagram explanation:** Send multiple diagrams in one API call to reduce latency.
* **Diagram comparison:** Generate explanations that compare/contrast related diagrams.
* **Interactive HTML output:** Generate clickable diagram gallery with expandable explanations.
* **OCR integration:** For scanned PDFs, run OCR before diagram detection to improve text extraction.
* **Diagram tagging:** Auto-tag diagrams by topic (e.g., "memory management", "scheduling") for better organization.

---

## Integration Checklist for Codebase

### Files to Create
1. **`scripts/1.5_detect_diagrams.py`** — Detect diagrams using Gemini vision or manual specification
2. **`scripts/2_extract_diagrams.py`** — Extract diagram pages as PNG images using PyMuPDF
3. **`scripts/3_explain_diagram.py`** — Generate exam-focused explanation for each diagram
4. **`scripts/4_combine_idv1.py`** — Combine diagrams with explanations into structured markdown

### Files to Modify
1. **`utils/gemini_client.py`**:
   - Add `DEFAULT_IDV1_DETECTION_PROMPT`
   - Add `DEFAULT_IDV1_EXPLANATION_PROMPT`
   - Add `detect_diagrams_in_pdf(pdf_path)` method
   - Add `explain_diagram_image(image_path, diagram_info)` method

2. **`utils/cli_args.py`**:
   - Update `--mode` choices to include `'idv1'`: `choices=['bnv1', 'qsv1', 'spqv1', 'idv1']`
   - Add `--diagram-pages` flag for manual page specification
   - Add `--min-diagram-confidence` flag (default: 0.70)
   - Add `--image-dpi` flag (default: 300)

3. **`scripts/run_pipeline.py`**:
   - Add `responses_idv1_dir` initialization
   - Add `step_1_5_detect_diagrams()` method (replaces chunk planning for IDV1)
   - Add `step_2_extract_diagram_images()` method (replaces PDF chunking for IDV1)
   - Add `step_3_explain_diagrams()` method (replaces chunk summarization for IDV1)
   - Add `step_4_combine_idv1()` method (replaces markdown combination for IDV1)
   - Update `run()` method to route IDV1 mode to new steps
   - Update state keys: `detect_diagrams`, `extract_diagrams`, `explain_diagrams`, `combine_idv1`, `convert_idv1_to_pdf`

4. **`scripts/6_cleanup.py`**:
   - Add cleanup rules for `responses_idv1/` files (delete manifest and markdown, keep images optional)

5. **`requirements.txt`**:
   - Already includes PyMuPDF (fitz) for image extraction ✓
   - Consider adding `pdf2image` as alternative (requires Poppler)

### Testing Strategy
1. **Unit tests** (`tests/test_idv1.py`):
   - Test diagram manifest JSON parsing and validation
   - Test manual page range parsing (e.g., "5,12,18-20" → list of pages)
   - Test image extraction with PyMuPDF
   - Test markdown combination with embedded images

2. **Integration test**:
   ```bash
   # Auto-detection mode
   python scripts/run_pipeline.py --input test_document.pdf --mode idv1 --output-dir ./test_runs --verbose
   
   # Manual mode
   python scripts/run_pipeline.py --input test_document.pdf --mode idv1 --diagram-pages "5,12,18-20" --output-dir ./test_runs --verbose
   ```

3. **Validation checklist**:
   - [ ] IDV1 does NOT use chunks/ directory (diagrams processed individually)
   - [ ] State tracking follows existing pattern
   - [ ] File naming matches `<base>-idv1.md/pdf` convention
   - [ ] Cleanup removes intermediate manifests/markdown on success
   - [ ] Resume capability works (can resume after Step 3 failure)
   - [ ] Logging follows existing pattern (run-id, step markers)
   - [ ] Rate limiting respects `--api-delay` flag
   - [ ] Pandoc can resolve relative image paths in generated PDF

---

## Metrics to Collect (for future improvement)

* **Detection accuracy:** Precision/recall of diagram detection vs manual labeling
* **Confidence distribution:** Histogram of confidence scores to tune threshold
* **Explanation quality:** Manual validation of explanation correctness (random sample of 10%)
* **Latency per stage:** Step-by-step performance profiling (especially diagram detection on large PDFs)
* **Image quality:** Check extracted image resolution and readability
* **API cost tracking:** Number of API calls and tokens used per run (diagram detection is expensive)

---

## Diagram Type Reference

For consistent classification in diagram detection:

| **Diagram Type** | **Description** | **Examples** |
|------------------|-----------------|--------------|
| `flowchart` | Sequential process with decision points | Algorithm flowcharts, workflow diagrams |
| `state-diagram` | Finite state machine with transitions | Process states, protocol states |
| `block-diagram` | System components with connections | System architecture, hardware blocks |
| `graph` | Nodes and edges representing relationships | Tree structures, network graphs |
| `chart` | Data visualization | Bar charts, pie charts, line graphs |
| `table` | Structured data in rows/columns | Comparison tables, feature matrices |
| `architecture` | Multi-layer system design | Software layers, network stack |
| `timeline` | Chronological sequence | Gantt charts, project timelines |
| `tree` | Hierarchical structure | Decision trees, directory trees |
| `network` | Interconnected nodes | Network topology, communication diagrams |
| `other` | Doesn't fit above categories | Mathematical proofs, equations with arrows |

---

## Example Usage Scenarios

### Scenario 1: Operating Systems Course Notes
```bash
python scripts/run_pipeline.py --input os_notes.pdf --mode idv1 --output-dir ./runs
```
**Expected Output:** PDF with ~15-20 diagrams covering process states, memory hierarchy, scheduling algorithms, file systems, etc., each with detailed explanations.

### Scenario 2: Scanned Lecture Slides (Manual Mode)
```bash
python scripts/run_pipeline.py --input slides.pdf --mode idv1 --diagram-pages "5,8,12,15-18,23" --output-dir ./runs
```
**Expected Output:** PDF with exactly 9 diagrams (pages 5, 8, 12, 15, 16, 17, 18, 23) extracted and explained.

### Scenario 3: Low-Confidence Filtering
```bash
python scripts/run_pipeline.py --input notes.pdf --mode idv1 --min-diagram-confidence 0.85 --output-dir ./runs
```
**Expected Output:** Only high-quality diagrams (confidence >= 0.85) included in final output; low-confidence detections skipped.

---

## Algorithm Improvements from Original Brief

1. **Added Gemini vision-based auto-detection** (Step 1.5) instead of manual page range extraction
2. **Structured JSON manifest** for diagram metadata (confidence, type, context)
3. **Confidence-based filtering** to reduce false positives
4. **Exam-focused explanation structure** (overview, components, relationships, key points, exam questions)
5. **Consistent with existing pipeline** (state tracking, retry logic, cleanup, logging)
6. **Fallback strategies** for detection failure, extraction issues, API errors
7. **Manual override option** via `--diagram-pages` flag for scanned PDFs or when auto-detection fails
8. **High-resolution extraction** (300 DPI) with configurable DPI
9. **Proper image embedding** in markdown with relative paths for Pandoc conversion
10. **No chunking overhead** — processes full PDF once for detection, then individual diagrams independently