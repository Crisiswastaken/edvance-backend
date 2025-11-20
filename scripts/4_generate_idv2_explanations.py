#!/usr/bin/env python3
"""Generate QSV1-style explanations for extracted diagrams and format as markdown.

This script takes extracted diagrams from Step 3, generates ultra-short
explanations for each, and combines them into a beautifully formatted
markdown document with table of contents.
"""

import sys
import os
import json
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.gemini_client import GeminiClient, GeminiClientError
from utils.logging import setup_basic_logging
from utils.file_utils import (
    load_json,
    atomic_write,
    save_json
)
import logging
import argparse


def load_diagrams(responses_dir: str, base_name: str) -> Dict[str, Any]:
    """
    Load extracted diagrams JSON.
    
    Args:
        responses_dir: Directory containing diagrams JSON
        base_name: Base name of input file
        
    Returns:
        Dictionary with diagrams data
    """
    diagrams_path = os.path.join(responses_dir, f"{base_name}-idv2-diagrams.json")
    
    if not os.path.exists(diagrams_path):
        raise FileNotFoundError(f"Diagrams file not found: {diagrams_path}")
    
    return load_json(diagrams_path)


def generate_explanations(
    diagrams_data: Dict[str, Any],
    responses_dir: str,
    client: GeminiClient,
    api_delay: float = 2.0
) -> List[str]:
    """
    Generate QSV1-style explanations for each diagram.
    
    Args:
        diagrams_data: Dictionary with diagrams
        responses_dir: Directory containing diagram images
        client: Gemini client instance
        api_delay: Delay between API requests
        
    Returns:
        List of explanation strings (one per diagram)
    """
    diagrams_dir = os.path.join(responses_dir, 'diagrams')
    diagrams = diagrams_data['diagrams']
    explanations = []
    
    total = len(diagrams)
    
    for i, diagram in enumerate(diagrams, 1):
        diagram_id = diagram.get('diagram_id', 'unknown')
        title = diagram.get('title', 'Unknown')
        image_filename = diagram.get('image_filename')
        
        if not image_filename:
            logging.warning(f"Diagram {diagram_id} missing image_filename, skipping")
            explanations.append("- (Diagram image not available)")
            continue
        
        image_path = os.path.join(diagrams_dir, image_filename)
        
        if not os.path.exists(image_path):
            logging.warning(f"Image file not found: {image_path}")
            explanations.append("- (Diagram image not found)")
            continue
        
        logging.info(f"Generating explanation {i}/{total}: {title}")
        
        try:
            explanation = client.generate_idv2_explanation(
                image_path,
                diagram
            )
            
            explanations.append(explanation)
            logging.info(f"Explanation generated for {diagram_id}")
            
            # Rate limiting
            if i < total and api_delay > 0:
                logging.info(f"Waiting {api_delay}s before next request...")
                time.sleep(api_delay)
                
        except Exception as e:
            logging.error(f"Failed to generate explanation for {diagram_id}: {e}")
            explanations.append("- (Explanation generation failed)")
    
    return explanations


def format_idv2_as_markdown(
    diagrams_data: Dict[str, Any],
    explanations: List[str],
    base_name: str
) -> str:
    """
    Convert diagrams and explanations to formatted markdown.
    
    Args:
        diagrams_data: Dictionary with diagrams
        explanations: List of explanation strings
        base_name: Base name for title
        
    Returns:
        Formatted markdown string
    """
    md_lines = [
        f"# IDV2: Important Diagrams with Micro-Explanations",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        f"**Total Diagrams**: {diagrams_data['filtered_diagrams']}\n",
        "---\n",
        "## Table of Contents\n"
    ]
    
    diagrams = diagrams_data['diagrams']
    
    # TOC
    for i, diagram in enumerate(diagrams, 1):
        diagram_id = diagram.get('diagram_id', 'unknown')
        title = diagram.get('title', 'Unknown')
        page_num = diagram.get('page_number', 0)
        md_lines.append(f"{i}. [{title}](#{diagram_id.lower()}) (Page {page_num})")
    
    md_lines.append("\n---\n")
    
    # Diagrams with explanations
    for i, (diagram, explanation) in enumerate(zip(diagrams, explanations), 1):
        diagram_id = diagram.get('diagram_id', 'unknown')
        title = diagram.get('title', 'Unknown')
        diagram_type = diagram.get('diagram_type', 'diagram')
        page_num = diagram.get('page_number', 0)
        source_context = diagram.get('source_context', 'N/A')
        image_filename = diagram.get('image_filename', '')
        
        md_lines.extend([
            f"\n## {i}. {title} {{#{diagram_id.lower()}}}\n",
            f"**Type**: {diagram_type} | **Page**: {page_num} | **Source**: {source_context}\n",
            f"![{title}](diagrams/{image_filename})\n",
            "**Key Points:**",
            explanation,
            "\n---\n"
        ])
    
    return "\n".join(md_lines)


def generate_idv2_explanations(
    responses_dir: str,
    output_dir: str,
    base_name: str,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001',
    api_delay: float = 2.0,
    save_intermediate: bool = False
) -> bool:
    """
    Generate IDV2 explanations and markdown output.
    
    Args:
        responses_dir: Directory with diagrams JSON and images
        output_dir: Output directory for final markdown
        base_name: Base name for output files
        api_key: Gemini API key
        model: Model name to use
        api_delay: Delay between API requests
        save_intermediate: Whether to save intermediate JSON
        
    Returns:
        True if successful
    """
    logging.info(f"Generating IDV2 explanations for: {base_name}")
    
    try:
        # Load diagrams
        diagrams_data = load_diagrams(responses_dir, base_name)
        
        total_diagrams = len(diagrams_data['diagrams'])
        logging.info(f"Loaded {total_diagrams} diagrams")
        
        if total_diagrams == 0:
            logging.warning("No diagrams to process")
            return False
        
        # Initialize Gemini client
        client = GeminiClient(
            api_key=api_key,
            model=model,
            logger=logging.getLogger()
        )
        
        # Generate explanations
        logging.info("Generating explanations for each diagram...")
        explanations = generate_explanations(
            diagrams_data,
            responses_dir,
            client,
            api_delay
        )
        
        # Save intermediate explanations JSON if requested
        if save_intermediate:
            explanations_json = {
                "diagrams": [
                    {
                        **diagram,
                        "qsv1_explanation": explanation
                    }
                    for diagram, explanation in zip(diagrams_data['diagrams'], explanations)
                ]
            }
            
            intermediate_path = os.path.join(responses_dir, f"{base_name}-idv2-explanations.json")
            save_json(intermediate_path, explanations_json)
            logging.info(f"Saved intermediate explanations: {intermediate_path}")
        
        # Format as markdown
        logging.info("Formatting markdown document...")
        markdown_content = format_idv2_as_markdown(
            diagrams_data,
            explanations,
            base_name
        )
        
        # Save final markdown
        output_md = os.path.join(output_dir, f"{base_name}-idv2.md")
        atomic_write(output_md, markdown_content, mode='w', encoding='utf-8')
        
        logging.info(f"IDV2 markdown saved: {output_md}")
        logging.info(f"Generation complete: {total_diagrams} diagrams with explanations")
        
        return True
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        return False
    except Exception as e:
        logging.error(f"Explanation generation failed: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Generate IDV2 explanations and markdown'
    )
    
    parser.add_argument(
        '--responses-dir',
        type=str,
        required=True,
        help='Directory with diagrams JSON and images (responses_idv2)'
    )
    
    parser.add_argument(
        '--output-dir',
        type=str,
        required=True,
        help='Output directory for final markdown'
    )
    
    parser.add_argument(
        '--base-name',
        type=str,
        required=True,
        help='Base name for output files'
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
        '--api-delay',
        type=float,
        default=2.0,
        help='Delay between API requests (default: 2.0)'
    )
    
    parser.add_argument(
        '--save-intermediate',
        action='store_true',
        help='Save intermediate explanations JSON'
    )
    
    args = parser.parse_args()
    
    setup_basic_logging()
    
    success = generate_idv2_explanations(
        args.responses_dir,
        args.output_dir,
        args.base_name,
        args.api_key,
        args.model,
        args.api_delay,
        args.save_intermediate
    )
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
