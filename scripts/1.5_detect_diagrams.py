#!/usr/bin/env python3
"""Detect diagrams in PDF using Gemini vision API or manual page specification.

This script identifies diagram-containing pages in a PDF document using either:
1. Gemini vision API for automatic detection with confidence scores
2. Manual page range specification for scanned PDFs or when auto-detection fails

Outputs a JSON manifest containing diagram metadata for subsequent extraction.
"""

import sys
import os
import json
from typing import Optional, List, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.gemini_client import GeminiClient, GeminiClientError
from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write, get_base_name, load_json, save_json
import logging


def parse_page_ranges(page_spec: str) -> List[int]:
    """
    Parse page ranges from string specification.
    
    Args:
        page_spec: Page specification like "5,12,18-20" or "5, 12, 18-20"
        
    Returns:
        List of page numbers (1-indexed)
        
    Example:
        "5,12,18-20" -> [5, 12, 18, 19, 20]
    """
    pages = []
    
    # Split by comma
    parts = page_spec.replace(' ', '').split(',')
    
    for part in parts:
        if '-' in part:
            # Range like "18-20"
            start, end = part.split('-')
            start_page = int(start)
            end_page = int(end)
            pages.extend(range(start_page, end_page + 1))
        else:
            # Single page like "5"
            pages.append(int(part))
    
    # Remove duplicates and sort
    pages = sorted(set(pages))
    
    return pages


def create_manual_manifest(
    pdf_path: str,
    page_numbers: List[int]
) -> Dict[str, Any]:
    """
    Create diagram manifest from manual page specification.
    
    Args:
        pdf_path: Path to PDF file
        page_numbers: List of page numbers containing diagrams
        
    Returns:
        Diagram manifest dictionary
    """
    import fitz  # PyMuPDF
    
    # Get PDF metadata
    doc = fitz.open(pdf_path)
    total_pages = len(doc)
    doc.close()
    
    pdf_filename = os.path.basename(pdf_path)
    
    # Create diagram entries
    diagrams = []
    for i, page_num in enumerate(page_numbers, 1):
        diagram_id = f"D{i:03d}"
        
        diagrams.append({
            "diagram_id": diagram_id,
            "page_number": page_num,
            "page_range": f"{page_num}-{page_num}",
            "title": f"Diagram {i}",
            "diagram_type": "unknown",
            "confidence": 1.0,  # Manual specification = 100% confidence
            "bounding_box": None,
            "context": {
                "preceding_heading": "N/A",
                "surrounding_text": "Manually specified diagram page"
            }
        })
    
    manifest = {
        "source_pdf": pdf_filename,
        "total_pages": total_pages,
        "total_diagrams": len(diagrams),
        "detection_method": "manual",
        "diagrams": diagrams
    }
    
    return manifest


def detect_diagrams_in_pdf(
    input_path: str,
    output_path: str,
    api_key: Optional[str] = None,
    model: str = 'gemini-2.0-flash-001',
    manual_pages: Optional[str] = None,
    min_confidence: float = 0.70
) -> bool:
    """
    Detect diagram pages in PDF using Gemini vision or manual specification.
    
    Args:
        input_path: Path to input PDF file
        output_path: Path to output JSON manifest file
        api_key: Gemini API key (if None, reads from environment)
        model: Gemini model name
        manual_pages: Manual page ranges (e.g., "5,12,18-20")
        min_confidence: Minimum confidence score for auto-detection
        
    Returns:
        True if successful
    """
    logging.info(f"Detecting diagrams in: {input_path}")
    
    try:
        # Manual mode: parse page ranges and create manifest
        if manual_pages:
            logging.info(f"Using manual page specification: {manual_pages}")
            page_numbers = parse_page_ranges(manual_pages)
            logging.info(f"Parsed pages: {page_numbers}")
            
            manifest = create_manual_manifest(input_path, page_numbers)
            
            # Save manifest
            save_json(output_path, manifest)
            
            logging.info(f"Manual manifest created: {len(page_numbers)} diagrams")
            logging.info(f"Saved manifest: {output_path}")
            
            return True
        
        # Auto-detection mode: use Gemini vision API
        logging.info("Using Gemini vision API for automatic detection")
        logging.info(f"Minimum confidence threshold: {min_confidence}")
        
        client = GeminiClient(
            api_key=api_key,
            model=model,
            logger=logging.getLogger()
        )
        
        # Generate diagram manifest
        logging.info("Uploading PDF to Gemini...")
        manifest_content = client.detect_diagrams_in_pdf(input_path)
        
        # Parse and validate JSON
        logging.info("Parsing response...")
        
        # Clean markdown code fences and any extra text
        manifest_content = manifest_content.strip()
        
        # Remove markdown code fences
        if manifest_content.startswith('```json'):
            manifest_content = manifest_content[7:]
        elif manifest_content.startswith('```'):
            manifest_content = manifest_content[3:]
        
        if manifest_content.endswith('```'):
            manifest_content = manifest_content[:-3]
        
        manifest_content = manifest_content.strip()
        
        # Find JSON object (between first { and last })
        start_idx = manifest_content.find('{')
        end_idx = manifest_content.rfind('}')
        
        if start_idx == -1 or end_idx == -1 or start_idx >= end_idx:
            logging.error("No valid JSON object found in response")
            logging.error(f"Response content (first 500 chars): {manifest_content[:500]}")
            raise GeminiClientError("No valid JSON object in response")
        
        manifest_content = manifest_content[start_idx:end_idx + 1]
        
        try:
            manifest = json.loads(manifest_content)
        except json.JSONDecodeError as e:
            logging.error(f"Failed to parse JSON response: {e}")
            logging.error(f"Response content (first 500 chars): {manifest_content[:500]}")
            raise GeminiClientError("Invalid JSON response from Gemini")
        
        # Validate and clean diagram data
        diagrams = manifest.get('diagrams', [])
        for diagram in diagrams:
            # Ensure context fields are never None
            if 'context' not in diagram or diagram['context'] is None:
                diagram['context'] = {}
            
            context = diagram['context']
            if not isinstance(context.get('preceding_heading'), str):
                context['preceding_heading'] = 'N/A'
            if not isinstance(context.get('surrounding_text'), str):
                context['surrounding_text'] = 'N/A'
        
        # Filter by confidence threshold
        original_count = len(diagrams)
        manifest['diagrams'] = [
            d for d in diagrams
            if d.get('confidence', 0) >= min_confidence
        ]
        filtered_count = len(manifest['diagrams'])
        
        manifest['total_diagrams'] = filtered_count
        manifest['detection_method'] = 'gemini-vision'
        
        logging.info(f"Found {original_count} diagrams, {filtered_count} after confidence filtering")
        
        if filtered_count == 0:
            logging.warning("No diagrams found or all filtered out by confidence threshold")
            logging.warning("Consider lowering --min-diagram-confidence or using manual mode")
        
        # Save atomically
        save_json(output_path, manifest)
        
        logging.info(f"Auto-detection manifest saved: {output_path}")
        logging.info(f"Total diagrams: {filtered_count}")
        
        return True
        
    except Exception as e:
        logging.error(f"Diagram detection failed: {e}", exc_info=True)
        return False


def parse_args():
    """Parse command-line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Detect diagrams in PDF using Gemini vision or manual specification'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output JSON manifest file path'
    )
    
    parser.add_argument(
        '--api-key',
        type=str,
        help='Gemini API key (or set GEMINI_API_KEY env var)'
    )
    
    parser.add_argument(
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Gemini model name (default: gemini-2.0-flash-001)'
    )
    
    parser.add_argument(
        '--manual-pages',
        type=str,
        help='Manual page specification (e.g., "5,12,18-20")'
    )
    
    parser.add_argument(
        '--min-confidence',
        type=float,
        default=0.70,
        help='Minimum confidence score for auto-detection (default: 0.70)'
    )
    
    return parser.parse_args()


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_args()
    
    # Validate inputs
    if not os.path.exists(args.input):
        logging.error(f"Input file not found: {args.input}")
        sys.exit(1)
    
    # Run detection
    success = detect_diagrams_in_pdf(
        args.input,
        args.output,
        api_key=args.api_key,
        model=args.model,
        manual_pages=args.manual_pages,
        min_confidence=args.min_confidence
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
