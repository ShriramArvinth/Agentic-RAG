import sys
from pathlib import Path
import json

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'shared_kernel'))
from src.shared_kernel.singleton_store import singleton_config_json, singleton_file_contents
from src.shared_kernel.fetch_configs import initialize_configs, fetch_service_specific_configs

# Load the startup_configs.json as a dict and pass to initialize_configs
startup_config_path = Path(__file__).resolve().parents[1] / 'secrets' / 'startup_configs.json'
with open(startup_config_path, 'r') as f:
    startup_configs_json = json.load(f)

initialize_configs(startup_configs_json)

def test_specific_configs_fetch():
    bucket_name = "tes-configs"
    directory_name = "wld"
    module_name = "orchestrator"
    config_names = [
        "medical knowledge base details",
        "hyde model",
        "hyde query prompt template",
        "condition name",
        "hyde bias"
    ]
    medical_kb_base_info, hyde_model, hyde_query_prompt_template, condition_name, hyde_bias = fetch_service_specific_configs(
        module_name=module_name,
        bucket_name=bucket_name,
        directory_name=directory_name,
        config_names=config_names
    )

    print(f"Medical KB Base Info: {medical_kb_base_info}")
    print(f"Hyde Model: {hyde_model}")
    print(f"Hyde Query Prompt Template: {hyde_query_prompt_template}")
    print(f"Condition Name: {condition_name}")
    print(f"Hyde Bias: {hyde_bias}")

if __name__ == "__main__":
    test_specific_configs_fetch()
    print("Test completed successfully.")