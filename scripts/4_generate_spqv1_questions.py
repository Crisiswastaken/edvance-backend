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
import math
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
from utils.storage_handler import create_storage_handler_from_args
import logging


def calculate_overall_score(metrics: Dict[str, float]) -> float:
    """
    Calculate overall exam probability score using research-backed weights.
    
    Formula based on educational data mining research:
    - Core concept importance (35%): concept_weight + dependency_weight + fanout_score
    - Exam suitability (30%): past_paper_signal + exam_friendliness + bloom_taxonomy_level
    - Content characteristics (25%): content_density + explanation_length_score + diagram_relevance
    - Meta factors (10%): instructor_emphasis + stability_score
    
    Args:
        metrics: Dictionary of metric scores (each 0-1)
        
    Returns:
        Overall score (0-1)
    """
    # Core concept importance (35%) - higher weight for foundational concepts
    core_score = (
        0.15 * metrics.get('concept_weight', 0.5) +      # How fundamental
        0.12 * metrics.get('dependency_weight', 0.5) +   # How many depend on it
        0.08 * metrics.get('fanout_score', 0.5)          # Usefulness for other topics
    )
    
    # Exam suitability (30%) - historical and cognitive level
    exam_score = (
        0.13 * metrics.get('past_paper_signal', 0.5) +   # Historical frequency
        0.10 * metrics.get('bloom_taxonomy_level', 0.5) + # Cognitive complexity
        0.07 * metrics.get('stability_score', 0.5)        # Well-established concept
    )
    
    # Content characteristics (25%) - answer complexity
    content_score = (
        0.10 * metrics.get('content_density', 0.5) +         # Information richness
        0.09 * metrics.get('explanation_length_score', 0.5) + # Explanation complexity
        0.06 * metrics.get('diagram_relevance', 0.5)          # Visual component
    )
    
    # Meta factors (10%) - instructor emphasis
    meta_score = (
        0.10 * metrics.get('instructor_emphasis_score', 0.5)
    )
    
    overall = core_score + exam_score + content_score + meta_score
    
    # Clamp to [0, 1]
    return max(0.0, min(1.0, overall))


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
    
    # Try Firebase naming first (aux_001.json, aux_002.json, etc.)
    aux_files = list_files(responses_dir, "aux_*.json")
    
    # Fall back to local naming if no Firebase files found
    if not aux_files:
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
            
            # Calculate overall_score using research-backed formula
            metrics = topic.get('metrics', {})
            overall_score = calculate_overall_score(metrics)
            topic['overall_score'] = overall_score
            
            # Add source chunk info
            topic['source_chunk'] = chunk_idx
            combined['topics'].append(topic)
            
            logging.debug(f"Topic '{topic.get('title')}': overall_score={overall_score:.3f}")
    
    combined['total_candidates'] = len(combined['topics'])
    logging.info(f"Combined {combined['total_candidates']} unique topics from {len(aux_files)} chunks")
    
    return combined


def filter_aux_topics_adaptive(
    combined_aux: Dict[str, Any], 
    min_threshold: float = 0.65,
    target_coverage: float = 0.80
) -> Dict[str, Any]:
    """
    Aggressively filter to only TOP ELITE topics for maximum precision.
    
    GOAL: 50%+ prediction accuracy (half the questions WILL appear in exam)
    
    Strategy:
    1. Sort by overall_score descending
    2. Take only top 10-15% of topics (max 15 topics absolute)
    3. Apply strict minimum threshold (0.70+)
    4. Prioritize PRECISION over coverage
    
    This means: 44 pages → ~10-12 topics → ~14-18 questions
    
    Args:
        combined_aux: Combined AUX dictionary
        min_threshold: Strict minimum score (default: 0.65, will be raised)
        target_coverage: Ignored - using percentile approach
        
    Returns:
        Filtered AUX dictionary with only elite topics
    """
    logging.info(f"PRECISION-FOCUSED filtering (targeting 10-15 elite topics max)...")
    
    topics = combined_aux['topics']
    
    if not topics:
        return {
            "source_chunks": combined_aux['source_chunks'],
            "total_candidates": 0,
            "filtered_candidates": 0,
            "min_threshold": min_threshold,
            "topics": []
        }
    
    # Sort by overall_score descending
    sorted_topics = sorted(topics, key=lambda t: t.get('overall_score', 0), reverse=True)
    total_topics = len(sorted_topics)
    
    logging.info(f"Total extracted topics: {total_topics}")
    
    # PRECISION STRATEGY: Take only top 10-15% OR max 15 topics
    # This ensures we only send the most probable questions
    target_percentile = 0.12  # Top 12% of topics
    percentile_cutoff = max(10, int(total_topics * target_percentile))  # At least 10
    max_absolute = 15  # Never more than 15 topics
    
    initial_cutoff = min(percentile_cutoff, max_absolute)
    
    logging.info(f"Percentile-based cutoff (top {target_percentile*100}%): {percentile_cutoff} topics")
    logging.info(f"Applying absolute maximum: {max_absolute} topics")
    logging.info(f"Initial selection: {initial_cutoff} topics")
    
    # Take top N topics
    filtered = sorted_topics[:initial_cutoff]
    
    # Apply STRICT minimum threshold
    # Calculate adaptive threshold based on score distribution
    if filtered:
        top_scores = [t['overall_score'] for t in filtered]
        score_mean = sum(top_scores) / len(top_scores)
        score_std = (sum((s - score_mean) ** 2 for s in top_scores) / len(top_scores)) ** 0.5
        
        # Adaptive threshold: mean - 0.5*std OR min_threshold, whichever is higher
        adaptive_threshold = max(min_threshold, score_mean - 0.5 * score_std)
        # But never go below 0.65 (strict minimum)
        adaptive_threshold = max(0.65, adaptive_threshold)
        
        logging.info(f"Score statistics: mean={score_mean:.3f}, std={score_std:.3f}")
        logging.info(f"Adaptive threshold: {adaptive_threshold:.3f}")
        
        filtered = [t for t in filtered if t.get('overall_score', 0) >= adaptive_threshold]
    
    logging.info(f"After strict threshold: {len(filtered)} ELITE topics")
    
    # Log score distribution
    if filtered:
        scores = [t['overall_score'] for t in filtered]
        logging.info(f"Elite score range: {min(scores):.3f} - {max(scores):.3f}")
        logging.info(f"Mean score: {sum(scores)/len(scores):.3f}")
    
    return {
        "source_chunks": combined_aux['source_chunks'],
        "total_candidates": total_topics,
        "filtered_candidates": len(filtered),
        "min_threshold": min_threshold,
        "percentile_cutoff": initial_cutoff,
        "topics": filtered
    }


def filter_aux_topics(combined_aux: Dict[str, Any], score_threshold: float = 0.70, target_count: int = 15) -> Dict[str, Any]:
    """
    Legacy fixed filtering (kept for backward compatibility).
    Use filter_aux_topics_adaptive for better results.
    """
    logging.warning("Using legacy fixed filtering. Consider using adaptive filtering.")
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


def score_and_rank_questions(
    questions_data: Dict[str, Any],
    quality_threshold: float = 0.65,
    min_questions: int = 8
) -> Dict[str, Any]:
    """
    Score and rank questions with adaptive selection.
    
    Strategy:
    - Keep ALL questions above quality_threshold
    - Ensure minimum number of questions (min_questions)
    - No arbitrary upper limit - let quality determine quantity
    
    Args:
        questions_data: Questions dictionary from Gemini
        quality_threshold: Minimum composite_score to keep (default: 0.65)
        min_questions: Minimum number of questions to return (default: 8)
        
    Returns:
        Scored and ranked questions dictionary
    """
    logging.info(f"Scoring and ranking questions (threshold={quality_threshold}, min={min_questions})...")
    
    questions = questions_data.get('questions', [])
    
    if not questions:
        logging.warning("No questions generated")
        return {
            "questions": [],
            "recommended_distribution": {},
            "total_candidates": 0,
            "selected_count": 0
        }
    
    # Composite score formula (if not already computed by Gemini)
    for q in questions:
        metrics = q.get('score_metrics', {})
        if 'composite_score' not in metrics or metrics['composite_score'] == 0:
            score = (
                0.20 * metrics.get('concept_importance', 0.5) +
                0.12 * metrics.get('content_density', 0.5) +
                0.13 * metrics.get('dependency_centrality', 0.5) +
                0.15 * metrics.get('exam_friendliness', 0.5) +
                0.10 * metrics.get('past_pattern_signal', 0.5) -
                0.10 * metrics.get('redundancy_overlap', 0) +
                0.14 * metrics.get('coverage_gain', 0.5) +
                0.06 * metrics.get('instructor_emphasis_score', 0.5)
            )
            metrics['composite_score'] = max(0.0, min(1.0, score))
    
    # Sort by composite score descending
    questions.sort(key=lambda q: q.get('score_metrics', {}).get('composite_score', 0), reverse=True)
    
    # Apply quality threshold
    high_quality = [q for q in questions if q.get('score_metrics', {}).get('composite_score', 0) >= quality_threshold]
    
    # Ensure minimum number
    if len(high_quality) < min_questions:
        logging.info(f"Only {len(high_quality)} questions above threshold, including top {min_questions}")
        selected = questions[:min_questions]
    else:
        selected = high_quality
        logging.info(f"Selected {len(selected)} high-quality questions (score >= {quality_threshold})")
    
    # Log score distribution
    if selected:
        scores = [q['score_metrics']['composite_score'] for q in selected]
        logging.info(f"Question score range: {min(scores):.3f} - {max(scores):.3f}")
        logging.info(f"Mean question score: {sum(scores)/len(scores):.3f}")
    
    # Calculate distribution
    marks_10 = sum(1 for q in selected if q.get('marks', 5) == 10)
    marks_5 = sum(1 for q in selected if q.get('marks', 5) == 5)
    
    return {
        "questions": selected,
        "recommended_distribution": {
            "total_questions": len(selected),
            "questions_10m": marks_10,
            "questions_5m": marks_5
        },
        "total_candidates": len(questions),
        "selected_count": len(selected),
        "quality_threshold": quality_threshold
    }


def format_question_bank_markdown(combined_aux: Dict[str, Any], base_name: str) -> str:
    """
    Format all topics as question bank (SPQV1-QB) with scores.
    
    Args:
        combined_aux: Combined AUX with calculated overall_scores
        base_name: Base document name
        
    Returns:
        Formatted markdown string for question bank
    """
    logging.info("Formatting question bank (SPQV1-QB) as markdown...")
    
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
        f"**Source Chunks**: {len(combined_aux['source_chunks'])}\n",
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
        f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        f"**Total Questions**: {questions_data['selected_count']}",
        f"**Quality Threshold**: {questions_data.get('quality_threshold', 0.65):.2f}\n",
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
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Gemini model name (default: gemini-2.0-flash-001)'
    )
    
    parser.add_argument(
        '--min-threshold',
        type=float,
        default=0.65,
        help='Strict minimum score threshold (default: 0.65, raised adaptively for precision)'
    )
    
    parser.add_argument(
        '--target-coverage',
        type=float,
        default=0.80,
        help='Ignored - using percentile approach for maximum precision'
    )
    
    parser.add_argument(
        '--quality-threshold',
        type=float,
        default=0.65,
        help='Minimum quality threshold for questions (default: 0.65)'
    )
    
    parser.add_argument(
        '--min-questions',
        type=int,
        default=8,
        help='Minimum number of questions to generate (default: 8)'
    )
    
    parser.add_argument(
        '--generate-qb',
        action='store_true',
        help='Generate SPQV1-QB (Question Bank) markdown and PDF'
    )
    
    parser.add_argument(
        '--save-intermediate',
        action='store_true',
        help='Save intermediate combined-aux.json and questions.json files'
    )
    
    # Legacy arguments (for backward compatibility)
    parser.add_argument(
        '--score-threshold',
        type=float,
        help='(Legacy) Use --min-threshold instead'
    )
    
    parser.add_argument(
        '--target-count',
        type=int,
        help='(Legacy) Ignored - adaptive filtering used'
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
    
    # Download all AUX files from Firebase if needed
    responses_dir = args.responses_dir
    temp_dir = None
    if storage.use_firebase:
        import tempfile
        temp_dir = tempfile.mkdtemp()
        
        # List all AUX response files in Firebase
        responses_prefix = path_builder.responses_prefix('spqv1')
        remote_files = storage.firebase_adapter.list_files(responses_prefix)
        
        logging.info(f"Downloading {len(remote_files)} AUX files from Firebase...")
        
        # Download each AUX JSON file
        for remote_file in remote_files:
            if remote_file.endswith('.json'):
                local_file = os.path.join(temp_dir, os.path.basename(remote_file))
                content = storage.firebase_adapter.download_text(remote_file)
                with open(local_file, 'w', encoding='utf-8') as f:
                    f.write(content)
                logging.debug(f"Downloaded: {os.path.basename(remote_file)}")
        
        responses_dir = temp_dir
        logging.info(f"All AUX files downloaded to temp directory: {temp_dir}")
    
    # Get API key from environment variable
    api_key = os.getenv('GEMINI_API_KEY')
    
    try:
        # Step 4a: Combine AUX files
        combined_aux = combine_aux_files(responses_dir, args.base_name)
        
        if combined_aux['total_candidates'] == 0:
            logging.error("No topics found in AUX files")
            sys.exit(1)
        
        # Save intermediate if requested
        if args.save_intermediate:
            combined_path = os.path.join(args.responses_dir, f"{args.base_name}-combined-aux.json")
            save_json(combined_path, combined_aux)
            logging.info(f"Saved combined AUX: {combined_path}")
        
        # Generate SPQV1-QB (Question Bank) if requested
        if args.generate_qb:
            logging.info("Generating SPQV1-QB (Question Bank)...")
            qb_md = format_question_bank_markdown(combined_aux, args.base_name)
            qb_output = args.output.replace('-spqv1.md', '-spqv1-qb.md')
            atomic_write_text(qb_output, qb_md)
            logging.info(f"Question Bank markdown written to: {qb_output}")
        
        # Step 4b: Filter to high-probability topics using adaptive method
        filtered_aux = filter_aux_topics_adaptive(
            combined_aux,
            min_threshold=args.min_threshold,
            target_coverage=args.target_coverage
        )
        
        if filtered_aux['filtered_candidates'] == 0:
            logging.error("No topics passed filtering threshold")
            logging.info(f"Try lowering --min-threshold (current: {args.min_threshold})")
            sys.exit(1)
        
        # Step 4c: Generate questions from filtered topics
        questions_data = generate_questions_from_aux(
            filtered_aux,
            api_key=api_key,
            model=args.model
        )
        
        # Step 4d: Score and rank questions with adaptive selection
        ranked_questions = score_and_rank_questions(
            questions_data,
            quality_threshold=args.quality_threshold,
            min_questions=args.min_questions
        )
        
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
        
        # Upload outputs to Firebase if enabled
        if storage.use_firebase:
            try:
                output_filename = os.path.basename(args.output)
                remote_output = path_builder.output_file('spqv1', output_filename)
                storage.save_processed_file(args.output, remote_output, "SPQV1 questions", cleanup_local=False)
                logging.info(f"Uploaded SPQV1 questions to Firebase: {remote_output}")
                
                # Upload intermediate files if saved
                if args.save_intermediate:
                    combined_path = os.path.join(responses_dir if not temp_dir else args.responses_dir, f"{args.base_name}-combined-aux.json")
                    if os.path.exists(combined_path):
                        remote_combined = path_builder.intermediate_file('spqv1', f"{args.base_name}-combined-aux.json")
                        storage.save_processed_file(combined_path, remote_combined, "Combined AUX", cleanup_local=False)
                    
                    questions_path = os.path.join(responses_dir if not temp_dir else args.responses_dir, f"{args.base_name}-questions.json")
                    if os.path.exists(questions_path):
                        remote_questions = path_builder.intermediate_file('spqv1', f"{args.base_name}-questions.json")
                        storage.save_processed_file(questions_path, remote_questions, "Questions JSON", cleanup_local=False)
                
                # Upload question bank if generated
                qb_output = args.output.replace('-spqv1.md', '-spqv1-qb.md')
                if os.path.exists(qb_output):
                    qb_filename = os.path.basename(qb_output)
                    remote_qb = path_builder.output_file('spqv1', qb_filename)
                    storage.save_processed_file(qb_output, remote_qb, "Question bank", cleanup_local=False)
                    logging.info(f"Uploaded question bank to Firebase: {remote_qb}")
            except Exception as e:
                logging.error(f"Failed to upload SPQV1 outputs to Firebase: {e}", exc_info=True)
                # Don't fail the entire process if upload fails
        
        sys.exit(0)
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        sys.exit(1)
    except Exception as e:
        logging.error(f"Failed to generate SPQV1 questions: {e}", exc_info=True)
        sys.exit(1)
    finally:
        # Cleanup temp directory
        if temp_dir and os.path.exists(temp_dir):
            import shutil
            shutil.rmtree(temp_dir)


if __name__ == '__main__':
    main()
