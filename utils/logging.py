"""Centralized logging utilities with run-id support.

This module provides structured logging with file and console output,
run-id based log organization, and different log levels.
"""

import logging
import sys
import os
from datetime import datetime
from pathlib import Path
from typing import Optional


# Log format
LOG_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
DATE_FORMAT = '%Y-%m-%d %H:%M:%S'


class RunLogger:
    """Logger for a specific pipeline run with file and console output."""
    
    def __init__(
        self,
        run_id: str,
        log_dir: str,
        name: str = 'pipeline',
        console_level: int = logging.INFO,
        file_level: int = logging.DEBUG
    ):
        """
        Initialize a run-specific logger.
        
        Args:
            run_id: Unique run identifier
            log_dir: Directory to store log files
            name: Logger name
            console_level: Minimum level for console output
            file_level: Minimum level for file output
        """
        self.run_id = run_id
        self.log_dir = log_dir
        self.name = name
        
        # Ensure log directory exists
        os.makedirs(log_dir, exist_ok=True)
        
        # Create logger
        self.logger = logging.getLogger(f"{name}.{run_id}")
        self.logger.setLevel(logging.DEBUG)
        self.logger.propagate = False
        
        # Clear any existing handlers
        self.logger.handlers.clear()
        
        # File handler
        log_file = os.path.join(log_dir, 'pipeline.log')
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(file_level)
        file_formatter = logging.Formatter(LOG_FORMAT, DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        self.logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(console_level)
        console_formatter = logging.Formatter(
            '%(levelname)s - %(message)s'
        )
        console_handler.setFormatter(console_formatter)
        self.logger.addHandler(console_handler)
        
        # Log initialization
        self.info(f"Logger initialized for run: {run_id}")
        self.info(f"Log file: {log_file}")
    
    def debug(self, message: str) -> None:
        """Log debug message."""
        self.logger.debug(message)
    
    def info(self, message: str) -> None:
        """Log info message."""
        self.logger.info(message)
    
    def warning(self, message: str) -> None:
        """Log warning message."""
        self.logger.warning(message)
    
    def error(self, message: str, exc_info: bool = False) -> None:
        """
        Log error message.
        
        Args:
            message: Error message
            exc_info: If True, include exception traceback
        """
        self.logger.error(message, exc_info=exc_info)
    
    def critical(self, message: str, exc_info: bool = False) -> None:
        """
        Log critical message.
        
        Args:
            message: Critical message
            exc_info: If True, include exception traceback
        """
        self.logger.critical(message, exc_info=exc_info)
    
    def exception(self, message: str) -> None:
        """
        Log exception with full traceback.
        
        Args:
            message: Exception message
        """
        self.logger.exception(message)
    
    def log_step(self, step_name: str, status: str = 'START') -> None:
        """
        Log a pipeline step.
        
        Args:
            step_name: Name of the step
            status: Status (START, SUCCESS, FAILED)
        """
        separator = '=' * 60
        self.info(f"\n{separator}")
        self.info(f"STEP: {step_name} - {status}")
        self.info(f"{separator}\n")
    
    def log_file_operation(self, operation: str, filepath: str, success: bool = True) -> None:
        """
        Log a file operation.
        
        Args:
            operation: Operation type (e.g., 'CREATE', 'DELETE', 'COPY')
            filepath: File path
            success: Whether operation succeeded
        """
        status = "[OK]" if success else "[FAIL]"
        self.debug(f"{status} {operation}: {filepath}")
    
    def close(self) -> None:
        """Close and cleanup logger handlers."""
        handlers = self.logger.handlers[:]
        for handler in handlers:
            handler.close()
            self.logger.removeHandler(handler)


def create_run_logger(
    run_id: str,
    run_dir: str,
    verbose: bool = False,
    quiet: bool = False
) -> RunLogger:
    """
    Create a logger for a pipeline run.
    
    Args:
        run_id: Unique run identifier
        run_dir: Run directory (logs will be in run_dir/logs/)
        verbose: If True, set console level to DEBUG
        quiet: If True, only show ERROR level on console
        
    Returns:
        Configured RunLogger instance
    """
    log_dir = os.path.join(run_dir, 'logs')
    
    # Determine console log level
    if quiet:
        console_level = logging.ERROR
    elif verbose:
        console_level = logging.DEBUG
    else:
        console_level = logging.INFO
    
    return RunLogger(
        run_id=run_id,
        log_dir=log_dir,
        console_level=console_level,
        file_level=logging.DEBUG
    )


def generate_run_id() -> str:
    """
    Generate a unique run ID based on timestamp.
    
    Returns:
        Run ID string (e.g., 'run_20251029_143022')
    """
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    return f"run_{timestamp}"


def setup_basic_logging(level: int = logging.INFO) -> None:
    """
    Setup basic logging for simple scripts without run context.
    
    Args:
        level: Logging level
    """
    logging.basicConfig(
        level=level,
        format=LOG_FORMAT,
        datefmt=DATE_FORMAT,
        handlers=[
            logging.StreamHandler(sys.stdout)
        ]
    )
