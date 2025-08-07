from dataclasses import dataclass
import logging
from enum import Enum
import traceback
from google.cloud import logging as cloud_logging
import os
import uuid
from concurrent.futures import ThreadPoolExecutor

logging.basicConfig(level=logging.INFO)

# Thread pool for non-blocking logging operations
_LOG_EXECUTOR = ThreadPoolExecutor(max_workers=2, thread_name_prefix="log-worker")

def shutdown_logger(wait=True, timeout=30):
    """
    Gracefully shutdown the logging thread pool.
    
    Args:
        wait (bool): Whether to wait for pending logs to complete
        timeout (int): Maximum seconds to wait for completion
    """
    global _LOG_EXECUTOR
    if _LOG_EXECUTOR:
        _LOG_EXECUTOR.shutdown(wait=wait, timeout=timeout)

def create_default_trace(function_name: str = "unknown") -> dict:
    """
    Create a default trace dictionary for cases where trace is not provided.
    This is a temporary helper during the transition period.
    """
    return {"id": str(uuid.uuid4()), "function": function_name}

@dataclass
class Error:
    module: str
    code: int
    description: str
    exception: Exception

@dataclass
class Info:
    module: str
    message: str

@dataclass
class Debug:
    module: str
    message: str

class Severity(Enum):
    DEBUG = 'DEBUG'
    INFO = 'INFO'
    WARN = 'WARN'
    ERROR = 'ERROR'
    CRITICAL = 'CRITICAL'

def _log_info_sync(trace: dict, info: Info):
    """Internal synchronous logging function for info messages."""
    logger = logging.getLogger(info.module)
    
    # Format trace information
    trace_parts = []
    if 'id' not in trace:
        raise ValueError("Trace dictionary must contain mandatory 'id' key")
    
    for key, value in trace.items():
        trace_parts.append(f"trace_{key}={value}")
    
    trace_str = " ".join(trace_parts)
    log_message = f"{trace_str} module={info.module} message=\"{info.message}\""

    try:
        if is_running_in_gcp():
            # Google Cloud Logging - respect local logging level
            if logger.isEnabledFor(logging.INFO):
                client = cloud_logging.Client()
                cloud_logger = client.logger(info.module)
                cloud_logger.log_text(log_message, severity='INFO')
        else:
            # Console Logging
            logger.info(log_message)
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log info: {e}", file=__import__('sys').stderr)

def log_info(trace: dict, info: Info):
    """Non-blocking info logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_info_sync, trace, info)

def _log_debug_sync(trace: dict, debug: Debug):
    """Internal synchronous logging function for debug messages."""
    logger = logging.getLogger(debug.module)
    # Format trace information
    trace_parts = []
    if 'id' not in trace:
        raise ValueError("Trace dictionary must contain mandatory 'id' key")
    for key, value in trace.items():
        trace_parts.append(f"trace_{key}={value}")
    trace_str = " ".join(trace_parts)
    log_message = f"{trace_str} module={debug.module} message=\"{debug.message}\""

    try:
        if is_running_in_gcp():
            # Google Cloud Logging - respect local logging level
            if logger.isEnabledFor(logging.DEBUG):
                client = cloud_logging.Client()
                cloud_logger = client.logger(debug.module)
                cloud_logger.log_text(log_message, severity='DEBUG')
        else:
            # Check LOG_LEVEL env variable
            log_level_env = os.getenv("LOG_LEVEL", "INFO").upper()
            if log_level_env == "DEBUG":
                logger.setLevel(logging.DEBUG)
                logger.debug(log_message)
            # If not debug, do not log debug messages to console
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log debug: {e}", file=__import__('sys').stderr)

def log_debug(trace: dict, debug: Debug):
    """Non-blocking debug logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_debug_sync, trace, debug)

def _log_error_sync(trace: dict, error: Error, severity: Severity):
    """Internal synchronous logging function for error messages."""
    logger = logging.getLogger(error.module)
    
    log_message = _format_error_message(trace, error)

    try:
        if is_running_in_gcp():
            # Google Cloud Logging - respect local logging level
            severity_level = _get_logging_level(severity)
            if logger.isEnabledFor(severity_level):
                client = cloud_logging.Client()
                cloud_logger = client.logger(error.module)
                _log_to_cloud(cloud_logger, log_message, severity)
        else:
            # Console Logging
            log_func = getattr(logger, severity.value.lower())
            log_func(log_message)
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log error: {e}", file=__import__('sys').stderr)

def log_error(trace: dict, error: Error, severity: Severity):
    """Non-blocking error logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_error_sync, trace, error, severity)

def _get_logging_level(severity: Severity):
    """Convert Severity enum to logging level."""
    mapping = {
        Severity.DEBUG: logging.DEBUG,
        Severity.INFO: logging.INFO,
        Severity.WARN: logging.WARNING,
        Severity.ERROR: logging.ERROR,
        Severity.CRITICAL: logging.CRITICAL
    }
    return mapping[severity]

def _log_to_cloud(cloud_logger, log_message: str, severity: Severity):
    """Handle Google Cloud logging with proper severity."""
    severity_mapping = {
        Severity.DEBUG: 'DEBUG',
        Severity.INFO: 'INFO',
        Severity.WARN: 'WARNING',
        Severity.ERROR: 'ERROR',
        Severity.CRITICAL: 'CRITICAL'
    }
    cloud_logger.log_text(log_message, severity=severity_mapping[severity])

def _format_error_message(trace: dict, error: Error) -> str:
    """Format error message with stack trace."""
    # Format trace information
    trace_parts = []
    if 'id' not in trace:
        raise ValueError("Trace dictionary must contain mandatory 'id' key")
    
    for key, value in trace.items():
        trace_parts.append(f"trace_{key}={value}")
    
    trace_str = " ".join(trace_parts)
    
    stack_trace = ''.join(traceback.format_exception(None, error.exception, error.exception.__traceback__))
    return f"{trace_str} module={error.module} code={error.code} description=\"{error.description}\" stack_trace=\"{stack_trace}\""

def is_running_in_gcp():
    return os.getenv('GAE_ENV', '').startswith('standard') or os.getenv('K_SERVICE') is not None