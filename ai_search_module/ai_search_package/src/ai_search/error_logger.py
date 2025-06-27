from dataclasses import dataclass
import logging
from enum import Enum
import traceback
from google.cloud import logging as cloud_logging
from google.oauth2 import service_account
import os
from pathlib import Path

logging.basicConfig(level=logging.WARNING)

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

class Severity(Enum):
    INFO = 'INFO'
    WARN = 'WARN'
    ERROR = 'ERROR'
    CRITICAL = 'CRITICAL'

def log_info(info: Info):
    logger = logging.getLogger(info.module)
    logger.setLevel(logging.INFO)
    
    log_message = f"module={info.module} message=\"{info.message}\""

    if is_running_in_gcp():
        # Google Cloud Logging
        # adjust path to top-level secrets directory
        service_account_file = Path(__file__).parent.parent.parent / "secrets" / "service_account.json"
        creds = service_account.Credentials.from_service_account_file(filename=str(service_account_file))
        client = cloud_logging.Client(
            credentials=creds
        )
        cloud_logger = client.logger(info.module)
        cloud_logger.log_text(log_message, severity='INFO')
    else:
        # Console Logging
        logger.info(log_message)

def log_error(error: Error, severity: Severity):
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


    if is_running_in_gcp():
        # Google Cloud Logging
        # adjust path to top-level secrets directory
        service_account_file = Path(__file__).parent.parent.parent / "secrets" / "service_account.json"
        creds = service_account.Credentials.from_service_account_file(filename=str(service_account_file))
        client = cloud_logging.Client(
            credentials=creds
        )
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
        # Console Logging
        if severity == Severity.INFO:
            logger.info(log_message)
        elif severity == Severity.WARN:
            logger.warning(log_message)
        elif severity == Severity.ERROR:
            logger.error(log_message)
        elif severity == Severity.CRITICAL:
            logger.critical(log_message)

def is_running_in_gcp():
    return os.getenv('GAE_ENV', '').startswith('standard') or os.getenv('K_SERVICE') is not None