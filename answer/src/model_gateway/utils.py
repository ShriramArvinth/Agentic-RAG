from datetime import datetime

def log_execution_time(function_name: str, description: str, status: str = "START"):
    """
    Log execution time in logfmt format.
    
    Args:
        function_name: Name of the function being logged
        description: Brief description of the operation
        status: Status of the operation (START, END, END-EXCEPTION)
    """
    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    print(f"timestamp={timestamp} function={function_name} description=\"{description}\" status={status}")


def log_start(function_name: str, description: str):
    """Log the start of a function execution."""
    log_execution_time(function_name, description, "START")


def log_end(function_name: str, description: str):
    """Log the successful end of a function execution."""
    log_execution_time(function_name, description, "END")


def log_exception(function_name: str, description: str):
    """Log the exception end of a function execution."""
    log_execution_time(function_name, description, "END-EXCEPTION")
