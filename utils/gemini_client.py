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
    
    # Default prompt for summarization
    DEFAULT_SUMMARIZE_PROMPT = """You are an academic summarizer helping a university student prepare for exams.
Go through the **attached PDF** carefully and generate detailed, well-structured notes **in Markdown format (.md)** that follow these rules:
1. **Coverage:** Include all topics, subtopics, definitions, formulas, keywords, and examples from the file.  
2. **Completeness:** If any topic appears incomplete or missing in the attached file, use reliable online sources or your search capabilities to fill in the gaps — but **do not hallucinate or invent information**.  
3. **Depth:** Make the notes concise enough for quick revision yet detailed enough for the student to confidently answer any question based on the material.  
4. **Format strictly in Markdown:**  
   - `#` for main topics  
   - `##` for subtopics  
   - `-` or `*` for bullet points  
   - Use **bold** for keywords and important concepts  
   - Use fenced code blocks (```language```) for small code/program examples  
5. **Clarity:** Keep tone academic, neutral, and focused. Avoid filler text or repetitive statements.  
6. **Consistency:** Assume this file is part of a multi-chunk document — keep structure and formatting consistent with other chunks.  
7. **Final Section:** Add a `## Quick Recap` section summarizing the most crucial points from this chunk.
Return only clean, valid Markdown output. Do not include explanations, system text, or metadata."""
    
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
    
    def summarize_pdf_chunk(
        self,
        pdf_path: str,
        prompt: Optional[str] = None
    ) -> str:
        """
        Summarize a PDF chunk using Gemini API.
        
        Args:
            pdf_path: Path to PDF file
            prompt: Custom prompt (if None, uses default)
            
        Returns:
            Markdown summary text
            
        Raises:
            GeminiClientError: If summarization fails
        """
        prompt = prompt or self.DEFAULT_SUMMARIZE_PROMPT
        
        # Upload PDF
        uploaded_file = self.upload_file(pdf_path)
        
        # Generate content
        self._log_info(f"Generating summary for: {pdf_path}")
        
        def _generate():
            if not GEMINI_AVAILABLE:
                # Placeholder mode - return mock summary
                self._log_warning("Running in placeholder mode - returning mock summary")
                return type('Response', (), {
                    'text': f"# Mock Summary\n\nThis is a placeholder summary for {os.path.basename(pdf_path)}.\n\n## Key Points\n\n- Point 1\n- Point 2\n- Point 3\n\n## Key Takeaways\n\nThis is a mock response."
                })()
            
            return self.client.models.generate_content(
                model=self.model,
                contents=[prompt, uploaded_file]
            )
        
        response = self._retry_with_backoff(
            _generate,
            f"Summarize {pdf_path}"
        )
        
        # Extract text
        summary = response.text if hasattr(response, 'text') else str(response)
        
        self._log_info(f"Summary generated ({len(summary)} chars)")
        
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
        
        return summary
    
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
