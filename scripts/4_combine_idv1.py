#!/usr/bin/env python3
"""Combine diagrams and explanations into structured markdown for IDV1.

This script reads a diagram manifest, combines diagram images with their
explanations, and generates a structured markdown document with TOC.
"""

import sys
import os
from datetime import datetime
from typing import List, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.file_utils import load_json, atomic_write, list_files
import logging


def read_file_text(filepath: str) -> str:
    """Read text file contents."""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception as e:
        logging.error(f"Failed to read {filepath}: {e}")
        return ""


def remove_duplicate_heading(content: str, expected_title: str) -> str:
    """
    Remove duplicate heading if explanation already contains the diagram title.
    
    Args:
        content: Explanation markdown content
        expected_title: Expected diagram title
        
    Returns:
        Content with duplicate heading removed
    """
    lines = content.strip().split('\n')
    
    # Check if first non-empty line is a heading matching the title
    for i, line in enumerate(lines):
        line = line.strip()
        if not line:
            continue
        
        if line.startswith('#'):
            # Remove markdown heading
            heading_text = line.lstrip('#').strip()
            if heading_text.lower() == expected_title.lower():
                # Remove this line
                return '\n'.join(lines[i+1:]).strip()
            else:
                # Different heading, keep it
                return content
        else:
            # First non-empty line is not a heading
            return content
    
    return content


def combine_diagrams_and_explanations(
    manifest_path: str,
    responses_dir: str,
    output_path: str,
    base_name: str
) -> bool:
    """
    Combine diagrams and explanations into structured markdown.
    
    Args:
        manifest_path: Path to diagram manifest JSON file
        responses_dir: Directory containing diagram images and explanations
        output_path: Path to output markdown file
        base_name: Base name for finding files
        
    Returns:
        True if successful
    """
    logging.info(f"Combining diagrams and explanations")
    logging.info(f"Manifest: {manifest_path}")
    logging.info(f"Responses dir: {responses_dir}")
    logging.info(f"Output: {output_path}")
    
    try:
        # Load manifest
        manifest = load_json(manifest_path)
        
        # Sort diagrams by page number
        diagrams = sorted(
            manifest.get('diagrams', []),
            key=lambda d: d.get('page_number', 0)
        )
        
        if not diagrams:
            logging.warning("No diagrams found in manifest")
            # Create empty output
            atomic_write(
                output_path,
                "# IDV1: Illustrated Study Guide\n\nNo diagrams found.\n",
                mode='w'
            )
            return True
        
        # Build markdown
        md_lines = [
            "# IDV1: Illustrated Study Guide",
            f"## {base_name.replace('_', ' ').title()}\n",
            f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
            f"**Total Diagrams**: {len(diagrams)}",
            f"**Source**: {manifest.get('source_pdf', 'Unknown')}\n",
            "---\n",
            "## Table of Contents\n"
        ]
        
        # TOC
        for i, diagram in enumerate(diagrams, 1):
            diagram_id = diagram['diagram_id'].lower()
            title = diagram.get('title', f'Diagram {i}')
            page = diagram.get('page_number', 'N/A')
            md_lines.append(f"{i}. [{title} (Page {page})](##{diagram_id})")
        
        md_lines.append("\n---\n")
        
        # Diagrams with explanations
        for i, diagram in enumerate(diagrams, 1):
            diagram_id = diagram['diagram_id']
            diagram_id_lower = diagram_id.lower()
            
            # Image path
            image_file = f"{base_name}-{diagram_id_lower}.png"
            image_path = os.path.join(responses_dir, image_file)
            
            # Explanation path
            explanation_file = f"{base_name}-{diagram_id_lower}.md"
            explanation_path = os.path.join(responses_dir, explanation_file)
            
            # Add section header
            title = diagram.get('title', f'Diagram {i}')
            page_num = diagram.get('page_number', 'N/A')
            diagram_type = diagram.get('diagram_type', 'unknown')
            confidence = diagram.get('confidence', 0.0)
            
            md_lines.append(f"\n## {i}. {title} {{#{diagram_id_lower}}}\n")
            md_lines.append(
                f"**Page {page_num}** | {diagram_type} | Confidence: {confidence:.2f}\n"
            )
            
            # Embed image
            if os.path.exists(image_path):
                # For markdown/PDF: use absolute path to ensure images are found
                # during PDF conversion (Pandoc needs access to actual files)
                md_lines.append(f"![{title}]({image_path})\n")
                md_lines.append("")  # Blank line for spacing
                logging.debug(f"Embedded image: {image_path}")
            else:
                md_lines.append(f"*[Image not found: {image_file}]*\n")
                logging.warning(f"Image not found: {image_path}")
            
            # Add explanation
            if os.path.exists(explanation_path):
                explanation_content = read_file_text(explanation_path)
                
                # Remove duplicate title if present
                explanation_content = remove_duplicate_heading(
                    explanation_content,
                    title
                )
                
                if explanation_content:
                    # Clean up explanation: remove any ## heading that matches diagram title
                    lines = explanation_content.strip().split('\n')
                    filtered_lines = []
                    skip_next_blank = False
                    
                    for line in lines:
                        stripped = line.strip()
                        # Skip lines that are just the diagram title as heading
                        if stripped.startswith('##') and title.lower() in stripped.lower():
                            skip_next_blank = True
                            continue
                        # Skip metadata lines that duplicate header info
                        if stripped.startswith('**Type**:') or stripped.startswith('**Page**:'):
                            continue
                        if skip_next_blank and not stripped:
                            skip_next_blank = False
                            continue
                        filtered_lines.append(line)
                    
                    explanation_content = '\n'.join(filtered_lines).strip()
                    md_lines.append(explanation_content)
                else:
                    md_lines.append("*[Explanation not available]*")
            else:
                md_lines.append("*[Explanation not available]*")
                logging.warning(f"Explanation not found: {explanation_path}")
            
            md_lines.append("\n---\n")
        
        # Write final markdown
        final_markdown = "\n".join(md_lines)
        atomic_write(output_path, final_markdown, mode='w')
        
        logging.info(f"Combined markdown created: {output_path}")
        logging.info(f"Total diagrams: {len(diagrams)}")
        logging.info(f"Total size: {len(final_markdown)} chars")
        
        return True
        
    except Exception as e:
        logging.error(f"Combination failed: {e}", exc_info=True)
        return False


def parse_args():
    """Parse command-line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Combine diagrams and explanations into structured markdown'
    )
    
    parser.add_argument(
        '--manifest',
        type=str,
        required=True,
        help='Diagram manifest JSON file path'
    )
    
    parser.add_argument(
        '--responses-dir',
        type=str,
        required=True,
        help='Directory containing diagram images and explanations'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output markdown file path'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        required=True,
        help='Base name for finding files (e.g., "main")'
    )
    
    return parser.parse_args()


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_args()
    
    # Validate inputs
    if not os.path.exists(args.manifest):
        logging.error(f"Manifest file not found: {args.manifest}")
        sys.exit(1)
    
    if not os.path.exists(args.responses_dir):
        logging.error(f"Responses directory not found: {args.responses_dir}")
        sys.exit(1)
    
    # Run combination
    success = combine_diagrams_and_explanations(
        args.manifest,
        args.responses_dir,
        args.output,
        args.base_name
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
