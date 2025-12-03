#!/usr/bin/env python3
"""Combine markdown response files into a single document.

This script concatenates multiple markdown response files in order,
cleans up artifacts, adds a table of contents, and ensures proper formatting.
"""

import sys
import os
import re
from typing import List

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_combine_args
from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write_text, list_files, clean_markdown
import logging


def extract_title(markdown_text: str) -> str:
    """
    Extract the first heading from markdown text as title.
    
    Args:
        markdown_text: Markdown content
        
    Returns:
        Title string or "Untitled Section"
    """
    # Look for first H2 or H3 heading (skip H1 as it's usually document title)
    match = re.search(r'^#{2,3}\s+(.+)$', markdown_text, re.MULTILINE)
    if match:
        return match.group(1).strip()
    
    # Fallback to H1 if no H2/H3 found
    match = re.search(r'^#\s+(.+)$', markdown_text, re.MULTILINE)
    if match:
        return match.group(1).strip()
    
    return "Untitled Section"


def generate_toc(chunks: List[dict], document_title: str = None) -> str:
    """
    Generate a table of contents from chunk information.
    
    Args:
        chunks: List of chunk dictionaries with 'title' and 'chunk_num'
        document_title: Optional document title
        
    Returns:
        Markdown table of contents
    """
    toc_lines = []
    
    # Add document title if provided
    if document_title:
        toc_lines.append(f"# {document_title}\n")
    
    toc_lines.extend([
        "## Table of Contents\n",
        ""
    ])
    
    for chunk in chunks:
        chunk_num = chunk['chunk_num']
        title = chunk['title']
        # Create anchor link (sanitize title for anchor)
        anchor = re.sub(r'[^\w\s-]', '', title.lower())
        anchor = re.sub(r'[-\s]+', '-', anchor)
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
        # Read all chunks and clean content
        chunks_data = []
        seen_titles = set()
        
        for idx, filepath in enumerate(response_files, start=1):
            logging.info(f"Reading chunk {idx}: {os.path.basename(filepath)}")
            
            with open(filepath, 'r', encoding='utf-8') as f:
                raw_content = f.read()
            
            # Clean the markdown
            cleaned_content = clean_markdown(raw_content)
            
            # Extract title
            title = extract_title(cleaned_content)
            
            # Deduplicate title if seen before
            original_title = title
            counter = 2
            while title in seen_titles:
                title = f"{original_title} ({counter})"
                counter += 1
            seen_titles.add(title)
            
            chunks_data.append({
                'chunk_num': idx,
                'filepath': filepath,
                'title': title,
                'content': cleaned_content
            })
        
        # Extract document title from first chunk or use base name
        document_title = extract_title(chunks_data[0]['content']) if chunks_data else base_name.replace('_', ' ').title()
        
        # Generate table of contents
        toc = generate_toc(chunks_data, document_title)
        
        # Combine content
        combined_parts = [toc]
        
        for chunk in chunks_data:
            chunk_num = chunk['chunk_num']
            content = chunk['content']
            title = chunk['title']
            
            # Add separator between chunks
            if chunk_num > 1:
                combined_parts.append("\n\n---\n\n")
            
            # Remove top-level H1 from chunk content if it duplicates document title
            content_lines = content.split('\n')
            if content_lines and content_lines[0].startswith('# '):
                # Remove first line if it's an H1
                content = '\n'.join(content_lines[1:]).lstrip()
            
            combined_parts.append(content)
        
        # Join all parts
        combined_content = "".join(combined_parts)
        
        # Final cleanup pass
        combined_content = clean_markdown(combined_content)
        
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
