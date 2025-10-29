#!/usr/bin/env python3
"""
Setup and installation script for AI Study Note Summarizer.

This script helps with initial setup and dependency installation.
"""

import sys
import os
import subprocess
import shutil


def print_header(text):
    """Print formatted header."""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70 + "\n")


def check_python_version():
    """Check if Python version is adequate."""
    print("Checking Python version...")
    version = sys.version_info
    
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print(f"❌ Python {version.major}.{version.minor} detected.")
        print("⚠️  Python 3.8+ required, 3.11+ recommended.")
        return False
    
    print(f"✓ Python {version.major}.{version.minor}.{version.micro}")
    return True


def create_virtual_environment():
    """Create a virtual environment."""
    print("\nCreating virtual environment...")
    
    if os.path.exists('venv'):
        response = input("Virtual environment already exists. Recreate? (y/N): ")
        if response.lower() != 'y':
            print("Skipping virtual environment creation.")
            return True
        
        print("Removing existing virtual environment...")
        shutil.rmtree('venv')
    
    try:
        subprocess.run([sys.executable, '-m', 'venv', 'venv'], check=True)
        print("✓ Virtual environment created: venv/")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to create virtual environment: {e}")
        return False


def get_pip_command():
    """Get the pip command for the current platform."""
    if os.path.exists('venv'):
        if sys.platform == 'win32':
            return os.path.join('venv', 'Scripts', 'pip.exe')
        else:
            return os.path.join('venv', 'bin', 'pip')
    return 'pip'


def install_dependencies():
    """Install Python dependencies."""
    print("\nInstalling dependencies...")
    
    pip_cmd = get_pip_command()
    
    try:
        # Upgrade pip
        print("Upgrading pip...")
        subprocess.run([pip_cmd, 'install', '--upgrade', 'pip'], check=True)
        
        # Install requirements
        print("Installing requirements from requirements.txt...")
        subprocess.run([pip_cmd, 'install', '-r', 'requirements.txt'], check=True)
        
        print("✓ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False


def setup_env_file():
    """Set up .env file from template."""
    print("\nSetting up environment file...")
    
    if os.path.exists('.env'):
        print("✓ .env file already exists")
        return True
    
    if not os.path.exists('.env.example'):
        print("❌ .env.example not found")
        return False
    
    shutil.copy('.env.example', '.env')
    print("✓ Created .env from .env.example")
    print("\n⚠️  IMPORTANT: Edit .env and add your Gemini API key!")
    print("   Get your API key from: https://makersuite.google.com/app/apikey")
    
    return True


def create_directories():
    """Create necessary directories."""
    print("\nCreating directories...")
    
    dirs = ['runs', 'tests']
    
    for directory in dirs:
        os.makedirs(directory, exist_ok=True)
        print(f"✓ {directory}/")
    
    return True


def print_next_steps():
    """Print next steps for the user."""
    print_header("Setup Complete!")
    
    print("Next steps:\n")
    
    print("1. Activate the virtual environment:")
    if sys.platform == 'win32':
        print("   venv\\Scripts\\activate")
    else:
        print("   source venv/bin/activate")
    
    print("\n2. Add your Gemini API key to .env file:")
    print("   - Open .env in a text editor")
    print("   - Replace 'your_api_key_here' with your actual API key")
    print("   - Get key from: https://makersuite.google.com/app/apikey")
    
    print("\n3. Validate the setup:")
    print("   python test_setup.py")
    
    print("\n4. Process your first document:")
    print("   python scripts/run_pipeline.py --input your_document.pdf")
    
    print("\n5. Check the README.md for more information:")
    print("   - Usage examples")
    print("   - Configuration options")
    print("   - Troubleshooting")
    
    print("\n" + "=" * 70 + "\n")


def main():
    """Main setup function."""
    print_header("AI Study Note Summarizer - Setup")
    
    # Check Python version
    if not check_python_version():
        print("\n❌ Setup cannot continue with current Python version.")
        sys.exit(1)
    
    # Ask user if they want to create virtual environment
    response = input("\nCreate virtual environment? (Y/n): ")
    if response.lower() != 'n':
        if not create_virtual_environment():
            print("\n⚠️  Virtual environment creation failed.")
            print("You can continue and install dependencies globally,")
            print("but a virtual environment is recommended.")
            response = input("Continue anyway? (y/N): ")
            if response.lower() != 'y':
                sys.exit(1)
    
    # Install dependencies
    response = input("\nInstall dependencies from requirements.txt? (Y/n): ")
    if response.lower() != 'n':
        if not install_dependencies():
            print("\n❌ Dependency installation failed.")
            print("You may need to install dependencies manually.")
            print("Run: pip install -r requirements.txt")
    
    # Setup .env file
    if not setup_env_file():
        print("\n⚠️  Could not setup .env file.")
        print("Create it manually from .env.example")
    
    # Create directories
    create_directories()
    
    # Print next steps
    print_next_steps()


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nSetup cancelled by user.")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Setup failed with error: {e}")
        sys.exit(1)
