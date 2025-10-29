#!/usr/bin/env python3
"""
Simple test script to validate the pipeline setup.

This script performs basic validation of the installation and configuration.
"""

import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from utils.logging import setup_basic_logging
import logging


def check_python_version():
    """Check Python version."""
    version = sys.version_info
    logging.info(f"Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 11):
        logging.warning("Python 3.11+ recommended")
        return False
    return True


def check_dependencies():
    """Check if required dependencies are installed."""
    dependencies = {
        'python-dotenv': 'dotenv',
        'pypdf': 'pypdf',
        'google-genai': 'google.genai',
    }
    
    optional = {
        'docx2pdf': 'docx2pdf',
        'pypandoc': 'pypandoc',
        'markdown': 'markdown',
        'weasyprint': 'weasyprint',
        'rich': 'rich',
    }
    
    logging.info("Checking required dependencies...")
    all_ok = True
    
    for name, module in dependencies.items():
        try:
            __import__(module)
            logging.info(f"  ✓ {name}")
        except ImportError:
            logging.error(f"  ✗ {name} - MISSING")
            all_ok = False
    
    logging.info("\nChecking optional dependencies...")
    for name, module in optional.items():
        try:
            __import__(module)
            logging.info(f"  ✓ {name}")
        except ImportError:
            logging.warning(f"  ○ {name} - not installed (optional)")
    
    return all_ok


def check_env_file():
    """Check if .env file exists and has API key."""
    logging.info("\nChecking environment configuration...")
    
    if not os.path.exists('.env'):
        logging.warning("  ○ .env file not found")
        logging.warning("    Copy .env.example to .env and add your API key")
        return False
    
    logging.info("  ✓ .env file exists")
    
    # Check if API key is set
    from dotenv import load_dotenv
    load_dotenv()
    
    api_key = os.getenv('GEMINI_API_KEY')
    if not api_key or api_key == 'your_api_key_here':
        logging.warning("  ○ GEMINI_API_KEY not configured")
        logging.warning("    Add your API key to .env file")
        return False
    
    logging.info("  ✓ GEMINI_API_KEY is set")
    return True


def check_directories():
    """Check if required directories exist."""
    logging.info("\nChecking directory structure...")
    
    dirs = ['scripts', 'utils', 'runs']
    all_ok = True
    
    for directory in dirs:
        if os.path.exists(directory):
            logging.info(f"  ✓ {directory}/")
        else:
            logging.error(f"  ✗ {directory}/ - MISSING")
            all_ok = False
    
    return all_ok


def check_scripts():
    """Check if all required scripts exist."""
    logging.info("\nChecking pipeline scripts...")
    
    scripts = [
        'run_pipeline.py',
        '1_convert_docx_to_pdf.py',
        '2_chunk_pdf.py',
        '3_summarize_chunk.py',
        '4_combine_md.py',
        '5_md_to_pdf.py',
        '6_cleanup.py',
    ]
    
    all_ok = True
    
    for script in scripts:
        path = os.path.join('scripts', script)
        if os.path.exists(path):
            logging.info(f"  ✓ {script}")
        else:
            logging.error(f"  ✗ {script} - MISSING")
            all_ok = False
    
    return all_ok


def main():
    """Run all checks."""
    setup_basic_logging()
    
    logging.info("=" * 60)
    logging.info("AI Study Note Summarizer - Setup Validation")
    logging.info("=" * 60)
    
    results = []
    
    # Run checks
    results.append(("Python version", check_python_version()))
    results.append(("Dependencies", check_dependencies()))
    results.append(("Environment", check_env_file()))
    results.append(("Directories", check_directories()))
    results.append(("Scripts", check_scripts()))
    
    # Summary
    logging.info("\n" + "=" * 60)
    logging.info("VALIDATION SUMMARY")
    logging.info("=" * 60)
    
    all_passed = True
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        logging.info(f"{status}: {name}")
        if not passed:
            all_passed = False
    
    logging.info("=" * 60)
    
    if all_passed:
        logging.info("\n✓ All checks passed! Setup is complete.")
        logging.info("\nNext steps:")
        logging.info("  1. Add your Gemini API key to .env file")
        logging.info("  2. Run: python scripts/run_pipeline.py --input your_file.pdf")
        return 0
    else:
        logging.error("\n✗ Some checks failed. Please fix the issues above.")
        logging.error("\nRefer to README.md for installation instructions.")
        return 1


if __name__ == '__main__':
    sys.exit(main())
