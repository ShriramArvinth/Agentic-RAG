from dataclasses import dataclass
import logging
from enum import Enum
import traceback
from google.cloud import logging as cloud_logging
import os
from concurrent.futures import ThreadPoolExecutor

logging.basicConfig(level=logging.WARNING)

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

def _log_info_sync(info: Info):
    """Internal synchronous logging function for info messages."""
    logger = logging.getLogger(info.module)
    logger.setLevel(logging.INFO)
    
    log_message = f"module={info.module} message=\"{info.message}\""

    try:
        if is_running_in_gcp():
            print("Running in GCP")
            # Google Cloud Logging
            client = cloud_logging.Client()
            cloud_logger = client.logger(info.module)
            cloud_logger.log_text(log_message, severity='INFO')
        else:
            print("Running in Non-GCP")
            # Console Logging
            logger.info(log_message)
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log info: {e}", file=__import__('sys').stderr)

def log_info(info: Info):
    """Non-blocking info logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_info_sync, info)

def _log_debug_sync(debug: Debug):
    """Internal synchronous logging function for debug messages."""
    logger = logging.getLogger(debug.module)
    logger.setLevel(logging.DEBUG)
    
    log_message = f"module={debug.module} message=\"{debug.message}\""

    try:
        if is_running_in_gcp():
            print("Running in GCP")
            # Google Cloud Logging
            client = cloud_logging.Client()
            cloud_logger = client.logger(debug.module)
            cloud_logger.log_text(log_message, severity='DEBUG')
        else:
            print("Running in Non-GCP")
            # Console Logging
            logger.debug(log_message)
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log debug: {e}", file=__import__('sys').stderr)

def log_debug(debug: Debug):
    """Non-blocking debug logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_debug_sync, debug)

def _log_error_sync(error: Error, severity: Severity):
    """Internal synchronous logging function for error messages."""
    logger = logging.getLogger(error.module)
    if severity == Severity.INFO:
        logger.setLevel(logging.INFO)
    elif severity == Severity.WARN:
        logger.setLevel(logging.WARNING)
    elif severity == Severity.ERROR:
        logger.setLevel(logging.ERROR)
    elif severity == Severity.CRITICAL:
        logger.setLevel(logging.CRITICAL)
    
    stack_trace = ''.join(traceback.format_exception(None, error.exception, error.exception.__traceback__))
    log_message = f"module={error.module} code={error.code} description=\"{error.description}\" stack_trace=\"{stack_trace}\""

    try:
        if is_running_in_gcp():
            print("Running in GCP")
            # Google Cloud Logging
            client = cloud_logging.Client()
            cloud_logger = client.logger(error.module)

            if severity == Severity.INFO:
                cloud_logger.log_text(log_message, severity='INFO')
            elif severity == Severity.WARN:
                cloud_logger.log_text(log_message, severity='WARNING')
            elif severity == Severity.ERROR:
                cloud_logger.log_text(log_message, severity='ERROR')
            elif severity == Severity.CRITICAL:
                cloud_logger.log_text(log_message, severity='CRITICAL')
        else:
            print("Running in Non-GCP")
            # Console Logging
            if severity == Severity.INFO:
                logger.info(log_message)
            elif severity == Severity.WARN:
                logger.warning(log_message)
            elif severity == Severity.ERROR:
                logger.error(log_message)
            elif severity == Severity.CRITICAL:
                logger.critical(log_message)
    except Exception as e:
        # Fallback to stderr if logging fails
        print(f"[ERROR] Failed to log error: {e}", file=__import__('sys').stderr)

def log_error(error: Error, severity: Severity):
    """Non-blocking error logging function that executes in a background thread."""
    _LOG_EXECUTOR.submit(_log_error_sync, error, severity)

def is_running_in_gcp():
    return os.getenv('GAE_ENV', '').startswith('standard') or os.getenv('K_SERVICE') is not None