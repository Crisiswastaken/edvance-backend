"""File utility functions for safe file operations and directory management.

This module provides utilities for atomic file operations, directory
management, and file system locking to support concurrent runs.
"""

import os
import shutil
import tempfile
import json
import sys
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
            
            # Atomic rename
            os.replace(temp_path, filepath)
        except Exception as e:
            # Clean up temp file on error
            if os.path.exists(temp_path):
                os.remove(temp_path)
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
