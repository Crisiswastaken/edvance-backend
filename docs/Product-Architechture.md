# # 📘 Product Architecture — BNV1 / QSV1 / SPQV1

### **AI-Powered Academic Content Generation Pipeline**

### Version: 1.0

### Author: Vince

---

# ## 1. Overview

This document describes the full architecture of the AI-powered academic content generation system.
The system converts a base PDF (lecture notes or academic material) into multiple high-utility educational outputs, each suited for different study needs:

* **BNV1 (Better Notes Version 1)** — detailed, improved notes
* **QSV1 (Quick Summaries Version 1)** — ultra-compressed keyword summaries
* **SPQV1 (Statistically Probable Questions Version 1)** — predicted exam questions

All products branch from a shared **semantic chunking stage**, ensuring accuracy, consistency, and structured output.

---

# ## 2. High-Level Pipeline

```
      +-----------------+
      |     Base PDF    |
      +--------+--------+
               |
               v
   +-------------------------+
   | Semantic Chunk Planning |
   |  (via Gemini JSON API)  |
   +-----------+-------------+
               |
               | produces chunk PDFs
               v
   +---------------------------------------+
   |            Content Generators         |
   +------------------+--------------------+
                      |
       +--------------+--------------+--------------+--------------+
       |                             |                             |
       v                             v                             v
+--------------+             +----------------+         +--------------------+
|    BNV1      |             |     QSV1       |         |       SPQV1        |
| Better Notes |             | Quick Summaries|         | Probable Questions |
+--------------+             +----------------+         +--------------------+
                                                        (implemented later)
```

---

# ## 3. Core Components

## ### 3.1 Base PDF Ingestion

The system accepts `.pdf` or `.docx` files.
If `.docx`, it is first converted to `.pdf`.

**Primary tasks:**

* Validate input
* Store in run-directory
* Normalize filename
* Document metadata extraction

---

## ### 3.2 Semantic Chunk Planning (Foundation of the System)

This is the most important stage.

The full PDF is uploaded once to Gemini with a specialized prompt requesting optimal **concept-aligned chunk boundaries**, not fixed page sizes.

### **Chunk constraints:**

* Minimum: **5 pages**
* Maximum: **12 pages**
* Never split a concept across chunks
* Output: **JSON array** containing:

  * chunk number
  * start page
  * end page
  * topic label

### Example JSON:

```json
[
  {"chunk": 1, "start": 1, "end": 7, "topic": "OS Basics"},
  {"chunk": 2, "start": 8, "end": 18, "topic": "Process Management"},
  {"chunk": 3, "start": 19, "end": 29, "topic": "Memory Management"}
]
```

### Tools:

* Gemini API
* PyMuPDF for page count and chunk extraction
* JSON for parsing

This JSON drives **all downstream products**.

---

# ## 4. Product Lines

## #️⃣ **BNV1 — Better Notes Version 1**

### Description

BNV1 produces **detailed, improved academic notes** that are clearer and more structured than the original PDF.
It includes:

* Full explanations
* Concepts
* Examples
* Code snippets
* Subtopic breakdown
* Proper Markdown formatting

BNV1 is essentially a fully rewritten, cleaned, and logically organized version of the source notes.

### Output format:

* Markdown: `<base>-bnv1.md`
* PDF: `<base>-bnv1.pdf`

### When to use BNV1:

* During normal study sessions
* When learning a subject for the first time
* When needing a textbook-style reference

---

## #️⃣ **QSV1 — Quick Summaries Version 1**

### Description

QSV1 is an ultra-compressed summary mode designed for:

* Last-minute revision
* Fast recall
* Exam day memory triggers

### Output style:

* Short concept headings
* 1–5-word bullet points
* Only essential keywords
* No explanations, no examples

### Example:
**Actual Content**
Operating system goals:
•	Make the computer system convenient to use. It hides the difficulty in managing the hardware.
•	Use the computer hardware in an efficient manner
•	Provide and environment in which user can easily interface with computer.
•	It is a resource allocator


**BNV1 Output:**
Operating system goals:
* Make system convenient
* Efficient hardware use
* Provide interface
* Resource allocator

**QSV1 Output:**

```
## Operating System Goals
- Convenience
- Efficiency
- User interaction
- Resource allocation
```

### Output files:

* Markdown: `<base>-qsv1.md`
* PDF: `<base>-qsv1.pdf`

### Use cases:

* Night-before exam
* High-speed reviewing
* Quick memorization sessions

---

## #️⃣ **SPQV1 — Statistically Probable Questions Version 1** *(future phase)*

### Description

SPQV1 generates exam-style questions based on:

* BNV1 content
* QSV1 key topics
* Topic weight distribution
* Past question patterns
* Online academic resources

### Expected features:

* Top 10 most probable questions
* Categorized by marks (5m, 10m)
* With or without short answers
* Difficulty level classification

### Planned outputs:

* `<base>-spqv1.md`
* `<base>-spqv1.pdf`

### Use cases:

* Exam preparation
* Practice sessions
* Topic prioritization

---

# ## 5. Shared Components

## ### 5.1 Markdown Cleaning Layer

All generated Markdown is passed through a cleaning layer that:

* Removes chunk anchors
* Removes wrapper fences
* Normalizes headers
* Cleans spacing
* Ensures consistent formatting

Used for:

* BNV1
* QSV1
* SPQV1 (future)

---

## ### 5.2 PDF Conversion Layer

All final `.md` files are converted to `.pdf` using:

* **Pandoc**
* **XeLaTeX**
* Optional:

  * custom fonts
  * TOC
  * margins
  * page geometry

This ensures:

* clean wrapping
* beautiful layout
* proper code block formatting

---

# ## 6. Directory Structure (per run)

```
runs/<run-id>/
    main.pdf
    chunks/
        c1.pdf
        c2.pdf
        ...
    responses_bnv1/
        chunk1.md
        chunk2.md
        ...
    responses_qsv1/
        chunk1.md
        chunk2.md
        ...
    responses_spqv1/
        (placeholder)
    output/
        <base>-bnv1.md
        <base>-bnv1.pdf
        <base>-qsv1.md
        <base>-qsv1.pdf
        <base>-spqv1.md (future)
        <base>-spqv1.pdf (future)
```

---

# ## 7. Technology Stack

### **Core Libraries**

* PyMuPDF / fitz (PDF chunking)
* pypandoc (Markdown → PDF)
* json (chunk boundary parsing)
* re (Markdown cleanup)
* pathlib (file management)
* subprocess (pandoc execution)

### **AI**

* Gemini (file upload + text generation)
* Semantic chunk planning prompt
* BNV1 generation prompt
* QSV1 generation prompt
* SPQV1 prompt (future)

---

# ## 8. Future Expansion

### Planned product extensions:

* Flashcards (FCV1)
* MCQ generation (MCQV1)
* Visual mindmaps
* Topic weight maps
* Lecture transcript cleaners
* Auto-glossaries

### Engineering improvements:

* Background queueing
* Web dashboard
* Firebase integration
* Run history + logs
* Streaming generation

---

# ## 9. Conclusion

This architecture transforms static academic PDFs into a **multi-product knowledge engine** that produces:

* Highly structured notes
* Micro-compressed summaries
* Probabilistic exam questions

All while sharing a unified semantic foundation.

BNV1, QSV1, and SPQV1 together form a **complete academic study system**, scalable for any subject, any university, and any exam format.

