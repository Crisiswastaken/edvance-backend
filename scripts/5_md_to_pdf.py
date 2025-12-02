#!/usr/bin/env python3
"""Convert Markdown to PDF.

This script converts a Markdown file to PDF using various conversion methods.
Tries pypandoc first, then falls back to markdown + weasyprint.
"""

import sys
import os
import tempfile

# Add parent directory to path for imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from utils.cli_args import parse_md_to_pdf_args
from utils.logging import setup_basic_logging
from utils.storage_handler import create_storage_handler_from_args
import logging


def convert_with_pypandoc(input_path: str, output_path: str) -> bool:
    """
    Convert markdown to PDF using pypandoc with XeLaTeX engine.
    
    Args:
        input_path: Input markdown file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        import pypandoc
        
        # Check if pandoc is installed
        try:
            pandoc_version = pypandoc.get_pandoc_version()
            logging.info(f"Found Pandoc version: {pandoc_version}")
        except OSError:
            logging.error(
                "Pandoc not installed. Install from https://pandoc.org/installing.html"
            )
            return False
        
        logging.info("Converting with pypandoc + XeLaTeX...")
        
        # Convert with pypandoc using XeLaTeX for high-quality output
        pypandoc.convert_file(
            input_path,
            'pdf',
            outputfile=output_path,
            extra_args=[
                '--pdf-engine=xelatex',
                '--toc',  # Generate table of contents
                '-V', 'geometry:margin=1in',
                '-V', 'fontsize=11pt',
                '-V', 'mainfont=DejaVu Serif',
                '-V', 'monofont=DejaVu Sans Mono',
                '--highlight-style=tango',
                '--wrap=auto'  # Enable automatic line wrapping
            ]
        )
        
        logging.info("Conversion successful with XeLaTeX")
        return True
        
    except ImportError:
        logging.warning("pypandoc not installed. Install with: pip install pypandoc")
        return False
    except Exception as e:
        logging.error(f"pypandoc conversion failed: {e}", exc_info=True)
        logging.info("This may be due to missing XeLaTeX. Ensure you have a TeX distribution installed.")
        return False


def convert_with_weasyprint(input_path: str, output_path: str) -> bool:
    """
    Convert markdown to PDF using markdown + weasyprint.
    
    Args:
        input_path: Input markdown file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        import markdown
        from weasyprint import HTML, CSS
        
        logging.info("Converting with markdown + weasyprint...")
        
        # Read markdown
        with open(input_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        
        # Convert markdown to HTML
        html_content = markdown.markdown(
            md_content,
            extensions=[
                'extra',
                'codehilite',
                'toc',
                'tables',
                'fenced_code'
            ]
        )
        
        # Wrap in HTML document with CSS
        html_doc = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            line-height: 1.6;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }}
        h2 {{
            color: #34495e;
            margin-top: 30px;
        }}
        h3 {{
            color: #7f8c8d;
        }}
        code {{
            background-color: #f4f4f4;
            padding: 2px 6px;
            border-radius: 3px;
            font-family: 'Courier New', monospace;
        }}
        pre {{
            background-color: #f4f4f4;
            padding: 15px;
            border-radius: 5px;
            overflow-x: auto;
        }}
        pre code {{
            background-color: transparent;
            padding: 0;
        }}
        blockquote {{
            border-left: 4px solid #3498db;
            padding-left: 20px;
            color: #7f8c8d;
            font-style: italic;
        }}
        table {{
            border-collapse: collapse;
            width: 100%;
            margin: 20px 0;
        }}
        th, td {{
            border: 1px solid #ddd;
            padding: 12px;
            text-align: left;
        }}
        th {{
            background-color: #3498db;
            color: white;
        }}
        a {{
            color: #3498db;
            text-decoration: none;
        }}
        a:hover {{
            text-decoration: underline;
        }}
        hr {{
            border: none;
            border-top: 2px solid #ecf0f1;
            margin: 30px 0;
        }}
    </style>
</head>
<body>
{html_content}
</body>
</html>"""
        
        # Convert HTML to PDF
        HTML(string=html_doc).write_pdf(output_path)
        
        return True
        
    except ImportError as e:
        logging.warning(f"Required library not installed: {e}")
        return False
    except Exception as e:
        logging.error(f"weasyprint conversion failed: {e}")
        return False


def convert_with_pdfkit(input_path: str, output_path: str) -> bool:
    """
    Convert markdown to PDF using markdown + pdfkit.
    
    Args:
        input_path: Input markdown file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    try:
        import markdown
        import pdfkit
        
        logging.info("Converting with markdown + pdfkit...")
        
        # Read markdown
        with open(input_path, 'r', encoding='utf-8') as f:
            md_content = f.read()
        
        # Convert markdown to HTML
        html_content = markdown.markdown(
            md_content,
            extensions=['extra', 'codehilite', 'toc']
        )
        
        # Add basic styling
        html_doc = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        code {{ background: #f4f4f4; padding: 2px 6px; }}
        pre {{ background: #f4f4f4; padding: 15px; }}
    </style>
</head>
<body>
{html_content}
</body>
</html>"""
        
        # Convert to PDF
        pdfkit.from_string(html_doc, output_path)
        
        return True
        
    except ImportError:
        logging.warning("pdfkit or markdown not installed")
        return False
    except Exception as e:
        logging.error(f"pdfkit conversion failed: {e}")
        return False


def md_to_pdf(input_path: str, output_path: str) -> bool:
    """
    Convert Markdown to PDF using available method.
    
    Args:
        input_path: Input markdown file path
        output_path: Output PDF file path
        
    Returns:
        True if successful
    """
    logging.info(f"Converting Markdown to PDF: {input_path} -> {output_path}")
    
    # Validate input
    if not os.path.exists(input_path):
        logging.error(f"Input file not found: {input_path}")
        return False
    
    # Ensure output directory exists
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    
    # Try conversion methods in order of preference
    methods = [
        ("pypandoc (with pandoc)", convert_with_pypandoc),
        ("markdown + weasyprint", convert_with_weasyprint),
        ("markdown + pdfkit", convert_with_pdfkit),
    ]
    
    for method_name, method_func in methods:
        logging.info(f"Trying method: {method_name}")
        if method_func(input_path, output_path):
            logging.info(f"Conversion successful with {method_name}")
            return True
    
    # All methods failed
    logging.error("All conversion methods failed")
    logging.error("Please install one of the following:")
    logging.error("  - pypandoc + pandoc: pip install pypandoc")
    logging.error("  - weasyprint: pip install markdown weasyprint")
    logging.error("  - pdfkit: pip install markdown pdfkit (+ wkhtmltopdf)")
    
    return False


def main():
    """Main entry point."""
    setup_basic_logging()
    
    args = parse_md_to_pdf_args()
    
    # Initialize storage handler
    storage = create_storage_handler_from_args(args)
    path_builder = storage.get_path_builder() if storage.use_firebase else None
    
    # Get input markdown (download from Firebase if needed)
    input_path = args.input
    temp_input = None
    if storage.use_firebase:
        # Extract mode from input filename (e.g., "doc-bnv1.md" -> "bnv1")
        input_filename = os.path.basename(args.input)
        mode = 'bnv1'  # Default
        if 'qsv1' in input_filename:
            mode = 'qsv1'
        elif 'spqv1' in input_filename:
            mode = 'spqv1'
        
        remote_md = path_builder.output_file(mode, input_filename)
        temp_input = storage.get_file_for_processing(remote_md, args.input, "Combined markdown")
        input_path = temp_input
        logging.info(f"Downloaded markdown from Firebase: {remote_md}")
    
    try:
        # Convert to PDF (local processing)
        success = md_to_pdf(input_path, args.output)
        
        # Upload final PDF to Firebase if enabled
        if success and storage.use_firebase:
            try:
                # Extract mode from output filename
                output_filename = os.path.basename(args.output)
                mode = 'bnv1'  # Default
                if 'qsv1' in output_filename:
                    mode = 'qsv1'
                elif 'spqv1' in output_filename:
                    mode = 'spqv1'
                
                remote_pdf = path_builder.output_file(mode, output_filename)
                storage.save_processed_file(args.output, remote_pdf, "Final PDF", cleanup_local=False)
                logging.info(f"Uploaded final PDF to Firebase: {remote_pdf}")
            except Exception as e:
                logging.error(f"Failed to upload PDF to Firebase: {e}", exc_info=True)
                sys.exit(1)
        
        sys.exit(0 if success else 1)
    finally:
        # Cleanup temp input file
        if temp_input and os.path.exists(temp_input):
            os.remove(temp_input)


if __name__ == '__main__':
    main()
