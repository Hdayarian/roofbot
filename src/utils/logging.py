"""
Logging configuration for RoofBot.
Provides structured logging with file and console output.
"""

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
    """
    Configure logging for the entire application.
    
    Args:
        log_level: Logging level (default: INFO)
        debug: If True, set to DEBUG level and add more detail
    
    Returns:
        Logger instance for the app
    """
    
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
    """
    Get a logger instance for a specific module.
    
    Usage:
        from src.utils.logging import get_logger
        logger = get_logger(__name__)
        logger.info("Something happened")
    
    Args:
        name: Usually __name__ of the calling module
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name)
