# Installation Guide - Pipeline Improvements

## Quick Start

After implementing the pipeline improvements, follow these steps to get everything running:

### 1. Install Python Dependencies

```bash
pip install -r requirements.txt
```

This will install:
- `PyMuPDF>=1.23.0` - For semantic chunk planning
- `pypandoc>=1.13` - For high-quality PDF conversion
- All other existing dependencies

### 2. Install External Dependencies

#### Pandoc (Required for best PDF quality)

**Windows**:
```bash
choco install pandoc
# OR download installer from: https://pandoc.org/installing.html
```

**macOS**:
```bash
brew install pandoc
```

**Linux**:
```bash
sudo apt-get install pandoc
# OR
sudo yum install pandoc
```

#### XeLaTeX (Required for Pandoc PDF conversion)

XeLaTeX is part of a TeX distribution. Install one of the following:

**Windows**:
- [MiKTeX](https://miktex.org/download) (recommended)
- [TeX Live](https://tug.org/texlive/)

**macOS**:
- [MacTeX](https://www.tug.org/mactex/)
```bash
brew install --cask mactex
```

**Linux**:
```bash
sudo apt-get install texlive-xetex texlive-fonts-recommended
# OR
sudo yum install texlive-xetex texlive-collection-fontsrecommended
```

### 3. Verify Installation

```bash
# Check Pandoc
pandoc --version

# Check XeLaTeX
xelatex --version

# Check Python packages
python -c "import fitz; import pypandoc; print('All packages installed!')"
```

### 4. Set Up API Key

Ensure your `.env` file contains:
```env
GEMINI_API_KEY=your_api_key_here
```

### 5. Test the Pipeline

```bash
# Run with a test document
python scripts/run_pipeline.py --input test.pdf --output-dir ./runs --verbose
```

## Troubleshooting

### "Import fitz could not be resolved"
```bash
pip install PyMuPDF
```

### "Pandoc not installed"
Follow the Pandoc installation steps above, then verify with `pandoc --version`

### "XeLaTeX not found"
Install a TeX distribution (see XeLaTeX section above). On some systems, you may need to add the TeX bin directory to your PATH.

### "No module named 'pypandoc'"
```bash
pip install pypandoc
```

### Fallback Behavior

If external dependencies are not installed, the pipeline will still work with reduced quality:

1. **No Pandoc/XeLaTeX**: Falls back to `weasyprint` → Falls back to `pdfkit`
2. **No PyMuPDF**: Semantic planning will fail, but pipeline uses fixed 10-page chunks
3. **No Gemini API**: Runs in placeholder mode for testing

## Minimal Installation (Testing Only)

If you just want to test the structure without external dependencies:

```bash
pip install python-dotenv tqdm pypdf google-genai markdown weasyprint
```

This will allow the pipeline to run with:
- Fixed-size chunking (no semantic planning)
- Weasyprint PDF conversion (lower quality than Pandoc)

## Recommended Installation (Production)

```bash
# Python packages
pip install -r requirements.txt

# System packages (Ubuntu/Debian)
sudo apt-get update
sudo apt-get install pandoc texlive-xetex texlive-fonts-recommended

# Verify
pandoc --version
xelatex --version
python -c "import fitz, pypandoc; print('Ready!')"
```

## Environment Check Script

Create a file `check_environment.py`:

```python
#!/usr/bin/env python3
"""Check if all dependencies are installed."""

import sys
import subprocess

def check_python_package(package_name, import_name=None):
    import_name = import_name or package_name
    try:
        __import__(import_name)
        print(f"✅ {package_name} is installed")
        return True
    except ImportError:
        print(f"❌ {package_name} is NOT installed - pip install {package_name}")
        return False

def check_command(command, name):
    try:
        result = subprocess.run([command, "--version"], 
                              capture_output=True, text=True)
        if result.returncode == 0:
            print(f"✅ {name} is installed")
            return True
    except FileNotFoundError:
        pass
    print(f"❌ {name} is NOT installed")
    return False

print("Checking Python dependencies...")
py_ok = all([
    check_python_package("PyMuPDF", "fitz"),
    check_python_package("pypandoc"),
    check_python_package("google-genai", "google.genai"),
    check_python_package("pypdf"),
    check_python_package("python-dotenv", "dotenv"),
])

print("\nChecking external dependencies...")
ext_ok = all([
    check_command("pandoc", "Pandoc"),
    check_command("xelatex", "XeLaTeX"),
])

print("\n" + "="*50)
if py_ok and ext_ok:
    print("✅ All dependencies installed! Ready to run pipeline.")
    sys.exit(0)
else:
    print("❌ Some dependencies missing. See messages above.")
    sys.exit(1)
```

Run it:
```bash
python check_environment.py
```

## Docker Installation (Optional)

If you prefer a containerized environment:

```dockerfile
FROM python:3.11-slim

RUN apt-get update && apt-get install -y \
    pandoc \
    texlive-xetex \
    texlive-fonts-recommended \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["python", "scripts/run_pipeline.py", "--help"]
```

Build and run:
```bash
docker build -t summarizer .
docker run -v $(pwd)/runs:/app/runs -v $(pwd)/.env:/app/.env summarizer \
  python scripts/run_pipeline.py --input document.pdf --output-dir ./runs
```

---

**Note**: The pipeline is designed to work with partial installations, but for best results (semantic chunking + high-quality PDFs), install all dependencies.
