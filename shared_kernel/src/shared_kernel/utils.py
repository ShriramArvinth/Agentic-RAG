from datetime import datetime

def execution_time_info(function_name: str, description: str, status: str = "START"):
    """
    Log execution time in logfmt format.
    
    Args:
        function_name: Name of the function being logged
        description: Brief description of the operation
        status: Status of the operation (START, END, END-EXCEPTION)
    """
    now = datetime.now()
    timestamp = now.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    return f"timestamp={timestamp} function={function_name} description=\"{description}\" status={status}"
