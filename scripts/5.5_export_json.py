#!/usr/bin/env python3
"""Export combined markdown to structured JSON format.

This script converts the combined markdown output (BNV1/QSV1/SPQV1) into a structured
JSON format containing metadata, hierarchical content, and statistics.
"""

import sys
import os
import json
import re
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write_text, load_json
from utils.storage_handler import create_storage_handler_from_args
import logging


def parse_export_json_args():
    """Parse command-line arguments for JSON export script."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Export markdown to structured JSON'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input markdown file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output JSON file path'
    )
    
    parser.add_argument(
        '--mode',
        type=str,
        choices=['bnv1', 'qsv1', 'spqv1'],
        required=True,
        help='Generation mode (bnv1, qsv1, or spqv1)'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        required=True,
        help='Base document name'
    )
    
    parser.add_argument(
        '--manifest',
        type=str,
        help='Optional path to chunk manifest JSON for metadata'
    )
    
    parser.add_argument(
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Model used for generation (default: gemini-2.0-flash-001)'
    )
    
    # Firebase arguments
    parser.add_argument(
        '--use-firebase',
        action='store_true',
        help='Use Firebase Storage for file operations'
    )
    
    parser.add_argument(
        '--firebase-course-id',
        type=str,
        help='Firebase course identifier (required with --use-firebase)'
    )
    
    parser.add_argument(
        '--firebase-exam-id',
        type=str,
        help='Firebase exam identifier (required with --use-firebase)'
    )
    
    parser.add_argument(
        '--firebase-document-id',
        type=str,
        help='Firebase document identifier (required with --use-firebase)'
    )
    
    return parser.parse_args()


def parse_markdown_structure(markdown_content: str) -> List[Dict[str, Any]]:
    """
    Parse markdown content into hierarchical section structure.
    
    Args:
        markdown_content: Markdown text to parse
        
    Returns:
        List of section dictionaries with hierarchical structure
    """
    lines = markdown_content.split('\n')
    sections = []
    current_section = None
    current_content = []
    
    for line in lines:
        # Check for headings
        heading_match = re.match(r'^(#{1,6})\s+(.+)$', line)
        
        if heading_match:
            # Save previous section
            if current_section is not None:
                current_section['content'] = '\n'.join(current_content).strip()
                sections.append(current_section)
                current_content = []
            
            # Start new section
            level = len(heading_match.group(1))
            title = heading_match.group(2).strip()
            
            current_section = {
                'title': title,
                'level': level,
                'content': '',
                'subsections': []
            }
        else:
            # Accumulate content
            if current_section is not None:
                current_content.append(line)
    
    # Save last section
    if current_section is not None:
        current_section['content'] = '\n'.join(current_content).strip()
        sections.append(current_section)
    
    # Build hierarchy
    return build_section_hierarchy(sections)


def build_section_hierarchy(flat_sections: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Convert flat section list into hierarchical structure.
    
    Args:
        flat_sections: Flat list of sections
        
    Returns:
        Hierarchical section list
    """
    if not flat_sections:
        return []
    
    root_sections = []
    section_stack = []
    
    for section in flat_sections:
        level = section['level']
        
        # Pop sections from stack until we find the parent level
        while section_stack and section_stack[-1]['level'] >= level:
            section_stack.pop()
        
        # Add to parent's subsections or root
        if section_stack:
            if 'subsections' not in section_stack[-1]:
                section_stack[-1]['subsections'] = []
            section_stack[-1]['subsections'].append(section)
        else:
            root_sections.append(section)
        
        # Push current section onto stack
        section_stack.append(section)
    
    return root_sections


def calculate_statistics(markdown_content: str) -> Dict[str, Any]:
    """
    Calculate statistics about the markdown content.
    
    Args:
        markdown_content: Markdown text
        
    Returns:
        Dictionary of statistics
    """
    # Count characters and words
    total_characters = len(markdown_content)
    total_words = len(re.findall(r'\b\w+\b', markdown_content))
    
    # Count headings by level
    headings = {
        'h1': len(re.findall(r'^#\s+.+$', markdown_content, re.MULTILINE)),
        'h2': len(re.findall(r'^##\s+.+$', markdown_content, re.MULTILINE)),
        'h3': len(re.findall(r'^###\s+.+$', markdown_content, re.MULTILINE)),
        'h4': len(re.findall(r'^####\s+.+$', markdown_content, re.MULTILINE)),
        'h5': len(re.findall(r'^#####\s+.+$', markdown_content, re.MULTILINE)),
        'h6': len(re.findall(r'^######\s+.+$', markdown_content, re.MULTILINE))
    }
    
    # Count code blocks
    code_blocks = len(re.findall(r'```[\s\S]*?```', markdown_content))
    
    # Count tables
    tables = len(re.findall(r'\|.+\|', markdown_content, re.MULTILINE))
    
    # Count bullet points
    bullet_points = len(re.findall(r'^[\s]*[-*+]\s+', markdown_content, re.MULTILINE))
    
    return {
        'total_characters': total_characters,
        'total_words': total_words,
        'headings_count': headings,
        'code_blocks': code_blocks,
        'tables': tables,
        'bullet_points': bullet_points
    }


def export_to_json(
    markdown_path: str,
    output_path: str,
    mode: str,
    base_name: str,
    manifest_path: Optional[str] = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """
    Export markdown to structured JSON.
    
    Args:
        markdown_path: Path to input markdown file
        output_path: Path to output JSON file
        mode: Generation mode (bnv1, qsv1, spqv1)
        base_name: Base document name
        manifest_path: Optional path to chunk manifest
        model: Model name used for generation
        
    Returns:
        True if successful
    """
    logging.info(f"Exporting markdown to JSON: {markdown_path} -> {output_path}")
    
    # Read markdown content
    try:
        with open(markdown_path, 'r', encoding='utf-8') as f:
            markdown_content = f.read()
    except Exception as e:
        logging.error(f"Failed to read markdown file: {e}")
        return False
    
    # Load manifest if available
    manifest = None
    if manifest_path and os.path.exists(manifest_path):
        try:
            manifest = load_json(manifest_path)
        except Exception as e:
            logging.warning(f"Failed to load manifest: {e}")
    
    # Parse markdown structure
    logging.info("Parsing markdown structure...")
    sections = parse_markdown_structure(markdown_content)
    
    # Calculate statistics
    logging.info("Calculating statistics...")
    statistics = calculate_statistics(markdown_content)
    
    # Build JSON structure
    json_data = {
        'metadata': {
            'document_title': base_name,
            'base_filename': base_name,
            'mode': mode,
            'generated_at': datetime.now().isoformat(),
            'model': model,
            'pipeline_version': '1.0.0'
        },
        'content': {
            'sections': sections
        },
        'statistics': statistics
    }
    
    # Add manifest data if available
    if manifest:
        json_data['metadata']['total_pages'] = manifest.get('total_pages')
        json_data['metadata']['total_chunks'] = manifest.get('num_chunks')
        json_data['metadata']['chunk_method'] = manifest.get('method', 'fixed')
    
    # Write JSON to file
    try:
        json_str = json.dumps(json_data, indent=2, ensure_ascii=False)
        atomic_write_text(output_path, json_str)
        logging.info(f"JSON exported successfully: {output_path}")
        return True
    except Exception as e:
        logging.error(f"Failed to write JSON file: {e}")
        return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_export_json_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input markdown (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    temp_manifest = None
    
    if storage.use_firebase:
        # Download markdown from Firebase
        input_filename = os.path.basename(args.input)
        remote_md = path_builder.output_file(args.mode, input_filename)
        temp_input = storage.get_file_for_processing(remote_md, args.input, "Combined markdown")
        input_path = temp_input
        logging.info(f"Downloaded markdown from Firebase: {remote_md}")
        
        # Download manifest from Firebase if specified
        if args.manifest:
            remote_manifest = path_builder.chunk_manifest()
            temp_manifest = storage.get_file_for_processing(remote_manifest, args.manifest, "Chunk manifest")
            args.manifest = temp_manifest
            logging.info(f"Downloaded manifest from Firebase: {remote_manifest}")
    else:
        # Validate input file exists locally
        if not os.path.exists(args.input):
            logging.error(f"Input file not found: {args.input}")
            sys.exit(1)
    
    try:
        # Export to JSON (local processing)
        success = export_to_json(
            markdown_path=input_path,
            output_path=args.output,
            mode=args.mode,
            base_name=args.base_name,
            manifest_path=args.manifest,
            model=args.model
        )
        
        # Upload JSON to Firebase if enabled and export was successful
        if success and storage.use_firebase:
            try:
                output_filename = os.path.basename(args.output)
                remote_json = path_builder.output_file(args.mode, output_filename)
                storage.save_processed_file(args.output, remote_json, "JSON export", cleanup_local=False)
                logging.info(f"Uploaded JSON to Firebase: {remote_json}")
            except Exception as e:
                logging.error(f"Failed to upload JSON to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0 if success else 1)
    finally:
        # Cleanup temp files
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)
        if temp_manifest and os.path.exists(temp_manifest):
            os.remove(temp_manifest)


if __name__ == '__main__':
    main()
