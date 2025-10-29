#!/usr/bin/env python3
"""Combine markdown response files into a single document.

This script concatenates multiple markdown response files in order,
adds a table of contents, and creates chunk separators.
"""

import sys
import os
import re
from typing import List

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_combine_args
from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write_text, list_files
import logging


def extract_title(markdown_text: str) -> str:
    """
    Extract the first heading from markdown text as title.
    
    Args:
        markdown_text: Markdown content
        
    Returns:
        Title string or "Untitled Section"
    """
    # Look for first H1 or H2 heading
    match = re.search(r'^#{1,2}\s+(.+)$', markdown_text, re.MULTILINE)
    if match:
        return match.group(1).strip()
    return "Untitled Section"


def generate_toc(chunks: List[dict]) -> str:
    """
    Generate a table of contents from chunk information.
    
    Args:
        chunks: List of chunk dictionaries with 'title' and 'chunk_num'
        
    Returns:
        Markdown table of contents
    """
    toc_lines = [
        "# Table of Contents\n",
        ""
    ]
    
    for chunk in chunks:
        chunk_num = chunk['chunk_num']
        title = chunk['title']
        # Create anchor link
        anchor = f"chunk-{chunk_num}"
        toc_lines.append(f"{chunk_num}. [{title}](#{anchor})")
    
    toc_lines.append("\n---\n")
    
    return "\n".join(toc_lines)


def combine_markdown_files(
    input_dir: str,
    output_path: str,
    base_name: str
) -> bool:
    """
    Combine markdown response files into a single document.
    
    Args:
        input_dir: Directory containing response markdown files
        output_path: Output combined markdown file path
        base_name: Base name for finding response files (e.g., "main")
        
    Returns:
        True if successful
    """
    logging.info(f"Combining markdown files from: {input_dir}")
    logging.info(f"Base name: {base_name}")
    logging.info(f"Output: {output_path}")
    
    # Find all response markdown files
    pattern = f"{base_name}-r*.md"
    response_files = list_files(input_dir, pattern)
    
    if not response_files:
        logging.error(f"No response files found matching pattern: {pattern}")
        return False
    
    # Sort files by chunk number (extract number from filename)
    def extract_chunk_num(filepath: str) -> int:
        match = re.search(r'-r(\d+)\.md$', filepath)
        if match:
            return int(match.group(1))
        return 0
    
    response_files.sort(key=extract_chunk_num)
    
    logging.info(f"Found {len(response_files)} response files")
    
    try:
        # Read all chunks and extract titles
        chunks_data = []
        
        for idx, filepath in enumerate(response_files, start=1):
            logging.info(f"Reading chunk {idx}: {os.path.basename(filepath)}")
            
            with open(filepath, 'r', encoding='utf-8') as f:
                content = f.read()
            
            title = extract_title(content)
            
            chunks_data.append({
                'chunk_num': idx,
                'filepath': filepath,
                'title': title,
                'content': content
            })
        
        # Generate table of contents
        toc = generate_toc(chunks_data)
        
        # Combine content
        combined_parts = [toc]
        
        for chunk in chunks_data:
            chunk_num = chunk['chunk_num']
            content = chunk['content']
            
            # Add separator and anchor
            separator = f"\n\n---\n\n<a id=\"chunk-{chunk_num}\"></a>\n\n"
            separator += f"## Chunk {chunk_num}\n\n"
            
            combined_parts.append(separator)
            combined_parts.append(content)
        
        # Add footer
        footer = f"\n\n---\n\n*Combined from {len(chunks_data)} chunks*\n"
        combined_parts.append(footer)
        
        # Join all parts
        combined_content = "".join(combined_parts)
        
        # Write output
        atomic_write_text(output_path, combined_content)
        
        logging.info(f"Combined markdown written to: {output_path}")
        logging.info(f"Total length: {len(combined_content)} characters")
        logging.info(f"Chunks combined: {len(chunks_data)}")
        
        return True
        
    except Exception as e:
        logging.error(f"Failed to combine markdown files: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_combine_args()
    
    success = combine_markdown_files(
        args.input_dir,
        args.output,
        args.base_name
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
