"""Logger middleware for health monitor service."""
from shared_kernel.error_logger import Error, Severity, log_error, Info, log_info, create_default_trace

class HealthLogger:
    """Logger wrapper for health monitor service."""
    
    @staticmethod
    def info(message: str) -> None:
        """Log info message with automatic trace generation."""
        trace = create_default_trace("health_monitor")
        log_info(
            trace,
            Info(
                module="health_monitor",
                message=message
            )
        )
    
    @staticmethod
    def error(error: Exception, message: str) -> None:
        """Log error message with automatic trace generation."""
        trace = create_default_trace("health_monitor")
        log_error(
            trace,
            Error(
                module="health_monitor",
                code=5000,
                description=message,
                exception=error
            ),
            Severity.ERROR
        )
    
    @staticmethod
    def warning(message: str) -> None:
        """Log warning message with automatic trace generation."""
        trace = create_default_trace("health_monitor")
        log_error(
            trace,
            Error(
                module="health_monitor",
                code=4000,
                description=message,
                exception=Exception(message)
            ),
            Severity.WARN
        )
