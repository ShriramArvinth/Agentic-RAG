#!/usr/bin/env python3
"""
Test script to verify non-blocking logging behavior
"""
import time
import sys
import os

# Add the path to test the error_logger
sys.path.append('/workspaces/icliniq-intelli-rag/answer/src')
sys.path.append('/workspaces/icliniq-intelli-rag/orchestrator/src')
sys.path.append('/workspaces/icliniq-intelli-rag/ai_search_module/src')

def test_non_blocking_behavior():
    """Test that logging doesn't block the main thread"""
    
    print("Testing non-blocking logging behavior...")
    
    # Test with mock classes since google cloud isn't installed
    class MockError:
        def __init__(self, module, code, description, exception):
            self.module = module
            self.code = code
            self.description = description
            self.exception = exception
    
    class MockInfo:
        def __init__(self, module, message):
            self.module = module
            self.message = message
    
    # Mock the google cloud logging to avoid import errors
    import sys
    import types
    
    # Create mock modules
    google_module = types.ModuleType('google')
    google_cloud_module = types.ModuleType('google.cloud')
    google_cloud_logging_module = types.ModuleType('google.cloud.logging')
    google_oauth2_module = types.ModuleType('google.oauth2')
    google_oauth2_service_account_module = types.ModuleType('google.oauth2.service_account')
    
    # Add to sys.modules
    sys.modules['google'] = google_module
    sys.modules['google.cloud'] = google_cloud_logging_module
    sys.modules['google.cloud.logging'] = google_cloud_logging_module
    sys.modules['google.oauth2'] = google_oauth2_module
    sys.modules['google.oauth2.service_account'] = google_oauth2_service_account_module
    
    # Mock the Client class
    class MockClient:
        def logger(self, name):
            return MockLogger()
    
    class MockLogger:
        def log_text(self, message, severity=None):
            time.sleep(0.1)  # Simulate network delay
            print(f"[MOCK LOG] {severity}: {message}")
    
    google_cloud_logging_module.Client = MockClient
    google_oauth2_service_account_module.Credentials = types.ModuleType('Credentials')
    
    # Now test the actual logging modules
    try:
        from model_gateway.error_logger import log_info, log_error, Info, Error, Severity
        
        print("✓ Successfully imported answer/model_gateway error_logger")
        
        # Test timing
        start_time = time.time()
        
        # These should return immediately (non-blocking)
        log_info(MockInfo("test", "This is a test info message"))
        log_error(MockError("test", 500, "This is a test error", Exception("test")), Severity.ERROR)
        
        end_time = time.time()
        execution_time = end_time - start_time
        
        print(f"✓ Logging calls completed in {execution_time:.4f} seconds")
        
        if execution_time < 0.05:  # Should be nearly instantaneous
            print("✓ SUCCESS: Logging is non-blocking!")
        else:
            print("✗ FAIL: Logging appears to be blocking")
        
        # Wait a bit for background threads to complete
        time.sleep(0.5)
        
    except Exception as e:
        print(f"✗ Error testing answer error_logger: {e}")
    
    # Test orchestrator
    try:
        import error_logger as orchestrator_logger
        
        print("✓ Successfully imported orchestrator error_logger")
        
        start_time = time.time()
        orchestrator_logger.log_error(MockError("test", 500, "orchestrator test", Exception("test")), orchestrator_logger.Severity.ERROR)
        end_time = time.time()
        execution_time = end_time - start_time
        
        print(f"✓ Orchestrator logging completed in {execution_time:.4f} seconds")
        
        if execution_time < 0.05:
            print("✓ SUCCESS: Orchestrator logging is non-blocking!")
        else:
            print("✗ FAIL: Orchestrator logging appears to be blocking")
        
    except Exception as e:
        print(f"✗ Error testing orchestrator error_logger: {e}")
    
    print("\nTest completed. Background threads may still be processing...")

if __name__ == "__main__":
    test_non_blocking_behavior()
