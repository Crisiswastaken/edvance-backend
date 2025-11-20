#!/usr/bin/env python3
"""Extract and rank diagrams from full PDF for IDV2 mode.

This script uploads the entire PDF to Gemini Vision API to extract all
meaningful diagrams with importance scores, then saves diagram images
and metadata for explanation generation.
"""

import sys
import os
import json
import base64
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.gemini_client import GeminiClient, GeminiClientError
from utils.logging import setup_basic_logging
from utils.file_utils import (
    ensure_directory,
    atomic_write,
    save_json,
    get_base_name
)
import logging
import argparse


def extract_json_from_response(content: str) -> str:
    """
    Extract JSON from Gemini response that may contain markdown fences.
    
    Args:
        content: Raw response content
        
    Returns:
        Clean JSON string
    """
    # Remove markdown code fences if present
    content = content.strip()
    
    if content.startswith('```json'):
        content = content[7:]
    elif content.startswith('```'):
        content = content[3:]
    
    if content.endswith('```'):
        content = content[:-3]
    
    return content.strip()


def extract_diagrams_from_pdf(
    input_path: str,
    output_dir: str,
    base_name: str,
    min_importance: float = 0.70,
    max_diagrams: int = 15,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """
    Extract and rank diagrams from full PDF.
    
    Args:
        input_path: Path to input PDF
        output_dir: Output directory for responses_idv2
        base_name: Base name for output files
        min_importance: Minimum importance score for inclusion
        max_diagrams: Maximum number of diagrams to include
        api_key: Gemini API key
        model: Model name to use
        
    Returns:
        True if successful
    """
    logging.info(f"Extracting IDV2 diagrams from: {input_path}")
    logging.info(f"Min importance: {min_importance}, Max diagrams: {max_diagrams}")
    
    try:
        # Initialize Gemini client
        client = GeminiClient(
            api_key=api_key,
            model=model,
            logger=logging.getLogger()
        )
        
        # Generate diagram extraction
        logging.info("Uploading PDF and extracting diagrams...")
        diagrams_json = client.extract_idv2_diagrams(
            input_path,
            min_importance=min_importance,
            max_diagrams=max_diagrams
        )
        
        # Extract JSON from response (handle markdown fences)
        diagrams_json = extract_json_from_response(diagrams_json)
        
        # Parse and validate JSON
        try:
            diagrams_data = json.loads(diagrams_json)
        except json.JSONDecodeError as e:
            logging.error(f"Failed to parse diagrams JSON: {e}")
            logging.error(f"Response content: {diagrams_json[:500]}...")
            raise
        
        # Validate structure
        if 'diagrams' not in diagrams_data:
            raise ValueError("Missing 'diagrams' key in response")
        
        total_diagrams = diagrams_data.get('total_diagrams', 0)
        filtered_diagrams = len(diagrams_data['diagrams'])
        
        logging.info(f"Found {total_diagrams} total diagrams, filtered to {filtered_diagrams}")
        
        # Create diagrams directory
        diagrams_dir = os.path.join(output_dir, 'diagrams')
        ensure_directory(diagrams_dir)
        
        # Save extracted diagram images
        for diagram in diagrams_data['diagrams']:
            diagram_id = diagram.get('diagram_id', 'unknown')
            page_num = diagram.get('page_number', 0)
            
            if 'extracted_image_base64' not in diagram:
                logging.warning(f"Diagram {diagram_id} missing base64 image, skipping")
                continue
            
            try:
                # Decode base64 image
                img_data = base64.b64decode(diagram['extracted_image_base64'])
                
                # Save as PNG
                img_filename = f"diagram_{diagram_id}_page{page_num}.png"
                img_path = os.path.join(diagrams_dir, img_filename)
                atomic_write(img_path, img_data, mode='wb')
                
                logging.info(f"Saved diagram {diagram_id}: {img_filename}")
                
                # Update diagram entry with filename
                diagram['image_filename'] = img_filename
                del diagram['extracted_image_base64']  # Remove large base64 data
                
            except Exception as e:
                logging.error(f"Failed to save diagram {diagram_id}: {e}")
                # Continue with other diagrams
        
        # Save processed JSON
        output_path = os.path.join(output_dir, f"{base_name}-idv2-diagrams.json")
        save_json(output_path, diagrams_data)
        
        logging.info(f"Diagram metadata saved: {output_path}")
        logging.info(f"Extraction complete: {filtered_diagrams} diagrams extracted")
        
        return True
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        return False
    except Exception as e:
        logging.error(f"Extraction failed: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Extract diagrams from PDF for IDV2 mode'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF file path'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        required=True,
        help='Output directory (responses_idv2)'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        required=True,
        help='Base name for output files'
    )
    
    parser.add_argument(
        '--min-importance',
        type=float,
        default=0.70,
        help='Minimum importance score (default: 0.70)'
    )
    
    parser.add_argument(
        '--max-diagrams',
        type=int,
        default=15,
        help='Maximum diagrams to include (default: 15)'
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
    
    args = parser.parse_args()
    
    setup_basic_logging()
    
    success = extract_diagrams_from_pdf(
        args.input,
        args.output_dir,
        args.base_name,
        args.min_importance,
        args.max_diagrams,
        args.api_key,
        args.model
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
