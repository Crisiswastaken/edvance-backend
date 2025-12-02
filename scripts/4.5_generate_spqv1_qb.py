#!/usr/bin/env python3
"""Generate SPQV1-QB (Question Bank) from combined AUX file.

This script is a lightweight variant that generates only the question bank
without going through full question generation. Can be run independently
or as part of the pipeline.
"""

import sys
import os
from datetime import datetime

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.file_utils import load_json, atomic_write_text
from utils.storage_handler import create_storage_handler_from_args
import logging


def calculate_overall_score(metrics: dict) -> float:
    """
    Calculate overall exam probability score using research-backed weights.
    
    Same formula as in 4_generate_spqv1_questions.py for consistency.
    """
    # Core concept importance (35%)
    core_score = (
        0.15 * metrics.get('concept_weight', 0.5) +
        0.12 * metrics.get('dependency_weight', 0.5) +
        0.08 * metrics.get('fanout_score', 0.5)
    )
    
    # Exam suitability (30%)
    exam_score = (
        0.13 * metrics.get('past_paper_signal', 0.5) +
        0.10 * metrics.get('bloom_taxonomy_level', 0.5) +
        0.07 * metrics.get('stability_score', 0.5)
    )
    
    # Content characteristics (25%)
    content_score = (
        0.10 * metrics.get('content_density', 0.5) +
        0.09 * metrics.get('explanation_length_score', 0.5) +
        0.06 * metrics.get('diagram_relevance', 0.5)
    )
    
    # Meta factors (10%)
    meta_score = (
        0.10 * metrics.get('instructor_emphasis_score', 0.5)
    )
    
    overall = core_score + exam_score + content_score + meta_score
    return max(0.0, min(1.0, overall))


def format_question_bank_markdown(combined_aux: dict, base_name: str) -> str:
    """
    Format all topics as question bank with scores.
    
    Args:
        combined_aux: Combined AUX dictionary with topics
        base_name: Base document name
        
    Returns:
        Formatted markdown string
    """
    logging.info("Formatting question bank (SPQV1-QB) as markdown...")
    
    # Calculate overall_score for each topic if not present
    for topic in combined_aux['topics']:
        if 'overall_score' not in topic or topic['overall_score'] == 0:
            metrics = topic.get('metrics', {})
            topic['overall_score'] = calculate_overall_score(metrics)
    
    # Sort by overall_score descending
    topics = sorted(
        combined_aux['topics'],
        key=lambda t: t.get('overall_score', 0),
        reverse=True
    )
    
    md_lines = [
        f"# SPQV1-QB: Question Bank",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**Total Topics**: {len(topics)}",
        f"**Source Chunks**: {len(combined_aux.get('source_chunks', []))}\n",
        "---\n",
        "## About This Question Bank\n",
        "This document contains ALL exam-answerable topics extracted from your notes, ",
        "ranked by probability of appearing on the exam. Each topic shows:\n",
        "- **Overall Score**: Composite exam probability (0-1 scale)",
        "- **Tags**: Topic categories and characteristics",
        "- **Source**: Which chunk/pages this topic comes from\n",
        "Use this to create your own questions or focus your study efforts.\n",
        "---\n",
        "## Table of Contents\n"
    ]
    
    # TOC
    for i, topic in enumerate(topics, 1):
        topic_id = topic.get('id', f'T{i:03d}').lower()
        score = topic.get('overall_score', 0)
        md_lines.append(f"{i}. [{topic['title']}](#{topic_id}) (Score: {score:.3f})")
    
    md_lines.append("\n---\n")
    
    # Topics
    for i, topic in enumerate(topics, 1):
        topic_id = topic.get('id', f'T{i:03d}').lower()
        
        md_lines.extend([
            f"\n## {i}. {topic['title']} {{#{topic_id}}}\n",
            f"**Overall Score**: {topic.get('overall_score', 0):.3f} (Higher = More Likely on Exam)",
            f"**Source**: Chunk {topic.get('source_chunk', '?')}, Pages {topic.get('page_range', 'N/A')}",
            f"**Tags**: {', '.join(topic.get('tags', []))}\n",
            "**Detailed Metrics**:"
        ])
        
        metrics = topic.get('metrics', {})
        metric_labels = {
            'concept_weight': 'Concept Importance',
            'content_density': 'Content Density',
            'dependency_weight': 'Dependency Weight',
            'diagram_relevance': 'Diagram Relevance',
            'explanation_length_score': 'Explanation Complexity',
            'past_paper_signal': 'Historical Exam Frequency',
            'stability_score': 'Concept Stability',
            'fanout_score': 'Usefulness for Other Topics',
            'instructor_emphasis_score': 'Instructor Emphasis',
            'bloom_taxonomy_level': 'Cognitive Level (Bloom\'s)'
        }
        
        for metric_key, label in metric_labels.items():
            value = metrics.get(metric_key, 0)
            md_lines.append(f"- {label}: {value:.2f}")
        
        md_lines.append("")
    
    return "\n".join(md_lines)


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate SPQV1-QB (Question Bank) from combined AUX'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input combined AUX JSON file path'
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
        help='Base document name'
    )
    
    # Firebase Storage arguments
    parser.add_argument('--use-firebase', action='store_true')
    parser.add_argument('--firebase-course-id', type=str)
    parser.add_argument('--firebase-exam-id', type=str)
    parser.add_argument('--firebase-document-id', type=str)
    
    args = parser.parse_args()
    
    setup_basic_logging()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input file (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    if storage.use_firebase:
        input_filename = os.path.basename(args.input)
        remote_aux = path_builder.intermediate_file('spqv1', input_filename)
        temp_input = storage.get_file_for_processing(remote_aux, args.input, "Combined AUX")
        input_path = temp_input
        logging.info(f"Downloaded combined AUX from Firebase: {remote_aux}")
    
    try:
        # Load combined AUX
        logging.info(f"Loading combined AUX from: {input_path}")
        combined_aux = load_json(input_path)
        
        if not combined_aux.get('topics'):
            logging.error("No topics found in combined AUX")
            sys.exit(1)
        
        # Generate markdown
        markdown_content = format_question_bank_markdown(combined_aux, args.base_name)
        
        # Write output
        atomic_write_text(args.output, markdown_content)
        
        logging.info(f"SPQV1-QB markdown written to: {args.output}")
        logging.info(f"Total topics: {len(combined_aux['topics'])}")
        
        # Upload to Firebase if enabled
        if storage.use_firebase:
            try:
                output_filename = os.path.basename(args.output)
                remote_qb = path_builder.output_file('spqv1', output_filename)
                storage.save_processed_file(args.output, remote_qb, "Question bank", cleanup_local=False)
                logging.info(f"Uploaded question bank to Firebase: {remote_qb}")
            except Exception as e:
                logging.error(f"Failed to upload question bank to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0)
        
    except Exception as e:
        logging.error(f"Failed to generate SPQV1-QB: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Cleanup temp input file
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)


if __name__ == '__main__':
    main()
