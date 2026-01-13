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
from datetime import datetime
from typing import Optional, Dict, Any, List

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
        
        # Multi-mode support
        self.modes = getattr(args, 'modes', [args.mode]) if hasattr(args, 'mode') else ['bnv1']
        self.mode = args.mode  # Keep for backward compatibility
        
        # Create NEW multi-mode directory structure
        self.input_dir = os.path.join(self.run_dir, 'input')
        self.preprocessing_dir = os.path.join(self.run_dir, 'preprocessing')
        self.chunks_dir = os.path.join(self.preprocessing_dir, 'chunks')
        self.logs_dir = os.path.join(self.run_dir, 'logs')
        
        # Mode-specific directories
        self.mode_dirs = {}
        self.responses_dirs = {}
        self.output_dirs = {}
        
        for mode in self.modes:
            mode_dir = os.path.join(self.run_dir, mode)
            self.mode_dirs[mode] = mode_dir
            self.responses_dirs[mode] = os.path.join(mode_dir, 'responses')
            self.output_dirs[mode] = os.path.join(mode_dir, 'output')
        
        # Backward compatibility: set old directory names to first mode
        if self.modes:
            first_mode = self.modes[0]
            self.responses_dir = self.responses_dirs[first_mode]
            self.output_dir = self.output_dirs[first_mode]
        
        # Ensure all directories exist
        ensure_directory(self.input_dir)
        ensure_directory(self.preprocessing_dir)
        ensure_directory(self.chunks_dir)
        ensure_directory(self.logs_dir)
        
        for mode in self.modes:
            ensure_directory(self.mode_dirs[mode])
            ensure_directory(self.responses_dirs[mode])
            ensure_directory(self.output_dirs[mode])
        
        # Initialize logger
        self.logger = create_run_logger(
            self.run_id,
            self.run_dir,
            verbose=args.verbose,
            quiet=getattr(args, 'quiet', False)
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
    
    def _sanitize_command_for_logging(self, cmd: list) -> str:
        """
        Sanitize command for logging by masking sensitive information.
        
        Args:
            cmd: Command list to sanitize
            
        Returns:
            Sanitized command string safe for logging
        """
        sanitized = []
        mask_next = False
        
        for arg in cmd:
            if mask_next:
                # Mask the value after sensitive flags
                sanitized.append('***REDACTED***')
                mask_next = False
            elif arg in ['--api-key', '--password', '--secret', '--token']:
                # Flag that indicates next argument should be masked
                sanitized.append(arg)
                mask_next = True
            elif any(arg.startswith(f'{flag}=') for flag in ['--api-key', '--password', '--secret', '--token']):
                # Handle --flag=value format
                flag_name = arg.split('=')[0]
                sanitized.append(f'{flag_name}=***REDACTED***')
            else:
                sanitized.append(arg)
        
        return ' '.join(sanitized)
    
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
        
        # Log sanitized command (with sensitive data masked)
        sanitized_cmd = self._sanitize_command_for_logging(cmd)
        self.logger.info(f"Running: {sanitized_cmd}")
        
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
            if extension in ['.docx', '.ppt', '.pptx']:
                # Copy document, will convert to PDF
                doc_path = os.path.join(self.input_dir, f"{self.base_name}{extension}")
                safe_copy(input_path, doc_path)
                self.logger.info(f"Copied {extension.upper()}: {doc_path}")
                
                self.input_file = os.path.join(self.input_dir, f"{self.base_name}.pdf")
                
                # Convert to PDF
                file_type = 'DOCX' if extension == '.docx' else 'PowerPoint'
                self.logger.info(f"Converting {file_type} to PDF...")
                
                if not self._run_script('1_convert_to_pdf.py', [
                    '--input', doc_path,
                    '--output', self.input_file
                ]):
                    raise PipelineError(f"{file_type} to PDF conversion failed")
                
                self.logger.info(f"Conversion successful: {self.input_file}")
                
            elif extension == '.pdf':
                # Copy PDF directly
                self.input_file = os.path.join(self.input_dir, f"{self.base_name}.pdf")
                safe_copy(input_path, self.input_file)
                self.logger.info(f"Copied PDF: {self.input_file}")
                
            else:
                raise PipelineError(f"Unsupported file type: {extension} (expected .pdf, .docx, .ppt, or .pptx)")
            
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
            
            cmd_args = [
                '--input', self.input_file,
                '--output', self.chunk_plan_file,
                '--fallback-pages', str(self.args.chunk_pages)
            ]
            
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
            
            cmd_args = [
                '--responses-dir', self.responses_dir,
                '--output', output_md,
                '--base-name', self.base_name,
                '--model', self.args.model,
                '--save-intermediate'  # Save intermediate files for debugging
            ]
            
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
    
    def step_4_5_export_json(self) -> bool:
        """Step 4.5: Export combined markdown to JSON."""
        mode_suffix = f"-{self.mode}" if self.mode else "-bnv1"
        self.logger.log_step("Step 4.5: Export JSON", "START")
        
        try:
            input_md = os.path.join(self.output_dir, f"{self.base_name}{mode_suffix}.md")
            output_json = os.path.join(self.output_dir, f"{self.base_name}{mode_suffix}.json")
            
            # Get manifest path
            manifest_path = os.path.join(self.chunks_dir, f"{self.base_name}-manifest.json")
            
            cmd_args = [
                '--input', input_md,
                '--output', output_json,
                '--mode', self.mode,
                '--base-name', self.base_name,
                '--model', self.args.model
            ]
            
            if os.path.exists(manifest_path):
                cmd_args.extend(['--manifest', manifest_path])
            
            if not self._run_script('5.5_export_json.py', cmd_args):
                raise PipelineError("JSON export failed")
            
            self.logger.info(f"JSON exported: {output_json}")
            
            # Also export QB JSON if it exists (SPQV1 mode)
            qb_md = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.md")
            qb_json = os.path.join(self.output_dir, f"{self.base_name}-spqv1-qb.json")
            
            if self.mode == 'spqv1' and os.path.exists(qb_md):
                self.logger.info("Exporting SPQV1-QB JSON...")
                cmd_args_qb = [
                    '--input', qb_md,
                    '--output', qb_json,
                    '--mode', 'spqv1',
                    '--base-name', f"{self.base_name}-qb",
                    '--model', self.args.model
                ]
                
                if os.path.exists(manifest_path):
                    cmd_args_qb.extend(['--manifest', manifest_path])
                
                if self._run_script('5.5_export_json.py', cmd_args_qb):
                    self.logger.info(f"SPQV1-QB JSON exported: {qb_json}")
                else:
                    self.logger.warning("Failed to export QB JSON, but continuing")
            
            state_key = f'export_{self.mode}_json'
            self._update_state(state_key, 'SUCCESS',
                             mode=self.mode,
                             output_file=output_json,
                             qb_json=qb_json if os.path.exists(qb_json) else None)
            
            self.logger.log_step("Step 4.5: Export JSON", "SUCCESS")
            return True
            
        except Exception as e:
            state_key = f'export_{self.mode}_json'
            self._update_state(state_key, 'FAILED', error=str(e))
            self.logger.log_step("Step 4.5: Export JSON", "FAILED")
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
    
    def run_mode_pipeline(self, mode: str) -> Dict[str, Any]:
        """
        Run pipeline for a specific mode.
        
        Args:
            mode: Mode to run ('bnv1', 'qsv1', or 'spqv1')
            
        Returns:
            Dictionary with mode result status
        """
        mode_result = {
            'mode': mode,
            'status': 'PENDING',
            'started_at': None,
            'completed_at': None,
            'error': None
        }
        
        try:
            mode_result['started_at'] = datetime.now().isoformat()
            mode_name = mode.upper()
            self.logger.info(f"\n{'=' * 60}")
            self.logger.info(f"STARTING {mode_name} PIPELINE")
            self.logger.info(f"{'=' * 60}\n")
            
            # Set active directories for this mode
            self.mode = mode
            self.responses_dir = self.responses_dirs[mode]
            self.output_dir = self.output_dirs[mode]
            
            # Run mode-specific steps
            if mode == 'spqv1':
                # SPQV1: Extract AUX then generate questions
                if not self.step_3_generate_spqv1_chunks():
                    raise PipelineError(f"{mode_name} AUX generation failed")
                
                if not self.step_4_generate_spqv1_questions():
                    raise PipelineError(f"{mode_name} question generation failed")
            else:
                # BNV1/QSV1: Generate notes then combine
                if not self.step_3_generate_chunks():
                    raise PipelineError(f"{mode_name} chunk generation failed")
                
                if not self.step_4_combine_markdown():
                    raise PipelineError(f"{mode_name} markdown combination failed")
            
            # Common steps for all modes
            if not self.step_4_5_export_json():
                raise PipelineError(f"{mode_name} JSON export failed")
            
            if not self.step_5_convert_to_pdf():
                raise PipelineError(f"{mode_name} PDF conversion failed")
            
            mode_result['status'] = 'SUCCESS'
            mode_result['completed_at'] = datetime.now().isoformat()
            self.logger.info(f"\n{mode_name} pipeline completed successfully")
            
        except Exception as e:
            mode_result['status'] = 'FAILED'
            mode_result['error'] = {
                'message': str(e),
                'type': type(e).__name__
            }
            self.logger.error(f"{mode.upper()} pipeline failed: {e}", exc_info=True)
        
        return mode_result
    
    def step_6_firebase_upload(self, succeeded_modes: List[str]) -> bool:
        """Step 6: Upload outputs to Firebase Cloud Storage."""
        self.logger.log_step("Step 6: Firebase Upload", "START")
        
        try:
            # Import Firebase storage client
            sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'firebase-storage-trial'))
            from firebase.storage_client import FirebaseStorageClient
            
            # Get Firebase configuration
            credentials_path = os.getenv('FIREBASE_CREDENTIALS_PATH')
            bucket_name = os.getenv('FIREBASE_STORAGE_BUCKET')
            
            if not credentials_path or not bucket_name:
                raise PipelineError("Firebase credentials not configured in environment")
            
            # Initialize Firebase client
            client = FirebaseStorageClient(credentials_path, bucket_name)
            
            # Get document_id (use provided or fallback to base_name)
            document_id = getattr(self.args, 'document_id', None) or self.base_name
            course_id = self.args.course_id
            exam_id = self.args.exam_id
            
            # Base path for all uploads
            base_path = f"courses/{course_id}/{exam_id}/{document_id}"
            
            self.logger.info(f"Uploading to Firebase Storage:")
            self.logger.info(f"  Course: {course_id}")
            self.logger.info(f"  Exam: {exam_id}")
            self.logger.info(f"  Document: {document_id}")
            
            # Upload each successful mode
            for mode in succeeded_modes:
                self.logger.info(f"\nUploading {mode.upper()} outputs...")
                output_dir = self.output_dirs[mode]
                
                # Define files to upload
                mode_suffix = f"-{mode}"
                files_to_upload = {
                    'markdown': (f"{self.base_name}{mode_suffix}.md", 'text/markdown'),
                    'pdf': (f"{self.base_name}{mode_suffix}.pdf", 'application/pdf'),
                    'json': (f"{self.base_name}{mode_suffix}.json", 'application/json')
                }
                
                # Add SPQV1 question bank files
                if mode == 'spqv1':
                    files_to_upload.update({
                        'qb_markdown': (f"{self.base_name}-spqv1-qb.md", 'text/markdown'),
                        'qb_pdf': (f"{self.base_name}-spqv1-qb.pdf", 'application/pdf'),
                        'qb_json': (f"{self.base_name}-spqv1-qb.json", 'application/json')
                    })
                
                # Upload each file
                for file_type, (filename, content_type) in files_to_upload.items():
                    local_path = os.path.join(output_dir, filename)
                    
                    if os.path.exists(local_path):
                        # Build remote path
                        remote_path = f"{base_path}/{mode}/{filename}"
                        
                        # Read and upload file
                        with open(local_path, 'rb') as f:
                            data = f.read()
                        
                        client.upload_from_bytes(remote_path, data)
                        self.logger.info(f"  ✓ {filename} ({len(data)} bytes)")
                    else:
                        self.logger.warning(f"  ✗ {filename} not found at {local_path}")
            
            # Upload original input file
            self.logger.info(f"\nUploading original files...")
            input_files_dir = self.input_dir
            if os.path.exists(input_files_dir):
                for filename in os.listdir(input_files_dir):
                    file_path = os.path.join(input_files_dir, filename)
                    if os.path.isfile(file_path):
                        remote_path = f"{base_path}/original/{filename}"
                        with open(file_path, 'rb') as f:
                            data = f.read()
                        client.upload_from_bytes(remote_path, data)
                        self.logger.info(f"  ✓ {filename}")
            
            # Upload preprocessing artifacts (chunk plan, manifest)
            self.logger.info(f"\nUploading preprocessing artifacts...")
            preprocessing_files = [
                (self.chunk_plan_file, 'chunk-plan.json'),
                (os.path.join(self.chunks_dir, f"{self.base_name}-manifest.json"), 'chunk-manifest.json')
            ]
            
            for local_file, remote_name in preprocessing_files:
                if local_file and os.path.exists(local_file):
                    remote_path = f"{base_path}/preprocessing/{remote_name}"
                    with open(local_file, 'rb') as f:
                        data = f.read()
                    client.upload_from_bytes(remote_path, data)
                    self.logger.info(f"  ✓ {remote_name}")
            
            # Upload pipeline state
            self.logger.info(f"\nUploading pipeline state...")
            if os.path.exists(self.state_file):
                remote_path = f"{base_path}/pipeline_state.json"
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    state_content = f.read()
                client.upload_from_string(remote_path, state_content)
                self.logger.info(f"  ✓ pipeline_state.json")
            
            # Upload metadata
            metadata = {
                'document_id': document_id,
                'course_id': course_id,
                'exam_id': exam_id,
                'modes': succeeded_modes,
                'generated_at': datetime.now().isoformat(),
                'base_name': self.base_name,
                'run_id': self.run_id
            }
            
            metadata_path = f"{base_path}/metadata.json"
            client.upload_json(metadata_path, metadata)
            self.logger.info(f"\n  ✓ Metadata uploaded")
            
            # Upload logs
            log_file = os.path.join(self.logs_dir, 'pipeline.log')
            if os.path.exists(log_file):
                with open(log_file, 'r', encoding='utf-8') as f:
                    log_content = f.read()
                
                log_path = f"{base_path}/logs/pipeline-{self.run_id}.log"
                client.upload_from_string(log_path, log_content)
                self.logger.info(f"  ✓ Pipeline log uploaded")
            
            self._update_state('firebase_upload', 'SUCCESS')
            self.logger.log_step("Step 6: Firebase Upload", "SUCCESS")
            return True
            
        except Exception as e:
            self._update_state('firebase_upload', 'FAILED', error=str(e))
            self.logger.log_step("Step 6: Firebase Upload", "FAILED")
            self.logger.error(f"Failed: {e}", exc_info=True)
            return False
    
    def step_6_cleanup(self, success: bool) -> bool:
        """Step 7: Clean up intermediate files."""
        self.logger.log_step("Step 7: Cleanup", "START")
        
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
        Run the complete multi-mode pipeline.
        
        Returns:
            True if pipeline completed successfully or partially
        """
        self.logger.info("=" * 80)
        self.logger.info("AI STUDY NOTE SUMMARIZER - MULTI-MODE PIPELINE START")
        self.logger.info("=" * 80)
        self.logger.info(f"Run ID: {self.run_id}")
        self.logger.info(f"Run Directory: {self.run_dir}")
        self.logger.info(f"Modes: {', '.join(self.modes)}")
        
        if self.args.resume:
            self.logger.info(f"Resuming previous run: {self.run_id}")
        
        if self.args.dry_run:
            self.logger.info("DRY RUN MODE - No actions will be taken")
            return True
        
        # Track overall success
        pipeline_success = False
        mode_results = {}
        
        try:
            # ================================================================
            # PREPROCESSING PHASE (Shared across all modes)
            # ================================================================
            self.logger.info("\n" + "=" * 80)
            self.logger.info("PREPROCESSING PHASE (Shared)")
            self.logger.info("=" * 80 + "\n")
            
            # Step 1: Prepare input
            if self.args.resume and self.state.get('prepare_input', {}).get('status') == 'SUCCESS':
                self.logger.info("Step 1: Already completed, skipping")
                self.input_file = self.state['prepare_input']['input_file']
                self.base_name = self.state['prepare_input']['base_name']
            else:
                if not self.step_1_prepare_input():
                    return False
            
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
            
            # ================================================================
            # MODE EXECUTION PHASE (Run each mode)
            # ================================================================
            self.logger.info("\n" + "=" * 80)
            self.logger.info("MODE EXECUTION PHASE")
            self.logger.info("=" * 80 + "\n")
            
            # Execute each mode sequentially
            for mode in self.modes:
                mode_result = self.run_mode_pipeline(mode)
                mode_results[mode] = mode_result
                
                # Update state for this mode
                self.state[f'mode_{mode}'] = mode_result
                self._save_state()
            
            # Determine overall status
            succeeded = [m for m, r in mode_results.items() if r['status'] == 'SUCCESS']
            failed = [m for m, r in mode_results.items() if r['status'] == 'FAILED']
            
            overall_success = len(failed) == 0
            partial_success = len(succeeded) > 0 and len(failed) > 0
            
            pipeline_success = overall_success or partial_success
            
            # Step 6: Firebase Upload (if enabled and at least one mode succeeded)
            firebase_upload_success = False
            firebase_mode = getattr(self.args, 'firebase_mode', False)
            if firebase_mode and len(succeeded) > 0:
                self.logger.info("Firebase mode enabled, uploading outputs...")
                firebase_upload_success = self.step_6_firebase_upload(succeeded)
                if not firebase_upload_success:
                    self.logger.warning("Firebase upload failed, but pipeline completed successfully")
            elif not firebase_mode:
                self.logger.info("Firebase mode not enabled, skipping upload")
            elif len(succeeded) == 0:
                self.logger.warning("No successful modes to upload to Firebase")
            
            # Step 7: Cleanup
            # If delete-after-upload is enabled and firebase upload succeeded, delete everything
            delete_after_upload = getattr(self.args, 'delete_after_upload', False)
            if delete_after_upload and firebase_upload_success:
                self.logger.info("Delete-after-upload enabled - removing run directory")
                try:
                    shutil.rmtree(self.run_dir)
                    self.logger.info(f"Deleted run directory: {self.run_dir}")
                except Exception as e:
                    self.logger.warning(f"Failed to delete run directory: {e}")
            else:
                if not delete_after_upload:
                    self.logger.info("Delete-after-upload not enabled, running normal cleanup")
                elif not firebase_upload_success:
                    self.logger.info("Firebase upload did not succeed, running normal cleanup")
                self.step_6_cleanup(success=overall_success)
            
            # ================================================================
            # SUMMARY
            # ================================================================
            self._print_summary(mode_results, succeeded, failed)
            
            return pipeline_success
            
        except Exception as e:
            self.logger.error(f"Pipeline failed with exception: {e}", exc_info=True)
            return False
            
        finally:
            # Always attempt cleanup (will keep files if failed)
            if not pipeline_success:
                self.step_6_cleanup(success=False)
    
    def _print_summary(self, mode_results: Dict[str, Dict], succeeded: List[str], failed: List[str]) -> None:
        """Print pipeline execution summary."""
        self.logger.info("\n" + "=" * 80)
        self.logger.info("PIPELINE SUMMARY")
        self.logger.info("=" * 80)
        
        self.logger.info(f"Requested Modes: {len(self.modes)}")
        self.logger.info(f"Succeeded: {len(succeeded)} ({', '.join(succeeded) if succeeded else 'none'})")
        self.logger.info(f"Failed: {len(failed)} ({', '.join(failed) if failed else 'none'})")
        
        # Show output files for successful modes
        if succeeded:
            self.logger.info("\nOutput files:")
            for mode in succeeded:
                output_dir = self.output_dirs[mode]
                self.logger.info(f"\n  {mode.upper()}:")
                self.logger.info(f"    Directory: {output_dir}")
                
                # List generated files
                mode_suffix = f"-{mode}"
                md_file = os.path.join(output_dir, f"{self.base_name}{mode_suffix}.md")
                pdf_file = os.path.join(output_dir, f"{self.base_name}{mode_suffix}.pdf")
                json_file = os.path.join(output_dir, f"{self.base_name}{mode_suffix}.json")
                
                if os.path.exists(md_file):
                    self.logger.info(f"    - {self.base_name}{mode_suffix}.md")
                if os.path.exists(pdf_file):
                    self.logger.info(f"    - {self.base_name}{mode_suffix}.pdf")
                if os.path.exists(json_file):
                    self.logger.info(f"    - {self.base_name}{mode_suffix}.json")
                
                # SPQV1 QB files
                if mode == 'spqv1':
                    qb_md = os.path.join(output_dir, f"{self.base_name}-spqv1-qb.md")
                    qb_pdf = os.path.join(output_dir, f"{self.base_name}-spqv1-qb.pdf")
                    qb_json = os.path.join(output_dir, f"{self.base_name}-spqv1-qb.json")
                    
                    if os.path.exists(qb_md):
                        self.logger.info(f"    - {self.base_name}-spqv1-qb.md (Question Bank)")
                    if os.path.exists(qb_pdf):
                        self.logger.info(f"    - {self.base_name}-spqv1-qb.pdf (Question Bank)")
                    if os.path.exists(qb_json):
                        self.logger.info(f"    - {self.base_name}-spqv1-qb.json (Question Bank)")
        
        if failed:
            self.logger.error(f"\nFailed modes: {', '.join(failed)}")
            self.logger.error(f"Check logs in: {self.logs_dir}")
        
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
