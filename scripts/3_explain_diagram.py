#!/usr/bin/env python3
"""Generate exam-focused explanation for a diagram using Gemini vision API.

This script takes a diagram image and its metadata, uploads it to Gemini,
and generates a structured, exam-ready explanation following the IDV1 format.
"""

import sys
import os
from typing import Optional, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.gemini_client import GeminiClient, GeminiClientError
from utils.logging import setup_basic_logging
from utils.file_utils import atomic_write
import logging


def explain_diagram(
    image_path: str,
    output_path: str,
    diagram_info: Dict[str, Any],
    api_key: Optional[str] = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """
    Generate explanation for a diagram image using Gemini vision.
    
    Args:
        image_path: Path to diagram image file
        output_path: Path to output markdown file
        diagram_info: Dictionary with diagram metadata
        api_key: Gemini API key (if None, reads from environment)
        model: Gemini model name
        
    Returns:
        True if successful
    """
    logging.info(f"Generating explanation for: {image_path}")
    logging.info(f"Diagram ID: {diagram_info.get('diagram_id', 'unknown')}")
    logging.info(f"Page: {diagram_info.get('page_number', 'unknown')}")
    
    try:
        client = GeminiClient(
            api_key=api_key,
            model=model,
            logger=logging.getLogger()
        )
        
        # Generate explanation
        logging.info("Uploading diagram to Gemini...")
        explanation = client.explain_diagram_image(image_path, diagram_info)
        
        # Validate output
        if not explanation or len(explanation.strip()) < 50:
            logging.warning("Generated explanation is very short or empty")
        
        # Save atomically
        atomic_write(output_path, explanation, mode='w')
        
        logging.info(f"Explanation saved: {output_path} ({len(explanation)} chars)")
        
        return True
        
    except Exception as e:
        logging.error(f"Explanation generation failed: {e}", exc_info=True)
        return False


def parse_args():
    """Parse command-line arguments."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate exam-focused explanation for a diagram'
    )
    
    parser.add_argument(
        '--image',
        type=str,
        required=True,
        help='Input diagram image file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output markdown file path'
    )
    
    parser.add_argument(
        '--diagram-id',
        type=str,
        required=True,
        help='Diagram ID (e.g., D001)'
    )
    
    parser.add_argument(
        '--page-number',
        type=int,
        required=True,
        help='Page number where diagram appears'
    )
    
    parser.add_argument(
        '--title',
        type=str,
        default='Diagram',
        help='Diagram title'
    )
    
    parser.add_argument(
        '--diagram-type',
        type=str,
        default='unknown',
        help='Diagram type (e.g., flowchart, state-diagram)'
    )
    
    parser.add_argument(
        '--preceding-heading',
        type=str,
        default='N/A',
        help='Preceding section heading'
    )
    
    parser.add_argument(
        '--surrounding-text',
        type=str,
        default='N/A',
        help='Surrounding text context'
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
    
    return parser.parse_args()


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_args()
    
    # Validate inputs
    if not os.path.exists(args.image):
        logging.error(f"Image file not found: {args.image}")
        sys.exit(1)
    
    # Build diagram info dictionary
    diagram_info = {
        'diagram_id': args.diagram_id,
        'page_number': args.page_number,
        'title': args.title,
        'diagram_type': args.diagram_type,
        'context': {
            'preceding_heading': args.preceding_heading,
            'surrounding_text': args.surrounding_text
        }
    }
    
    # Run explanation generation
    success = explain_diagram(
        args.image,
        args.output,
        diagram_info,
        api_key=args.api_key,
        model=args.model
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
