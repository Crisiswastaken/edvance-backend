#!/usr/bin/env python3
"""AI Study Note Summarizer - Main Pipeline Orchestrator.

This script orchestrates the entire pipeline from DOCX/PDF input to
BNV1 (Better Notes) or QSV1 (Quick Summaries) PDF output, with intermediate
semantic chunking and Gemini API calls.

Product Line Architecture:
  Base PDF → Semantic Chunking → (BNV1 OR QSV1 OR SPQV1)
  
Supported Modes:
  - BNV1: Detailed, improved academic notes
  - QSV1: Ultra-compressed keyword summaries for exam cramming
  - SPQV1: (Coming soon) Statistically probable exam questions
"""

import sys
import os
import subprocess
import shutil
import time
import json
from pathlib import Path
from typing import Optional, Dict, Any

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_pipeline_args
from utils.logging import create_run_logger, generate_run_id
from utils.file_utils import (
    ensure_directory,
    safe_copy,
    get_base_name,
    get_extension,
    load_json,
    save_json
)


class PipelineError(Exception):
    """Custom exception for pipeline errors."""
    pass


class Pipeline:
    """Main pipeline orchestrator."""
    
    def __init__(self, args):
        """
        Initialize pipeline.
        
        Args:
            args: Parsed command-line arguments
        """
        self.args = args
        self.run_id = args.resume or generate_run_id()
        self.run_dir = os.path.join(args.output_dir, self.run_id)
        
        # Create run directory structure
        self.input_dir = os.path.join(self.run_dir, 'input')
        self.chunks_dir = os.path.join(self.run_dir, 'chunks')
        self.output_dir = os.path.join(self.run_dir, 'output')
        self.logs_dir = os.path.join(self.run_dir, 'logs')
        
        # Mode-specific response directories
        self.mode = args.mode
        self.responses_bnv1_dir = os.path.join(self.run_dir, 'responses_bnv1')
        self.responses_qsv1_dir = os.path.join(self.run_dir, 'responses_qsv1')
        self.responses_spqv1_dir = os.path.join(self.run_dir, 'responses_spqv1')
        self.responses_idv1_dir = os.path.join(self.run_dir, 'responses_idv1')
        
        # Set active responses directory based on mode
        if self.mode == 'qsv1':
            self.responses_dir = self.responses_qsv1_dir
        elif self.mode == 'spqv1':
            self.responses_dir = self.responses_spqv1_dir
        elif self.mode == 'idv1':
            self.responses_dir = self.responses_idv1_dir
        else:
            self.responses_dir = self.responses_bnv1_dir
        
        # Ensure directories exist
        for directory in [self.input_dir, self.chunks_dir, 
                         self.responses_bnv1_dir, self.responses_qsv1_dir,
                         self.responses_spqv1_dir, self.responses_idv1_dir,
                         self.output_dir, self.logs_dir]:
            ensure_directory(directory)
        
        # Initialize logger
        self.logger = create_run_logger(
            self.run_id,
            self.run_dir,
            verbose=args.verbose
        )
        
        # State tracking
        self.state_file = os.path.join(self.run_dir, 'pipeline_state.json')
        self.state = self._load_state()
        
        # Input file paths
        self.input_file = None
        self.base_name = None
        self.chunk_plan_file = None
        
    def _load_state(self) -> Dict[str, Any]:
        """Load pipeline state from file."""
        if os.path.exists(self.state_file):
            try:
                return load_json(self.state_file)
            except:
                return {}
        return {}
    
    def _save_state(self):
        """Save pipeline state to file."""
        save_json(self.state_file, self.state)
    
    def _update_state(self, step: str, status: str, **kwargs):
        """Update and save pipeline state."""
        self.state[step] = {
            'status': status,
            **kwargs
        }
        self._save_state()
    
    def _run_script(self, script_name: str, args_list: list) -> bool:
        """
        Run a pipeline script as subprocess.
        
        Args:
            script_name: Name of script to run
            args_list: List of command-line arguments
            
        Returns:
            True if successful
        """
        script_path = os.path.join(
            os.path.dirname(__file__),
            script_name
        )
        
        cmd = [sys.executable, script_path] + args_list
        
        self.logger.info(f"Running: {' '.join(cmd)}")
        
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False
            )
            
            # Log output
            if result.stdout:
                for line in result.stdout.strip().split('\n'):
                    self.logger.debug(f"  {line}")
            
            if result.returncode != 0:
                self.logger.error(f"Script failed with exit code {result.returncode}")
                if result.stderr:
                    for line in result.stderr.strip().split('\n'):
                        self.logger.error(f"  {line}")
                return False
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to run script: {e}", exc_info=True)
            return False
    
    def step_1_prepare_input(self) -> bool:
        """Step 1: Copy input file and convert if needed."""
        self.logger.log_step("Step 1: Prepare Input", "START")
        
        try:
            # Copy input file to run directory
            input_path = os.path.abspath(self.args.input)
            self.base_name = get_base_name(input_path, include_ext=False)
            extension = get_extension(input_path)
            
            # Determine target file
            if extension == '.docx':
                # Copy DOCX, will convert to PDF
                docx_path = os.path.join(self.input_dir, f"{self.base_name}.docx")
                safe_copy(input_path, docx_path)
                self.logger.info(f"Copied DOCX: {docx_path}")
                
                self.input_file = os.path.join(self.input_dir, f"{self.base_name}.pdf")
                
                # Convert DOCX to PDF
                self.logger.info("Converting DOCX to PDF...")
                
                if not self._run_script('1_convert_docx_to_pdf.py', [
                    '--input', docx_path,
                    '--output', self.input_file
                ]):
                    raise PipelineError("DOCX to PDF conversion failed")
                
                self.logger.info(f"Conversion successful: {self.input_file}")
                
            elif extension == '.pdf':
                # Copy PDF directly
                self.input_file = os.path.join(self.input_dir, f"{self.base_name}.pdf")
                safe_copy(input_path, self.input_file)
                self.logger.info(f"Copied PDF: {self.input_file}")
                
            else:
                raise PipelineError(f"Unsupported file type: {extension}")
            
            self._update_state('prepare_input', 'SUCCESS', 
                             input_file=self.input_file,
                             base_name=self.base_name)
            
            self.logger.log_step("Step 1: Prepare Input", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('prepare_input', 'FAILED', error=str(e))
            self.logger.log_step("Step 1: Prepare Input", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_1_5_plan_chunks(self) -> bool:
        """Step 1.5: Plan intelligent semantic chunk boundaries."""
        self.logger.log_step("Step 1.5: Plan Semantic Chunks", "START")
        
        try:
            # Output chunk plan file
            self.chunk_plan_file = os.path.join(
                self.chunks_dir, 
                f"{self.base_name}-chunk-plan.json"
            )
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            cmd_args = [
                '--input', self.input_file,
                '--output', self.chunk_plan_file,
                '--fallback-pages', str(self.args.chunk_pages)
            ]
            
            if api_key:
                cmd_args.extend(['--api-key', api_key])
            
            if not self._run_script('1.5_plan_chunks.py', cmd_args):
                raise PipelineError("Semantic chunk planning failed")
            
            # Load plan to get info
            chunk_plan = load_json(self.chunk_plan_file)
            num_chunks = len(chunk_plan.get('chunks', []))
            method = chunk_plan.get('method', 'unknown')
            
            self.logger.info(f"Chunk plan created: {num_chunks} chunks using {method} method")
            
            self._update_state('plan_chunks', 'SUCCESS',
                             chunk_plan=self.chunk_plan_file,
                             num_chunks=num_chunks,
                             method=method)
            
            self.logger.log_step("Step 1.5: Plan Semantic Chunks", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('plan_chunks', 'FAILED', error=str(e))
            self.logger.log_step("Step 1.5: Plan Semantic Chunks", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_2_chunk_pdf(self) -> bool:
        """Step 2: Chunk PDF into smaller files using semantic boundaries."""
        self.logger.log_step("Step 2: Chunk PDF", "START")
        
        try:
            cmd_args = [
                '--input', self.input_file,
                '--output-dir', self.chunks_dir,
                '--chunk-pages', str(self.args.chunk_pages)
            ]
            
            # Add chunk plan if available
            if self.chunk_plan_file and os.path.exists(self.chunk_plan_file):
                cmd_args.extend(['--chunk-plan', self.chunk_plan_file])
                self.logger.info("Using semantic chunk plan")
            else:
                self.logger.info("Using fixed-size chunking")
            
            if not self._run_script('2_chunk_pdf.py', cmd_args):
                raise PipelineError("PDF chunking failed")
            
            # Load manifest to get chunk info
            manifest_path = os.path.join(self.chunks_dir, f"{self.base_name}-manifest.json")
            manifest = load_json(manifest_path)
            
            num_chunks = manifest['num_chunks']
            self.logger.info(f"Created {num_chunks} chunks")
            
            self._update_state('chunk_pdf', 'SUCCESS',
                             manifest=manifest_path,
                             num_chunks=num_chunks)
            
            self.logger.log_step("Step 2: Chunk PDF", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('chunk_pdf', 'FAILED', error=str(e))
            self.logger.log_step("Step 2: Chunk PDF", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_3_generate_chunks(self) -> bool:
        """Step 3: Generate BNV1 or QSV1 for each chunk using Gemini API."""
        mode_name = "BNV1" if self.mode == 'bnv1' else "QSV1"
        self.logger.log_step(f"Step 3: Generate {mode_name} Chunks", "START")
        
        try:
            # Load manifest
            manifest_path = os.path.join(self.chunks_dir, f"{self.base_name}-manifest.json")
            manifest = load_json(manifest_path)
            
            chunks = manifest['chunks']
            total_chunks = len(chunks)
            
            self.logger.info(f"Generating {mode_name} for {total_chunks} chunks...")
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            if not api_key:
                self.logger.warning(
                    f"API key not found in environment variable: {api_key_env}"
                )
                self.logger.warning("Running in placeholder mode")
            
            # Process each chunk
            successful = 0
            failed = 0
            
            # Rate limiting delay between API requests (important for free tier)
            # Default: 2 seconds between chunks to avoid rate limits
            delay_between_chunks = getattr(self.args, 'api_delay', 2.0)
            
            for i, chunk in enumerate(chunks):
                chunk_idx = chunk['chunk_index']
                chunk_path = chunk['path']
                
                # Output response file
                response_file = os.path.join(
                    self.responses_dir,
                    f"{self.base_name}-r{chunk_idx}.md"
                )
                
                # Skip if already exists (resumable)
                if os.path.exists(response_file):
                    self.logger.info(
                        f"Chunk {chunk_idx}/{total_chunks}: "
                        f"Already generated, skipping"
                    )
                    successful += 1
                    continue
                
                self.logger.info(
                    f"Chunk {chunk_idx}/{total_chunks}: "
                    f"Generating {mode_name} for {os.path.basename(chunk_path)}..."
                )
                
                # Build command args
                cmd_args = [
                    '--input', chunk_path,
                    '--output', response_file,
                    '--model', self.args.model,
                    '--mode', self.mode
                ]
                
                if api_key:
                    cmd_args.extend(['--api-key', api_key])
                
                # Run generation
                if self._run_script('3_summarize_chunk.py', cmd_args):
                    successful += 1
                    self.logger.info(
                        f"Chunk {chunk_idx}/{total_chunks}: Success"
                    )
                    
                    # Add delay between API requests to avoid rate limits
                    # Skip delay after the last chunk
                    if i < len(chunks) - 1 and delay_between_chunks > 0:
                        self.logger.info(
                            f"Waiting {delay_between_chunks}s before next request "
                            f"(rate limit protection)..."
                        )
                        time.sleep(delay_between_chunks)
                else:
                    failed += 1
                    self.logger.error(
                        f"Chunk {chunk_idx}/{total_chunks}: Failed"
                    )
                    raise PipelineError(f"Chunk {chunk_idx} {mode_name} generation failed")
            
            self.logger.info(
                f"{mode_name} generation complete: {successful} successful, {failed} failed"
            )
            
            state_key = f'generate_{self.mode}_chunks'
            self._update_state(state_key, 'SUCCESS',
                             mode=self.mode,
                             total_chunks=total_chunks,
                             successful=successful,
                             failed=failed)
            
            self.logger.log_step(f"Step 3: Generate {mode_name} Chunks", "SUCCESS")
            return True
            
        except Exception as e:
            state_key = f'generate_{self.mode}_chunks'
            self._update_state(state_key, 'FAILED', error=str(e))
            self.logger.log_step(f"Step 3: Generate {mode_name} Chunks", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_3_generate_spqv1_chunks(self) -> bool:
        """Step 3 (SPQV1): Extract answer units (AUX) from each chunk using Gemini API."""
        self.logger.log_step("Step 3: Generate SPQV1 AUX", "START")
        
        try:
            # Load manifest
            manifest_path = os.path.join(self.chunks_dir, f"{self.base_name}-manifest.json")
            manifest = load_json(manifest_path)
            
            chunks = manifest['chunks']
            total_chunks = len(chunks)
            
            self.logger.info(f"Generating SPQV1 AUX for {total_chunks} chunks...")
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            if not api_key:
                self.logger.warning(
                    f"API key not found in environment variable: {api_key_env}"
                )
                self.logger.warning("Running in placeholder mode")
            
            # Process each chunk
            successful = 0
            failed = 0
            
            # Rate limiting delay between API requests
            delay_between_chunks = getattr(self.args, 'api_delay', 2.0)
            
            for i, chunk in enumerate(chunks):
                chunk_idx = chunk['chunk_index']
                chunk_path = chunk['path']
                
                # Output response file (JSON)
                response_file = os.path.join(
                    self.responses_dir,
                    f"{self.base_name}-r{chunk_idx}.json"
                )
                
                # Skip if already exists (resumable)
                if os.path.exists(response_file):
                    self.logger.info(
                        f"Chunk {chunk_idx}/{total_chunks}: "
                        f"Already generated, skipping"
                    )
                    successful += 1
                    continue
                
                self.logger.info(
                    f"Chunk {chunk_idx}/{total_chunks}: "
                    f"Generating SPQV1 AUX for {os.path.basename(chunk_path)}..."
                )
                
                # Prepare chunk info for the script
                chunk_info = {
                    'start_page': chunk.get('start_page', 1),
                    'end_page': chunk.get('end_page', 10),
                    'topic': chunk.get('topic', 'Unknown')
                }
                chunk_info_json = json.dumps(chunk_info)
                
                # Build command args
                cmd_args = [
                    '--input', chunk_path,
                    '--output', response_file,
                    '--chunk-index', str(chunk_idx),
                    '--chunk-info', chunk_info_json,
                    '--model', self.args.model
                ]
                
                if api_key:
                    cmd_args.extend(['--api-key', api_key])
                
                # Run generation
                if self._run_script('3_generate_spqv1_aux.py', cmd_args):
                    successful += 1
                    self.logger.info(
                        f"Chunk {chunk_idx}/{total_chunks}: Success"
                    )
                    
                    # Add delay between API requests
                    if i < len(chunks) - 1 and delay_between_chunks > 0:
                        self.logger.info(
                            f"Waiting {delay_between_chunks}s before next request "
                            f"(rate limit protection)..."
                        )
                        time.sleep(delay_between_chunks)
                else:
                    failed += 1
                    self.logger.error(
                        f"Chunk {chunk_idx}/{total_chunks}: Failed"
                    )
                    raise PipelineError(f"Chunk {chunk_idx} SPQV1 AUX generation failed")
            
            self.logger.info(
                f"SPQV1 AUX generation complete: {successful} successful, {failed} failed"
            )
            
            self._update_state('generate_spqv1_chunks', 'SUCCESS',
                             mode='spqv1',
                             total_chunks=total_chunks,
                             successful=successful,
                             failed=failed)
            
            self.logger.log_step("Step 3: Generate SPQV1 AUX", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('generate_spqv1_chunks', 'FAILED', error=str(e))
            self.logger.log_step("Step 3: Generate SPQV1 AUX", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_4_generate_spqv1_questions(self) -> bool:
        """Step 4 (SPQV1): Combine AUX, filter, generate questions, and format markdown."""
        self.logger.log_step("Step 4: Generate SPQV1 Questions", "START")
        
        try:
            output_md = os.path.join(self.output_dir, f"{self.base_name}-spqv1.md")
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            cmd_args = [
                '--responses-dir', self.responses_dir,
                '--output', output_md,
                '--base-name', self.base_name,
                '--model', self.args.model,
                '--save-intermediate'  # Save intermediate files for debugging
            ]
            
            if api_key:
                cmd_args.extend(['--api-key', api_key])
            # Add --generate-qb flag if QB generation requested
            if getattr(self.args, 'generate_qb', True):  # Default to True for SPQV1
                cmd_args.append('--generate-qb')
            
            if not self._run_script('4_generate_spqv1_questions.py', cmd_args):
                raise PipelineError("SPQV1 question generation failed")
            
            self.logger.info(f"SPQV1 questions markdown: {output_md}")
            
            # Check if QB was generated
            qb_md = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.md")
            if os.path.exists(qb_md):
                self.logger.info(f"SPQV1-QB question bank also generated: {qb_md}")
            
            self._update_state('generate_spqv1_questions', 'SUCCESS',
                             mode='spqv1',
                             output_file=output_md,
                             qb_file=qb_md if os.path.exists(qb_md) else None)
            
            self.logger.log_step("Step 4: Generate SPQV1 Questions", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('generate_spqv1_questions', 'FAILED', error=str(e))
            self.logger.log_step("Step 4: Generate SPQV1 Questions", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_4_combine_markdown(self) -> bool:
        """Step 4: Combine response markdown files."""
        mode_suffix = f"-{self.mode}" if self.mode else "-bnv1"
        self.logger.log_step("Step 4: Combine Markdown", "START")
        
        try:
            output_md = os.path.join(self.output_dir, f"{self.base_name}{mode_suffix}.md")
            
            if not self._run_script('4_combine_md.py', [
                '--input-dir', self.responses_dir,
                '--output', output_md,
                '--base-name', self.base_name
            ]):
                raise PipelineError("Markdown combination failed")
            
            self.logger.info(f"Combined markdown: {output_md}")
            
            state_key = f'combine_{self.mode}_markdown'
            self._update_state(state_key, 'SUCCESS',
                             mode=self.mode,
                             output_file=output_md)
            
            self.logger.log_step("Step 4: Combine Markdown", "SUCCESS")
            return True
            
        except Exception as e:
            state_key = f'combine_{self.mode}_markdown'
            self._update_state(state_key, 'FAILED', error=str(e))
            self.logger.log_step("Step 4: Combine Markdown", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_5_convert_to_pdf(self) -> bool:
        """Step 5: Convert combined markdown to PDF."""
        mode_suffix = f"-{self.mode}" if self.mode else "-bnv1"
        self.logger.log_step("Step 5: Convert to PDF", "START")
        
        try:
            input_md = os.path.join(self.output_dir, f"{self.base_name}{mode_suffix}.md")
            output_pdf = os.path.join(self.output_dir, f"{self.base_name}{mode_suffix}.pdf")
            
            if not self._run_script('5_md_to_pdf.py', [
                '--input', input_md,
                '--output', output_pdf
            ]):
                raise PipelineError("Markdown to PDF conversion failed")
            
            self.logger.info(f"Final PDF created: {output_pdf}")
            
            # Also convert QB markdown if it exists (SPQV1 mode)
            qb_md = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.md")
            qb_pdf = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.pdf")
            
            if self.mode == 'spqv1' and os.path.exists(qb_md):
                self.logger.info("Converting SPQV1-QB markdown to PDF...")
                if self._run_script('5_md_to_pdf.py', [
                    '--input', qb_md,
                    '--output', qb_pdf
                ]):
                    self.logger.info(f"SPQV1-QB PDF created: {qb_pdf}")
                else:
                    self.logger.warning("Failed to convert QB to PDF, but continuing")
            
            state_key = f'convert_{self.mode}_to_pdf'
            self._update_state(state_key, 'SUCCESS',
                             mode=self.mode,
                             output_file=output_pdf,
                             qb_pdf=qb_pdf if os.path.exists(qb_pdf) else None)
            
            self.logger.log_step("Step 5: Convert to PDF", "SUCCESS")
            return True
            
        except Exception as e:
            state_key = f'convert_{self.mode}_to_pdf'
            self._update_state(state_key, 'FAILED', error=str(e))
            self.logger.log_step("Step 5: Convert to PDF", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_1_5_detect_diagrams_idv1(self) -> bool:
        """Step 1.5 (IDV1): Detect diagrams using Gemini vision or manual specification."""
        self.logger.log_step("Step 1.5: Detect Diagrams (IDV1)", "START")
        
        try:
            # Output diagram manifest file
            manifest_file = os.path.join(
                self.responses_idv1_dir,
                f"{self.base_name}-diagram-manifest.json"
            )
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            cmd_args = [
                '--input', self.input_file,
                '--output', manifest_file,
                '--model', self.args.model,
                '--min-confidence', str(getattr(self.args, 'min_diagram_confidence', 0.70))
            ]
            
            if api_key:
                cmd_args.extend(['--api-key', api_key])
            
            # Add manual page specification if provided
            if hasattr(self.args, 'diagram_pages') and self.args.diagram_pages:
                cmd_args.extend(['--manual-pages', self.args.diagram_pages])
                self.logger.info(f"Using manual diagram pages: {self.args.diagram_pages}")
            
            if not self._run_script('1.5_detect_diagrams.py', cmd_args):
                raise PipelineError("Diagram detection failed")
            
            # Load manifest to get info
            manifest = load_json(manifest_file)
            num_diagrams = manifest.get('total_diagrams', 0)
            method = manifest.get('detection_method', 'unknown')
            
            self.logger.info(f"Diagram manifest created: {num_diagrams} diagrams using {method} method")
            
            if num_diagrams == 0:
                self.logger.warning("No diagrams detected! Check --min-diagram-confidence or use --diagram-pages for manual specification.")
            
            self._update_state('detect_diagrams', 'SUCCESS',
                             manifest=manifest_file,
                             num_diagrams=num_diagrams,
                             method=method)
            
            self.logger.log_step("Step 1.5: Detect Diagrams (IDV1)", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('detect_diagrams', 'FAILED', error=str(e))
            self.logger.log_step("Step 1.5: Detect Diagrams (IDV1)", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_2_extract_diagrams_idv1(self) -> bool:
        """Step 2 (IDV1): Extract diagram pages as PNG images."""
        self.logger.log_step("Step 2: Extract Diagrams (IDV1)", "START")
        
        try:
            manifest_file = os.path.join(
                self.responses_idv1_dir,
                f"{self.base_name}-diagram-manifest.json"
            )
            
            cmd_args = [
                '--input', self.input_file,
                '--manifest', manifest_file,
                '--output-dir', self.responses_idv1_dir,
                '--dpi', str(getattr(self.args, 'image_dpi', 300))
            ]
            
            if not self._run_script('2_extract_diagrams.py', cmd_args):
                raise PipelineError("Diagram extraction failed")
            
            # Count extracted images
            import glob
            image_files = glob.glob(os.path.join(self.responses_idv1_dir, f"{self.base_name}-d*.png"))
            num_extracted = len(image_files)
            
            self.logger.info(f"Extracted {num_extracted} diagram images")
            
            self._update_state('extract_diagrams', 'SUCCESS',
                             total_extracted=num_extracted,
                             output_dir=self.responses_idv1_dir)
            
            self.logger.log_step("Step 2: Extract Diagrams (IDV1)", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('extract_diagrams', 'FAILED', error=str(e))
            self.logger.log_step("Step 2: Extract Diagrams (IDV1)", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_3_explain_diagrams_idv1(self) -> bool:
        """Step 3 (IDV1): Generate explanations for each diagram."""
        self.logger.log_step("Step 3: Explain Diagrams (IDV1)", "START")
        
        try:
            # Load manifest
            manifest_file = os.path.join(
                self.responses_idv1_dir,
                f"{self.base_name}-diagram-manifest.json"
            )
            manifest = load_json(manifest_file)
            
            diagrams = manifest.get('diagrams', [])
            total_diagrams = len(diagrams)
            
            self.logger.info(f"Generating explanations for {total_diagrams} diagrams...")
            
            # Get API key from environment variable
            api_key_env = self.args.api_key_env
            api_key = os.getenv(api_key_env)
            
            if not api_key:
                self.logger.warning(
                    f"API key not found in environment variable: {api_key_env}"
                )
                self.logger.warning("Running in placeholder mode")
            
            # Process each diagram
            successful = 0
            failed = 0
            
            # Rate limiting delay between API requests
            delay_between_diagrams = getattr(self.args, 'api_delay', 2.0)
            
            for i, diagram in enumerate(diagrams):
                diagram_id = diagram['diagram_id']
                diagram_id_lower = diagram_id.lower()
                
                # Image path
                image_file = os.path.join(
                    self.responses_idv1_dir,
                    f"{self.base_name}-{diagram_id_lower}.png"
                )
                
                # Output explanation file
                explanation_file = os.path.join(
                    self.responses_idv1_dir,
                    f"{self.base_name}-{diagram_id_lower}.md"
                )
                
                # Skip if already exists (resumable)
                if os.path.exists(explanation_file):
                    self.logger.info(
                        f"Diagram {diagram_id} ({i+1}/{total_diagrams}): "
                        f"Already explained, skipping"
                    )
                    successful += 1
                    continue
                
                # Check if image exists
                if not os.path.exists(image_file):
                    self.logger.error(
                        f"Diagram {diagram_id}: Image not found: {image_file}"
                    )
                    failed += 1
                    continue
                
                self.logger.info(
                    f"Diagram {diagram_id} ({i+1}/{total_diagrams}): "
                    f"Generating explanation..."
                )
                
                # Build command args (ensure all values are strings)
                context = diagram.get('context', {})
                preceding_heading = context.get('preceding_heading') or 'N/A'
                surrounding_text = context.get('surrounding_text') or 'N/A'
                
                cmd_args = [
                    '--image', image_file,
                    '--output', explanation_file,
                    '--diagram-id', str(diagram_id),
                    '--page-number', str(diagram.get('page_number', 0)),
                    '--title', str(diagram.get('title', 'Diagram')),
                    '--diagram-type', str(diagram.get('diagram_type', 'unknown')),
                    '--preceding-heading', str(preceding_heading),
                    '--surrounding-text', str(surrounding_text),
                    '--model', str(self.args.model)
                ]
                
                if api_key:
                    cmd_args.extend(['--api-key', api_key])
                
                # Run explanation generation
                if self._run_script('3_explain_diagram.py', cmd_args):
                    successful += 1
                    self.logger.info(
                        f"Diagram {diagram_id} ({i+1}/{total_diagrams}): Success"
                    )
                    
                    # Add delay between API requests
                    if i < len(diagrams) - 1 and delay_between_diagrams > 0:
                        self.logger.info(
                            f"Waiting {delay_between_diagrams}s before next request "
                            f"(rate limit protection)..."
                        )
                        time.sleep(delay_between_diagrams)
                else:
                    failed += 1
                    self.logger.error(
                        f"Diagram {diagram_id} ({i+1}/{total_diagrams}): Failed"
                    )
                    raise PipelineError(f"Diagram {diagram_id} explanation generation failed")
            
            self.logger.info(
                f"Explanation generation complete: {successful} successful, {failed} failed"
            )
            
            self._update_state('explain_diagrams', 'SUCCESS',
                             mode='idv1',
                             total_diagrams=total_diagrams,
                             successful=successful,
                             failed=failed)
            
            self.logger.log_step("Step 3: Explain Diagrams (IDV1)", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('explain_diagrams', 'FAILED', error=str(e))
            self.logger.log_step("Step 3: Explain Diagrams (IDV1)", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_4_combine_idv1(self) -> bool:
        """Step 4 (IDV1): Combine diagrams with explanations into structured markdown."""
        self.logger.log_step("Step 4: Combine IDV1 Markdown", "START")
        
        try:
            manifest_file = os.path.join(
                self.responses_idv1_dir,
                f"{self.base_name}-diagram-manifest.json"
            )
            
            output_md = os.path.join(self.output_dir, f"{self.base_name}-idv1.md")
            
            if not self._run_script('4_combine_idv1.py', [
                '--manifest', manifest_file,
                '--responses-dir', self.responses_idv1_dir,
                '--output', output_md,
                '--base-name', self.base_name
            ]):
                raise PipelineError("IDV1 markdown combination failed")
            
            self.logger.info(f"Combined IDV1 markdown: {output_md}")
            
            self._update_state('combine_idv1', 'SUCCESS',
                             mode='idv1',
                             output_file=output_md)
            
            self.logger.log_step("Step 4: Combine IDV1 Markdown", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('combine_idv1', 'FAILED', error=str(e))
            self.logger.log_step("Step 4: Combine IDV1 Markdown", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_6_cleanup(self, success: bool) -> bool:
        """Step 6: Clean up intermediate files."""
        self.logger.log_step("Step 6: Cleanup", "START")
        
        try:
            cmd_args = [
                '--run-dir', self.run_dir
            ]
            
            if success:
                cmd_args.append('--success')
            
            if self.args.keep_intermediate:
                cmd_args.append('--keep-intermediate')
            
            if not self._run_script('6_cleanup.py', cmd_args):
                # Cleanup failure is not critical
                self.logger.warning("Cleanup had issues, but continuing")
            
            self._update_state('cleanup', 'SUCCESS')
            
            self.logger.log_step("Step 6: Cleanup", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('cleanup', 'FAILED', error=str(e))
            self.logger.log_step("Step 6: Cleanup", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def run(self) -> bool:
        """
        Run the complete pipeline.
        
        Returns:
            True if pipeline completed successfully
        """
        self.logger.info("=" * 80)
        self.logger.info("AI STUDY NOTE SUMMARIZER - PIPELINE START")
        self.logger.info("=" * 80)
        self.logger.info(f"Run ID: {self.run_id}")
        self.logger.info(f"Run Directory: {self.run_dir}")
        
        # Display mode name
        mode_names = {
            'bnv1': 'BNV1 (Better Notes)',
            'qsv1': 'QSV1 (Quick Summaries)',
            'spqv1': 'SPQV1 (Statistically Probable Questions)',
            'idv1': 'IDV1 (Illustration Delineation)'
        }
        mode_name = mode_names.get(self.mode, self.mode.upper())
        self.logger.info(f"Mode: {mode_name}")
        
        if self.args.resume:
            self.logger.info(f"Resuming previous run: {self.run_id}")
        
        if self.args.dry_run:
            self.logger.info("DRY RUN MODE - No actions will be taken")
            return True
        
        # Track overall success
        pipeline_success = False
        
        try:
            # Step 1: Prepare input
            if self.args.resume and self.state.get('prepare_input', {}).get('status') == 'SUCCESS':
                self.logger.info("Step 1: Already completed, skipping")
                self.input_file = self.state['prepare_input']['input_file']
                self.base_name = self.state['prepare_input']['base_name']
            else:
                if not self.step_1_prepare_input():
                    return False
            
            # Step 1.5 & 2 & 3 & 4: Mode-specific processing
            if self.mode == 'idv1':
                # IDV1 mode: Detect diagrams, extract images, explain, and combine
                # No chunking needed for IDV1
                
                # Step 1.5 (IDV1): Detect diagrams
                if self.args.resume and self.state.get('detect_diagrams', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 1.5 (IDV1): Already completed, skipping")
                else:
                    if not self.step_1_5_detect_diagrams_idv1():
                        return False
                
                # Step 2 (IDV1): Extract diagram images
                if self.args.resume and self.state.get('extract_diagrams', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 2 (IDV1): Already completed, skipping")
                else:
                    if not self.step_2_extract_diagrams_idv1():
                        return False
                
                # Step 3 (IDV1): Explain diagrams
                if self.args.resume and self.state.get('explain_diagrams', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 3 (IDV1): Already completed, skipping")
                else:
                    if not self.step_3_explain_diagrams_idv1():
                        return False
                
                # Step 4 (IDV1): Combine diagrams with explanations
                if self.args.resume and self.state.get('combine_idv1', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 4 (IDV1): Already completed, skipping")
                else:
                    if not self.step_4_combine_idv1():
                        return False
            else:
                # BNV1/QSV1/SPQV1 modes: Use chunking
                
                # Step 1.5: Plan semantic chunks
                if self.args.resume and self.state.get('plan_chunks', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 1.5: Already completed, skipping")
                    self.chunk_plan_file = self.state['plan_chunks'].get('chunk_plan')
                else:
                    if not self.step_1_5_plan_chunks():
                        return False
                
                # Step 2: Chunk PDF using semantic boundaries
                if self.args.resume and self.state.get('chunk_pdf', {}).get('status') == 'SUCCESS':
                    self.logger.info("Step 2: Already completed, skipping")
                else:
                    if not self.step_2_chunk_pdf():
                        return False
                
                # Step 3 & 4: Mode-specific processing
                if self.mode == 'spqv1':
                    # SPQV1 mode: Extract AUX then generate questions
                    if not self.step_3_generate_spqv1_chunks():
                        return False
                    
                    if not self.step_4_generate_spqv1_questions():
                        return False
                else:
                    # BNV1/QSV1 mode: Generate notes then combine
                    if not self.step_3_generate_chunks():
                        return False
                    
                    if not self.step_4_combine_markdown():
                        return False
            
            # Step 5: Convert to PDF
            if not self.step_5_convert_to_pdf():
                return False
            
            # Mark pipeline as successful
            pipeline_success = True
            
            # Step 6: Cleanup
            self.step_6_cleanup(success=True)
            
            return True
            
        except Exception as e:
            self.logger.error(f"Pipeline failed with exception: {e}", exc_info=True)
            return False
            
        finally:
            # Always attempt cleanup (will keep files if failed)
            if not pipeline_success:
                self.step_6_cleanup(success=False)
            
            # Print summary
            mode_suffix = f"-{self.mode}" if self.mode else "-bnv1"
            self.logger.info("=" * 80)
            if pipeline_success:
                self.logger.info("PIPELINE COMPLETED SUCCESSFULLY")
                self.logger.info(f"Output files in: {self.output_dir}")
                self.logger.info(f"  - {self.base_name}{mode_suffix}.md")
                self.logger.info(f"  - {self.base_name}{mode_suffix}.pdf")
                
                # Show QB files if SPQV1 mode
                if self.mode == 'spqv1':
                    qb_md = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.md")
                    qb_pdf = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.pdf")
                    if os.path.exists(qb_md):
                        self.logger.info(f"  - {self.base_name}-spqv1-qb.md (Question Bank)")
                    if os.path.exists(qb_pdf):
                        self.logger.info(f"  - {self.base_name}-spqv1-qb.pdf (Question Bank)")
                
                # Show diagram info if IDV1 mode
                if self.mode == 'idv1':
                    manifest_file = os.path.join(self.responses_idv1_dir, f"{self.base_name}-diagram-manifest.json")
                    if os.path.exists(manifest_file):
                        manifest = load_json(manifest_file)
                        num_diagrams = manifest.get('total_diagrams', 0)
                        self.logger.info(f"  Total diagrams processed: {num_diagrams}")
            else:
                self.logger.error("PIPELINE FAILED")
                self.logger.error(f"Check logs in: {self.logs_dir}")
                self.logger.error("Intermediate files preserved for debugging")
            self.logger.info("=" * 80)


def main():
    """Main entry point."""
    args = parse_pipeline_args()
    
    # Create and run pipeline
    pipeline = Pipeline(args)
    success = pipeline.run()
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
