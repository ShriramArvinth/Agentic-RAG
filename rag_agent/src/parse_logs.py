import re
from datetime import datetime
from collections import defaultdict

# paste log string here
log_data = """

"""

# Regular expression to extract relevant fields
log_pattern = re.compile(
    r'module=(?P<module>[^ ]+).*?message="timestamp=(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z)\s+function=(?P<function>[^ ]+)\s+description="(?P<description>[^"]*)"\s+status=(?P<status>START|END)"'
)

# Define relevant modules for transformation and retrieval
transformation_modules = ["query_enrichment", "normal_query", "hypothetical_document_embeddings"]
retrieval_modules = ["qe_retriever", "normal_query_retriever", "hyde_retriever"]

# Parse logs into a list of dictionaries, filtering for relevant modules
parsed_logs = []
for line_number, line in enumerate(log_data.splitlines(), 1):
    if not line.strip() or line.startswith("____"):  # Skip empty lines or separators
        continue
    match = log_pattern.search(line)
    if match:
        entry = match.groupdict()
        # Only include specified modules
        if entry["module"] in transformation_modules + retrieval_modules:
            try:
                entry["timestamp"] = datetime.strptime(entry["timestamp"], "%Y-%m-%dT%H:%M:%S.%fZ")
                parsed_logs.append(entry)
            except ValueError:
                print(f"Warning: Invalid timestamp format in line {line_number}: {line}")
    # Silently ignore irrelevant or malformed log entries

# Group by (module, function) and track START and END times
log_timings = defaultdict(dict)
for log in parsed_logs:
    key = (log["module"], log["function"])
    status = log["status"]
    if status == "START":
        log_timings[key]["start"] = log["timestamp"]
    elif status == "END":
        log_timings[key]["end"] = log["timestamp"]

# Define module name mapping for minimalistic output
module_mapping = {
    "query_enrichment": "qe",
    "normal_query": "normal",
    "hypothetical_document_embeddings": "hyde",
    "qe_retriever": "qe",
    "normal_query_retriever": "normal",
    "hyde_retriever": "hyde"
}

# Check for modules with missing START or END entries
for (module, function), times in log_timings.items():
    if module in transformation_modules + retrieval_modules:
        if "start" not in times or "end" not in times:
            missing = "START" if "start" not in times else "END"
            print(f"Warning: Missing {missing} log for module: {module}, function: {function}")

# Output minimalistic view
print("transformation:")
for module in transformation_modules:
    for (log_module, log_function), times in sorted(log_timings.items()):
        if log_module == module and "start" in times and "end" in times:
            short_name = module_mapping.get(log_module, log_module)
            start_time = times["start"].strftime("%H:%M:%S.%f")[:-4]  # HH:MM:SS.ss
            end_time = times["end"].strftime("%H:%M:%S.%f")[:-4]
            print(f"{short_name} start {start_time}")
            print(f"{short_name} end {end_time}")
print("\n--------------------------------------------------\n")
print("retrieval:")
for module in retrieval_modules:
    for (log_module, log_function), times in sorted(log_timings.items()):
        if log_module == module and "start" in times and "end" in times:
            short_name = module_mapping.get(log_module, log_module)
            start_time = times["start"].strftime("%H:%M:%S.%f")[:-4]  # HH:MM:SS.ss
            end_time = times["end"].strftime("%H:%M:%S.%f")[:-4]
            print(f"{short_name} start {start_time}")
            print(f"{short_name} end {end_time}")