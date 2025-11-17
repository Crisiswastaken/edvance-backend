Awesome — here’s an **extremely polished, implementation-ready SPQV1 algorithm** that combines your page-cutting + PDF-attachment approach with the scoring, reverse-engineering, and validation improvements we discussed. It’s written for direct copy into your repo docs or handed to Copilot to implement.

I keep it concrete: JSON schemas, exact Gemini prompt templates (for each stage), scoring math, selection heuristics, file outputs, safety guards, and practical engineering notes. This will let you implement SPQV1 with confidence.

---

# SPQV1 — Polished Algorithm & Pipeline Specification

**Goal:** From a base PDF (BNV1 + original notes), produce a *high-confidence, compact set* of 5-mark and 10-mark exam questions (SPQV1). We do this by: (A) extracting all exam-answerable *answers*, (B) filtering to the most probable topics, (C) reverse-generating canonical direct questions, and (D) producing alternate phrasings — all while using Gemini’s PDF upload capability for best extraction fidelity.

---

## Quick overview (one-line)

1. Upload full PDF → semantic analysis → JSON of candidate *answer-units* (AUX set).
2. For each candidate, record page range(s) (for later cut/paste).
3. Compile pages for entire AUX set into a compiled PDF; run a strict *filter* pass with Gemini to reduce to high-probability topics (Filtered AUX).
4. Compile Filtered AUX pages into Final PDF.
5. From Final PDF produce canonical 10m & 5m direct questions (reverse-generation).
6. For each direct question, generate N alternate phrasings (indirect variants).
7. Score, rank, and output final SPQV1 deliverables.

---

## High-level constraints / design decisions

* **Use PDF uploads everywhere** (Gemini handles PDF parsing better than local OCR/text extraction). We only cut pages locally when combining PDFs for narrower passes; otherwise send PDFs to Gemini.
* **Reverse-engineer by answers:** identify finite, self-contained answers first; generate questions from them second.
* **No hallucination policy:** LLM enrichment via web is permitted only to *fill gaps in canonical phrasing* or to estimate concept importance — but never to add new, unsupported facts that change the canonical answer. All generated questions must be answerable from BNV1 + enriched canonical answer.
* **Focus only on 5- and 10-mark** exam items.
* **Variable K:** number of final SPQV1 questions changes depending on content; default target ~8–12 for ~50-page notes. Use scoring elbow method to choose final K.

---

## Data models (JSON schemas)

### 1) Candidate Answer Unit (AUX) — top-level JSON returned from initial semantic pass

```json
{
  "topics": [
    {
      "id": "T001",
      "title": "Process State Model",
      "summary": "Concise 2-3 sentence canonical answer summary.",
      "page_range": "12-14",
      "estimated_5m_words": 60,
      "estimated_10m_words": 180,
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
    },
    ...
  ]
}
```

### 2) Filtered AUX (after filter pass)

Same structure but reduced `topics` array and updated `page_range` if recombined.

### 3) Question Candidate object (post-question-generation)

```json
{
  "question_id": "Q001",
  "topic_id": "T001",
  "marks": 10,
  "canonical_question": "Explain the Process State Model with a labeled diagram.",
  "alternate_phrasings": ["Describe process states and transitions with a diagram.","Explain process state model and context-switching."],
  "diagram_required": true,
  "model_answer_10m": "Full canonical 10m answer text...",
  "model_answer_5m": "Condensed 5m answer text...",
  "mark_map": ["Definition (2m)","States list (3m)","State transitions (2m)","Diagram labels (3m)"],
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
```

---

## Step-by-step pipeline (detailed)

### Step 0 — Inputs & env

* Input: `main.pdf` or `main.docx` (if docx, convert to pdf first).
* BNV1: existing improved notes (`<base>-bnv1.pdf`/`.md`) — recommended to accompany the original PDF. SPQV1 will primarily use `main.pdf` (original) but BNV1 can be provided as a secondary input for grounding canonical answers.
* Config flags: `--spqv1`, `--enrich-web` (bool), `--target-time` (minutes for student to study), `--max-questions` (hard cap).
* Run folder layout: `runs/<run-id>/input`, `runs/<run-id>/responses_spqv1/`, `runs/<run-id>/temp/`, `output/`.

---

### Step 1 — Full PDF semantic analysis (AUX generation)

**Action:** Upload the full PDF to Gemini in a single request with this prompt (exact). Return must be valid JSON matching "Candidate Answer Unit (AUX)" schema.

**Gemini Prompt — Semantic AUX Extraction**

```
You are a document analyst. I will attach a multi-page PDF (lecture notes). 
Your task: identify every self-contained exam-answerable unit (atomic answers) suitable for 5-mark or 10-mark questions.

For each unit, return a JSON object with:
- id: unique id
- title: short label
- summary: 2–3 sentence canonical answer
- page_range: the start-end pages where this unit is located (1-indexed)
- estimated_5m_words: words needed for a good 5m answer
- estimated_10m_words: words needed for a good 10m answer
- tags: ["definition","algorithm","diagram","comparison","list","cause-effect",...]
- metrics: { concept_weight, content_density, dependency_weight, diagram_relevance, explanation_length_score, past_paper_signal, stability_score, fanout_score, instructor_emphasis_score } each in [0,1]
- overall_score: composite in [0,1]

Return only valid JSON with a top-level key "topics": [ ... ].
Notes:
- Use both the PDF content and reliable online sources to compute concept importance/stability, but DO NOT invent facts for canonical answers.
- Page ranges must be accurate; if a concept spans multiple non-contiguous pages, provide the minimal covering range (e.g., "12-18").
```

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-aux.json`

**Validation:** Parse JSON, ensure `topics` exists, `page_range` integers valid, `overall_score` present. If parsing fails, try to extract JSON substring; if still fails, retry up to 2 times.

---

### Step 2 — Compile AUX pages into a Candidate PDF

**Action:** For each AUX topic in the JSON, extract the specified `page_range` from the original `main.pdf` and append them (in topic order by overall_score descending) into `runs/<run-id>/temp/aux_compiled.pdf`.

**Why:** This creates a compact PDF that contains the raw material for all candidate answers — ideal for the filter pass while still using PDF upload capabilities.

**Tooling:** PyMuPDF / fitz for reliable page extraction and concatenation.

---

### Step 3 — Filter pass: refine AUX → Filtered AUX

**Action:** Upload `aux_compiled.pdf` to Gemini with a strict filter prompt. Gemini will return a reduced JSON of the highest-probability topics. The filter should apply more stringent thresholds and consider cross-topic coverage.

**Gemini Prompt — High-Probability Filter (returns filtered JSON)**

```
You are a question-selection agent. I will attach a compact PDF containing candidate answer sections. 
Using the provided candidate topic JSON (attached as metadata), filter and return a reduced list of topics that are MOST LIKELY to produce 5-mark or 10-mark exam questions for an undergraduate exam. 

Return JSON with keys:
- selected_topics: [ { id, title, page_range, overall_score, reason } ... ]
- recommended_distribution: { "estimated_total_questions": N, "estimated_10m": X, "estimated_5m": Y }

Filtering rules:
- Prioritize topics with high overall_score, high concept_weight, diagram_relevance, and fanout_score.
- Ensure unit coverage: at least one topic from each major section unit if present.
- Target study budget: default ~10 questions for a 1-night study; select between 8–14 depending on density.
- If `--enrich-web` true, use online consensus to prefer universally emphasized concepts.

Return only valid JSON.
```

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-filtered.json`

**Action After Output:** Validate. If selection is too small (<6) or empty, lower threshold and re-run automatically once.

---

### Step 4 — Recompile Filtered pages into Final PDF

**Action:** Extract `page_range`s from filtered JSON and combine them into `runs/<run-id>/temp/final_spqv1_compiled.pdf`. This is the final focused PDF used to generate direct questions.

**Why:** reduces noise for question-generation pass and ensures Gemini attends only to the highest-probability material.

---

### Step 5 — Reverse Question Generation (direct questions)

**Action:** Upload `final_spqv1_compiled.pdf` to Gemini. Ask it to produce **direct canonical 10m and 5m questions** for each topic, together with model answers and mark maps.

**Gemini Prompt — Direct Question Generation**

```
You are an exam-question generator. I will attach a focused PDF that contains high-probability exam topics. 
For each topic present, generate:
- one canonical 10-mark direct question (should require the full canonical answer and diagram if applicable),
- one canonical 5-mark direct question (concise variant),
- a model 10m answer (~120–250 words),
- a model 5m answer (~40–80 words),
- a mark_map: ordered bullet points indicating how marks would be allocated (3–8 points),
- flags: diagram_required (true/false)

Return JSON: [ { topic_id, q10, q5, model_10m, model_5m, mark_map, diagram_required } ... ]

Ensure each question is fully answerable from the material in the attached PDF and the model answers cover required marks.
Do NOT include extraneous topics. Return only JSON.
```

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-questions.json`

---

### Step 6 — Generate N alternate phrasings per direct question (indirect variants)

**Action:** For each canonical question, generate 2–4 alternate phrasings that require the same model answer.

**Gemini Prompt — Alternate Phrasings**

```
For each canonical question provided, generate 2–4 alternate exam-style phrasings that test the same answer. 
Keep marks the same, do not change the required answer. Provide JSON:
{ "canonical_question": "...", "alternates": ["...", "..."] }
Return only JSON.
```

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-variants.json`

---

### Step 7 — Scoring, Ranking & Selection (deterministic)

**Action:** Compute composite scores for all generated question candidates (if any duplication, cluster them). Use the scoring formula:

**Composite score S (per question)**
S = normalize( w1*C + w2*D + w3*Dep + w4*E + w5*P - w6*R + w7*G + w8*I )

Where:

* C = concept_importance (from AUX)
* D = content_density
* Dep = dependency_centrality
* E = exam_friendliness (how well it maps to 5/10 formats)
* P = past_pattern_signal (web-based heuristic)
* R = redundancy_overlap (higher overlap reduces score)
* G = coverage_gain (marginal new content this question adds)
* I = instructor_emphasis_score

Suggested starting weights (tuneable):
w1=0.20, w2=0.12, w3=0.13, w4=0.15, w5=0.10, w6=0.10, w7=0.14, w8=0.06

**Deterministic selection:** sort by S descending. Select K using score-elbow + distribution constraints:

* Compute cumulative explained coverage — pick smallest K where cumulative coverage ≥ 0.75 (or until score drop > 0.12).
* Enforce min and max: K_min = max(6, round(total_words/700)), K_max = min(20, round(total_words/300)). (Tune with experiments.)
* Enforce per-unit coverage: no unit > 30% of K.

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-top.json`

---

### Step 8 — Validation & QA pass

**Action:** Send the selected top candidates + their model answers back to Gemini for validation. Ask Gemini to:

* Confirm the model answer covers required marks
* Suggest minor clarifications to question wording to avoid ambiguity
* Provide confidence score [0–1] for each Q/A pair

**Gemini Prompt — Validation**

```
Given a list of selected top questions and their model answers, validate each:
- Is the model answer sufficient to get full marks? (yes/no)
- If not, add missing mark items to the mark_map.
- If the question is ambiguous, rephrase to clarify.
- Provide a confidence_score [0,1].
Return JSON with fields: validated_question, validated_answer, updated_mark_map, confidence_score, notes.
```

**If any question has confidence_score < 0.5**, mark for human review (or optionally rerun enrichment).

**Output:** `runs/<run-id>/responses_spqv1/<base>-spqv1-validated.json`

---

### Step 9 — Render final human-readable outputs

Create:

* `output/<base>-spqv1.md` detailing top questions grouped by marks, model answers, mark-checklist, alternate phrasings, and brief "why selected" rationale per question (derived from score metrics).
* `output/<base>-spqv1.pdf` (pandoc + xelatex) for printing.

Also export:

* `responses_spqv1/<base>-spqv1-full-candidates.json` (all candidates)
* `responses_spqv1/<base>-spqv1-top.json` (selected top set)
* `responses_spqv1/<base>-spqv1-validated.json` (final)

---

## Safety & anti-hallucination rules (hard guards)

* **All direct & alternate questions must be answerable from BNV1 + canonical enriched answer.** If web enrichment added a new fact, mark it as "external" and do not use it to create a question unless user enables `--allow-external-facts`.
* **Require citations** if enrichment sources fill a factual gap; include them in the model answer metadata (short domain names).
* **Keep human-in-the-loop for early runs**: questions with low confidence must be flagged.
* **Log everything** with run-id for auditability.

---

## Implementation notes, performance, and edge cases

* **Gemini JSON reliability:** If Gemini returns extra text around JSON, implement a robust extractor that locates the first `[` / `{` and last matching bracket and parse.
* **Retries:** retry LLM calls with exponential backoff (1s, 3s, 7s).
* **Fallbacks:** If filter pass fails, fall back to top-N by overall_score from initial AUX.
* **Page accuracy:** Because you prefer PDF-based extraction, use page ranges (not paragraph extraction) but use the minimal covering page range; if a topic spans many pages, mark `oversize: true`.
* **Tuning weights:** run an offline backtest on any past papers (if/when available) and adjust weights to maximize precision@K.
* **User options:** allow `--target_k`, `--study_time_minutes`, `--enrich-web` flags.
* **Human review UI:** produce a simple HTML preview (`output/<base>-spqv1-preview.html`) to speed manual QA.

---


## Metrics to collect (for future improvement)

* precision@K (with past papers)
* coverage ratio over units
* average confidence score
* human QA pass rate
* latency per stage

