
# 🧾 PRD — AI Study Note Summarizer (Revised pipeline)

**Author:** Vince
**Date:** 29 Oct 2025 (updated)
**Version:** 1.1
**Status:** Draft

---

## 1 — Project Summary (one-liner)

Automated Python CLI pipeline that accepts `.docx`/`.pdf`, converts (if needed), chunks the PDF into 10-page PDF files, uploads each chunk directly to the Gemini API (PDF upload) for `.md` summaries, stores/combines the `.md` responses into one `main-r.md`, converts that to a final `main-r.pdf`, and only deletes intermediate chunk/response files after the entire process finishes successfully.

---

## 2 — Requirements (functional)

**Inputs**

* Single document: `.docx` or `.pdf`.

**Outputs**

* Final compiled markdown: `/<output-folder>/<base>-r.md`
* Final compiled PDF: `/<output-folder>/<base>-r.pdf`

**Pipeline (enforced order)**

1. User uploads `main.docx` or `main.pdf`.
2. If `.docx` → convert to `main.pdf`. If `.pdf` → skip.
3. Chunk `main.pdf` into N chunk PDFs; each chunk = **10 pages**. Named `<base>-c1.pdf`, `<base>-c2.pdf`, ...
4. For each chunk PDF call Gemini API with a prompt that requests **Markdown** output; Gemini accepts direct PDF upload. Write each response to `<base>-r1.md`, `<base>-r2.md`, ...
5. When all chunk responses succeed, concatenate them into single `/<output-folder>/<base>-r.md`.
6. Convert `main-r.md` → `main-r.pdf`.
7. Only after successful final PDF creation, delete *all* intermediate chunk PDFs and chunk response `.md` files (but keep final md+pdf). If any step fails, keep intermediate artifacts and provide logs so you can debug.

---

## 3 — Scripts (one script per task; orchestrator calls them in order)

**Top-level orchestrator**

* `run_pipeline.py` — CLI entrypoint; validates inputs, runs the scripts in sequence, enforces cleanup policy, provides a resumable/run-id based log.

**Individual scripts (atomic)**

* `1_convert_docx_to_pdf.py`

  * Input: `input.docx`
  * Output: `input.pdf` (overwrite if exists)
  * Exit codes: 0 success, non-zero on failure
  * Uses: only run if input extension `.docx`

* `2_chunk_pdf.py`

  * Input: `input.pdf`
  * Output: `chunks/<base>-c{idx}.pdf` (10 pages each; last chunk may be <10 pages)
  * Also writes `chunks/<base>-manifest.json` listing chunk filenames & page ranges.

* `3_summarize_chunk.py`

  * Input: one chunk PDF path + Gemini creds
  * Output: `responses/<base>-r{idx}.md` (raw Gemini `.md` response)
  * Behavior: retry on transient network/API failures (exponential backoff, up to N times). Writes per-chunk log.

* `4_combine_md.py`

  * Input: `responses/<base>-r{1..N}.md`
  * Output: `output/<base>-r.md` (ordered concatenation). Adds a generated Table of Contents and chunk separators.

* `5_md_to_pdf.py`

  * Input: `output/<base>-r.md`
  * Output: `output/<base>-r.pdf`
  * Uses: convert via `pypandoc` or `markdown -> HTML -> weasyprint/pdfkit`.

* `6_cleanup.py`

  * Input: run-id and success flag
  * Behavior: If pipeline success → delete `chunks/*` and `responses/*` for that run. If failure → **do not delete**; mark in logs.

**Utility modules**

* `utils/file_utils.py` — safe file operations, atomic moves, fs locking for concurrent runs.
* `utils/logging.py` — centralized logging (file + console), run-id support.
* `utils/gemini_client.py` — encapsulate Gemini upload, request building, and retries.
* `utils/cli_args.py` — parsing of CLI args (used by orchestrator).

---

## 4 — Folder structure & naming conventions

```
project-root/
├─ runs/                      # per-run state & logs
│  ├─ <run-id>/
│     ├─ input/               # uploaded original files
│     ├─ chunks/              # generated chunk pdfs
│     ├─ responses/           # per-chunk md responses
│     ├─ output/              # final md + pdf
│     └─ logs/                # run logs
├─ scripts/
│  ├─ run_pipeline.py
│  ├─ 1_convert_docx_to_pdf.py
│  ├─ 2_chunk_pdf.py
│  ├─ 3_summarize_chunk.py
│  ├─ 4_combine_md.py
│  ├─ 5_md_to_pdf.py
│  └─ 6_cleanup.py
├─ utils/
├─ .env                       # Gemini API key (not committed)
└─ README.md
```

**Filename rules**

* Original: `main.docx` or `main.pdf`
* Chunks: `main-c1.pdf`, `main-c2.pdf`, ...
* Responses: `main-r1.md`, `main-r2.md`, ...
* Final: `main-r.md`, `main-r.pdf`

---

## 5 — Gemini API: prompt & behavior

**Important**: You will upload the PDF chunk directly; prompt must be passed along in the multipart metadata or request body depending on Gemini API.

**Sample prompt (exact text to send with each chunk)**:

```
You are an AI assistant preparing last-minute revision notes. Read the attached PDF chunk and produce a clear, concise, structured Markdown document suitable for quick study. Use:

- A short title for the section.
- A 2–3 sentence summary.
- Bullet point list of key facts / formulas / definitions.
- Short code snippets where relevant (use triple-backtick fences).
- Important warnings/commonly-missed points labeled as "Note:".
- A "Key Takeaways" section at the end.

Output ONLY valid Markdown. Do not include any extraneous commentary. Keep the style terse and exam-focused.
```

* Ensure the request asks Gemini to return the result in Markdown format (the prompt states it; also set API response format param if available).
* The gemini client should handle PDFs as file uploads (no local text extraction).

---

## 6 — Error handling, retries & resumability

**Retries**

* For chunk summarization (network/API errors): retry with exponential backoff: 3 attempts (e.g., 1s, 4s, 10s).
* For PDF creation or conversion errors: fail fast, log full stack trace.

**Resumability**

* Each run gets a `run-id`. Intermediate files persist under `runs/<run-id>`.
* Orchestrator checks `manifest.json` to see which chunk outputs are present and resumes from the first incomplete step.
* If any chunk fails permanently → stop pipeline and **do not** trigger cleanup.

**Atomic finalization**

* Final assembly and PDF conversion must be atomic: only on successful `5_md_to_pdf.py` exit do we call `6_cleanup.py` to delete interim artifacts.

**Logging**

* Plaintext logs per run at `runs/<run-id>/logs/pipeline.log`. Use different log levels and timestamps.

---

## 7 — Security & credentials

* Store Gemini API key in `.env` referenced by `python-dotenv`. Never commit `.env`.
* Limit file permissions to the user running the script.
* If running on shared machine, consider encrypting `runs/<run-id>/` or use access-restricted cloud storage.

---

## 8 — Dependencies / libraries (Python)

**Core**

* `python >= 3.11`
* `python-dotenv` (load .env)
* `PyPDF2` or `pikepdf` (pdf page extraction and writing / chunking)
* `docx2pdf` OR `python-docx + pdfkit` (docx → pdf)
* `requests` or `httpx` (for Gemini REST API)
* `tqdm` (progress bars)
* `pypandoc` or (`markdown` + `weasyprint`/`pdfkit`) (md → pdf)
* `argparse` (CLI)
* `logging` (built-in)
* `json` (manifest)
* `retrying` or custom retry logic (backoff)
* `rich` (optional pretty console output)

**Suggested choices for speed & reliability**

* Use `pikepdf` for faster PDF page operations (if available). `PyPDF2` is also fine.
* Use `docx2pdf` on Windows/Mac for reliable DOCX → PDF. On Linux you might need `libreoffice` headless conversion (call via subprocess).
* For md→pdf: `pypandoc` (uses pandoc) if pandoc is installed, otherwise `markdown` → HTML → `weasyprint`.

---

## 9 — Orchestration & example CLI usage

**Run single file**:

```
python scripts/run_pipeline.py --input ./inputs/main.docx --output-dir ./runs/ --chunk-pages 10 --api-key-env GEMINI_KEY
```

**Flags**

* `--input` path to original file
* `--output-dir` base runs folder
* `--chunk-pages` default `10`
* `--resume` resume if partial run exists
* `--keep-intermediate` (for debugging) prevents cleanup even on success

**Orchestrator pseudo-flow inside `run_pipeline.py`**

1. create `run-id` folder and copy input into `input/`
2. if .docx → call `1_convert_docx_to_pdf.py`
3. call `2_chunk_pdf.py` → produce `chunks/` and manifest
4. loop chunks:

   * call `3_summarize_chunk.py` for each chunk; parallelism optional
5. call `4_combine_md.py`
6. call `5_md_to_pdf.py`
7. if success call `6_cleanup.py`; else leave artifacts and exit non-zero

---

## 10 — Testing & QA

**Unit tests (suggested)**

* `test_chunking` — feed 23-page pdf → expect 3 chunks (10,10,3) and manifest correctness.
* `test_docx_conversion` — sample `.docx` → valid `.pdf` produced (page count check).
* `test_gemini_client_mock` — mock Gemini endpoint; ensure MD is written to response path.
* `test_md_concat` — ensure `combine_md` keeps order and adds TOC.

**Integration test**

* Run full pipeline on a small 12-page sample doc and assert:

  * `chunks/*` exist,
  * `responses/*` exist,
  * final `output/*-r.md` and `output/*-r.pdf` exist,
  * `chunks/*` and `responses/*` deleted after success (unless `--keep-intermediate`).

---

## 11 — Deliverables

1. `scripts/` (6 scripts above) + `utils/`
2. `README.md` with setup + examples
3. `.env.example`
4. Unit + integration tests
5. Optional: Dockerfile for consistent runtime (useful if `libreoffice/pandoc` needed)

---

