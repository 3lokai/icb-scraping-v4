"""Structured JSON logging configuration for ICB Scraping System v4.

This module provides structured JSON logging with context fields for
roaster_id, product_id, and run_id to enable better log aggregation
and analysis in production.

Note: Logger instances created with context fields (via get_logger())
have immutable context. To log with different context values, create
a new logger instance.
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from logging.handlers import TimedRotatingFileHandler
from typing import Any, Dict, Optional


class JSONFormatter(logging.Formatter):
    """Custom JSON formatter for structured logging."""

    def format(self, record: logging.LogRecord) -> str:
        """Format log record as JSON.
        
        Handles JSON serialization errors gracefully by falling back to
        a simple string representation if serialization fails.
        """
        log_data: Dict[str, Any] = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        # Add context fields if present
        if hasattr(record, "roaster_id"):
            log_data["roaster_id"] = record.roaster_id

        if hasattr(record, "product_id"):
            log_data["product_id"] = record.product_id

        if hasattr(record, "run_id"):
            log_data["run_id"] = record.run_id

        # Add exception info if present
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)

        # Add extra fields
        if hasattr(record, "extra_fields"):
            log_data.update(record.extra_fields)

        # Serialize to JSON with error handling
        try:
            return json.dumps(log_data)
        except (TypeError, ValueError) as e:
            # Fallback if JSON serialization fails (e.g., non-serializable objects)
            return json.dumps({
                "timestamp": datetime.utcnow().isoformat() + "Z",
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
                "error": f"JSON serialization failed: {str(e)}",
                "raw_data": str(log_data),
            })


class ContextAdapter(logging.LoggerAdapter):
    """Logger adapter that adds context fields to log records.
    
    Context fields (roaster_id, product_id, run_id) are set at adapter
    creation time and remain immutable. To log with different context,
    create a new adapter instance.
    """
    
    def __init__(
        self,
        logger: logging.Logger,
        roaster_id: Optional[str] = None,
        product_id: Optional[str] = None,
        run_id: Optional[str] = None,
    ):
        """Initialize context adapter.
        
        Args:
            logger: Base logger instance.
            roaster_id: Optional roaster ID for context.
            product_id: Optional product ID for context.
            run_id: Optional run ID for context.
        """
        super().__init__(logger, {})
        self.roaster_id = roaster_id
        self.product_id = product_id
        self.run_id = run_id
    
    def process(self, msg: str, kwargs: Dict[str, Any]) -> tuple:
        """Add context fields to log record."""
        extra = kwargs.setdefault("extra", {})
        if self.roaster_id:
            extra["roaster_id"] = self.roaster_id
        if self.product_id:
            extra["product_id"] = self.product_id
        if self.run_id:
            extra["run_id"] = self.run_id
        return msg, kwargs


def _get_log_directory() -> Path:
    """Get the log directory path.
    
    Checks environment variable ICB_LOG_DIR first, then falls back to
    logs/ directory in project root.
    
    Returns:
        Path to log directory (created if it doesn't exist).
    """
    # Check environment variable first
    env_log_dir = os.getenv("ICB_LOG_DIR")
    if env_log_dir:
        log_dir = Path(env_log_dir)
    else:
        # Default to logs/ in project root
        # Find project root by looking for common markers (pyproject.toml, README.md, etc.)
        current_path = Path(__file__).resolve()
        project_root = current_path
        # Go up from src/utils/logging.py to find project root
        while project_root.parent != project_root:
            if (project_root / "pyproject.toml").exists() or (project_root / "README.md").exists():
                break
            project_root = project_root.parent
        log_dir = project_root / "logs"
    
    # Create directory if it doesn't exist
    log_dir.mkdir(parents=True, exist_ok=True)
    return log_dir


def setup_logging(
    level: Optional[str] = None,
    logger_name: str = "icb_scraping",
    enable_file_logging: bool = True,
) -> logging.Logger:
    """Set up structured JSON logging with console and optional file output.

    Args:
        level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL).
               If None, uses LOG_LEVEL environment variable or defaults to INFO.
        logger_name: Name of the logger instance.
        enable_file_logging: If True, logs are also written to files in the log directory.
                           Defaults to True. Can be disabled by setting ICB_DISABLE_FILE_LOGGING=1.

    Returns:
        Configured logger instance.
        
    Raises:
        ValueError: If an invalid log level is provided.
    """
    # Check if file logging is disabled via environment variable
    if os.getenv("ICB_DISABLE_FILE_LOGGING", "").lower() in ("1", "true", "yes"):
        enable_file_logging = False
    
    # Get log level from environment or use default
    if level is None:
        level = os.getenv("LOG_LEVEL", "INFO").upper()

    # Validate and convert string level to logging constant
    valid_levels = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
    if level not in valid_levels:
        raise ValueError(
            f"Invalid log level '{level}'. Must be one of: {', '.join(valid_levels)}"
        )
    
    numeric_level = getattr(logging, level)

    # Create logger
    logger = logging.getLogger(logger_name)
    logger.setLevel(numeric_level)

    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()

    # Set JSON formatter (shared between console and file handlers)
    json_formatter = JSONFormatter()

    # Create console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(json_formatter)
    logger.addHandler(console_handler)

    # Create file handler if enabled
    if enable_file_logging:
        try:
            log_dir = _get_log_directory()
            log_file = log_dir / "icb_scraping.log"
            
            # Use TimedRotatingFileHandler to rotate logs daily at midnight
            # Keeps 30 days of logs by default
            file_handler = TimedRotatingFileHandler(
                filename=str(log_file),
                when="midnight",
                interval=1,
                backupCount=int(os.getenv("ICB_LOG_BACKUP_COUNT", "30")),
                encoding="utf-8",
            )
            file_handler.setLevel(numeric_level)
            file_handler.setFormatter(json_formatter)
            logger.addHandler(file_handler)
        except (OSError, PermissionError) as e:
            # If file logging fails (e.g., permission denied), log warning and continue
            # with console logging only
            logger.warning(
                f"Failed to set up file logging: {str(e)}. Continuing with console logging only."
            )

    # Prevent propagation to root logger
    logger.propagate = False

    return logger


def get_logger(
    name: Optional[str] = None,
    roaster_id: Optional[str] = None,
    product_id: Optional[str] = None,
    run_id: Optional[str] = None,
) -> logging.Logger:
    """Get a logger instance with optional context fields.
    
    Note: Context fields are immutable once the logger is created. To log
    with different context values, create a new logger instance.

    Args:
        name: Logger name (defaults to 'icb_scraping').
        roaster_id: Optional roaster ID for context (immutable after creation).
        product_id: Optional product ID for context (immutable after creation).
        run_id: Optional run ID for context (immutable after creation).

    Returns:
        Logger instance with context adapter if context fields provided,
        otherwise returns the base logger instance.
        
    Example:
        >>> logger = get_logger(roaster_id="123", run_id="run-456")
        >>> logger.info("Processing products")  # Logs with roaster_id and run_id
        >>> 
        >>> # To log with different context, create a new logger:
        >>> logger2 = get_logger(roaster_id="456", product_id="prod-789")
        >>> logger2.info("Product details")  # Logs with new context
    """
    logger = logging.getLogger(name or "icb_scraping")

    # Create adapter with context fields if any are provided
    if roaster_id or product_id or run_id:
        return ContextAdapter(logger, roaster_id, product_id, run_id)

    return logger


# Initialize default logger on module import
_default_logger = setup_logging()


def get_default_logger() -> logging.Logger:
    """Get the default configured logger instance.

    Returns:
        Default logger instance.
    """
    return _default_logger

