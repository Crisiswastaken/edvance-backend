# IDV2 — Polished Algorithm & Pipeline Specification

**Goal:** From a base PDF, extract all meaningful diagrams, select the most conceptually important ones, and generate ultra-short QSV1-style explanations for each. The final output is a beautifully formatted PDF containing high-value diagrams with crisp explanations, organized by topics.

**Integration Note:** IDV2 integrates into the existing pipeline as `--mode idv2`, following the same 7-step architecture as BNV1, QSV1, and SPQV1 modes. Unlike other modes, IDV2 **does not use chunking** — it processes the entire PDF directly using Gemini's file upload capability for optimal diagram extraction and analysis.

---

## IDV2 Pipeline Architecture

**IDV2 follows the existing 7-step pipeline with modifications:**

1. **Step 1**: DOCX → PDF conversion (if needed) — *same as BNV1/QSV1/SPQV1*
2. **Step 1.5**: ~~Semantic chunk planning~~ — **SKIPPED for IDV2**
3. **Step 2**: ~~PDF → Dynamic semantic chunks~~ — **SKIPPED for IDV2**
4. **Step 3**: Upload full PDF → Extract all diagrams with metadata → Rank by importance → Save as `<base>-idv2-diagrams.json` in `responses_idv2/`
5. **Step 4**: For each important diagram → Generate QSV1-style explanation → Save as `<base>-idv2.md`
6. **Step 5**: Convert final markdown to `<base>-idv2.pdf` — *uses existing conversion*
7. **Step 6**: Cleanup intermediate files (only on success) — *same as BNV1/QSV1/SPQV1*

**Key Difference:** IDV2 processes the **entire PDF in one upload** to Gemini Vision API, extracting and analyzing diagrams directly without chunking. This ensures comprehensive diagram detection and maintains visual context.

---

## High-level constraints / design decisions

* **No chunking required**: Full PDF uploaded once to Gemini Vision for diagram extraction and analysis
* **Direct PDF upload**: Leverage Gemini's multimodal capabilities to analyze entire document structure
* **Vision-first approach:** Gemini Vision API identifies diagrams, evaluates importance, and extracts visual content
* **QSV1-style explanations:** Concise, keyword-focused descriptions (1-7 words per bullet)
* **No hallucination policy:** Explanations must describe ONLY what's visible in the diagram — no invented context or unsupported elaborations
* **Focus on conceptual diagrams**: Flowcharts, state machines, architecture diagrams, data structures, algorithms, concept maps
* **Filter decorative content:** Exclude logos, decorative images, repeated diagrams, low-information tables
* **Variable K:** Number of final diagrams varies by content density; typical range: 8-15 diagrams for ~50-page notes
* **Consistent with codebase**: Follow existing patterns from `gemini_client.py` (exponential backoff retry, file upload, cleanup), `run_pipeline.py` (state tracking, mode-based routing), and `file_utils.py` (atomic writes, JSON handling)

---

## Data models (JSON schemas)

### 1) Diagram Extraction Response (Step 3)

**Filename**: `responses_idv2/<base>-idv2-diagrams.json`

```json
{
  "total_diagrams": 45,
  "filtered_diagrams": 12,
  "diagrams": [
    {
      "diagram_id": "D001",
      "page_number": 12,
      "diagram_type": "flowchart",
      "title": "Process State Transitions",
      "description": "Process lifecycle state machine",
      "importance_score": 0.92,
      "metrics": {
        "visual_complexity": 0.88,
        "conceptual_density": 0.91,
        "explanatory_value": 0.89,
        "exam_relevance": 0.87,
        "uniqueness": 0.94
      },
      "extracted_image_base64": "iVBORw0KGgoAAAANSUhEUgAA...",
      "source_context": "Section 3: Operating System Processes"
    }
  ]
}
```

**Fields:**
- `diagram_id`: Unique identifier (D001, D002, etc.)
- `page_number`: Location in original PDF
- `diagram_type`: Category (flowchart, diagram, table, graph, chart, architecture, state-machine, data-structure)
- `title`: Short descriptive title (3-7 words)
- `description`: One-sentence context (what concept does this illustrate?)
- `importance_score`: Composite metric [0,1] for filtering
- `metrics`: Individual scoring dimensions
- `extracted_image_base64`: PNG-encoded diagram image
- `source_context`: Surrounding text/section for context

### 2) IDV2 Final Output (Step 4)

**Filename**: `responses_idv2/<base>-idv2-explanations.json` (intermediate, not kept on success)

```json
{
  "diagrams": [
    {
      "diagram_id": "D001",
      "page_number": 12,
      "title": "Process State Transitions",
      "qsv1_explanation": "- New → Ready → Running\n- Running → Blocked (I/O)\n- Blocked → Ready (completion)\n- Running → Terminated (exit)",
      "explanation_bullets": [
        "New → Ready → Running",
        "Running → Blocked (I/O)",
        "Blocked → Ready (completion)",
        "Running → Terminated (exit)"
      ],
      "image_filename": "diagram_D001_page12.png"
    }
  ]
}
```

---

## Step-by-step pipeline (detailed)

### Step 0 — Inputs & environment setup

**Command Line Interface:**
```bash
python scripts/run_pipeline.py --input document.pdf --mode idv2 --output-dir ./runs
```

**CLI Arguments (from `cli_args.py`):**
* `--mode idv2` — Required to activate IDV2 mode
* `--input` — Input PDF or DOCX file
* `--output-dir` — Base directory for run outputs (default: `./runs`)
* `--min-importance` — Minimum importance score for diagram inclusion (default: 0.70)
* `--max-diagrams` — Maximum number of diagrams to include (default: 15)
* `--model` — Gemini model to use (default: `gemini-2.0-flash-001`)
* `--api-delay` — Delay between API requests (default: 2.0s)
* `--keep-intermediate` — Keep intermediate files even on success
* `--verbose` — Enable verbose logging

**Environment Variables:**
* `GEMINI_API_KEY` — Required, loaded via `python-dotenv` from `.env` file

**Run Folder Layout** (`runs/<run_id>/`):
```
runs/run_20251121_143022/
├── input/                    # Step 1 output
│   └── document.pdf
├── responses_idv2/          # Step 3 & 4 outputs
│   ├── document-idv2-diagrams.json       # Extracted diagrams
│   ├── document-idv2-explanations.json   # Explanations (cleaned up)
│   └── diagrams/                         # Extracted images
│       ├── diagram_D001_page12.png
│       ├── diagram_D002_page15.png
│       └── ...
├── output/                   # Step 4 & 5 final outputs
│   ├── document-idv2.md     # Final markdown
│   └── document-idv2.pdf    # Final PDF
└── logs/
    └── pipeline.log
```

---

### Step 1 — Prepare Input (DOCX → PDF conversion if needed)

**Implementation**: Use existing `step_1_prepare_input()` from `run_pipeline.py` — *identical to all other modes*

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

### Step 1.5 — Plan Semantic Chunks

**Implementation**: **SKIPPED for IDV2 mode**

**Action:** 
1. Check `args.mode == 'idv2'`
2. If true, log "Skipping chunk planning for IDV2 mode" and return immediately
3. Update state: `plan_chunks` → `SKIPPED`

**State Tracking:**
```json
{
  "plan_chunks": {
    "status": "SKIPPED",
    "reason": "IDV2 processes full PDF without chunking"
  }
}
```

---

### Step 2 — Chunk PDF using Semantic Boundaries

**Implementation**: **SKIPPED for IDV2 mode**

**Action:**
1. Check `args.mode == 'idv2'`
2. If true, log "Skipping PDF chunking for IDV2 mode" and return immediately
3. Update state: `chunk_pdf` → `SKIPPED`

**State Tracking:**
```json
{
  "chunk_pdf": {
    "status": "SKIPPED",
    "reason": "IDV2 processes full PDF without chunking"
  }
}
```

---

### Step 3 — Extract and Rank Diagrams from Full PDF

**Implementation**: New `step_3_extract_idv2_diagrams()` in `run_pipeline.py` + new script `scripts/3_extract_idv2_diagrams.py`

**Action:** Upload entire PDF to Gemini Vision and extract all diagrams with importance scoring.

**Script:** `scripts/3_extract_idv2_diagrams.py`
```python
def extract_diagrams_from_pdf(
    input_path: str,
    output_dir: str,
    base_name: str,
    min_importance: float = 0.70,
    max_diagrams: int = 15,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """Extract and rank diagrams from full PDF."""
    client = GeminiClient(api_key=api_key, model=model, logger=logging.getLogger())
    
    # Generate diagram extraction using new method
    diagrams_json = client.extract_idv2_diagrams(
        input_path, 
        min_importance=min_importance,
        max_diagrams=max_diagrams
    )
    
    # Parse and validate JSON
    diagrams_data = json.loads(diagrams_json)
    
    # Create diagrams directory
    diagrams_dir = os.path.join(output_dir, 'diagrams')
    ensure_directory(diagrams_dir)
    
    # Save extracted diagram images
    for diagram in diagrams_data['diagrams']:
        diagram_id = diagram['diagram_id']
        page_num = diagram['page_number']
        
        # Decode base64 image
        img_data = base64.b64decode(diagram['extracted_image_base64'])
        
        # Save as PNG
        img_filename = f"diagram_{diagram_id}_page{page_num}.png"
        img_path = os.path.join(diagrams_dir, img_filename)
        atomic_write(img_path, img_data, mode='wb')
        
        # Update diagram entry with filename
        diagram['image_filename'] = img_filename
        del diagram['extracted_image_base64']  # Remove large base64 data
    
    # Save processed JSON
    output_path = os.path.join(output_dir, f"{base_name}-idv2-diagrams.json")
    save_json(output_path, diagrams_data)
    
    return True
```

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_IDV2_EXTRACT_PROMPT = """You are a visual content analyst for academic materials. I will attach a PDF containing lecture notes.

Your task: Extract ALL meaningful diagrams, flowcharts, state machines, architecture diagrams, data structures, algorithm visualizations, and conceptual illustrations.

For EACH diagram found, analyze and return:
- diagram_id: unique sequential ID (D001, D002, etc.)
- page_number: page location in PDF
- diagram_type: category [flowchart, state-machine, architecture, data-structure, algorithm, concept-map, graph, table, chart, other]
- title: short descriptive title (3-7 words)
- description: one-sentence explanation of what concept this illustrates
- importance_score: composite score [0,1] based on:
  * visual_complexity: how detailed/structured is it?
  * conceptual_density: how much information does it convey?
  * explanatory_value: how well does it clarify a concept?
  * exam_relevance: likely to appear in exams/tests?
  * uniqueness: is it repeated elsewhere?
- metrics: object with individual scores for each dimension above
- extracted_image_base64: PNG-encoded image of the diagram (base64)
- source_context: surrounding section/chapter title or text

EXCLUDE:
- Decorative images
- Logos and branding
- Low-information tables (simple lists)
- Repeated diagrams (keep only first occurrence)
- Screenshots of code (unless they show algorithm flow)

Return ONLY valid JSON with this structure:
{
  "total_diagrams": 45,
  "filtered_diagrams": 12,
  "diagrams": [
    {
      "diagram_id": "D001",
      "page_number": 12,
      "diagram_type": "flowchart",
      "title": "Process State Transitions",
      "description": "Shows how processes move between new, ready, running, blocked, and terminated states",
      "importance_score": 0.92,
      "metrics": {
        "visual_complexity": 0.88,
        "conceptual_density": 0.91,
        "explanatory_value": 0.89,
        "exam_relevance": 0.87,
        "uniqueness": 0.94
      },
      "extracted_image_base64": "iVBORw0KGgoAAAANSUhEUgAA...",
      "source_context": "Section 3.2: Process Management"
    }
  ]
}

Requirements:
- Scan ENTIRE PDF comprehensively
- Calculate importance_score as weighted average: (0.20*visual_complexity + 0.25*conceptual_density + 0.25*explanatory_value + 0.20*exam_relevance + 0.10*uniqueness)
- Filter to include only diagrams with importance_score >= {{min_importance}}
- Limit to top {{max_diagrams}} by importance_score
- Extract clean, high-resolution images
- DO NOT invent diagrams not present in PDF
- DO NOT include text-only pages
"""

def extract_idv2_diagrams(
    self,
    pdf_path: str,
    min_importance: float = 0.70,
    max_diagrams: int = 15,
    prompt: Optional[str] = None
) -> str:
    """Extract diagrams from full PDF for IDV2."""
    prompt = prompt or self.DEFAULT_IDV2_EXTRACT_PROMPT
    
    # Fill in template variables
    prompt = prompt.replace('{{min_importance}}', str(min_importance))
    prompt = prompt.replace('{{max_diagrams}}', str(max_diagrams))
    
    # Upload PDF
    uploaded_file = self.upload_file(pdf_path)
    
    self._log_info(f"Extracting IDV2 diagrams from full PDF: {pdf_path}")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            # Placeholder for development
            return type('Response', (), {'text': '{"total_diagrams": 0, "filtered_diagrams": 0, "diagrams": []}'})()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[prompt, uploaded_file]
        )
    
    response = self._retry_with_backoff(_generate, "Extract IDV2 diagrams")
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

**Output Files:** 
- `responses_idv2/<base>-idv2-diagrams.json`
- `responses_idv2/diagrams/diagram_D001_page12.png`, etc.

**State Tracking:**
```json
{
  "extract_idv2_diagrams": {
    "status": "SUCCESS",
    "mode": "idv2",
    "total_diagrams": 45,
    "filtered_diagrams": 12,
    "output_file": "runs/.../responses_idv2/document-idv2-diagrams.json"
  }
}
```

**Validation:** JSON must parse successfully and contain `diagrams` array. Each diagram must have valid `diagram_id`, `page_number`, and `image_filename`. Retry up to 3 times with exponential backoff on failure.

---

### Step 4 — Generate QSV1-Style Explanations for Each Diagram

**Implementation**: New `step_4_generate_idv2_explanations()` in `run_pipeline.py` + new script `scripts/4_generate_idv2_explanations.py`

**This step replaces the "combine markdown" step from BNV1/QSV1.**

**Sub-steps:**

#### 4a. Load extracted diagrams

```python
def load_diagrams(responses_dir: str, base_name: str) -> dict:
    """Load extracted diagrams JSON."""
    diagrams_path = os.path.join(responses_dir, f"{base_name}-idv2-diagrams.json")
    return load_json(diagrams_path)
```

#### 4b. Generate explanation for each diagram

For each diagram, send the image + context to Gemini and request QSV1-style explanation.

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_IDV2_EXPLAIN_PROMPT = """You are an educational content generator. I will provide a diagram extracted from academic lecture notes.

Your task: Generate an ultra-short QSV1-style explanation that describes ONLY what is visible in the diagram.

Rules:
- Use bullet points ONLY
- Each bullet: 1-7 words maximum
- NO examples, NO elaboration, NO context beyond what's shown
- Focus on: labels, arrows, relationships, flow, components
- Preserve technical terminology from diagram
- NO invented information

Diagram Context:
- Title: {{title}}
- Type: {{diagram_type}}
- Source: {{source_context}}

Return explanation as plain text with bullets, like:

- New → Ready → Running
- Running → Blocked (I/O wait)
- Blocked → Ready (I/O complete)  
- Running → Terminated (exit)
"""

def generate_idv2_explanation(
    self,
    diagram_image_path: str,
    diagram_metadata: dict,
    prompt: Optional[str] = None
) -> str:
    """Generate QSV1-style explanation for a single diagram."""
    prompt = prompt or self.DEFAULT_IDV2_EXPLAIN_PROMPT
    
    # Fill in template variables
    prompt = prompt.replace('{{title}}', diagram_metadata.get('title', 'Unknown'))
    prompt = prompt.replace('{{diagram_type}}', diagram_metadata.get('diagram_type', 'diagram'))
    prompt = prompt.replace('{{source_context}}', diagram_metadata.get('source_context', 'N/A'))
    
    # Upload diagram image
    uploaded_image = self.upload_file(diagram_image_path)
    
    self._log_info(f"Generating IDV2 explanation for: {diagram_metadata.get('title', 'Unknown')}")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            return type('Response', (), {'text': '- Placeholder explanation\n- For development'})()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[prompt, uploaded_image]
        )
    
    response = self._retry_with_backoff(_generate, f"Generate IDV2 explanation: {diagram_metadata.get('diagram_id')}")
    content = response.text if hasattr(response, 'text') else str(response)
    
    # Cleanup
    if self.request_delay > 0:
        time.sleep(self.request_delay)
    
    try:
        if GEMINI_AVAILABLE and hasattr(uploaded_image, 'name'):
            self.delete_file(uploaded_image.name)
    except Exception as e:
        self._log_warning(f"Failed to delete uploaded image: {e}")
    
    return content.strip()
```

#### 4c. Format as Markdown

```python
def format_idv2_as_markdown(diagrams_data: dict, explanations: list, base_name: str) -> str:
    """Convert diagrams and explanations to formatted markdown."""
    md_lines = [
        f"# IDV2: Important Diagrams with Micro-Explanations",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        f"**Total Diagrams**: {diagrams_data['filtered_diagrams']}\n",
        "---\n",
        "## Table of Contents\n"
    ]
    
    # TOC
    for i, diagram in enumerate(diagrams_data['diagrams'], 1):
        md_lines.append(f"{i}. [{diagram['title']}](#{diagram['diagram_id'].lower()}) (Page {diagram['page_number']})")
    
    md_lines.append("\n---\n")
    
    # Diagrams with explanations
    for i, (diagram, explanation) in enumerate(zip(diagrams_data['diagrams'], explanations), 1):
        md_lines.extend([
            f"\n## {i}. {diagram['title']} {{#{diagram['diagram_id'].lower()}}}\n",
            f"**Type**: {diagram['diagram_type']} | **Page**: {diagram['page_number']} | **Source**: {diagram['source_context']}\n",
            f"![{diagram['title']}](diagrams/{diagram['image_filename']})\n",
            "**Key Points:**",
            explanation,
            "\n---\n"
        ])
    
    return "\n".join(md_lines)
```

**Output Files:**
- `responses_idv2/<base>-idv2-explanations.json` (intermediate, deleted on cleanup)
- `output/<base>-idv2.md` (final output, kept)

**State Tracking:**
```json
{
  "generate_idv2_explanations": {
    "status": "SUCCESS",
    "mode": "idv2",
    "total_diagrams": 12,
    "explanations_generated": 12,
    "output_file": "runs/.../output/document-idv2.md"
  }
}
```

---

### Step 5 — Convert Markdown to PDF

**Implementation**: Use existing `step_5_convert_to_pdf()` from `run_pipeline.py` — *identical to all other modes*

**Action:**
1. Execute `scripts/5_md_to_pdf.py`
2. Input: `output/<base>-idv2.md`
3. Output: `output/<base>-idv2.pdf`
4. Copy diagram images to appropriate location for PDF embedding
5. Uses Pandoc + XeLaTeX for professional formatting (falls back to other methods if unavailable)

**Special Consideration:** Ensure diagram images are accessible from markdown file location for proper embedding.

**State Tracking:**
```json
{
  "convert_idv2_to_pdf": {
    "status": "SUCCESS",
    "mode": "idv2",
    "output_file": "runs/.../output/document-idv2.pdf"
  }
}
```

---

### Step 6 — Cleanup Intermediate Files

**Implementation**: Use existing `step_6_cleanup()` from `run_pipeline.py` — *modified for IDV2*

**Action:**
1. Execute `scripts/6_cleanup.py`
2. If `success=True` and not `--keep-intermediate`:
   - Delete intermediate JSON files in `responses_idv2/`:
     * `<base>-idv2-explanations.json`
   - Keep diagram images (referenced in final PDF):
     * `responses_idv2/diagrams/*.png`
   - Keep diagram metadata:
     * `<base>-idv2-diagrams.json`
   - Keep only final outputs in `output/`:
     * `<base>-idv2.md`
     * `<base>-idv2.pdf`
3. If `success=False`, keep ALL intermediate files for debugging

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

* **All explanations must describe only visible content:** Explanations can ONLY reference elements actually present in the diagram image. No invented labels, arrows, or components.
* **QSV1 style enforcement:** Explanations must be ultra-short (1-7 words per bullet). Any verbose output is rejected and regenerated.
* **No external context injection:** Diagram explanations should not reference information from other pages or external sources — only what's in the image.
* **Human-in-the-loop for validation:** Diagrams with importance_score < 0.70 are automatically excluded. Manual review recommended for borderline cases.
* **Log everything:** All API calls, retries, and decisions are logged to `logs/pipeline.log` with run-id for full auditability (consistent with existing logging pattern).
* **Validation at every step:** JSON parsing failures trigger retries (up to 3 attempts with exponential backoff, consistent with `GeminiClient` behavior).

---

## Implementation Notes & Edge Cases

### JSON Parsing Reliability
* **Robust extraction:** If Gemini returns markdown code fences or extra text around JSON, extract the substring between first `{`/`[` and last matching bracket before parsing (similar to `clean_markdown()` in `file_utils.py`).
* **Retry logic:** Use `GeminiClient._retry_with_backoff()` for all API calls (3 attempts: 1s, 4s, 10s delays).
* **Validation:** Each JSON response must parse successfully and match expected schema. Log failures with full context.

### Image Extraction Challenges
* **Base64 size limits:** Very high-resolution diagrams may exceed API limits. Implement automatic downscaling if needed.
* **Vector vs. raster:** PyMuPDF can extract both, but vector diagrams may need rasterization for Gemini Vision.
* **Multi-panel diagrams:** Large diagrams spanning multiple sub-figures should be extracted as single units.

### Fallback Strategies
* **If diagram extraction returns empty:** Log warning, check if PDF has selectable text/images. May need OCR preprocessing.
* **If explanation generation fails for a diagram:** Log error, use placeholder explanation, continue with remaining diagrams (don't fail entire pipeline).
* **If importance filtering is too aggressive:** Automatically lower threshold from 0.70 to 0.60 and retry once.

### Performance Considerations
* **Single PDF upload:** IDV2 uploads the full PDF once for diagram extraction (more efficient than chunking).
* **Rate limiting:** Use existing `--api-delay` flag (default 2.0s) between explanation requests to avoid Gemini API rate limits.
* **Image processing overhead:** PNG encoding/decoding adds latency but ensures quality preservation.
* **Parallel processing:** NOT RECOMMENDED for explanation generation — process diagrams sequentially to respect rate limits.

### Future Enhancements (out of scope for v1)
* **Diagram clustering:** Group similar/related diagrams together in output.
* **Interactive annotations:** Generate clickable regions on diagrams with popup explanations.
* **Diagram comparison:** Highlight differences between similar diagrams (e.g., "before/after" scenarios).
* **Auto-captioning:** Generate full-sentence captions in addition to QSV1 bullets.
* **Diagram quality scoring:** Identify low-quality/blurry diagrams and flag for manual review.
* **LaTeX diagram rendering:** Detect and render LaTeX-based diagrams separately.

---

## Integration Checklist for Codebase

### Files to Create
1. **`scripts/3_extract_idv2_diagrams.py`** — Extract diagrams from full PDF with importance ranking
2. **`scripts/4_generate_idv2_explanations.py`** — Generate QSV1-style explanations for each diagram and format markdown

### Files to Modify
1. **`utils/gemini_client.py`**:
   - Add `DEFAULT_IDV2_EXTRACT_PROMPT`
   - Add `DEFAULT_IDV2_EXPLAIN_PROMPT`
   - Add `extract_idv2_diagrams(pdf_path, min_importance, max_diagrams)` method
   - Add `generate_idv2_explanation(diagram_image_path, diagram_metadata)` method

2. **`utils/cli_args.py`**:
   - Update `--mode` choices to include `'idv2'`: `choices=['bnv1', 'qsv1', 'spqv1', 'idv2']`
   - Add `--min-importance` flag for diagram filtering (default: 0.70)
   - Add `--max-diagrams` flag for limiting output (default: 15)

3. **`scripts/run_pipeline.py`**:
   - Add `step_1_5_plan_chunks()` modification to skip for IDV2 mode
   - Add `step_2_chunk_pdf()` modification to skip for IDV2 mode
   - Add `step_3_extract_idv2_diagrams()` method
   - Add `step_4_generate_idv2_explanations()` method
   - Update `run()` method to route IDV2 mode to new steps
   - Update state keys: `extract_idv2_diagrams`, `generate_idv2_explanations`, `convert_idv2_to_pdf`

4. **`scripts/6_cleanup.py`**:
   - Add cleanup rules for `responses_idv2/*.json` files (delete intermediate, keep diagrams and final)

### Testing Strategy
1. **Unit tests** (`tests/test_idv2.py`):
   - Test diagram JSON parsing and validation
   - Test explanation formatting
   - Test base64 image encoding/decoding
   - Test markdown assembly with image references

2. **Integration test**:
   ```bash
   python scripts/run_pipeline.py --input test_document.pdf --mode idv2 --output-dir ./test_runs --verbose
   ```

3. **Validation checklist**:
   - [ ] IDV2 skips chunking steps properly
   - [ ] Full PDF upload works with large files
   - [ ] Diagram images extract correctly
   - [ ] Importance filtering works as expected
   - [ ] QSV1-style explanations are concise
   - [ ] State tracking follows existing pattern
   - [ ] File naming matches `<base>-idv2.md/pdf` convention
   - [ ] Cleanup preserves diagram images and final outputs
   - [ ] Resume capability works (can resume after Step 3 failure)
   - [ ] Logging follows existing pattern (run-id, step markers)
   - [ ] Rate limiting respects `--api-delay` flag
   - [ ] Image embedding in PDF works correctly

---

## Metrics to Collect (for future improvement)

* **extraction_recall**: Percentage of actual diagrams successfully detected
* **extraction_precision**: Percentage of detected items that are meaningful diagrams (not decorative)
* **avg_importance_score**: Mean importance score of included diagrams
* **explanation_conciseness**: Average word count per explanation (should be < 10 words/bullet)
* **human_QA_pass_rate**: Manual validation of explanation accuracy
* **diagram_diversity**: Distribution across diagram types (flowchart, architecture, etc.)
* **latency_per_stage**: Step-by-step performance profiling
* **API_cost_tracking**: Number of API calls and tokens used per run
