#!/usr/bin/env python3
"""
RoofBot Project Setup Script
Initializes folder structure, creates template files, installs dependencies, and sets up Git.
Run once to set up the entire project.
"""

import os
import subprocess
import sys
from pathlib import Path

# Define project structure
FOLDERS = [
    'src',
    'src/handlers',
    'src/utils',
    'config',
    'tests',
    'client_states',
    'logs',
    '.github/workflows',
]

INIT_FILES = [
    'src/__init__.py',
    'src/handlers/__init__.py',
    'src/utils/__init__.py',
    'tests/__init__.py',
]

# File templates
FILES = {
    'requirements.txt': """Flask==3.0.0
twilio==9.0.3
anthropic==0.7.1
requests==2.31.0
python-dotenv==1.0.0
""",
    
    '.env.example': """# Twilio Configuration
TWILIO_ACCOUNT_SID=your_sid_here
TWILIO_AUTH_TOKEN=your_token_here
TWILIO_PHONE_NUMBER=+1234567890

# Anthropic API
ANTHROPIC_API_KEY=your_key_here

# Flask Settings
FLASK_ENV=development
DEBUG=True

# Logging
LOG_LEVEL=INFO
""",
    
    '.gitignore': """# Python
venv/
__pycache__/
*.pyc
*.pyo
*.egg-info/
dist/
build/

# Secrets (NEVER commit these)
.env
*.key
*.pem

# Data
client_states/
logs/
*.db

# IDE
.vscode/
.idea/
*.swp
*.swo

# OS
.DS_Store
Thumbs.db
""",
    
    'README.md': """# RoofBot

AI-powered intake and triage system for roofing contractors. Automates client intake via SMS, WhatsApp, and voice.

## Quick Start

### Prerequisites
- Python 3.11+
- Twilio account (free trial at twilio.com)
- Anthropic API key (console.anthropic.com)

### Setup

1. Clone this repo:
```bash
git clone https://github.com/YOUR_USERNAME/roofbot.git
cd roofbot
```

2. Create a virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate  # macOS/Linux
# or
venv\\Scripts\\activate  # Windows
```

3. Copy `.env.example` to `.env` and fill in your credentials:
```bash
cp .env.example .env
# Edit .env with your Twilio SID, token, phone, and Anthropic API key
```

4. Install dependencies:
```bash
pip install -r requirements.txt
```

5. Start the server:
```bash
python -m src.app
```

6. In another terminal, expose to Twilio via Ngrok:
```bash
ngrok http 5000
```

7. Update Twilio webhook to your Ngrok URL

## Project Structure

```
src/
  ├── app.py          # Main Flask app
  ├── handlers/       # API integrations
  └── utils/          # Helper functions
config/               # App configuration
tests/                # Unit tests
client_states/        # Client conversation data (git ignored)
logs/                 # Application logs (git ignored)
```

## Features

- ✅ SMS/WhatsApp intake
- ✅ Claude-powered conversation flow
- ✅ Photo analysis (coming soon)
- ✅ Voice support (coming soon)
- ✅ State persistence
- ✅ Structured logging
- ✅ Git version control

## Logging

All logs are automatically stored in the `logs/` folder:
- `roofbot_YYYYMMDD.log` - All application logs
- `errors_YYYYMMDD.log` - Error logs only

View logs:
```bash
tail -f logs/roofbot_*.log
# or
make logs
```

## Git Workflow

```bash
# Check status
git status

# Stage changes
git add .

# Commit with message
git commit -m "Add feature X"

# Push to GitHub
git push origin main

# View commit history
git log --oneline
```

Or use Makefile shortcuts:
```bash
make git-status
make git-commit MSG="Your commit message"
make git-push
```

## Development

Run tests:
```bash
pytest tests/ -v
```

Format code:
```bash
black src/
```

View logs:
```bash
make logs
```

## Deployment

(Instructions for Phase 3)

## Contributing

1. Create a feature branch: `git checkout -b feature/your-feature`
2. Make changes and commit: `git commit -m "Add your feature"`
3. Push to GitHub: `git push origin feature/your-feature`
4. Create a Pull Request

## License

MIT
""",
    
    'Makefile': """
.PHONY: install run test clean logs help git-status git-commit git-push

install:
\tpip install -r requirements.txt

run:
\tpython -m src.app

test:
\tpytest tests/ -v

clean:
\tfind . -type d -name __pycache__ -exec rm -r {} +
\tfind . -type f -name "*.pyc" -delete
\trm -rf .pytest_cache

logs:
\ttail -f logs/roofbot_*.log

git-status:
\tgit status

git-commit:
\t@read -p "Enter commit message: " msg; git add . && git commit -m "$$msg"

git-push:
\tgit push origin main

git-log:
\tgit log --oneline -20

help:
\t@echo "Available commands:"
\t@echo ""
\t@echo "  Setup:"
\t@echo "    make install   - Install dependencies"
\t@echo ""
\t@echo "  Development:"
\t@echo "    make run       - Start the Flask server"
\t@echo "    make test      - Run tests"
\t@echo "    make logs      - View application logs"
\t@echo "    make clean     - Remove cache files"
\t@echo ""
\t@echo "  Git:"
\t@echo "    make git-status  - Check git status"
\t@echo "    make git-commit  - Stage and commit changes"
\t@echo "    make git-push    - Push to GitHub"
\t@echo "    make git-log     - View commit history"
""",

    'src/utils/logging.py': """\"\"\"
Logging configuration for RoofBot.
Provides structured logging with file and console output.
\"\"\"

import logging
import logging.handlers
from pathlib import Path
from datetime import datetime
import os

# Create logs directory if it doesn't exist
LOGS_DIR = Path('logs')
LOGS_DIR.mkdir(exist_ok=True)

# Log file paths
LOG_FILE = LOGS_DIR / f'roofbot_{datetime.now().strftime("%Y%m%d")}.log'
ERROR_LOG_FILE = LOGS_DIR / f'errors_{datetime.now().strftime("%Y%m%d")}.log'

# Log format
LOG_FORMAT = logging.Formatter(
    '%(asctime)s - %(name)s - %(levelname)s - [%(filename)s:%(lineno)d] - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

def setup_logging(log_level=logging.INFO, debug=False):
    \"\"\"
    Configure logging for the entire application.
    
    Args:
        log_level: Logging level (default: INFO)
        debug: If True, set to DEBUG level and add more detail
    
    Returns:
        Logger instance for the app
    \"\"\"
    
    # Determine log level
    if debug or os.getenv('DEBUG') == 'True':
        log_level = logging.DEBUG
    
    # Create root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Remove any existing handlers to avoid duplicates
    root_logger.handlers = []
    
    # Console handler (always show in terminal)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(LOG_FORMAT)
    root_logger.addHandler(console_handler)
    
    # File handler (all logs)
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=5  # Keep 5 backup files
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(LOG_FORMAT)
    root_logger.addHandler(file_handler)
    
    # Error file handler (only errors and above)
    error_handler = logging.handlers.RotatingFileHandler(
        ERROR_LOG_FILE,
        maxBytes=5 * 1024 * 1024,  # 5MB
        backupCount=3
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(LOG_FORMAT)
    root_logger.addHandler(error_handler)
    
    return root_logger


def get_logger(name: str):
    \"\"\"
    Get a logger instance for a specific module.
    
    Usage:
        from src.utils.logging import get_logger
        logger = get_logger(__name__)
        logger.info("Something happened")
    
    Args:
        name: Usually __name__ of the calling module
    
    Returns:
        Logger instance
    \"\"\"
    return logging.getLogger(name)
""",

    '.github/workflows/python-app.yml': """name: Python App Tests

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
    - uses: actions/checkout@v3
    
    - name: Set up Python
      uses: actions/setup-python@v4
      with:
        python-version: '3.11'
    
    - name: Install dependencies
      run: |
        python -m pip install --upgrade pip
        pip install -r requirements.txt
        pip install pytest
    
    - name: Run tests
      run: |
        pytest tests/ -v
""",
}


def print_header(text):
    """Print a formatted header."""
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")


def create_folders():
    """Create all required folders."""
    print_header("Creating Folders")
    for folder in FOLDERS:
        path = Path(folder)
        path.mkdir(parents=True, exist_ok=True)
        print(f"✓ Created {folder}/")


def create_init_files():
    """Create __init__.py files."""
    print_header("Creating Package Files")
    for init_file in INIT_FILES:
        path = Path(init_file)
        if not path.exists():
            path.touch()
            print(f"✓ Created {init_file}")
        else:
            print(f"✓ {init_file} already exists")


def create_template_files():
    """Create template files from dict."""
    print_header("Creating Configuration Files")
    for filename, content in FILES.items():
        path = Path(filename)
        path.parent.mkdir(parents=True, exist_ok=True)
        
        # Don't overwrite existing files (except .env.example)
        if path.exists() and filename != '.env.example':
            print(f"⊘ {filename} already exists (skipped)")
            continue
        
        with open(path, 'w') as f:
            f.write(content)
        print(f"✓ Created {filename}")


def create_venv():
    """Create and activate virtual environment."""
    print_header("Setting Up Virtual Environment")
    
    venv_path = Path('venv')
    if venv_path.exists():
        print("✓ venv/ already exists (skipped)")
        return
    
    try:
        subprocess.run(['python3', '-m', 'venv', 'venv'], check=True)
        print("✓ Created venv/")
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to create venv: {e}")
        sys.exit(1)


def install_dependencies():
    """Install Python dependencies."""
    print_header("Installing Dependencies")
    
    try:
        # Determine the pip executable
        if os.name == 'nt':  # Windows
            pip_cmd = 'venv\\Scripts\\pip'
        else:  # macOS/Linux
            pip_cmd = 'venv/bin/pip'
        
        subprocess.run([pip_cmd, 'install', '--upgrade', 'pip'], check=True)
        print("✓ Upgraded pip")
        
        subprocess.run([pip_cmd, 'install', '-r', 'requirements.txt'], check=True)
        print("✓ Installed dependencies from requirements.txt")
    except subprocess.CalledProcessError as e:
        print(f"✗ Failed to install dependencies: {e}")
        print("   Run manually: source venv/bin/activate && pip install -r requirements.txt")
        sys.exit(1)


def initialize_git():
    """Initialize Git repository."""
    print_header("Initializing Git Repository")
    
    git_dir = Path('.git')
    if git_dir.exists():
        print("✓ Git repo already exists (skipped)")
        return
    
    try:
        subprocess.run(['git', 'init'], check=True)
        print("✓ Initialized git repository")
        
        # Set default branch to main if possible
        subprocess.run(['git', 'config', 'user.email', 'you@example.com'], check=False)
        subprocess.run(['git', 'config', 'user.name', 'Your Name'], check=False)
        
        # Add all files
        subprocess.run(['git', 'add', '.'], check=True)
        print("✓ Staged all files")
        
        # Initial commit
        subprocess.run(['git', 'commit', '-m', 'Initial commit: Project structure and dependencies'], check=True)
        print("✓ Created initial commit")
        
        # Rename branch to main if on master
        subprocess.run(['git', 'branch', '-M', 'main'], check=False)
        print("✓ Set default branch to 'main'")
        
    except subprocess.CalledProcessError as e:
        print(f"⚠ Git initialization warning: {e}")
        print("  You can manually initialize git later with: git init")


def print_next_steps():
    """Print instructions for next steps."""
    print_header("✨ Setup Complete!")
    print("""Next steps:

1. Activate the virtual environment:
   
   macOS/Linux:
   source venv/bin/activate
   
   Windows:
   venv\\Scripts\\activate

2. Copy .env.example to .env and add your credentials:
   
   cp .env.example .env
   # Edit .env with your Twilio SID, token, phone, and Anthropic API key

3. Test that everything works:
   
   python -m src.app
   
   You should see: "Running on http://127.0.0.1:5000"

4. View logs:
   
   tail -f logs/roofbot_*.log
   # or
   make logs

5. Push to GitHub (when ready):
   
   # Create a new repo on github.com
   git remote add origin https://github.com/YOUR_USERNAME/roofbot.git
   git branch -M main
   git push -u origin main

6. Future commits:
   
   git add .
   git commit -m "Your message"
   git push

Or use Makefile shortcuts:
   make git-commit MSG="Your message"
   make git-push

Questions? See README.md or run: make help
""")


def main():
    """Run the entire setup."""
    print("\n")
    print("╔════════════════════════════════════════════════════════════╗")
    print("║          RoofBot Project Setup                              ║")
    print("║     Initializing folder structure, dependencies, and Git    ║")
    print("╚════════════════════════════════════════════════════════════╝")
    
    try:
        create_folders()
        create_init_files()
        create_template_files()
        create_venv()
        install_dependencies()
        initialize_git()
        print_next_steps()
    except Exception as e:
        print(f"\n✗ Setup failed: {e}")
        sys.exit(1)


if __name__ == '__main__':
    main()
