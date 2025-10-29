#!/usr/bin/env python3
"""Convert DOCX to PDF.

This script converts a Microsoft Word (.docx) file to PDF format.
Supports multiple conversion methods based on platform.
"""

import sys
import os
import subprocess
import platform
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_convert_args
from utils.logging import setup_basic_logging
import logging


def convert_docx_to_pdf_windows(input_path: str, output_path: str) -> bool:
    """
    Convert DOCX to PDF on Windows using docx2pdf.
    
    Args:
        input_path: Input DOCX file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        import docx2pdf
        docx2pdf.convert(input_path, output_path)
        return True
    except ImportError:
        logging.error("docx2pdf not installed. Install with: pip install docx2pdf")
        return False
    except Exception as e:
        logging.error(f"docx2pdf conversion failed: {e}")
        return False


def convert_docx_to_pdf_libreoffice(input_path: str, output_path: str) -> bool:
    """
    Convert DOCX to PDF using LibreOffice (headless).
    
    Args:
        input_path: Input DOCX file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        # Try to find LibreOffice
        libreoffice_cmds = [
            'libreoffice',
            'soffice',
            '/usr/bin/libreoffice',
            '/usr/bin/soffice',
            'C:\\Program Files\\LibreOffice\\program\\soffice.exe'
        ]
        
        libreoffice_cmd = None
        for cmd in libreoffice_cmds:
            try:
                result = subprocess.run(
                    [cmd, '--version'],
                    capture_output=True,
                    timeout=5
                )
                if result.returncode == 0:
                    libreoffice_cmd = cmd
                    break
            except (FileNotFoundError, subprocess.TimeoutExpired):
                continue
        
        if not libreoffice_cmd:
            logging.error(
                "LibreOffice not found. Please install LibreOffice or use Windows with docx2pdf"
            )
            return False
        
        # Get output directory
        output_dir = os.path.dirname(os.path.abspath(output_path))
        
        # Convert using LibreOffice
        cmd = [
            libreoffice_cmd,
            '--headless',
            '--convert-to', 'pdf',
            '--outdir', output_dir,
            os.path.abspath(input_path)
        ]
        
        logging.info(f"Running: {' '.join(cmd)}")
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=120
        )
        
        if result.returncode != 0:
            logging.error(f"LibreOffice conversion failed: {result.stderr}")
            return False
        
        # LibreOffice creates the PDF with the same base name
        base_name = Path(input_path).stem
        generated_pdf = os.path.join(output_dir, f"{base_name}.pdf")
        
        # Rename if needed
        if generated_pdf != output_path:
            os.rename(generated_pdf, output_path)
        
        return True
        
    except subprocess.TimeoutExpired:
        logging.error("LibreOffice conversion timed out")
        return False
    except Exception as e:
        logging.error(f"LibreOffice conversion failed: {e}")
        return False


def convert_docx_to_pdf(input_path: str, output_path: str) -> bool:
    """
    Convert DOCX to PDF using available method.
    
    Args:
        input_path: Input DOCX file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
        
    Raises:
        SystemExit: If conversion fails
    """
    logging.info(f"Converting DOCX to PDF: {input_path} -> {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    if not input_path.lower().endswith('.docx'):
        logging.error(f"Input file is not a .docx file: {input_path}")
        return False
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    
    # Try Windows method first (fastest and most reliable on Windows)
    if platform.system() == 'Windows':
        logging.info("Attempting conversion with docx2pdf (Windows)")
        if convert_docx_to_pdf_windows(input_path, output_path):
            logging.info("Conversion successful")
            return True
    
    # Fall back to LibreOffice (cross-platform)
    logging.info("Attempting conversion with LibreOffice (headless)")
    if convert_docx_to_pdf_libreoffice(input_path, output_path):
        logging.info("Conversion successful")
        return True
    
    # All methods failed
    logging.error("All conversion methods failed")
    return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_convert_args()
    
    success = convert_docx_to_pdf(args.input, args.output)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
