#!/usr/bin/env python3
"""Generate SPQV1 AUX (Answer Units) from a PDF chunk using Gemini API.

This script processes a single PDF chunk and extracts exam-answerable answer units
(AUX) with probability metrics for SPQV1 question generation.
"""

import sys
import os
import json
import re

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.logging import setup_basic_logging
from utils.gemini_client import create_gemini_client, GeminiClientError
from utils.file_utils import save_json, load_json
from utils.storage_handler import create_storage_handler_from_args
import logging


def extract_json_from_text(text: str) -> dict:
    """
    Extract JSON from text that may contain markdown code fences or extra content.
    
    Args:
        text: Text that should contain JSON
        
    Returns:
        Parsed JSON dictionary
        
    Raises:
        ValueError: If JSON cannot be extracted or parsed
    """
    # Try direct parsing first
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    
    # Try to extract JSON from markdown code fence
    json_match = re.search(r'```(?:json)?\s*\n(.*?)\n```', text, re.DOTALL)
    if json_match:
        try:
            return json.loads(json_match.group(1))
        except json.JSONDecodeError:
            pass
    
    # Try to find JSON object/array boundaries
    # Find first { or [ and last matching } or ]
    start_brace = text.find('{')
    start_bracket = text.find('[')
    
    start = -1
    if start_brace != -1 and (start_bracket == -1 or start_brace < start_bracket):
        start = start_brace
        end_char = '}'
    elif start_bracket != -1:
        start = start_bracket
        end_char = ']'
    
    if start != -1:
        end = text.rfind(end_char)
        if end != -1:
            try:
                return json.loads(text[start:end+1])
            except json.JSONDecodeError:
                pass
    
    raise ValueError("Could not extract valid JSON from response")


def generate_spqv1_aux(
    input_path: str,
    output_path: str,
    chunk_index: int,
    chunk_info: dict,
    api_key: str = None,
    model: str = 'gemini-2.0-flash-001'
) -> bool:
    """
    Generate SPQV1 AUX from a PDF chunk using Gemini API.
    
    Args:
        input_path: Input PDF chunk path
        output_path: Output JSON file path
        chunk_index: Chunk index (1-based)
        chunk_info: Dictionary with chunk metadata (start_page, end_page, topic)
        api_key: Gemini API key
        model: Model name to use
        
    Returns:
        True if successful
    """
    logging.info(f"Generating SPQV1 AUX for chunk {chunk_index}: {input_path}")
    logging.info(f"Output: {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    try:
        # Create Gemini client
        client = create_gemini_client(api_key=api_key)
        
        # Generate AUX
        aux_content = client.generate_spqv1_aux(
            input_path,
            chunk_index,
            chunk_info
        )
        
        # Parse JSON from response
        try:
            aux_data = extract_json_from_text(aux_content)
        except ValueError as e:
            logging.error(f"Failed to parse JSON from Gemini response: {e}")
            logging.debug(f"Response content: {aux_content[:500]}...")
            return False
        
        # Validate JSON structure
        if 'chunk_index' not in aux_data:
            logging.error("Invalid AUX JSON: missing 'chunk_index' field")
            return False
        
        if 'topics' not in aux_data:
            logging.error("Invalid AUX JSON: missing 'topics' field")
            return False
        
        # Validate metrics in topics (overall_score is calculated later, not by Gemini)
        for topic in aux_data.get('topics', []):
            if 'metrics' not in topic:
                logging.warning(f"Topic '{topic.get('title', 'Unknown')}' missing metrics field")
                topic['metrics'] = {}
        
        # Save JSON atomically
        save_json(output_path, aux_data)
        
        num_topics = len(aux_data.get('topics', []))
        logging.info(f"SPQV1 AUX written to: {output_path}")
        logging.info(f"Extracted {num_topics} answer unit candidates")
        
        return True
        
    except GeminiClientError as e:
        logging.error(f"Gemini API error: {e}", exc_info=True)
        return False
    except Exception as e:
        logging.error(f"Failed to generate SPQV1 AUX: {e}", exc_info=True)
        return False


def main():
    """Main entry point."""
    import argparse
    
    parser = argparse.ArgumentParser(
        description='Generate SPQV1 AUX from PDF chunk'
    )
    
    parser.add_argument(
        '--input',
        type=str,
        required=True,
        help='Input PDF chunk file path'
    )
    
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Output JSON file path'
    )
    
    parser.add_argument(
        '--chunk-index',
        type=int,
        required=True,
        help='Chunk index (1-based)'
    )
    
    parser.add_argument(
        '--chunk-info',
        type=str,
        required=True,
        help='Chunk metadata JSON string or file path'
    )
    
    parser.add_argument(
        '--model',
        type=str,
        default='gemini-2.0-flash-001',
        help='Gemini model name (default: gemini-2.0-flash-001)'
    )
    
    # Firebase flags
    parser.add_argument('--use-firebase', action='store_true')
    parser.add_argument('--firebase-course-id', type=str)
    parser.add_argument('--firebase-exam-id', type=str)
    parser.add_argument('--firebase-document-id', type=str)
    
    args = parser.parse_args()
    
    setup_basic_logging()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input chunk (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    if storage.use_firebase:
        remote_chunk = path_builder.chunk_file(args.chunk_index)
        temp_input = storage.get_file_for_processing(remote_chunk, args.input, f"Chunk {args.chunk_index}")
        input_path = temp_input
        logging.info(f"Downloaded chunk from Firebase: {remote_chunk}")
    
    try:
        # Get API key from environment variable
        api_key = os.getenv('GEMINI_API_KEY')
        
        # Parse chunk info (can be JSON string or file path)
        if os.path.exists(args.chunk_info):
            chunk_info = load_json(args.chunk_info)
        else:
            try:
                chunk_info = json.loads(args.chunk_info)
            except json.JSONDecodeError:
                logging.error(f"Invalid chunk info JSON: {args.chunk_info}")
                sys.exit(1)
        
        # Generate AUX (local processing with Gemini API)
        success = generate_spqv1_aux(
            input_path,
            args.output,
            args.chunk_index,
            chunk_info,
            api_key=api_key,
            model=args.model
        )
        
        # Upload AUX to Firebase if enabled
        if success and storage.use_firebase:
            try:
                remote_aux = path_builder.aux_response_file(args.chunk_index)
                storage.save_processed_file(args.output, remote_aux, f"SPQV1 AUX {args.chunk_index}", cleanup_local=False)
                logging.info(f"Uploaded AUX to Firebase: {remote_aux}")
            except Exception as e:
                logging.error(f"Failed to upload AUX to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0 if success else 1)
    finally:
        # Cleanup temp input file
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)


if __name__ == '__main__':
    main()
