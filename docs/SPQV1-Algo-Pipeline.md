

# SPQV1 — Polished Algorithm & Pipeline Specification

**Goal:** From a base PDF, produce a *high-confidence, compact set* of 5-mark and 10-mark exam questions (SPQV1). We do this by: (A) extracting all exam-answerable *answers*, (B) filtering to the most probable topics, (C) reverse-generating canonical direct questions, and (D) producing alternate phrasings — all while using Gemini's PDF upload capability for best extraction fidelity.

**Integration Note:** SPQV1 integrates into the existing pipeline as `--mode spqv1`, following the same 7-step architecture as BNV1 and QSV1 modes. It leverages existing semantic chunking infrastructure but processes chunks differently to generate exam questions instead of notes.

---

## SPQV1 Pipeline Architecture

**SPQV1 follows the existing 7-step pipeline:**

1. **Step 1**: DOCX → PDF conversion (if needed) — *same as BNV1/QSV1*
2. **Step 1.5**: Semantic chunk planning via Gemini — *same as BNV1/QSV1*
3. **Step 2**: PDF → Dynamic semantic chunks (5-12 pages each) — *same as BNV1/QSV1*
4. **Step 3**: Process each chunk → Extract candidate answer-units (AUX) with probability metrics → Save as `<base>-r{N}.json` in `responses_spqv1/`
5. **Step 4**: Combine all AUX → Filter to high-probability topics → Generate questions with scoring → Save as `<base>-spqv1.md`
6. **Step 5**: Convert final markdown to `<base>-spqv1.pdf` — *uses existing conversion*
7. **Step 6**: Cleanup intermediate files (only on success) — *same as BNV1/QSV1*

**Key Difference:** SPQV1 processes the *same semantic chunks* as BNV1/QSV1 but extracts question candidates instead of generating notes.

---

## High-level constraints / design decisions

* **Leverage existing chunking**: Use the same semantic chunks (5-12 pages) created by Step 1.5 and Step 2, avoiding redundant PDF processing
* **PDF upload per chunk**: Send each chunk PDF to Gemini for analysis (consistent with BNV1/QSV1 pattern)
* **Reverse-engineer by answers:** Identify finite, self-contained answers first; generate questions from them second
* **No hallucination policy:** LLM enrichment via web is permitted only to *fill gaps in canonical phrasing* or to estimate concept importance — but never to add new, unsupported facts that change the canonical answer. All generated questions must be answerable from the chunk content + enriched canonical answer
* **Focus only on 5- and 10-mark** exam items
* **Variable K:** Number of final SPQV1 questions changes depending on content; default target ~8–12 for ~50-page notes. Use scoring elbow method to choose final K
* **Consistent with codebase**: Follow existing patterns from `gemini_client.py` (exponential backoff retry, file upload, cleanup), `run_pipeline.py` (state tracking, mode-based routing), and `file_utils.py` (atomic writes, JSON handling)

---

## Data models (JSON schemas)

### 1) Candidate Answer Unit (AUX) — JSON returned from each chunk (Step 3)

**Filename**: `responses_spqv1/<base>-r{chunk_index}.json` (e.g., `main-r1.json`, `main-r2.json`)

```json
{
  "chunk_index": 1,
  "chunk_pages": "1-7",
  "chunk_topic": "Intro & OS Basics",
  "topics": [
    {
      "id": "T001",
      "title": "Process State Model",
      "page_range": "5-7",
      "tags": ["process", "diagram", "core"],
      "metrics": {
        "concept_weight": 0.92,
        "content_density": 0.88,
        "dependency_weight": 0.76,
        "diagram_relevance": 0.91,
        "explanation_length_score": 0.84,
        "past_paper_signal": 0.79,
        "stability_score": 0.88,
        "fanout_score": 0.83,
        "instructor_emphasis_score": 0.81
      },
      "overall_score": 0.89
    }
  ]
}
```

**Note**: Each chunk produces its own AUX JSON file. These are later combined in Step 4.

### 2) Combined and Filtered AUX (Step 4 intermediate)

**Filename**: `responses_spqv1/<base>-combined-aux.json` (intermediate, not kept on success)

Same structure as individual AUX but aggregated from all chunks with cross-chunk deduplication applied. Topics are sorted by `overall_score` descending and filtered to high-probability candidates only.

```json
{
  "source_chunks": [1, 2, 3, 4, 5],
  "total_candidates": 45,
  "filtered_candidates": 18,
  "topics": [
    {
      "id": "T001",
      "title": "Process State Model",
      "source_chunk": 2,
      "page_range": "12-14",
      "tags": ["process", "diagram", "core"],
      "metrics": { /* same as above */ },
      "overall_score": 0.89
    }
  ]
}
```

### 3) Question Candidate object (Step 4 final output)

**Filename**: `responses_spqv1/<base>-questions.json` (intermediate, not kept on success)

```json
{
  "questions": [
    {
      "question_id": "Q001",
      "topic_id": "T001",
      "marks": 10,
      "canonical_question": "Explain the Process State Model with a labeled diagram.",
      "alternate_phrasings": [
        "Describe process states and transitions with a diagram.",
        "Explain process state model and context-switching."
      ],
      "model_answer": "The Process State Model describes...",
      "score_metrics": {
        "concept_importance": 0.92,
        "content_density": 0.88,
        "dependency_centrality": 0.76,
        "exam_friendliness": 0.86,
        "past_pattern_signal": 0.78,
        "redundancy_overlap": 0.12,
        "composite_score": 0.87
      }
    }
  ],
  "recommended_distribution": {
    "total_questions": 10,
    "questions_10m": 6,
    "questions_5m": 4
  }
}
```

---

## Step-by-step pipeline (detailed)

### Step 0 — Inputs & environment setup

**Command Line Interface:**
```bash
python scripts/run_pipeline.py --input document.pdf --mode spqv1 --output-dir ./runs
```

**CLI Arguments (from `cli_args.py`):**
* `--mode spqv1` — Required to activate SPQV1 mode
* `--input` — Input PDF or DOCX file
* `--output-dir` — Base directory for run outputs (default: `./runs`)
* `--chunk-pages` — Pages per chunk for fallback (default: 10)
* `--model` — Gemini model to use (default: `gemini-2.0-flash-001`)
* `--api-delay` — Delay between API requests (default: 2.0s)
* `--keep-intermediate` — Keep intermediate files even on success
* `--verbose` — Enable verbose logging

**Environment Variables:**
* `GEMINI_API_KEY` — Required, loaded via `python-dotenv` from `.env` file

**Run Folder Layout** (`runs/<run_id>/`):
```
runs/run_20251118_143022/
├── input/                    # Step 1 output
│   └── document.pdf
├── chunks/                   # Step 2 output
│   ├── document-c1.pdf
│   ├── document-c2.pdf
│   ├── document-manifest.json
│   └── document-chunk-plan.json  # Step 1.5 output
├── responses_spqv1/         # Step 3 & 4 outputs
│   ├── document-r1.json     # AUX from chunk 1
│   ├── document-r2.json     # AUX from chunk 2
│   ├── document-combined-aux.json  # Combined (cleaned up)
│   └── document-questions.json     # Final questions (cleaned up)
├── output/                   # Step 4 & 5 final outputs
│   ├── document-spqv1.md    # Final markdown
│   └── document-spqv1.pdf   # Final PDF
└── logs/
    └── pipeline.log
```

---

### Step 1 — Prepare Input (DOCX → PDF conversion if needed)

**Implementation**: Use existing `step_1_prepare_input()` from `run_pipeline.py` — *identical to BNV1/QSV1*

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

**Implementation**: Use existing `step_1_5_plan_chunks()` from `run_pipeline.py` — *identical to BNV1/QSV1*

**Action:** 
1. Upload full PDF to Gemini via `scripts/1.5_plan_chunks.py`
2. Request intelligent chunk boundaries (5-12 pages, concept-aware)
3. Save plan to `chunks/<base>-chunk-plan.json`
4. On failure, fall back to fixed-size chunking

**State Tracking:**
```json
{
  "plan_chunks": {
    "status": "SUCCESS",
    "chunk_plan": "runs/.../chunks/document-chunk-plan.json",
    "num_chunks": 5,
    "method": "semantic"
  }
}
```

---

### Step 2 — Chunk PDF using Semantic Boundaries

**Implementation**: Use existing `step_2_chunk_pdf()` from `run_pipeline.py` — *identical to BNV1/QSV1*

**Action:**
1. Execute `scripts/2_chunk_pdf.py` with chunk plan
2. Create `<base>-c1.pdf`, `<base>-c2.pdf`, etc. in `chunks/`
3. Generate manifest JSON with chunk metadata

**Output:** `chunks/<base>-manifest.json`, `chunks/<base>-c{N}.pdf` files

**State Tracking:**
```json
{
  "chunk_pdf": {
    "status": "SUCCESS",
    "manifest": "runs/.../chunks/document-manifest.json",
    "num_chunks": 5
  }
}
```

---

### Step 3 — Extract Candidate Answer Units (AUX) from Each Chunk

**Implementation**: New `step_3_generate_spqv1_chunks()` in `run_pipeline.py` + new script `scripts/3_generate_spqv1_aux.py`

**Action:** For each chunk PDF, upload to Gemini and extract answer-unit candidates.

**Script:** `scripts/3_generate_spqv1_aux.py`
```python
def extract_aux_from_chunk(
    input_path: str,
    output_path: str,
    chunk_index: int,
    chunk_info: dict,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """Extract AUX candidates from a single PDF chunk."""
    client = GeminiClient(api_key=api_key, model=model, logger=logging.getLogger())
    
    # Generate AUX using new method
    aux_content = client.generate_spqv1_aux(input_path, chunk_index, chunk_info)
    
    # Parse and validate JSON
    aux_data = json.loads(aux_content)
    
    # Save atomically
    save_json(output_path, aux_data)
    
    return True
```

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_SPQV1_AUX_PROMPT = """You are an exam question analyst. I will attach a PDF chunk from lecture notes.
Your task: identify every self-contained exam-answerable unit (atomic answers) suitable for 5-mark or 10-mark questions.

For each unit, return a JSON object with:
- id: unique id (e.g., "T001", "T002")
- title: short descriptive label (3-7 words)
- page_range: pages where this unit is located relative to chunk (e.g., "2-4")
- tags: array of keywords ["definition","algorithm","diagram","comparison","list","cause-effect"]
- metrics: object with these fields, each scored [0,1]:
  * concept_weight: how fundamental is this concept?
  * content_density: how much explanation does it require?
  * dependency_weight: how many other topics depend on this?
  * diagram_relevance: does it need/have diagrams?
  * explanation_length_score: answer length appropriateness
  * past_paper_signal: likely to appear in exams (use online patterns)
  * stability_score: how stable/canonical is this concept?
  * fanout_score: how useful for understanding other topics?
  * instructor_emphasis_score: emphasis in notes
- overall_score: composite score [0,1] (weighted average)

Return ONLY valid JSON with this structure:
{
  "chunk_index": {{chunk_index}},
  "chunk_pages": "{{chunk_start}}-{{chunk_end}}",
  "chunk_topic": "{{chunk_topic}}",
  "topics": [
    {
      "id": "T001",
      "title": "Process State Model",
      "page_range": "2-4",
      "tags": ["process", "diagram", "core"],
      "metrics": {
        "concept_weight": 0.92,
        "content_density": 0.88,
        "dependency_weight": 0.76,
        "diagram_relevance": 0.91,
        "explanation_length_score": 0.84,
        "past_paper_signal": 0.79,
        "stability_score": 0.88,
        "fanout_score": 0.83,
        "instructor_emphasis_score": 0.81
      },
      "overall_score": 0.89
    }
  ]
}

Notes:
- Use reliable online sources to estimate concept importance/exam probability
- DO NOT invent facts or content not in the PDF
- Page ranges are relative to THIS CHUNK (1-indexed within chunk)
- Focus on concepts that would make good 5m or 10m questions
"""

def generate_spqv1_aux(
    self,
    pdf_path: str,
    chunk_index: int,
    chunk_info: dict,
    prompt: Optional[str] = None
) -> str:
    """Generate SPQV1 AUX (Answer Units) from PDF chunk."""
    prompt = prompt or self.DEFAULT_SPQV1_AUX_PROMPT
    
    # Fill in template variables
    prompt = prompt.replace('{{chunk_index}}', str(chunk_index))
    prompt = prompt.replace('{{chunk_start}}', str(chunk_info.get('start_page', '')))
    prompt = prompt.replace('{{chunk_end}}', str(chunk_info.get('end_page', '')))
    prompt = prompt.replace('{{chunk_topic}}', chunk_info.get('topic', 'Unknown'))
    
    # Upload PDF and generate
    uploaded_file = self.upload_file(pdf_path)
    
    self._log_info(f"Generating SPQV1 AUX for chunk {chunk_index}: {pdf_path}")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            # Placeholder for development
            return type('Response', (), {'text': '{"chunk_index": 1, "topics": []}'})()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[prompt, uploaded_file]
        )
    
    response = self._retry_with_backoff(_generate, f"Generate SPQV1 AUX chunk {chunk_index}")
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

**Output Files:** `responses_spqv1/<base>-r1.json`, `<base>-r2.json`, etc.

**State Tracking:**
```json
{
  "generate_spqv1_chunks": {
    "status": "SUCCESS",
    "mode": "spqv1",
    "total_chunks": 5,
    "successful": 5,
    "failed": 0
  }
}
```

**Validation:** Each JSON must parse successfully and contain `chunk_index` and `topics` array. Retry up to 3 times with exponential backoff on failure.

---

### Step 4 — Combine, Filter, and Generate Questions

**Implementation**: New `step_4_combine_and_generate_questions()` in `run_pipeline.py` + new script `scripts/4_generate_spqv1_questions.py`

**This step replaces the "combine markdown" step from BNV1/QSV1 with question generation logic.**

**Sub-steps:**

#### 4a. Combine AUX from all chunks

```python
def combine_aux_files(responses_dir: str, base_name: str) -> dict:
    """Combine all AUX JSON files into one structure."""
    aux_files = list_files(responses_dir, f"{base_name}-r*.json")
    aux_files.sort(key=lambda f: extract_chunk_num(f))
    
    combined = {
        "source_chunks": [],
        "total_candidates": 0,
        "topics": []
    }
    
    seen_titles = set()
    
    for aux_file in aux_files:
        aux_data = load_json(aux_file)
        chunk_idx = aux_data['chunk_index']
        combined['source_chunks'].append(chunk_idx)
        
        for topic in aux_data.get('topics', []):
            # Deduplicate by title
            if topic['title'] in seen_titles:
                continue
            seen_titles.add(topic['title'])
            
            # Add source chunk info
            topic['source_chunk'] = chunk_idx
            combined['topics'].append(topic)
    
    combined['total_candidates'] = len(combined['topics'])
    return combined
```

#### 4b. Filter to high-probability topics

```python
def filter_aux_topics(combined_aux: dict, target_count: int = 20) -> dict:
    """Filter to top candidates by overall_score."""
    # Sort by overall_score descending
    sorted_topics = sorted(
        combined_aux['topics'],
        key=lambda t: t.get('overall_score', 0),
        reverse=True
    )
    
    # Apply score threshold (e.g., keep only score >= 0.70)
    threshold = 0.70
    filtered = [t for t in sorted_topics if t.get('overall_score', 0) >= threshold]
    
    # Limit to target count
    filtered = filtered[:target_count]
    
    return {
        "source_chunks": combined_aux['source_chunks'],
        "total_candidates": combined_aux['total_candidates'],
        "filtered_candidates": len(filtered),
        "topics": filtered
    }
```

#### 4c. Generate questions from filtered topics

Upload the filtered AUX JSON to Gemini and request question generation.

**Gemini Client Method** (add to `utils/gemini_client.py`):
```python
DEFAULT_SPQV1_QUESTIONS_PROMPT = """You are an exam question generator. I will provide JSON containing high-probability exam topics extracted from lecture notes.

Your task: For each topic, generate:
1. One canonical 10-mark question (comprehensive, requires detailed explanation)
2. One canonical 5-mark question (focused, requires concise explanation)
3. 2-3 alternate phrasings for EACH question (different wording, same answer)
4. Score metrics for question quality

Return ONLY valid JSON with this structure:
{
  "questions": [
    {
      "question_id": "Q001",
      "topic_id": "T001",
      "marks": 10,
      "canonical_question": "Explain the Process State Model with a labeled diagram.",
      "alternate_phrasings": [
        "Describe the different states of a process and transitions between them.",
        "Explain how processes move between states in an operating system."
      ],
      "model_answer": "The Process State Model consists of five states: New, Ready, Running, Waiting, and Terminated. A process transitions between these states based on scheduler decisions and I/O operations. [Key points: state definitions, transition triggers, diagram description]",
      "score_metrics": {
        "concept_importance": 0.92,
        "content_density": 0.88,
        "dependency_centrality": 0.76,
        "exam_friendliness": 0.86,
        "past_pattern_signal": 0.78,
        "redundancy_overlap": 0.12,
        "composite_score": 0.87
      }
    },
    {
      "question_id": "Q002",
      "topic_id": "T001",
      "marks": 5,
      "canonical_question": "List and briefly describe the five process states.",
      "alternate_phrasings": [
        "Name the states a process can be in.",
        "What are the different process states?"
      ],
      "score_metrics": {
        "concept_importance": 0.92,
        "content_density": 0.88,
        "dependency_centrality": 0.76,
        "exam_friendliness": 0.90,
        "past_pattern_signal": 0.85,
        "redundancy_overlap": 0.15,
        "composite_score": 0.85
      }
    }
  ],
  "recommended_distribution": {
    "total_questions": 10,
    "questions_10m": 6,
    "questions_5m": 4
  }
}

Requirements:
- Generate questions for ALL topics provided
- Each topic should have at least one 10m and one 5m question
- Alternate phrasings must test the SAME knowledge
- Score metrics should reflect question quality and exam-appropriateness
- DO NOT hallucinate facts not in the original topic data
- Keep output concise to avoid token limits (no model answers)
"""

def generate_spqv1_questions(
    self,
    filtered_aux: dict,
    prompt: Optional[str] = None
) -> str:
    """Generate exam questions from filtered AUX topics."""
    prompt = prompt or self.DEFAULT_SPQV1_QUESTIONS_PROMPT
    
    # Convert filtered AUX to formatted text for Gemini
    aux_text = json.dumps(filtered_aux, indent=2)
    full_prompt = f"{prompt}\n\nFiltered Topics JSON:\n{aux_text}"
    
    self._log_info("Generating SPQV1 questions from filtered AUX")
    
    def _generate():
        if not GEMINI_AVAILABLE:
            return type('Response', (), {'text': '{"questions": [], "recommended_distribution": {}}'})()
        
        return self.client.models.generate_content(
            model=self.model,
            contents=[full_prompt]
        )
    
    response = self._retry_with_backoff(_generate, "Generate SPQV1 questions")
    content = response.text if hasattr(response, 'text') else str(response)
    
    if self.request_delay > 0:
        time.sleep(self.request_delay)
    
    return content
```

#### 4d. Score and rank questions

```python
def score_and_rank_questions(questions_data: dict) -> dict:
    """Apply composite scoring and rank questions."""
    questions = questions_data.get('questions', [])
    
    # Composite score formula (if not already computed by Gemini)
    for q in questions:
        if 'composite_score' not in q.get('score_metrics', {}):
            metrics = q.get('score_metrics', {})
            score = (
                0.20 * metrics.get('concept_importance', 0) +
                0.12 * metrics.get('content_density', 0) +
                0.13 * metrics.get('dependency_centrality', 0) +
                0.15 * metrics.get('exam_friendliness', 0) +
                0.10 * metrics.get('past_pattern_signal', 0) -
                0.10 * metrics.get('redundancy_overlap', 0) +
                0.14 * metrics.get('coverage_gain', 0.5) +
                0.06 * metrics.get('instructor_emphasis_score', 0.5)
            )
            q['score_metrics']['composite_score'] = max(0.0, min(1.0, score))
    
    # Sort by composite score
    questions.sort(key=lambda q: q.get('score_metrics', {}).get('composite_score', 0), reverse=True)
    
    # Select top K using elbow method (simplified: top 10-12)
    target_k = min(12, len(questions))
    selected = questions[:target_k]
    
    return {
        "questions": selected,
        "recommended_distribution": questions_data.get('recommended_distribution', {}),
        "total_candidates": len(questions),
        "selected_count": len(selected)
    }
```

#### 4e. Format as Markdown

```python
def format_questions_as_markdown(questions_data: dict, base_name: str) -> str:
    """Convert questions JSON to formatted markdown."""
    md_lines = [
        f"# SPQV1: Statistically Probable Questions",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        f"**Total Questions**: {questions_data['selected_count']}",
        f"**Recommended Distribution**: {questions_data['recommended_distribution']['questions_10m']} × 10-mark, {questions_data['recommended_distribution']['questions_5m']} × 5-mark\n",
        "---\n",
        "## Table of Contents\n"
    ]
    
    # TOC
    for i, q in enumerate(questions_data['questions'], 1):
        md_lines.append(f"{i}. [{q['canonical_question']}](#{q['question_id'].lower()}) ({q['marks']}m)")
    
    md_lines.append("\n---\n")
    
    # Questions
    for i, q in enumerate(questions_data['questions'], 1):
        md_lines.extend([
            f"\n## Question {i} ({q['marks']}-mark) {{#{q['question_id'].lower()}}}\n",
            f"**Canonical**: {q['canonical_question']}\n",
            "**Alternate Phrasings**:",
            *[f"- {alt}" for alt in q['alternate_phrasings']],
            f"\n**Model Answer Outline**:",
            f"{q['model_answer']}\n",
            f"**Score**: {q['score_metrics']['composite_score']:.2f}",
            f"**Topic**: {q.get('topic_id', 'N/A')}\n"
        ])
    
    return "\n".join(md_lines)
```

**Output Files:**
- `responses_spqv1/<base>-combined-aux.json` (intermediate, deleted on cleanup)
- `responses_spqv1/<base>-questions.json` (intermediate, deleted on cleanup)
- `output/<base>-spqv1.md` (final output, kept)

**State Tracking:**
```json
{
  "combine_spqv1_and_generate": {
    "status": "SUCCESS",
    "mode": "spqv1",
    "total_candidates": 45,
    "filtered_candidates": 18,
    "final_questions": 10,
    "output_file": "runs/.../output/document-spqv1.md"
  }
}
```

---

---

### Step 5 — Convert Markdown to PDF

**Implementation**: Use existing `step_5_convert_to_pdf()` from `run_pipeline.py` — *identical to BNV1/QSV1*

**Action:**
1. Execute `scripts/5_md_to_pdf.py`
2. Input: `output/<base>-spqv1.md`
3. Output: `output/<base>-spqv1.pdf`
4. Uses Pandoc + XeLaTeX for professional formatting (falls back to other methods if unavailable)

**State Tracking:**
```json
{
  "convert_spqv1_to_pdf": {
    "status": "SUCCESS",
    "mode": "spqv1",
    "output_file": "runs/.../output/document-spqv1.pdf"
  }
}
```

---

### Step 6 — Cleanup Intermediate Files

**Implementation**: Use existing `step_6_cleanup()` from `run_pipeline.py` — *identical to BNV1/QSV1*

**Action:**
1. Execute `scripts/6_cleanup.py`
2. If `success=True` and not `--keep-intermediate`:
   - Delete `chunks/` directory
   - Delete intermediate JSON files in `responses_spqv1/`:
     * `<base>-r*.json` (individual AUX files)
     * `<base>-combined-aux.json`
     * `<base>-questions.json`
   - Keep only final outputs in `output/`:
     * `<base>-spqv1.md`
     * `<base>-spqv1.pdf`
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

---

## Safety & Anti-Hallucination Rules (Hard Guards)

* **All questions must be answerable from chunk content:** Questions and model answers can ONLY reference content actually present in the PDF chunks. Web enrichment is allowed only to estimate *probability metrics* (e.g., past_paper_signal), not to add new factual content.
* **Require citations for enrichment:** If online sources influence scoring (e.g., "this concept frequently appears in exams"), log the heuristic source in metadata, but don't modify the canonical answer.
* **Human-in-the-loop for validation:** Questions with composite_score < 0.70 should be flagged for manual review in future iterations.
* **Log everything:** All API calls, retries, and decisions are logged to `logs/pipeline.log` with run-id for full auditability (consistent with existing logging pattern).
* **Validation at every step:** JSON parsing failures trigger retries (up to 3 attempts with exponential backoff, consistent with `GeminiClient` behavior).

---

---

## Implementation Notes & Edge Cases

### JSON Parsing Reliability
* **Robust extraction:** If Gemini returns markdown code fences or extra text around JSON, extract the substring between first `{`/`[` and last matching bracket before parsing (similar to `clean_markdown()` in `file_utils.py`).
* **Retry logic:** Use `GeminiClient._retry_with_backoff()` for all API calls (3 attempts: 1s, 4s, 10s delays).
* **Validation:** Each JSON response must parse successfully and match expected schema. Log failures with full context.

### Fallback Strategies
* **If AUX extraction fails for a chunk:** Log error, skip chunk, continue with remaining chunks (don't fail entire pipeline).
* **If question generation returns empty:** Fall back to top-N topics by overall_score and regenerate with simpler prompt.
* **If filtering is too aggressive:** Automatically lower threshold from 0.70 to 0.60 and retry once.

### Performance Considerations
* **Rate limiting:** Use existing `--api-delay` flag (default 2.0s) between chunk processing to avoid Gemini API rate limits.
* **Chunk reuse:** SPQV1 uses the same semantic chunks as BNV1/QSV1, so chunks/ can be reused if running multiple modes on same document.
* **Parallel processing:** NOT RECOMMENDED — rate limits are tight on free tier. Process chunks sequentially (consistent with BNV1/QSV1).

### Future Enhancements (out of scope for v1)
* **Weight tuning:** Add `--scoring-weights` CLI flag to customize composite score formula.
* **Target K control:** Add `--target-questions` and `--study-time-minutes` flags.
* **Web enrichment flag:** Add `--enrich-web` to enable/disable online concept importance lookups.
* **HTML preview:** Generate `output/<base>-spqv1-preview.html` for quick manual QA.
* **Backtest mode:** Compare generated questions against known past papers to tune weights.

---

## Integration Checklist for Codebase

### Files to Create
1. **`scripts/3_generate_spqv1_aux.py`** — Extract AUX from chunk PDFs
2. **`scripts/4_generate_spqv1_questions.py`** — Combine AUX, filter, generate questions, format markdown

### Files to Modify
1. **`utils/gemini_client.py`**:
   - Add `DEFAULT_SPQV1_AUX_PROMPT`
   - Add `DEFAULT_SPQV1_QUESTIONS_PROMPT`
   - Add `generate_spqv1_aux(pdf_path, chunk_index, chunk_info)` method
   - Add `generate_spqv1_questions(filtered_aux)` method

2. **`utils/cli_args.py`**:
   - Update `--mode` choices to include `'spqv1'`: `choices=['bnv1', 'qsv1', 'spqv1']`
   - (Future) Add `--target-questions`, `--enrich-web`, `--scoring-weights` flags

3. **`scripts/run_pipeline.py`**:
   - Add `step_3_generate_spqv1_chunks()` method
   - Add `step_4_generate_spqv1_questions()` method
   - Update `run()` method to route SPQV1 mode to new steps
   - Update state keys: `generate_spqv1_chunks`, `combine_spqv1_and_generate`, `convert_spqv1_to_pdf`

4. **`scripts/6_cleanup.py`**:
   - Add cleanup rules for `responses_spqv1/*.json` files (delete intermediate, keep final)

### Testing Strategy
1. **Unit tests** (`tests/test_spqv1.py`):
   - Test AUX JSON parsing and validation
   - Test question JSON parsing and validation
   - Test scoring formula
   - Test markdown formatting

2. **Integration test**:
   ```bash
   python scripts/run_pipeline.py --input test_document.pdf --mode spqv1 --output-dir ./test_runs --verbose
   ```

3. **Validation checklist**:
   - [ ] SPQV1 uses same semantic chunks as BNV1/QSV1
   - [ ] State tracking follows existing pattern
   - [ ] File naming matches `<base>-spqv1.md/pdf` convention
   - [ ] Cleanup removes intermediate JSONs on success
   - [ ] Resume capability works (can resume after Step 3 failure)
   - [ ] Logging follows existing pattern (run-id, step markers)
   - [ ] Rate limiting respects `--api-delay` flag

---

## Metrics to Collect (for future improvement)

* **precision@K**: Accuracy of generated questions vs past papers (when available)
* **coverage ratio**: Percentage of document topics represented in final questions
* **average confidence score**: Mean composite_score of selected questions
* **human QA pass rate**: Manual validation of question quality
* **latency per stage**: Step-by-step performance profiling
* **API cost tracking**: Number of API calls and tokens used per run

