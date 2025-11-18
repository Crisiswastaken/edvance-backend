#!/usr/bin/env python3
"""Combine SPQV1 AUX files, filter topics, generate questions, and format as markdown.

This script performs Step 4 of the SPQV1 pipeline:
1. Combine all AUX JSON files from responses_spqv1/
2. Filter to high-probability topics
3. Generate questions from filtered topics using Gemini API
4. Score and rank questions
5. Format as markdown output
"""

import sys
import os
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.gemini_client import create_gemini_client, GeminiClientError
from utils.file_utils import load_json, save_json, atomic_write_text, list_files
import logging


def extract_chunk_num(filepath: str) -> int:
    """Extract chunk number from filename like 'doc-r1.json'."""
    match = re.search(r'-r(\d+)\.json$', filepath)
    if match:
        return int(match.group(1))
    return 0


def combine_aux_files(responses_dir: str, base_name: str) -> Dict[str, Any]:
    """
    Combine all AUX JSON files into one structure.
    
    Args:
        responses_dir: Directory containing AUX JSON files
        base_name: Base name for finding files (e.g., "document")
        
    Returns:
        Combined AUX dictionary
    """
    logging.info("Combining AUX files...")
    
    aux_files = list_files(responses_dir, f"{base_name}-r*.json")
    aux_files.sort(key=extract_chunk_num)
    
    if not aux_files:
        logging.warning(f"No AUX files found in {responses_dir} for base name '{base_name}'")
        return {
            "source_chunks": [],
            "total_candidates": 0,
            "topics": []
        }
    
    logging.info(f"Found {len(aux_files)} AUX files")
    
    combined = {
        "source_chunks": [],
        "total_candidates": 0,
        "topics": []
    }
    
    seen_titles = set()
    
    for aux_file in aux_files:
        logging.debug(f"Processing: {os.path.basename(aux_file)}")
        
        try:
            aux_data = load_json(aux_file)
        except Exception as e:
            logging.error(f"Failed to load {aux_file}: {e}")
            continue
        
        chunk_idx = aux_data.get('chunk_index', 0)
        combined['source_chunks'].append(chunk_idx)
        
        for topic in aux_data.get('topics', []):
            # Deduplicate by title (case-insensitive)
            title_lower = topic.get('title', '').lower()
            if title_lower in seen_titles:
                logging.debug(f"Skipping duplicate topic: {topic.get('title')}")
                continue
            
            seen_titles.add(title_lower)
            
            # Add source chunk info
            topic['source_chunk'] = chunk_idx
            combined['topics'].append(topic)
    
    combined['total_candidates'] = len(combined['topics'])
    logging.info(f"Combined {combined['total_candidates']} unique topics from {len(aux_files)} chunks")
    
    return combined


def filter_aux_topics(combined_aux: Dict[str, Any], score_threshold: float = 0.70, target_count: int = 15) -> Dict[str, Any]:
    """
    Filter to high-probability topics by overall_score.
    
    Args:
        combined_aux: Combined AUX dictionary
        score_threshold: Minimum overall_score to keep (default: 0.70)
        target_count: Maximum number of topics to keep (default: 15, reduced to prevent response truncation)
        
    Returns:
        Filtered AUX dictionary
    """
    logging.info(f"Filtering topics (threshold={score_threshold}, target={target_count})...")
    
    # Sort by overall_score descending
    sorted_topics = sorted(
        combined_aux['topics'],
        key=lambda t: t.get('overall_score', 0),
        reverse=True
    )
    
    # Apply score threshold
    filtered = [t for t in sorted_topics if t.get('overall_score', 0) >= score_threshold]
    
    logging.info(f"After threshold filter: {len(filtered)} topics")
    
    # Limit to target count
    filtered = filtered[:target_count]
    
    logging.info(f"After count limit: {len(filtered)} topics")
    
    return {
        "source_chunks": combined_aux['source_chunks'],
        "total_candidates": combined_aux['total_candidates'],
        "filtered_candidates": len(filtered),
        "score_threshold": score_threshold,
        "topics": filtered
    }


def extract_json_from_text(text: str) -> dict:
    """Extract JSON from text that may contain markdown code fences or extra content."""
    logging.debug(f"Attempting to extract JSON from text (length: {len(text)} chars)")
    logging.debug(f"First 500 chars: {text[:500]}")
    
    # Try direct parsing first
    try:
        result = json.loads(text)
        logging.debug("Successfully parsed JSON directly")
        return result
    except json.JSONDecodeError as e:
        logging.debug(f"Direct JSON parsing failed: {e}")
    
    # Strip markdown code fences if present (handles incomplete fences)
    cleaned_text = text.strip()
    if cleaned_text.startswith('```'):
        # Remove opening fence
        lines = cleaned_text.split('\n')
        if lines[0].startswith('```'):
            lines = lines[1:]  # Remove first line
        cleaned_text = '\n'.join(lines)
    
    if cleaned_text.endswith('```'):
        # Remove closing fence
        lines = cleaned_text.split('\n')
        if lines[-1].strip() == '```':
            lines = lines[:-1]  # Remove last line
        cleaned_text = '\n'.join(lines)
    
    # Try parsing cleaned text
    try:
        result = json.loads(cleaned_text)
        logging.debug("Successfully parsed JSON after stripping code fences")
        return result
    except json.JSONDecodeError as e:
        logging.debug(f"Cleaned text JSON parsing failed: {e}")
    
    # Find JSON object boundaries with proper brace counting
    start_brace = cleaned_text.find('{')
    if start_brace != -1:
        # Count braces to find matching closing brace
        brace_count = 0
        end_brace = -1
        for i in range(start_brace, len(cleaned_text)):
            if cleaned_text[i] == '{':
                brace_count += 1
            elif cleaned_text[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    end_brace = i
                    break
        
        if end_brace != -1:
            json_str = cleaned_text[start_brace:end_brace+1]
            try:
                result = json.loads(json_str)
                logging.debug("Successfully extracted JSON by brace counting")
                return result
            except json.JSONDecodeError as e:
                logging.debug(f"Brace-counted JSON parsing failed: {e}")
        else:
            # Truncated JSON - try to repair
            logging.warning("JSON appears truncated - attempting repair")
            json_str = cleaned_text[start_brace:]
            
            # Try to close incomplete JSON structures
            repaired = attempt_json_repair(json_str)
            if repaired:
                try:
                    result = json.loads(repaired)
                    logging.info("Successfully repaired truncated JSON")
                    return result
                except json.JSONDecodeError as e:
                    logging.debug(f"Repaired JSON parsing failed: {e}")
    
    # Log failure details
    logging.error(f"All JSON extraction methods failed")
    logging.error(f"Response preview (first 1000 chars): {text[:1000]}")
    logging.error(f"Response preview (last 1000 chars): {text[-1000:]}")
    
    raise ValueError("Could not extract valid JSON from response")


def attempt_json_repair(json_str: str) -> str:
    """Attempt to repair truncated JSON by closing open structures."""
    # Count open braces/brackets
    brace_count = 0
    bracket_count = 0
    in_string = False
    escape_next = False
    
    for char in json_str:
        if escape_next:
            escape_next = False
            continue
        
        if char == '\\':
            escape_next = True
            continue
        
        if char == '"' and not escape_next:
            in_string = not in_string
            continue
        
        if not in_string:
            if char == '{':
                brace_count += 1
            elif char == '}':
                brace_count -= 1
            elif char == '[':
                bracket_count += 1
            elif char == ']':
                bracket_count -= 1
    
    # If in the middle of a string, close it
    repaired = json_str
    if in_string:
        repaired += '"'
        logging.debug("Closed unterminated string")
    
    # Close any incomplete values with null or empty structures
    # Check if we're in the middle of a value
    stripped = repaired.rstrip()
    if stripped and stripped[-1] in [',', ':']:
        repaired = stripped[:-1]  # Remove trailing comma or colon
        logging.debug(f"Removed trailing '{stripped[-1]}'")
    
    # Close open arrays
    while bracket_count > 0:
        repaired += ']'
        bracket_count -= 1
        logging.debug("Closed open array")
    
    # Close open objects
    while brace_count > 0:
        repaired += '}'
        brace_count -= 1
        logging.debug("Closed open object")
    
    return repaired


def generate_questions_from_aux(
    filtered_aux: Dict[str, Any],
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> Dict[str, Any]:
    """
    Generate questions from filtered AUX using Gemini API.
    
    Args:
        filtered_aux: Filtered AUX dictionary
        api_key: Gemini API key
        model: Model name to use
        
    Returns:
        Questions dictionary
        
    Raises:
        GeminiClientError: If generation fails
    """
    logging.info("Generating questions from filtered AUX...")
    
    # Create Gemini client
    client = create_gemini_client(api_key=api_key)
    
    # Generate questions
    questions_content = client.generate_spqv1_questions(filtered_aux)
    
    # Parse JSON from response
    try:
        questions_data = extract_json_from_text(questions_content)
    except ValueError as e:
        logging.error(f"Failed to parse JSON from Gemini response: {e}")
        logging.debug(f"Response content: {questions_content[:500]}...")
        raise
    
    # Validate JSON structure
    if 'questions' not in questions_data:
        raise ValueError("Invalid questions JSON: missing 'questions' field")
    
    logging.info(f"Generated {len(questions_data.get('questions', []))} questions")
    
    return questions_data


def score_and_rank_questions(questions_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply composite scoring and rank questions.
    
    Args:
        questions_data: Questions dictionary from Gemini
        
    Returns:
        Scored and ranked questions dictionary
    """
    logging.info("Scoring and ranking questions...")
    
    questions = questions_data.get('questions', [])
    
    # Composite score formula (if not already computed by Gemini)
    for q in questions:
        metrics = q.get('score_metrics', {})
        if 'composite_score' not in metrics or metrics['composite_score'] == 0:
            score = (
                0.20 * metrics.get('concept_importance', 0) +
                0.12 * metrics.get('content_density', 0) +
                0.13 * metrics.get('dependency_centrality', 0) +
                0.15 * metrics.get('exam_friendliness', 0) +
                0.10 * metrics.get('past_pattern_signal', 0) -
                0.10 * metrics.get('redundancy_overlap', 0) +
                0.14 * metrics.get('coverage_gain', 0.5) +
                0.06 * metrics.get('instructor_emphasis_score', 0.5)
            )
            metrics['composite_score'] = max(0.0, min(1.0, score))
    
    # Sort by composite score
    questions.sort(key=lambda q: q.get('score_metrics', {}).get('composite_score', 0), reverse=True)
    
    # Select top K (simplified: top 10-12)
    target_k = min(12, len(questions))
    selected = questions[:target_k]
    
    logging.info(f"Selected top {len(selected)} questions")
    
    return {
        "questions": selected,
        "recommended_distribution": questions_data.get('recommended_distribution', {}),
        "total_candidates": len(questions),
        "selected_count": len(selected)
    }


def format_questions_as_markdown(questions_data: Dict[str, Any], base_name: str) -> str:
    """
    Convert questions JSON to formatted markdown.
    
    Args:
        questions_data: Questions dictionary
        base_name: Base document name
        
    Returns:
        Formatted markdown string
    """
    logging.info("Formatting questions as markdown...")
    
    md_lines = [
        f"# SPQV1: Statistically Probable Questions",
        f"## {base_name.replace('_', ' ').title()}\n",
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        f"**Total Questions**: {questions_data['selected_count']}",
    ]
    
    # Add distribution if available
    dist = questions_data.get('recommended_distribution', {})
    if dist:
        md_lines.append(
            f"**Recommended Distribution**: "
            f"{dist.get('questions_10m', 0)} × 10-mark, "
            f"{dist.get('questions_5m', 0)} × 5-mark\n"
        )
    
    md_lines.extend([
        "---\n",
        "## Table of Contents\n"
    ])
    
    # TOC
    for i, q in enumerate(questions_data['questions'], 1):
        question_id = q.get('question_id', f'Q{i:03d}').lower()
        md_lines.append(f"{i}. [{q['canonical_question']}](#{question_id}) ({q['marks']}m)")
    
    md_lines.append("\n---\n")
    
    # Questions
    for i, q in enumerate(questions_data['questions'], 1):
        question_id = q.get('question_id', f'Q{i:03d}').lower()
        
        md_lines.extend([
            f"\n## Question {i} ({q['marks']}-mark) {{#{question_id}}}\n",
            f"**Canonical**: {q['canonical_question']}\n",
            "**Alternate Phrasings**:",
        ])
        
        for alt in q.get('alternate_phrasings', []):
            md_lines.append(f"- {alt}")
        
        md_lines.extend([
            f"\n**Score**: {q.get('score_metrics', {}).get('composite_score', 0):.2f}",
            f"**Topic**: {q.get('topic_id', 'N/A')}\n"
        ])
    
    return "\n".join(md_lines)


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate SPQV1 questions from combined AUX'
    )
    
    parser.add_argument(
        '--responses-dir',
        type=str,
        required=True,
        help='Directory containing AUX JSON files'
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
        help='Base name for finding files (e.g., "document")'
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
        '--score-threshold',
        type=float,
        default=0.70,
        help='Minimum overall_score to keep topics (default: 0.70)'
    )
    
    parser.add_argument(
        '--target-count',
        type=int,
        default=15,
        help='Maximum number of topics to keep (default: 15, prevents response truncation)'
    )
    
    parser.add_argument(
        '--save-intermediate',
        action='store_true',
        help='Save intermediate combined-aux.json and questions.json files'
    )
    
    args = parser.parse_args()
    
    setup_basic_logging()
    
    try:
        # Step 4a: Combine AUX files
        combined_aux = combine_aux_files(args.responses_dir, args.base_name)
        
        if combined_aux['total_candidates'] == 0:
            logging.error("No topics found in AUX files")
            sys.exit(1)
        
        # Save intermediate if requested
        if args.save_intermediate:
            combined_path = os.path.join(args.responses_dir, f"{args.base_name}-combined-aux.json")
            save_json(combined_path, combined_aux)
            logging.info(f"Saved combined AUX: {combined_path}")
        
        # Step 4b: Filter to high-probability topics
        filtered_aux = filter_aux_topics(
            combined_aux,
            score_threshold=args.score_threshold,
            target_count=args.target_count
        )
        
        if filtered_aux['filtered_candidates'] == 0:
            logging.error("No topics passed filtering threshold")
            logging.info("Try lowering --score-threshold")
            sys.exit(1)
        
        # Step 4c: Generate questions from filtered topics
        questions_data = generate_questions_from_aux(
            filtered_aux,
            api_key=args.api_key,
            model=args.model
        )
        
        # Step 4d: Score and rank questions
        ranked_questions = score_and_rank_questions(questions_data)
        
        # Save intermediate if requested
        if args.save_intermediate:
            questions_path = os.path.join(args.responses_dir, f"{args.base_name}-questions.json")
            save_json(questions_path, ranked_questions)
            logging.info(f"Saved questions JSON: {questions_path}")
        
        # Step 4e: Format as markdown
        markdown_content = format_questions_as_markdown(ranked_questions, args.base_name)
        
        # Write output
        atomic_write_text(args.output, markdown_content)
        
        logging.info(f"SPQV1 markdown written to: {args.output}")
        logging.info(f"Total questions: {ranked_questions['selected_count']}")
        
        sys.exit(0)
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        sys.exit(1)
    except Exception as e:
        logging.error(f"Failed to generate SPQV1 questions: {e}", exc_info=True)
        sys.exit(1)


if __name__ == '__main__':
    main()
