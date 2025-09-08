import re
from datetime import datetime
from collections import defaultdict

log_data = """
INFO:serve_graph:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=serve_graph message="Processing query request productSpecialtyKey=tes/weight-loss-drugs question=What are weight loss drugs?"
DEBUG:hypothetical_document_embeddings:trace_id=unknown trace_function=hypothetical_document_embeddings module=hypothetical_document_embeddings message="timestamp=2025-09-08T11:15:16.653Z function=hypothetical_document_embeddings description="Generate hypothetical document using HYDE technique" status=START"
DEBUG:answer_module_init_chat_model:trace_id=unknown trace_function=hypothetical_document_embeddings module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:16.654Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=unknown trace_function=hypothetical_document_embeddings module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:16.657Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku using provider anthropic" status=END"
DEBUG:langchain_answer:trace_id=unknown trace_function=hypothetical_document_embeddings module=langchain_answer message="timestamp=2025-09-08T11:15:16.665Z function=_stream_response description="Streaming response started" status=START"
DEBUG:normal_query:trace_id=unknown trace_function=normal_query module=normal_query message="timestamp=2025-09-08T11:15:16.666Z function=normal_query description="Prepare user query for retrieval" status=START"
DEBUG:normal_query:trace_id=unknown trace_function=normal_query module=normal_query message="timestamp=2025-09-08T11:15:16.666Z function=normal_query description="Successfully prepared user query for retrieval" status=END"
DEBUG:normal_query_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query_retriever message="timestamp=2025-09-08T11:15:16.666Z function=_normal_query_retriever description="Execute retrieval for normal query" status=START"
DEBUG:call_retriever:trace_id=3e9285db-3909-4709-ac14-b7927dfc0723 trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:16.667Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:query_enrichment:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=query_enrichment message="timestamp=2025-09-08T11:15:16.667Z function=query_enrichment description="Enrich user query using LLM for better retrieval" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:16.667Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:16.668Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku using provider anthropic" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:15:16.668Z function=_stream_response description="Streaming response started" status=START"
DEBUG:ai_search_module:trace_id=3e9285db-3909-4709-ac14-b7927dfc0723 trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:16.676Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=082beeb6-be54-4efe-8d19-ec6560f838be trace_function=unknown module=embedding_manager message="Loading embedding model: pubmedbert-base-embeddings from /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models"
INFO:sentence_transformers.SentenceTransformer:Load pretrained SentenceTransformer: /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models/pubmedbert-base-embeddings
INFO:embedding_manager:trace_id=082beeb6-be54-4efe-8d19-ec6560f838be trace_function=unknown module=embedding_manager message="Cached embedding model: pubmedbert-base-embeddings. Cache size: 1"
DEBUG:ai_search_module:trace_id=3e9285db-3909-4709-ac14-b7927dfc0723 trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:17.017Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=3e9285db-3909-4709-ac14-b7927dfc0723 trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:call_retriever:trace_id=3e9285db-3909-4709-ac14-b7927dfc0723 trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:18.843Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:normal_query_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query_retriever message="timestamp=2025-09-08T11:15:18.843Z function=_normal_query_retriever description="Successfully executed retrieval for normal query" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:15:18.854Z function=_stream_response description="Streaming first chunk" status=END"
DEBUG:langchain_answer:trace_id=unknown trace_function=hypothetical_document_embeddings module=langchain_answer message="timestamp=2025-09-08T11:15:18.858Z function=_stream_response description="Streaming first chunk" status=END"
DEBUG:hypothetical_document_embeddings:trace_id=unknown trace_function=hypothetical_document_embeddings module=hypothetical_document_embeddings message="timestamp=2025-09-08T11:15:19.677Z function=hypothetical_document_embeddings description="Successfully generated hypothetical document using HYDE technique" status=END"
DEBUG:hyde_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hyde_retriever message="timestamp=2025-09-08T11:15:19.677Z function=_hyde_retriever description="Execute retrieval for HYDE query" status=START"
DEBUG:call_retriever:trace_id=3a1777c2-f4dc-4413-bc66-4b4eb1bed3ba trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:19.677Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:ai_search_module:trace_id=3a1777c2-f4dc-4413-bc66-4b4eb1bed3ba trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:19.678Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=17dc9cc7-cab4-4b9d-9cd1-333a8c1ab88e trace_function=unknown module=embedding_manager message="Cache hit for embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=3a1777c2-f4dc-4413-bc66-4b4eb1bed3ba trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:19.678Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=3a1777c2-f4dc-4413-bc66-4b4eb1bed3ba trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:call_retriever:trace_id=3a1777c2-f4dc-4413-bc66-4b4eb1bed3ba trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:20.645Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:hyde_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hyde_retriever message="timestamp=2025-09-08T11:15:20.645Z function=_hyde_retriever description="Successfully executed retrieval for HYDE query" status=END"
DEBUG:query_enrichment:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=query_enrichment message="timestamp=2025-09-08T11:15:22.809Z function=query_enrichment description="Successfully enriched query using LLM" status=END"
DEBUG:qe_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=qe_retriever message="timestamp=2025-09-08T11:15:22.809Z function=_qe_retriever description="Execute retrieval for enriched query" status=START"
DEBUG:call_retriever:trace_id=88e538c3-a8f1-4634-87d9-48174fcfe0c7 trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:22.809Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:ai_search_module:trace_id=88e538c3-a8f1-4634-87d9-48174fcfe0c7 trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:22.810Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=eab24457-2cc9-4678-94f0-f3aa6cc60c1a trace_function=unknown module=embedding_manager message="Cache hit for embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=88e538c3-a8f1-4634-87d9-48174fcfe0c7 trace_function=unknown module=ai_search_module message="timestamp=2025-09-08T11:15:22.810Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=88e538c3-a8f1-4634-87d9-48174fcfe0c7 trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:call_retriever:trace_id=88e538c3-a8f1-4634-87d9-48174fcfe0c7 trace_function=unknown module=call_retriever message="timestamp=2025-09-08T11:15:24.215Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:qe_retriever:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=qe_retriever message="timestamp=2025-09-08T11:15:24.215Z function=_qe_retriever description="Successfully executed retrieval for enriched query" status=END"
DEBUG:rerank_chunks_node:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-09-08T11:15:24.247Z function=load_cross_encoder_model description="Loading cross-encoder model from encoder_manager" status=START"
INFO:encoder_manager:trace_id=df1b0baa-05f5-4054-9f87-cb804fdeb555 trace_function=unknown module=encoder_manager message="Loading encoder model: cross-encoder-ms-marco-MiniLM-L-6-v2 from /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models"
INFO:sentence_transformers.cross_encoder.CrossEncoder:Use pytorch device: cpu
Batches:   0%|                         | 0/1 [00:00<?, ?it/s]INFO:encoder_manager:trace_id=df1b0baa-05f5-4054-9f87-cb804fdeb555 trace_function=unknown module=encoder_manager message="Cached encoder model: cross-encoder-ms-marco-MiniLM-L-6-v2. Cache size: 1"
DEBUG:rerank_chunks_node:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-09-08T11:15:24.376Z function=load_cross_encoder_model description="Cross-encoder model loaded from encoder_manager" status=END"
DEBUG:rerank_chunks_node:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-09-08T11:15:24.376Z function=rerank_chunks description="Reranking chunks started" status=START"
Batches: 100%|█████████████████| 1/1 [00:00<00:00,  1.30it/s]
DEBUG:rerank_chunks_node:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-09-08T11:15:25.149Z function=rerank_chunks description="Reranking chunks completed" status=END"
DEBUG:answer_service:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-09-08T11:15:25.164Z function=answer_service description="Generate answer using LLM with retrieved context" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:25.164Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-4-sonnet using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:15:25.165Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-4-sonnet using provider anthropic" status=END"
DEBUG:answer_service:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-09-08T11:15:25.165Z function=answer_service description="Starting to stream answer chunks" status=START"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:15:25.165Z function=_stream_response description="Streaming response started" status=START"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:19.876Z function=_stream_response description="Streaming first chunk" status=END"
DEBUG:answer_service:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-09-08T11:16:19.876Z function=answer_service description="Successfully generated first answer chunk using LLM" status=END"
INFO:answer_service:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="Successfully generated complete answer using LLMWeight loss drugs, also known as anti-obesity medicines, are medications prescribed to individuals who are overweight or obese to help them reduce excess weight and maintain it for a prolonged period. [These drugs are typically recommended for people with a body mass index (BMI) of more than 30 kg/sq.m or for those who have failed to achieve significant weight loss after approximately six months of lifestyle modifications](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

## How Weight Loss Drugs Work

Weight loss drugs operate through different mechanisms to help reduce body weight:

**1. Appetite Suppressants**
[These medications promote weight loss by withholding and reducing the expression of hunger, enabling people to cut down on food intake and reduce calorie consumption. They work through the body's chemical messengers including hormones (ghrelin, insulin, cortisol, and leptin), GLP-1 (glucagon-like peptide 1), and neurotransmitters (serotonin and gamma-aminobutyric acid)](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

**2. Metabolic Modulators**
[These drugs bring forth weight loss by tempering and tuning the body's metabolism, upscaling energy expenditure to force more calories to burn up](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

**3. Fat Absorption Inhibitors**
[This group works by repressing the uptake and processing of dietary fats, obstructing fat molecules from being absorbed in the intestines so they are expelled unabsorbed. For example, Orlistat prevents about 30 percent of dietary fat absorption by inactivating gastrointestinal lipase](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

## Expected Outcomes and Purpose

[The main purpose of weight loss drugs is to help individuals reduce excess weight according to their body mass index and maintain it for a prolonged period. While the amount of extra weight loss can be attributed to approximately less than 5 kg (11 lbs) in one year, this weight loss has contributed to improvements in glycemic control, hypertension, insulin sensitivity, and dyslipidemia in obese patients](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

[The main aim of weight management is to prevent cardiovascular risks and reduce obesity-related morbidity and mortality](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

## Important Considerations

[Several weight loss drugs have been approved by the US FDA, but it is always recommended to consult an expert healthcare professional before taking them. These drugs, when combined with lifestyle and behavior modifications, can help lose excess weight and maintain appropriate weight](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

[As obesity is a chronic condition, pharmacotherapy may be required lifelong, along with physical activities, good nutrition, and behavioral counseling](drug-and-supplements/the-ultimate-guide-to-weight-loss-drugs).

For personalized guidance on which weight loss medication might be appropriate for your specific situation, our healthcare providers can offer comprehensive evaluation and recommendations tailored to your individual health needs."
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.764Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.765Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:29.765Z function=answer_question description="Generating Normal answer with Langchain" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.767Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.767Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:29.767Z function=answer_question description="Generating Normal answer with Langchain" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.770Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=START"
DEBUG:answer_module_init_chat_model:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-09-08T11:16:29.770Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022 using provider anthropic" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:29.770Z function=answer_question description="Generating Normal answer with Langchain" status=START"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:31.261Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:31.269Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"
DEBUG:langchain_answer:trace_id=3e3f7972-276b-4b01-9dc6-d0079610e177 trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-09-08T11:16:31.849Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"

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