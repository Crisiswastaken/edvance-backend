"""Gemini API client wrapper with retry logic and file upload support.

This module encapsulates Gemini API interactions for PDF upload,
content generation, and response handling with automatic retries.
"""

import os
import time
import mimetypes
from typing import Optional, Dict, Any, Callable
from pathlib import Path

# Placeholder imports - will be replaced with actual google-genai
try:
    from google import genai
    from google.genai import types
    from google.genai import errors
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    # Placeholder for development
    class genai:
        class Client:
            def __init__(self, api_key: str = None, **kwargs):
                pass
    
    class types:
        class UploadFileConfig:
            def __init__(self, display_name: str = None, mime_type: str = None):
                pass
    
    class errors:
        class APIError(Exception):
            def __init__(self, message: str):
                super().__init__(message)
                self.code = 500
                self.message = message


class GeminiClientError(Exception):
    """Custom exception for Gemini client errors."""
    pass


class GeminiClient:
    """
    Wrapper for Gemini API with retry logic and PDF upload support.
    """
    
    # Default prompt for BNV1 generation
    DEFAULT_BNV1_PROMPT = """
You are an academic summarizer helping a university student prepare for exams.
Read the attached PDF chunk and generate detailed, well-structured notes **in valid Markdown (.md)** following these rules:
->Content Requirements
1. **Coverage:** Include all topics, subtopics, definitions, formulas, keywords, examples, and code snippets present in the attached file.
2. **Completeness:** If any concept appears incomplete, unclear, or partially explained in the attached document, use reliable online sources or your search capabilities to fill in the missing information — but **do NOT hallucinate or invent incorrect details**.
3. **Depth:** Keep the notes concise enough for fast revision yet detailed enough so the student can confidently answer any exam question based on this material.
4. **Accuracy:** Maintain factual correctness and avoid filler content or repetition.
->Formatting Rules (Markdown Only)
1. **Heading hierarchy:**
   - `##` for main sections  
   - `###` for subsections  
2. Use **bold** for important terms and definitions.
3. Use `-` or `*` for bullet points.
4. Use fenced code blocks (```language) for short code/program examples.
5. Maintain consistent structure across chunks (this may be part of a larger multi-chunk document).
->Output Restrictions
1. **Output only Markdown content.**
2. Do **NOT** include:
   - HTML anchors (e.g., `<a id="chunk-1"></a>`)
   - Chunk labels (“Chunk 1”, “## Chunk 1”, etc.)
   - Wrapper code fences like ```md
   - System messages, disclaimers, or commentary
3. The output must be clean, self-contained, and free of references to other chunks.
->Final Section
At the end, include a concise **## Quick Recap** summarizing the most important points from this chunk.
Return **only valid Markdown**, and nothing else.
"""

    # Default prompt for QSV1 generation
    DEFAULT_QSV1_PROMPT = """
You are generating *Quick Exam Summaries (QSV1)* from an attached PDF chunk.
QSV1 is an ultra-compressed study format designed for **fast recall**.  
Each bullet point must give:
- a **keyword** (1 to 4 words)
- a **micro-explanation** (under 15 words)
This creates a memory trigger without becoming full notes.

### QSV1 Output Rules
1. Keep the original headings/topics exactly as they appear.
2. For each concept, extract ONLY the essential keywords.
3. For every bullet point:
   - Start with the keyword (1 to 4 words)
   - Add a short recall hint after a dash (under 15 words)
   - NOT full sentences
   - NOT detailed explanations
4. Do NOT include:
   - Examples
   - Code blocks
   - Long descriptions
   - Paragraphs
   - Chunk markers, HTML anchors, or metadata
5. Maintain the same topic structure as the input, but in compressed form.

### Formatting
- Use headings (`##`) for each concept/topic.
- Use bullets (`-`) for keyword + micro-explanation pairs.
- Keep the output extremely compact and exam-friendly.

### Example
BNV1 Input:
Operating system goals:
- Make system convenient to use
- Efficient hardware use
- Provide user interface environment
- Resource allocator

QSV1 Output:
## Operating System Goals
- Convenience — easier system use
- Efficiency — better hardware utilization
- User interface — smooth interaction
- Resource allocation — distributes CPU/memory

### Important
If any concept is unclear or incomplete, use reliable online sources ONLY to fill missing keywords or micro-explanations.  
Do NOT hallucinate detailed explanations or incorrect information.

Return only clean Markdown with headings and bullet points.
"""

    # Default prompt for SPQV1 AUX extraction
    DEFAULT_SPQV1_AUX_PROMPT = """You are an ELITE exam question analyst with ONE GOAL: Identify HIGH-PROBABILITY exam topics.

I will attach a PDF chunk from lecture notes.

Your task: Extract ONLY topics that have HIGH likelihood of appearing in exams.
Focus on QUALITY over quantity - be SELECTIVE, not comprehensive.

PRIORITY CRITERIA (topics scoring 0.7+ on metrics are ideal):
1. **Core foundational concepts** (Process, Thread, Memory Management basics)
2. **Heavily emphasized topics** (repeated, detailed explanations, multiple examples)
3. **Standard exam staples** (definitions, diagrams, algorithms, comparisons)
4. **Prerequisite knowledge** (topics needed to understand other topics)
5. **Classic formulations** (well-known problems, standard questions)

AVOID extracting:
- Minor details or edge cases
- Obscure subtopics mentioned once
- Implementation specifics unless heavily emphasized
- Topics with low instructor emphasis
- Overly specific scenarios

For each HIGH-PROBABILITY topic, return JSON with:
- id: unique id (e.g., "T001", "T002")
- title: short descriptive label (3-7 words)
- page_range: pages where this unit is located relative to chunk (e.g., "2-4")
- tags: array of keywords ["definition","algorithm","diagram","comparison","list","cause-effect","theory","application"]
- metrics: object with fields scored [0,1] - BE HONEST with scores, reserve 0.8+ for truly exceptional topics:
  * concept_weight: How fundamental/core? (0.3=minor, 0.6=supporting, 0.8+=foundational ONLY)
  * content_density: Information richness needed for answer (0.3=brief, 0.6=moderate, 0.8+=complex)
  * dependency_weight: Is it a prerequisite for other topics? (0.3=isolated, 0.6=some links, 0.8+=keystone)
  * diagram_relevance: Visual explanation needed? (0.3=textual, 0.6=helpful, 0.8+=essential)
  * explanation_length_score: Answer complexity (0.3=short, 0.6=paragraph, 0.8+=multi-part)
  * past_paper_signal: Historical exam frequency (0.3=rare, 0.6=occasional, 0.8+=very common - use knowledge of typical OS exams)
  * stability_score: How canonical/standard? (0.3=new, 0.6=established, 0.8+=textbook classic)
  * fanout_score: Enables understanding of other topics? (0.3=standalone, 0.6=some utility, 0.8+=keystone)
  * instructor_emphasis_score: Attention in notes (0.3=mentioned, 0.6=explained, 0.8+=HEAVILY emphasized with examples)
  * bloom_taxonomy_level: Cognitive level (1-2=remember/understand, 3-4=apply/analyze, 5-6=evaluate/create - divide by 6 for 0-1)

Return ONLY valid JSON:
{
  "chunk_index": {{chunk_index}},
  "chunk_pages": "{{chunk_start}}-{{chunk_end}}",
  "chunk_topic": "{{chunk_topic}}",
  "topics": [
    {
      "id": "T001",
      "title": "Process State Model",
      "page_range": "2-4",
      "tags": ["process", "diagram", "core", "theory"],
      "metrics": {
        "concept_weight": 0.92,
        "content_density": 0.88,
        "dependency_weight": 0.76,
        "diagram_relevance": 0.91,
        "explanation_length_score": 0.84,
        "past_paper_signal": 0.85,
        "stability_score": 0.88,
        "fanout_score": 0.83,
        "instructor_emphasis_score": 0.87,
        "bloom_taxonomy_level": 0.67
      }
    }
  ]
}

CRITICAL: 
- Extract ~5-10 HIGH-QUALITY topics per chunk, not 20-30 mediocre ones
- Score metrics HONESTLY - most topics should score 0.5-0.7, only exceptional ones get 0.8+
- Focus on what professors ACTUALLY ask, not theoretical possibilities
- Target precision over coverage - better to miss a borderline topic than include noise
"""

    # Default prompt for SPQV1 question generation
    DEFAULT_SPQV1_QUESTIONS_PROMPT = """You are an ELITE exam question generator with ONE GOAL: Maximum prediction accuracy.

You will receive 10-15 carefully filtered ELITE topics that have the HIGHEST probability of appearing in the exam.
These topics have already been rigorously scored and filtered - they represent the top 10-15% most exam-critical content.

Your task: For EACH elite topic, generate:
1. ONE canonical 10-mark question (comprehensive, requires detailed explanation)
2. ONE canonical 5-mark question (focused, shorter answer)
3. 2-3 alternate phrasings for EACH question (different wording, tests SAME knowledge)
4. Score metrics for question quality

CRITICAL CONSTRAINTS:
- These are ELITE topics - treat them as GUARANTEED exam content
- Generate questions that professors ACTUALLY ask (not theoretical edge cases)
- Focus on core concepts, standard formulations, classic explanations
- Avoid obscure details or overly specific scenarios
- Each question should be answerable in exam time limits
- Prioritize PRECISION - every question should have 50%+ probability of appearing

IMPORTANT: 
- Return ONLY valid JSON without markdown code fences (```json)
- Do NOT include explanations or text before/after JSON
- Response must be valid JSON that fits in token limit
- Generate exactly 2 questions per topic (1x 10m, 1x 5m)

Expected JSON structure:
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
    "total_questions": 20,
    "questions_10m": 10,
    "questions_5m": 10
  }
}

Requirements:
- Generate EXACTLY 2 questions per topic (1x 10-mark, 1x 5-mark)
- Each question gets 2-3 alternate phrasings
- Score metrics reflect actual exam probability
- NO hallucinated content - stick to provided topic data
- Focus on STANDARD exam formulations (how professors typically ask)
- Target: 50%+ of generated questions should appear in actual exam
"""

    # Default prompt for IDV2 diagram extraction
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

    # Default prompt for IDV2 explanation generation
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

    
    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = 'gemini-2.0-flash-001',
        max_retries: int = 3,
        base_delay: float = 1.0,
        request_delay: float = 0.5,
        logger: Optional[Any] = None
    ):
        """
        Initialize Gemini client.
        
        Args:
            api_key: Gemini API key (if None, reads from GEMINI_API_KEY env var)
            model: Model name to use
            max_retries: Maximum number of retry attempts
            base_delay: Base delay for exponential backoff (seconds)
            request_delay: Delay after each successful request (seconds) to avoid rate limits
            logger: Logger instance
        """
        self.api_key = api_key or os.getenv('GEMINI_API_KEY')
        if not self.api_key:
            raise GeminiClientError(
                "API key not provided. Set GEMINI_API_KEY environment variable "
                "or pass api_key parameter."
            )
        
        self.model = model
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.request_delay = request_delay
        self.logger = logger
        
        # Initialize client
        if GEMINI_AVAILABLE:
            self.client = genai.Client(api_key=self.api_key)
        else:
            self.client = genai.Client(api_key=self.api_key)
            self._log_warning(
                "google-genai not installed. Running in placeholder mode. "
                "Install with: pip install google-genai"
            )
    
    def _log_info(self, message: str) -> None:
        """Log info message if logger available."""
        if self.logger:
            self.logger.info(message)
    
    def _log_warning(self, message: str) -> None:
        """Log warning message if logger available."""
        if self.logger:
            self.logger.warning(message)
    
    def _log_error(self, message: str, exc_info: bool = False) -> None:
        """Log error message if logger available."""
        if self.logger:
            self.logger.error(message, exc_info=exc_info)
    
    def _log_debug(self, message: str) -> None:
        """Log debug message if logger available."""
        if self.logger:
            self.logger.debug(message)
    
    def _retry_with_backoff(
        self,
        func: Callable,
        operation_name: str,
        *args,
        **kwargs
    ) -> Any:
        """
        Execute a function with exponential backoff retry logic.
        
        Args:
            func: Function to execute
            operation_name: Name of operation (for logging)
            *args: Positional arguments for func
            **kwargs: Keyword arguments for func
            
        Returns:
            Result of func
            
        Raises:
            GeminiClientError: If all retries fail
        """
        last_error = None
        
        for attempt in range(1, self.max_retries + 1):
            try:
                self._log_debug(
                    f"{operation_name}: Attempt {attempt}/{self.max_retries}"
                )
                result = func(*args, **kwargs)
                
                if attempt > 1:
                    self._log_info(
                        f"{operation_name}: Succeeded on attempt {attempt}"
                    )
                
                return result
                
            except Exception as e:
                last_error = e
                
                # Check if it's a retryable error
                is_retryable = self._is_retryable_error(e)
                
                if not is_retryable or attempt >= self.max_retries:
                    self._log_error(
                        f"{operation_name}: Failed on attempt {attempt}: {e}",
                        exc_info=True
                    )
                    break
                
                # Calculate delay with exponential backoff
                delay = self.base_delay * (2 ** (attempt - 1))
                
                self._log_warning(
                    f"{operation_name}: Attempt {attempt} failed: {e}. "
                    f"Retrying in {delay:.1f}s..."
                )
                
                time.sleep(delay)
        
        # All retries failed
        raise GeminiClientError(
            f"{operation_name} failed after {self.max_retries} attempts: {last_error}"
        )
    
    def _is_retryable_error(self, error: Exception) -> bool:
        """
        Determine if an error is retryable.
        
        Args:
            error: Exception to check
            
        Returns:
            True if error is retryable (transient network/API issues)
        """
        # Check for known retryable error codes
        if hasattr(error, 'code'):
            # 429: Rate limit, 500-504: Server errors
            return error.code in [429, 500, 502, 503, 504]
        
        # Check for network-related exceptions
        error_str = str(error).lower()
        retryable_patterns = [
            'timeout',
            'connection',
            'network',
            'temporary',
            'unavailable'
        ]
        
        return any(pattern in error_str for pattern in retryable_patterns)
    
    def upload_file(
        self,
        file_path: str,
        display_name: Optional[str] = None
    ) -> Any:
        """
        Upload a file to Gemini API.
        
        Args:
            file_path: Path to file to upload
            display_name: Optional display name for the file
            
        Returns:
            Uploaded file object
            
        Raises:
            GeminiClientError: If upload fails
        """
        if not os.path.exists(file_path):
            raise GeminiClientError(f"File not found: {file_path}")
        
        # Guess MIME type
        mime_type, _ = mimetypes.guess_type(file_path)
        if not mime_type:
            # Default to PDF
            mime_type = 'application/pdf'
        
        display_name = display_name or os.path.basename(file_path)
        
        self._log_info(f"Uploading file: {file_path} ({mime_type})")
        
        def _upload():
            if not GEMINI_AVAILABLE:
                # Placeholder mode
                self._log_warning("Running in placeholder mode - file not actually uploaded")
                return {"name": f"files/{display_name}", "uri": f"gs://placeholder/{display_name}"}
            
            return self.client.files.upload(
                file=file_path,
                config=types.UploadFileConfig(
                    display_name=display_name,
                    mime_type=mime_type
                )
            )
        
        uploaded_file = self._retry_with_backoff(
            _upload,
            f"Upload {file_path}"
        )
        
        self._log_info(f"File uploaded successfully: {uploaded_file.name if hasattr(uploaded_file, 'name') else uploaded_file}")
        
        # Wait for processing if needed
        if GEMINI_AVAILABLE and hasattr(uploaded_file, 'state'):
            self._wait_for_processing(uploaded_file)
        
        return uploaded_file
    
    def _wait_for_processing(self, uploaded_file: Any, timeout: int = 60) -> None:
        """
        Wait for uploaded file to finish processing.
        
        Args:
            uploaded_file: Uploaded file object
            timeout: Maximum wait time in seconds
        """
        start_time = time.time()
        
        while hasattr(uploaded_file, 'state') and uploaded_file.state == 'PROCESSING':
            if time.time() - start_time > timeout:
                raise GeminiClientError(
                    f"File processing timeout after {timeout}s"
                )
            
            self._log_debug("Waiting for file processing...")
            time.sleep(2)
            
            uploaded_file = self.client.files.get(name=uploaded_file.name)
        
        if hasattr(uploaded_file, 'state'):
            self._log_debug(f"File processing complete. State: {uploaded_file.state}")
    
    def generate_bnv1_chunk(
        self,
        pdf_path: str,
        prompt: Optional[str] = None
    ) -> str:
        """
        Generate BNV1 (Better Notes Version 1) from a PDF chunk using Gemini API.
        
        Args:
            pdf_path: Path to PDF file
            prompt: Custom prompt (if None, uses default BNV1 prompt)
            
        Returns:
            Markdown BNV1 text
            
        Raises:
            GeminiClientError: If generation fails
        """
        prompt = prompt or self.DEFAULT_BNV1_PROMPT
        
        # Upload PDF
        uploaded_file = self.upload_file(pdf_path)
        
        # Generate content
        self._log_info(f"Generating BNV1 for: {pdf_path}")
        
        def _generate():
            if not GEMINI_AVAILABLE:
                # Placeholder mode - return mock BNV1
                self._log_warning("Running in placeholder mode - returning mock BNV1")
                return type('Response', (), {
                    'text': f"# Mock BNV1\n\nThis is a placeholder BNV1 for {os.path.basename(pdf_path)}.\n\n## Key Points\n\n- Point 1\n- Point 2\n- Point 3\n\n## Quick Recap\n\nThis is a mock response."
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file]
            )
        
        response = self._retry_with_backoff(
            _generate,
            f"Generate BNV1 {pdf_path}"
        )
        
        # Extract text
        content = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"BNV1 generated ({len(content)} chars)")
        
        # Add a small delay after successful API call to avoid rate limits
        if self.request_delay > 0:
            time.sleep(self.request_delay)
        
        # Clean up uploaded file
        try:
            if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
                self.client.files.delete(name=uploaded_file.name)
                self._log_debug(f"Deleted uploaded file: {uploaded_file.name}")
        except Exception as e:
            self._log_warning(f"Failed to delete uploaded file: {e}")
        
        return content
    
    def generate_qsv1_chunk(
        self,
        pdf_path: str,
        prompt: Optional[str] = None
    ) -> str:
        """
        Generate QSV1 (Quick Summaries Version 1) from a PDF chunk using Gemini API.
        
        Args:
            pdf_path: Path to PDF file
            prompt: Custom prompt (if None, uses default QSV1 prompt)
            
        Returns:
            Markdown QSV1 text
            
        Raises:
            GeminiClientError: If generation fails
        """
        prompt = prompt or self.DEFAULT_QSV1_PROMPT
        
        # Upload PDF
        uploaded_file = self.upload_file(pdf_path)
        
        # Generate content
        self._log_info(f"Generating QSV1 for: {pdf_path}")
        
        def _generate():
            if not GEMINI_AVAILABLE:
                # Placeholder mode - return mock QSV1
                self._log_warning("Running in placeholder mode - returning mock QSV1")
                return type('Response', (), {
                    'text': f"# Mock QSV1\n\n## Topic 1\n- Keyword 1\n- Keyword 2\n\n## Topic 2\n- Keyword 3\n- Keyword 4"
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file]
            )
        
        response = self._retry_with_backoff(
            _generate,
            f"Generate QSV1 {pdf_path}"
        )
        
        # Extract text
        content = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"QSV1 generated ({len(content)} chars)")
        
        # Add a small delay after successful API call to avoid rate limits
        if self.request_delay > 0:
            time.sleep(self.request_delay)
        
        # Clean up uploaded file
        try:
            if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
                self.client.files.delete(name=uploaded_file.name)
                self._log_debug(f"Deleted uploaded file: {uploaded_file.name}")
        except Exception as e:
            self._log_warning(f"Failed to delete uploaded file: {e}")
        
        return content
    
    def generate_spqv1_aux(
        self,
        pdf_path: str,
        chunk_index: int,
        chunk_info: Dict[str, Any],
        prompt: Optional[str] = None
    ) -> str:
        """
        Generate SPQV1 AUX (Answer Units) from PDF chunk using Gemini API.
        
        Args:
            pdf_path: Path to PDF chunk file
            chunk_index: Index of this chunk (1-based)
            chunk_info: Dictionary with chunk metadata (start_page, end_page, topic)
            prompt: Custom prompt (if None, uses default SPQV1 AUX prompt)
            
        Returns:
            JSON string containing answer unit candidates
            
        Raises:
            GeminiClientError: If generation fails
        """
        prompt = prompt or self.DEFAULT_SPQV1_AUX_PROMPT
        
        # Fill in template variables
        prompt = prompt.replace('{{chunk_index}}', str(chunk_index))
        prompt = prompt.replace('{{chunk_start}}', str(chunk_info.get('start_page', '')))
        prompt = prompt.replace('{{chunk_end}}', str(chunk_info.get('end_page', '')))
        prompt = prompt.replace('{{chunk_topic}}', chunk_info.get('topic', 'Unknown'))
        
        # Upload PDF
        uploaded_file = self.upload_file(pdf_path)
        
        # Generate content
        self._log_info(f"Generating SPQV1 AUX for chunk {chunk_index}: {pdf_path}")
        
        def _generate():
            if not GEMINI_AVAILABLE:
                # Placeholder for development
                self._log_warning("Running in placeholder mode - returning mock AUX JSON")
                import json
                return type('Response', (), {
                    'text': json.dumps({
                        "chunk_index": chunk_index,
                        "chunk_pages": f"{chunk_info.get('start_page', 1)}-{chunk_info.get('end_page', 10)}",
                        "chunk_topic": chunk_info.get('topic', 'Unknown'),
                        "topics": []
                    })
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file]
            )
        
        response = self._retry_with_backoff(
            _generate,
            f"Generate SPQV1 AUX chunk {chunk_index}"
        )
        
        # Extract text
        content = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"SPQV1 AUX generated for chunk {chunk_index} ({len(content)} chars)")
        
        # Add delay after successful API call
        if self.request_delay > 0:
            time.sleep(self.request_delay)
        
        # Clean up uploaded file
        try:
            if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
                self.client.files.delete(name=uploaded_file.name)
                self._log_debug(f"Deleted uploaded file: {uploaded_file.name}")
        except Exception as e:
            self._log_warning(f"Failed to delete uploaded file: {e}")
        
        return content
    
    def generate_spqv1_questions(
        self,
        filtered_aux: Dict[str, Any],
        prompt: Optional[str] = None
    ) -> str:
        """
        Generate exam questions from filtered AUX topics using Gemini API.
        
        Args:
            filtered_aux: Dictionary containing filtered answer unit topics
            prompt: Custom prompt (if None, uses default SPQV1 questions prompt)
            
        Returns:
            JSON string containing generated questions
            
        Raises:
            GeminiClientError: If generation fails
        """
        prompt = prompt or self.DEFAULT_SPQV1_QUESTIONS_PROMPT
        
        # Convert filtered AUX to formatted text for Gemini
        import json
        aux_text = json.dumps(filtered_aux, indent=2)
        full_prompt = f"{prompt}\n\nFiltered Topics JSON:\n{aux_text}"
        
        self._log_info("Generating SPQV1 questions from filtered AUX")
        
        def _generate():
            if not GEMINI_AVAILABLE:
                # Placeholder for development
                self._log_warning("Running in placeholder mode - returning mock questions JSON")
                return type('Response', (), {
                    'text': json.dumps({
                        "questions": [],
                        "recommended_distribution": {
                            "total_questions": 0,
                            "questions_10m": 0,
                            "questions_5m": 0
                        }
                    })
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[full_prompt]
            )
        
        response = self._retry_with_backoff(
            _generate,
            "Generate SPQV1 questions"
        )
        
        # Extract text
        content = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"SPQV1 questions generated ({len(content)} chars)")
        
        # Add delay after successful API call
        if self.request_delay > 0:
            time.sleep(self.request_delay)
        
        return content
    
    def extract_idv2_diagrams(
        self,
        pdf_path: str,
        min_importance: float = 0.70,
        max_diagrams: int = 15,
        prompt: Optional[str] = None
    ) -> str:
        """
        Extract diagrams from full PDF for IDV2 mode.
        
        Args:
            pdf_path: Path to full PDF file
            min_importance: Minimum importance score for inclusion (0-1)
            max_diagrams: Maximum number of diagrams to include
            prompt: Custom prompt (if None, uses default IDV2 extract prompt)
            
        Returns:
            JSON string containing extracted diagrams with metadata
            
        Raises:
            GeminiClientError: If extraction fails
        """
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
                import json
                self._log_warning("Running in placeholder mode - returning empty diagrams JSON")
                return type('Response', (), {
                    'text': json.dumps({
                        "total_diagrams": 0,
                        "filtered_diagrams": 0,
                        "diagrams": []
                    })
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file]
            )
        
        response = self._retry_with_backoff(_generate, "Extract IDV2 diagrams")
        content = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"IDV2 diagrams extracted ({len(content)} chars)")
        
        # Cleanup
        if self.request_delay > 0:
            time.sleep(self.request_delay)
        
        try:
            if GEMINI_AVAILABLE and hasattr(uploaded_file, 'name'):
                self.delete_file(uploaded_file.name)
        except Exception as e:
            self._log_warning(f"Failed to delete uploaded file: {e}")
        
        return content
    
    def generate_idv2_explanation(
        self,
        diagram_image_path: str,
        diagram_metadata: Dict[str, Any],
        prompt: Optional[str] = None
    ) -> str:
        """
        Generate QSV1-style explanation for a single diagram.
        
        Args:
            diagram_image_path: Path to diagram image file (PNG)
            diagram_metadata: Dictionary with diagram metadata (title, diagram_type, source_context)
            prompt: Custom prompt (if None, uses default IDV2 explain prompt)
            
        Returns:
            Markdown text with bullet-point explanation
            
        Raises:
            GeminiClientError: If generation fails
        """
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
                self._log_warning("Running in placeholder mode - returning placeholder explanation")
                return type('Response', (), {'text': '- Placeholder explanation\n- For development'})()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_image]
            )
        
        response = self._retry_with_backoff(
            _generate, 
            f"Generate IDV2 explanation: {diagram_metadata.get('diagram_id', 'unknown')}"
        )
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
    
    def delete_file(self, file_name: str) -> None:
        """
        Delete an uploaded file from Gemini.
        
        Args:
            file_name: Name of file to delete
        """
        try:
            if GEMINI_AVAILABLE:
                self.client.files.delete(name=file_name)
                self._log_debug(f"Deleted file: {file_name}")
        except Exception as e:
            self._log_warning(f"Failed to delete file {file_name}: {e}")


def create_gemini_client(
    api_key: Optional[str] = None,
    logger: Optional[Any] = None
) -> GeminiClient:
    """
    Create a Gemini client instance.
    
    Args:
        api_key: API key (if None, reads from environment)
        logger: Logger instance
        
    Returns:
        Configured GeminiClient
    """
    return GeminiClient(api_key=api_key, logger=logger)
