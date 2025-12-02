#!/usr/bin/env python3
"""Convert DOCX or PowerPoint to PDF.

This script converts Microsoft Word (.docx) or PowerPoint (.ppt/.pptx) files to PDF format.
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
from utils.storage_handler import create_storage_handler_from_args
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


def convert_pptx_to_pdf_pythonpptx(input_path: str, output_path: str) -> bool:
    """
    Convert PowerPoint to PDF using python-pptx + Pillow.
    
    This method extracts slides as images and combines them into a PDF.
    Works cross-platform but may lose some formatting.
    
    Args:
        input_path: Input PPT/PPTX file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        from pptx import Presentation
        from PIL import Image
        import io
        
        logging.info("Converting PowerPoint using python-pptx + Pillow method")
        
        # Load presentation
        prs = Presentation(input_path)
        
        if len(prs.slides) == 0:
            logging.error("No slides found in PowerPoint file")
            return False
        
        # For now, use ReportLab or img2pdf to create PDF from slides
        # This requires additional implementation - fall back to LibreOffice for now
        logging.warning("python-pptx method requires additional PDF assembly - falling back")
        return False
        
    except ImportError:
        logging.debug("python-pptx or Pillow not available")
        return False
    except Exception as e:
        logging.error(f"python-pptx conversion failed: {e}")
        return False


def convert_pptx_to_pdf_comtypes(input_path: str, output_path: str) -> bool:
    """
    Convert PowerPoint to PDF on Windows using comtypes (PowerPoint COM automation).
    
    Requires PowerPoint to be installed on the system.
    
    Args:
        input_path: Input PPT/PPTX file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    if platform.system() != 'Windows':
        return False
    
    try:
        import comtypes.client
        
        logging.info("Converting PowerPoint using comtypes (PowerPoint COM)")
        
        # Initialize PowerPoint
        powerpoint = comtypes.client.CreateObject("Powerpoint.Application")
        powerpoint.Visible = 1
        
        # Convert paths to absolute Windows paths
        abs_input = os.path.abspath(input_path)
        abs_output = os.path.abspath(output_path)
        
        # Open presentation
        presentation = powerpoint.Presentations.Open(abs_input)
        
        # Save as PDF (format 32 = ppSaveAsPDF)
        presentation.SaveAs(abs_output, 32)
        
        # Close presentation
        presentation.Close()
        powerpoint.Quit()
        
        logging.info("Conversion successful using PowerPoint COM")
        return True
        
    except ImportError:
        logging.debug("comtypes not available")
        return False
    except Exception as e:
        logging.error(f"PowerPoint COM conversion failed: {e}")
        try:
            # Try to cleanup PowerPoint instance
            if 'powerpoint' in locals():
                powerpoint.Quit()
        except:
            pass
        return False


def convert_to_pdf_libreoffice(input_path: str, output_path: str) -> bool:
    """
    Convert DOCX or PowerPoint to PDF using LibreOffice (headless).
    
    Works cross-platform if LibreOffice is installed.
    
    Args:
        input_path: Input file path (.docx, .ppt, .pptx)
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
            'C:\\Program Files\\LibreOffice\\program\\soffice.exe',
            '/Applications/LibreOffice.app/Contents/MacOS/soffice'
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
                "LibreOffice not found. Please install LibreOffice for cross-platform support"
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


def convert_to_pdf(input_path: str, output_path: str) -> bool:
    """
    Convert DOCX or PowerPoint to PDF using available method.
    
    Tries multiple conversion methods in order of preference:
    1. Platform-specific fast methods (docx2pdf on Windows, comtypes for PPT)
    2. LibreOffice (cross-platform fallback)
    
    Args:
        input_path: Input file path (.docx, .ppt, .pptx)
        output_path: Output PDF file path
        
    Returns:
        True if successful
        
    Raises:
        SystemExit: If conversion fails
    """
    logging.info(f"Converting to PDF: {input_path} -> {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    extension = os.path.splitext(input_path)[1].lower()
    
    if extension not in ['.docx', '.ppt', '.pptx']:
        logging.error(f"Unsupported file type: {extension} (expected .docx, .ppt, or .pptx)")
        return False
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    
    # Try conversion methods based on file type
    if extension == '.docx':
        # DOCX conversion
        if platform.system() == 'Windows':
            logging.info("Attempting DOCX conversion with docx2pdf (Windows)")
            if convert_docx_to_pdf_windows(input_path, output_path):
                logging.info("Conversion successful")
                return True
        
        # Fall back to LibreOffice for DOCX
        logging.info("Attempting DOCX conversion with LibreOffice (headless)")
        if convert_to_pdf_libreoffice(input_path, output_path):
            logging.info("Conversion successful")
            return True
    
    elif extension in ['.ppt', '.pptx']:
        # PowerPoint conversion
        if platform.system() == 'Windows':
            logging.info("Attempting PowerPoint conversion with comtypes (Windows)")
            if convert_pptx_to_pdf_comtypes(input_path, output_path):
                logging.info("Conversion successful")
                return True
        
        # Try python-pptx method (currently incomplete)
        # logging.info("Attempting PowerPoint conversion with python-pptx + Pillow")
        # if convert_pptx_to_pdf_pythonpptx(input_path, output_path):
        #     logging.info("Conversion successful")
        #     return True
        
        # Fall back to LibreOffice for PowerPoint
        logging.info("Attempting PowerPoint conversion with LibreOffice (headless)")
        if convert_to_pdf_libreoffice(input_path, output_path):
            logging.info("Conversion successful")
            return True
    
    # All methods failed
    logging.error("All conversion methods failed")
    return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_convert_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Convert to PDF (always local processing)
    success = convert_to_pdf(args.input, args.output)
    
    if success and storage.use_firebase:
        try:
            # Upload original file
            original_filename = os.path.basename(args.input)
            remote_original = path_builder.original_file(original_filename)
            storage.save_processed_file(args.input, remote_original, "Original file", cleanup_local=False)
            logging.info(f"Uploaded original file to Firebase: {remote_original}")
            
            # Upload converted PDF
            pdf_filename = os.path.basename(args.output)
            remote_pdf = path_builder.converted_pdf(pdf_filename)
            storage.save_processed_file(args.output, remote_pdf, "Converted PDF", cleanup_local=False)
            logging.info(f"Uploaded converted PDF to Firebase: {remote_pdf}")
        except Exception as e:
            logging.error(f"Failed to upload files to Firebase: {e}", exc_info=True)
            sys.exit(1)
    
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    main()
