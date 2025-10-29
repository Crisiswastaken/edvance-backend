"""
Unit tests for the AI Study Note Summarizer pipeline.

Run with: python -m pytest tests/
"""

import sys
import os
import tempfile
import shutil
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.file_utils import (
    ensure_directory,
    atomic_write_text,
    safe_copy,
    get_base_name,
    get_extension,
    load_json,
    save_json
)
from utils.logging import generate_run_id


def test_ensure_directory():
    """Test directory creation."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_dir = os.path.join(tmpdir, 'test', 'nested', 'dir')
        result = ensure_directory(test_dir)
        
        assert os.path.exists(test_dir)
        assert os.path.isdir(test_dir)
        assert result == os.path.abspath(test_dir)


def test_atomic_write_text():
    """Test atomic text file writing."""
    with tempfile.TemporaryDirectory() as tmpdir:
        test_file = os.path.join(tmpdir, 'test.txt')
        content = "Hello, World!"
        
        atomic_write_text(test_file, content)
        
        assert os.path.exists(test_file)
        
        with open(test_file, 'r', encoding='utf-8') as f:
            assert f.read() == content


def test_safe_copy():
    """Test safe file copying."""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create source file
        src = os.path.join(tmpdir, 'source.txt')
        with open(src, 'w') as f:
            f.write("test content")
        
        # Copy to destination
        dst = os.path.join(tmpdir, 'subdir', 'dest.txt')
        safe_copy(src, dst)
        
        assert os.path.exists(dst)
        
        with open(dst, 'r') as f:
            assert f.read() == "test content"


def test_get_base_name():
    """Test base name extraction."""
    assert get_base_name('/path/to/file.pdf') == 'file'
    assert get_base_name('/path/to/file.pdf', include_ext=True) == 'file.pdf'
    assert get_base_name('document.docx') == 'document'


def test_get_extension():
    """Test file extension extraction."""
    assert get_extension('file.pdf') == '.pdf'
    assert get_extension('file.DOCX') == '.docx'  # lowercase
    assert get_extension('/path/to/document.md') == '.md'


def test_json_operations():
    """Test JSON save and load."""
    with tempfile.TemporaryDirectory() as tmpdir:
        json_file = os.path.join(tmpdir, 'test.json')
        
        data = {
            'name': 'test',
            'value': 123,
            'nested': {'key': 'value'}
        }
        
        # Save
        save_json(json_file, data)
        assert os.path.exists(json_file)
        
        # Load
        loaded = load_json(json_file)
        assert loaded == data


def test_generate_run_id():
    """Test run ID generation."""
    run_id1 = generate_run_id()
    run_id2 = generate_run_id()
    
    # Should start with 'run_'
    assert run_id1.startswith('run_')
    assert run_id2.startswith('run_')
    
    # Should have timestamp format
    assert len(run_id1) > 15
    
    # Should contain underscore
    assert '_' in run_id1


# Additional tests can be added here for:
# - PDF chunking logic
# - Markdown combination
# - File cleanup
# - Error handling


if __name__ == '__main__':
    # Run tests manually
    print("Running tests...")
    
    try:
        test_ensure_directory()
        print("✓ test_ensure_directory")
        
        test_atomic_write_text()
        print("✓ test_atomic_write_text")
        
        test_safe_copy()
        print("✓ test_safe_copy")
        
        test_get_base_name()
        print("✓ test_get_base_name")
        
        test_get_extension()
        print("✓ test_get_extension")
        
        test_json_operations()
        print("✓ test_json_operations")
        
        test_generate_run_id()
        print("✓ test_generate_run_id")
        
        print("\nAll tests passed!")
        
    except AssertionError as e:
        print(f"\n✗ Test failed: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n✗ Error: {e}")
        sys.exit(1)
