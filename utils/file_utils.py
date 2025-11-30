"""File utility functions for safe file operations and directory management.

This module provides utilities for atomic file operations, directory
management, and file system locking to support concurrent runs.
"""

import os
import shutil
import tempfile
import json
import sys
import time
from pathlib import Path
from typing import Optional, Dict, Any
from contextlib import contextmanager

# Import fcntl only on Unix systems
if sys.platform != 'win32':
    import fcntl
else:
    fcntl = None


class FileOperationError(Exception):
    """Custom exception for file operation errors."""
    pass


def ensure_directory(path: str) -> str:
    """
    Ensure a directory exists, creating it if necessary.
    
    Args:
        path: Directory path to ensure exists
        
    Returns:
        Absolute path to the directory
        
    Raises:
        FileOperationError: If directory cannot be created
    """
    try:
        abs_path = os.path.abspath(path)
        os.makedirs(abs_path, exist_ok=True)
        return abs_path
    except Exception as e:
        raise FileOperationError(f"Failed to create directory {path}: {e}")


def atomic_write(filepath: str, content: bytes, mode: str = 'wb') -> None:
    """
    Write content to a file atomically using a temporary file and rename.
    
    Args:
        filepath: Target file path
        content: Content to write (bytes)
        mode: Write mode ('wb' for binary)
        
    Raises:
        FileOperationError: If write operation fails
    """
    try:
        # Ensure parent directory exists
        parent_dir = os.path.dirname(filepath)
        if parent_dir:
            ensure_directory(parent_dir)
        
        # Write to temporary file in same directory
        fd, temp_path = tempfile.mkstemp(
            dir=parent_dir or '.',
            prefix='.tmp_',
            suffix=os.path.splitext(filepath)[1]
        )
        
        try:
            with os.fdopen(fd, mode) as f:
                f.write(content)
            
            # Atomic rename with Windows retry logic
            # Windows can hold file locks briefly, so retry with exponential backoff
            max_retries = 5
            retry_delay = 0.1  # Start with 100ms
            
            for attempt in range(max_retries):
                try:
                    # Close any open handles to the target file (Windows specific)
                    if os.path.exists(filepath):
                        # Force garbage collection to close any lingering handles
                        import gc
                        gc.collect()
                        time.sleep(0.05)  # Brief pause for handles to close
                    
                    os.replace(temp_path, filepath)
                    break  # Success!
                except PermissionError as pe:
                    if attempt < max_retries - 1:
                        # Retry with exponential backoff
                        time.sleep(retry_delay)
                        retry_delay *= 2
                    else:
                        # Final attempt failed
                        raise pe
        except Exception as e:
            # Clean up temp file on error
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                except:
                    pass  # Ignore cleanup errors
            raise e
            
    except Exception as e:
        raise FileOperationError(f"Failed to write file {filepath}: {e}")


def atomic_write_text(filepath: str, content: str, encoding: str = 'utf-8') -> None:
    """
    Write text content to a file atomically.
    
    Args:
        filepath: Target file path
        content: Text content to write
        encoding: Text encoding (default: utf-8)
        
    Raises:
        FileOperationError: If write operation fails
    """
    atomic_write(filepath, content.encode(encoding), mode='wb')


def safe_copy(src: str, dst: str) -> None:
    """
    Safely copy a file from source to destination.
    
    Args:
        src: Source file path
        dst: Destination file path
        
    Raises:
        FileOperationError: If copy operation fails
    """
    try:
        # Ensure destination directory exists
        dst_dir = os.path.dirname(dst)
        if dst_dir:
            ensure_directory(dst_dir)
        
        shutil.copy2(src, dst)
    except Exception as e:
        raise FileOperationError(f"Failed to copy {src} to {dst}: {e}")


def safe_move(src: str, dst: str) -> None:
    """
    Safely move a file from source to destination.
    
    Args:
        src: Source file path
        dst: Destination file path
        
    Raises:
        FileOperationError: If move operation fails
    """
    try:
        # Ensure destination directory exists
        dst_dir = os.path.dirname(dst)
        if dst_dir:
            ensure_directory(dst_dir)
        
        shutil.move(src, dst)
    except Exception as e:
        raise FileOperationError(f"Failed to move {src} to {dst}: {e}")


def safe_remove(filepath: str, missing_ok: bool = True) -> bool:
    """
    Safely remove a file.
    
    Args:
        filepath: File path to remove
        missing_ok: If True, don't raise error if file doesn't exist
        
    Returns:
        True if file was removed, False if it didn't exist
        
    Raises:
        FileOperationError: If removal fails
    """
    try:
        if not os.path.exists(filepath):
            if missing_ok:
                return False
            raise FileOperationError(f"File not found: {filepath}")
        
        os.remove(filepath)
        return True
    except Exception as e:
        if missing_ok and isinstance(e, FileNotFoundError):
            return False
        raise FileOperationError(f"Failed to remove {filepath}: {e}")


def safe_remove_dir(dirpath: str, missing_ok: bool = True) -> bool:
    """
    Safely remove a directory and all its contents.
    
    Args:
        dirpath: Directory path to remove
        missing_ok: If True, don't raise error if directory doesn't exist
        
    Returns:
        True if directory was removed, False if it didn't exist
        
    Raises:
        FileOperationError: If removal fails
    """
    try:
        if not os.path.exists(dirpath):
            if missing_ok:
                return False
            raise FileOperationError(f"Directory not found: {dirpath}")
        
        shutil.rmtree(dirpath)
        return True
    except Exception as e:
        if missing_ok and isinstance(e, FileNotFoundError):
            return False
        raise FileOperationError(f"Failed to remove directory {dirpath}: {e}")


@contextmanager
def file_lock(filepath: str, timeout: float = 10.0):
    """
    Context manager for file locking to support concurrent runs.
    
    Note: This uses fcntl on Unix systems. On Windows, this will
    work but without actual locking (graceful degradation).
    
    Args:
        filepath: Path to lock file
        timeout: Lock timeout in seconds
        
    Yields:
        Lock file descriptor
        
    Raises:
        FileOperationError: If lock cannot be acquired
    """
    lock_path = f"{filepath}.lock"
    ensure_directory(os.path.dirname(lock_path) or '.')
    
    lock_fd = None
    try:
        lock_fd = open(lock_path, 'w')
        
        # Try to acquire lock (Unix only)
        if fcntl is not None and hasattr(fcntl, 'flock'):
            try:
                fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except IOError:
                raise FileOperationError(
                    f"Could not acquire lock on {filepath} - "
                    f"another process may be using it"
                )
        
        yield lock_fd
        
    finally:
        if lock_fd:
            # Release lock
            if fcntl is not None and hasattr(fcntl, 'flock'):
                try:
                    fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
                except:
                    pass
            lock_fd.close()
            
            # Clean up lock file
            try:
                os.remove(lock_path)
            except:
                pass


def load_json(filepath: str) -> Dict[str, Any]:
    """
    Load and parse a JSON file.
    
    Args:
        filepath: Path to JSON file
        
    Returns:
        Parsed JSON data as dictionary
        
    Raises:
        FileOperationError: If file cannot be read or parsed
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        raise FileOperationError(f"Failed to load JSON from {filepath}: {e}")


def save_json(filepath: str, data: Dict[str, Any], indent: int = 2) -> None:
    """
    Save data to a JSON file atomically.
    
    Args:
        filepath: Target file path
        data: Data to serialize as JSON
        indent: JSON indentation level
        
    Raises:
        FileOperationError: If file cannot be written
    """
    try:
        json_str = json.dumps(data, indent=indent, ensure_ascii=False)
        atomic_write_text(filepath, json_str)
    except Exception as e:
        raise FileOperationError(f"Failed to save JSON to {filepath}: {e}")


def get_file_size(filepath: str) -> int:
    """
    Get file size in bytes.
    
    Args:
        filepath: Path to file
        
    Returns:
        File size in bytes
        
    Raises:
        FileOperationError: If file doesn't exist or cannot be accessed
    """
    try:
        return os.path.getsize(filepath)
    except Exception as e:
        raise FileOperationError(f"Failed to get size of {filepath}: {e}")


def list_files(directory: str, pattern: str = "*") -> list:
    """
    List files in a directory matching a pattern.
    
    Args:
        directory: Directory to search
        pattern: Glob pattern (default: all files)
        
    Returns:
        List of file paths
    """
    path = Path(directory)
    if not path.exists():
        return []
    
    return [str(f) for f in path.glob(pattern) if f.is_file()]


def get_base_name(filepath: str, include_ext: bool = False) -> str:
    """
    Get base name of a file (without directory and optionally without extension).
    
    Args:
        filepath: File path
        include_ext: If True, include file extension
        
    Returns:
        Base file name
    """
    base = os.path.basename(filepath)
    if not include_ext:
        base = os.path.splitext(base)[0]
    return base


def get_extension(filepath: str) -> str:
    """
    Get file extension (including dot).
    
    Args:
        filepath: File path
        
    Returns:
        File extension (e.g., '.pdf', '.docx')
    """
    return os.path.splitext(filepath)[1].lower()


def clean_markdown(markdown_text: str) -> str:
    """
    Clean up Markdown output to remove Gemini artifacts and normalize formatting.
    
    This function removes:
    - HTML anchors like <a id="chunk-n">
    - Chunk headings like "## Chunk 1"
    - Wrapper code fences like ```md ... ```
    - Excessive blank lines
    
    Args:
        markdown_text: Raw markdown text to clean
        
    Returns:
        Cleaned markdown text
    """
    import re
    
    # Remove code fence wrappers that wrap the entire output
    # Pattern: ```md at start and ``` at end
    markdown_text = re.sub(r'^```(?:md|markdown)\s*\n', '', markdown_text, flags=re.MULTILINE)
    markdown_text = re.sub(r'\n```\s*$', '', markdown_text, flags=re.MULTILINE)
    
    # Remove HTML anchors like <a id="chunk-1"></a>
    markdown_text = re.sub(r'<a\s+id=["\']?chunk-\d+["\']?\s*></a>', '', markdown_text, flags=re.IGNORECASE)
    
    # Remove chunk heading markers like "## Chunk 1", "# Chunk 1", "Chunk 1", etc.
    markdown_text = re.sub(r'^#{1,6}\s*Chunk\s+\d+\s*$', '', markdown_text, flags=re.MULTILINE | re.IGNORECASE)
    markdown_text = re.sub(r'^\*\*Chunk\s+\d+\*\*\s*$', '', markdown_text, flags=re.MULTILINE | re.IGNORECASE)
    
    # Remove horizontal rules that immediately follow each other
    markdown_text = re.sub(r'(\n---+\s*\n)(\s*\n---+\s*\n)+', r'\1', markdown_text)
    
    # Reduce excessive blank lines (more than 2) to just 2
    markdown_text = re.sub(r'\n{4,}', '\n\n\n', markdown_text)
    
    # Trim leading and trailing whitespace
    markdown_text = markdown_text.strip()
    
    # Ensure file ends with single newline
    if markdown_text and not markdown_text.endswith('\n'):
        markdown_text += '\n'
    
    return markdown_text


# ============================================================================
# Enhanced Error Handling - Validation Utilities
# ============================================================================

def check_disk_space(path: str, required_mb: int = 100) -> bool:
    """
    Check if sufficient disk space is available.
    
    Args:
        path: Directory path to check
        required_mb: Required space in megabytes
        
    Returns:
        True if sufficient space available
        
    Raises:
        FileOperationError: If disk space check fails
    """
    try:
        stat = shutil.disk_usage(path)
        available_mb = stat.free / (1024 * 1024)
        
        if available_mb < required_mb:
            raise FileOperationError(
                f"Insufficient disk space: {available_mb:.1f}MB available, "
                f"{required_mb}MB required"
            )
        
        return True
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to check disk space: {e}")


def validate_write_permissions(directory: str) -> bool:
    """
    Validate write permissions for a directory.
    
    Args:
        directory: Directory path to check
        
    Returns:
        True if directory is writable
        
    Raises:
        FileOperationError: If directory is not writable
    """
    try:
        # Create directory if it doesn't exist
        if not os.path.exists(directory):
            ensure_directory(directory)
        
        # Try to create a temporary file
        test_file = os.path.join(directory, '.write_test')
        try:
            with open(test_file, 'w') as f:
                f.write('test')
            os.remove(test_file)
            return True
        except Exception as e:
            raise FileOperationError(
                f"Directory not writable: {directory} ({e})"
            )
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to validate write permissions: {e}")


def validate_path_length(filepath: str, max_length: int = 260) -> bool:
    """
    Validate that file path doesn't exceed system limits.
    
    On Windows, the default MAX_PATH is 260 characters.
    On Unix systems, PATH_MAX is typically 4096.
    
    Args:
        filepath: File path to validate
        max_length: Maximum path length (default: 260 for Windows)
        
    Returns:
        True if path length is acceptable
        
    Raises:
        FileOperationError: If path is too long
    """
    try:
        abs_path = os.path.abspath(filepath)
        path_length = len(abs_path)
        
        if path_length > max_length:
            raise FileOperationError(
                f"Path too long: {path_length} characters "
                f"(max {max_length}): {abs_path}"
            )
        
        return True
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to validate path length: {e}")


def validate_pdf(filepath: str) -> bool:
    """
    Validate that a file is a valid PDF.
    
    Args:
        filepath: Path to PDF file
        
    Returns:
        True if file is a valid PDF
        
    Raises:
        FileOperationError: If file is not a valid PDF
    """
    try:
        import pypdf
        
        if not os.path.exists(filepath):
            raise FileOperationError(f"PDF file not found: {filepath}")
        
        # Try to open the PDF
        try:
            with open(filepath, 'rb') as f:
                reader = pypdf.PdfReader(f)
                num_pages = len(reader.pages)
                
                if num_pages == 0:
                    raise FileOperationError(f"PDF has no pages: {filepath}")
                
            return True
        except Exception as e:
            raise FileOperationError(f"Invalid or corrupted PDF: {filepath} ({e})")
            
    except ImportError:
        # If pypdf not available, do basic validation
        if not os.path.exists(filepath):
            raise FileOperationError(f"PDF file not found: {filepath}")
        
        # Check file signature (PDF files start with %PDF)
        try:
            with open(filepath, 'rb') as f:
                header = f.read(4)
                if header != b'%PDF':
                    raise FileOperationError(f"Invalid PDF header: {filepath}")
            return True
        except Exception as e:
            raise FileOperationError(f"Failed to validate PDF: {filepath} ({e})")
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to validate PDF: {e}")


def validate_document_size(filepath: str, max_pages: int = 500, max_size_mb: int = 50) -> bool:
    """
    Validate document size constraints.
    
    Args:
        filepath: Path to document file
        max_pages: Maximum number of pages allowed
        max_size_mb: Maximum file size in megabytes
        
    Returns:
        True if document meets size constraints
        
    Raises:
        FileOperationError: If document exceeds limits
    """
    try:
        # Check file size
        file_size_mb = get_file_size(filepath) / (1024 * 1024)
        if file_size_mb > max_size_mb:
            raise FileOperationError(
                f"File too large: {file_size_mb:.1f}MB (max {max_size_mb}MB)"
            )
        
        # Check page count for PDFs
        if filepath.lower().endswith('.pdf'):
            try:
                import pypdf
                with open(filepath, 'rb') as f:
                    reader = pypdf.PdfReader(f)
                    num_pages = len(reader.pages)
                    
                    if num_pages > max_pages:
                        raise FileOperationError(
                            f"Too many pages: {num_pages} (max {max_pages})"
                        )
            except ImportError:
                # If pypdf not available, skip page count check
                pass
        
        return True
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to validate document size: {e}")


def validate_file_extension(filepath: str, allowed_extensions: list) -> bool:
    """
    Validate file extension against allowed list.
    
    Args:
        filepath: File path to check
        allowed_extensions: List of allowed extensions (e.g., ['.pdf', '.docx'])
        
    Returns:
        True if extension is allowed
        
    Raises:
        FileOperationError: If extension is not allowed
    """
    try:
        ext = get_extension(filepath)
        
        # Normalize extensions
        allowed_lower = [e.lower() for e in allowed_extensions]
        
        if ext not in allowed_lower:
            raise FileOperationError(
                f"Unsupported file type: {ext} "
                f"(expected: {', '.join(allowed_extensions)})"
            )
        
        return True
    except Exception as e:
        if isinstance(e, FileOperationError):
            raise
        raise FileOperationError(f"Failed to validate file extension: {e}")


# ============================================================================
# Firebase Storage Integration Utilities
# ============================================================================

def create_temp_cache_dir() -> str:
    """
    Create a temporary cache directory for Firebase file operations.
    
    Returns:
        Path to temporary cache directory
        
    Raises:
        FileOperationError: If directory cannot be created
    """
    try:
        # Create cache directory in system temp
        cache_dir = os.path.join(tempfile.gettempdir(), 'pipeline_cache')
        ensure_directory(cache_dir)
        return cache_dir
    except Exception as e:
        raise FileOperationError(f"Failed to create temp cache directory: {e}")


def get_cached_file_path(cloud_path: str, cache_dir: Optional[str] = None) -> str:
    """
    Get local cache file path for a Firebase cloud path.
    
    Args:
        cloud_path: Cloud storage path
        cache_dir: Optional cache directory (uses temp if not provided)
        
    Returns:
        Local cache file path
    """
    if cache_dir is None:
        cache_dir = create_temp_cache_dir()
    
    # Convert cloud path to safe local path
    # Replace / with _ and remove invalid characters
    safe_name = cloud_path.replace('/', '_').replace('\\', '_')
    return os.path.join(cache_dir, safe_name)


def download_to_cache(
    firebase_client,
    cloud_path: str,
    cache_dir: Optional[str] = None
) -> str:
    """
    Download file from Firebase to local cache.
    
    Args:
        firebase_client: FirebaseStorageClient instance
        cloud_path: Cloud storage path
        cache_dir: Optional cache directory
        
    Returns:
        Local cached file path
        
    Raises:
        FileOperationError: If download fails
    """
    try:
        local_path = get_cached_file_path(cloud_path, cache_dir)
        
        # Download only if not already cached
        if not os.path.exists(local_path):
            firebase_client.download_file(cloud_path, local_path)
        
        return local_path
    except Exception as e:
        raise FileOperationError(f"Failed to download to cache: {e}")


def upload_from_cache(
    firebase_client,
    local_path: str,
    cloud_path: str,
    make_public: bool = False
) -> str:
    """
    Upload file from local cache to Firebase.
    
    Args:
        firebase_client: FirebaseStorageClient instance
        local_path: Local file path
        cloud_path: Destination cloud storage path
        make_public: Whether to make file publicly accessible
        
    Returns:
        URL to uploaded file
        
    Raises:
        FileOperationError: If upload fails
    """
    try:
        return firebase_client.upload_file(local_path, cloud_path, make_public)
    except Exception as e:
        raise FileOperationError(f"Failed to upload from cache: {e}")


def cleanup_cache(cache_dir: Optional[str] = None) -> None:
    """
    Clean up temporary cache directory.
    
    Args:
        cache_dir: Cache directory to clean (uses temp if not provided)
    """
    if cache_dir is None:
        cache_dir = os.path.join(tempfile.gettempdir(), 'pipeline_cache')
    
    safe_remove_dir(cache_dir, missing_ok=True)
