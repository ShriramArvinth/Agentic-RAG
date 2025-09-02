import re
from datetime import datetime
from collections import defaultdict

log_data = """
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/aggregate.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/base.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/base_search.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/batch_delete.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/batch.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/search_get.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/generative.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/properties.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/google/protobuf/runtime_version.py:98: UserWarning: Protobuf gencode version 5.29.0 is exactly one major version older than the runtime version 6.31.1 at v1/tenants.proto. Please update the gencode to avoid compatibility violations in the next runtime release.
  warnings.warn(
INFO:numexpr.utils:NumExpr defaulting to 16 threads.
INFO:encoder_manager:trace_id=8c5bdbe8-e524-4795-9bae-9b9695a40d55 trace_function=unknown module=encoder_manager message="EncoderManager singleton initialized"
INFO:embedding_manager:trace_id=31282d7f-c926-481c-9351-ef553ec30d6d trace_function=unknown module=embedding_manager message="EmbeddingManager singleton initialized"
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/websockets/legacy/__init__.py:6: DeprecationWarning: websockets.legacy is deprecated; see https://websockets.readthedocs.io/en/stable/howto/upgrade.html for upgrade instructions
  warnings.warn(  # deprecated in 14.0 - 2024-11-09
/home/icliniq/Projects/icliniq-intelli-rag/rag_agent/.venv/lib/python3.11/site-packages/uvicorn/protocols/websockets/websockets_impl.py:17: DeprecationWarning: websockets.server.WebSocketServerProtocol is deprecated
  from websockets.server import WebSocketServerProtocol
INFO:     Started server process [897585]
INFO:     Waiting for application startup.
INFO:fetch_configs:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=fetch_configs message="Starting configuration initialization"
Downloaded breast_cancer/configs.json to ../config_buckets/tes-configs/breast_cancer/configs.json.
Downloaded breast_cancer/orchestrator/final_step_system_prompt.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/final_step_system_prompt.txt.
Downloaded breast_cancer/orchestrator/final_step_user_prompt_w_context.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/final_step_user_prompt_w_context.txt.
Downloaded breast_cancer/orchestrator/final_step_user_prompt_wo_context.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/final_step_user_prompt_wo_context.txt.
Downloaded breast_cancer/orchestrator/followup_system_prompt.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/followup_system_prompt.txt.
Downloaded breast_cancer/orchestrator/hyde_template.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/hyde_template.txt.
Downloaded breast_cancer/orchestrator/kb_base_info.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/kb_base_info.txt.
Downloaded breast_cancer/orchestrator/qe_template.txt to ../config_buckets/tes-configs/breast_cancer/orchestrator/qe_template.txt.
Downloaded epilepsy_and_seizures/configs.json to ../config_buckets/tes-configs/epilepsy_and_seizures/configs.json.
Downloaded epilepsy_and_seizures/orchestrator/final_step_system_prompt.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/final_step_system_prompt.txt.
Downloaded epilepsy_and_seizures/orchestrator/final_step_user_prompt_w_context.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/final_step_user_prompt_w_context.txt.
Downloaded epilepsy_and_seizures/orchestrator/final_step_user_prompt_wo_context.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/final_step_user_prompt_wo_context.txt.
Downloaded epilepsy_and_seizures/orchestrator/followup_system_prompt.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/followup_system_prompt.txt.
Downloaded epilepsy_and_seizures/orchestrator/hyde_template.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/hyde_template.txt.
Downloaded epilepsy_and_seizures/orchestrator/kb_base_info.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/kb_base_info.txt.
Downloaded epilepsy_and_seizures/orchestrator/qe_template.txt to ../config_buckets/tes-configs/epilepsy_and_seizures/orchestrator/qe_template.txt.
Downloaded hiv_aids/configs.json to ../config_buckets/tes-configs/hiv_aids/configs.json.
Downloaded hiv_aids/orchestrator/final_step_system_prompt.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/final_step_system_prompt.txt.
Downloaded hiv_aids/orchestrator/final_step_user_prompt_w_context.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/final_step_user_prompt_w_context.txt.
Downloaded hiv_aids/orchestrator/final_step_user_prompt_wo_context.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/final_step_user_prompt_wo_context.txt.
Downloaded hiv_aids/orchestrator/followup_system_prompt.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/followup_system_prompt.txt.
Downloaded hiv_aids/orchestrator/hyde_template.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/hyde_template.txt.
Downloaded hiv_aids/orchestrator/kb_base_info.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/kb_base_info.txt.
Downloaded hiv_aids/orchestrator/qe_template.txt to ../config_buckets/tes-configs/hiv_aids/orchestrator/qe_template.txt.
Downloaded t1d/configs.json to ../config_buckets/tes-configs/t1d/configs.json.
Downloaded t1d/orchestrator/final_step_system_prompt.txt to ../config_buckets/tes-configs/t1d/orchestrator/final_step_system_prompt.txt.
Downloaded t1d/orchestrator/final_step_user_prompt_w_context.txt to ../config_buckets/tes-configs/t1d/orchestrator/final_step_user_prompt_w_context.txt.
Downloaded t1d/orchestrator/final_step_user_prompt_wo_context.txt to ../config_buckets/tes-configs/t1d/orchestrator/final_step_user_prompt_wo_context.txt.
Downloaded t1d/orchestrator/followup_system_prompt.txt to ../config_buckets/tes-configs/t1d/orchestrator/followup_system_prompt.txt.
Downloaded t1d/orchestrator/hyde_template.txt to ../config_buckets/tes-configs/t1d/orchestrator/hyde_template.txt.
Downloaded t1d/orchestrator/kb_base_info.txt to ../config_buckets/tes-configs/t1d/orchestrator/kb_base_info.txt.
Downloaded t1d/orchestrator/qe_template.txt to ../config_buckets/tes-configs/t1d/orchestrator/qe_template.txt.
Failed to download t1d/test_dataset/ due to exception: [Errno 21] Is a directory: '../config_buckets/tes-configs/t1d/test_dataset/'
Downloaded t1d/test_dataset/T1D_10_sample.csv to ../config_buckets/tes-configs/t1d/test_dataset/T1D_10_sample.csv.
Downloaded wld/configs.json to ../config_buckets/tes-configs/wld/configs.json.
Downloaded wld/orchestrator/final_step_system_prompt.txt to ../config_buckets/tes-configs/wld/orchestrator/final_step_system_prompt.txt.
Downloaded wld/orchestrator/final_step_user_prompt_w_context.txt to ../config_buckets/tes-configs/wld/orchestrator/final_step_user_prompt_w_context.txt.
Downloaded wld/orchestrator/final_step_user_prompt_wo_context.txt to ../config_buckets/tes-configs/wld/orchestrator/final_step_user_prompt_wo_context.txt.
Downloaded wld/orchestrator/followup_system_prompt.txt to ../config_buckets/tes-configs/wld/orchestrator/followup_system_prompt.txt.
Downloaded wld/orchestrator/hyde_template.txt to ../config_buckets/tes-configs/wld/orchestrator/hyde_template.txt.
Downloaded wld/orchestrator/kb_base_info.txt to ../config_buckets/tes-configs/wld/orchestrator/kb_base_info.txt.
Downloaded wld/orchestrator/qe_template.txt to ../config_buckets/tes-configs/wld/orchestrator/qe_template.txt.
Failed to download wld/test_dataset/ due to exception: [Errno 21] Is a directory: '../config_buckets/tes-configs/wld/test_dataset/'
Downloaded wld/test_dataset/WLD_10.csv to ../config_buckets/tes-configs/wld/test_dataset/WLD_10.csv.
Downloaded wld/test_dataset/Wld_evaluation.csv to ../config_buckets/tes-configs/wld/test_dataset/Wld_evaluation.csv.
configs and file contents initialized successfully.
INFO:orchestrator:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=orchestrator message="Query enrichment HYDE RAG graph compiled and stored for config: tes-configs/wld"
INFO:orchestrator:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=orchestrator message="Query enrichment HYDE RAG graph compiled and stored for config: tes-configs/t1d"
INFO:orchestrator:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=orchestrator message="Query enrichment HYDE RAG graph compiled and stored for config: tes-configs/epilepsy_and_seizures"
INFO:orchestrator:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=orchestrator message="All graphs compiled and stored in singleton_subdomain_graphs."
INFO:httpx:HTTP Request: GET http://35.202.131.76:8080/v1/.well-known/openid-configuration "HTTP/1.1 404 Not Found"
INFO:httpx:HTTP Request: GET http://35.202.131.76:8080/v1/meta "HTTP/1.1 200 OK"
INFO:httpx:HTTP Request: GET https://pypi.org/pypi/weaviate-client/json "HTTP/1.1 200 OK"
INFO:     Application startup complete.
INFO:retriever_logic:trace_id=2bcc253a-14d7-4dc2-9cfb-0d37be9272be trace_function=unknown module=retriever_logic message="Weaviate client initialized and connected successfully"
INFO:serve_graph:trace_id=bde2bed8-d82a-4670-b8a2-22d4450fa857 trace_function=lifespan_startup module=serve_graph message="Orchestrator service initialized successfully"
INFO:     Uvicorn running on http://0.0.0.0:8001 (Press CTRL+C to quit)
INFO:     127.0.0.1:38524 - "POST /query HTTP/1.1" 200 OK
INFO:serve_graph:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=serve_graph message="Processing query request for productSpecialtyKey: tes/weight-loss-drugs"
DEBUG:hypothetical_document_embeddings:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hypothetical_document_embeddings message="timestamp=2025-08-08T14:35:55.885Z function=hypothetical_document_embeddings description="Generate hypothetical document using HYDE technique" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:35:55.886Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:35:56.004Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022" status=END"
DEBUG:hypothetical_document_embeddings:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hypothetical_document_embeddings message="timestamp=2025-08-08T14:35:56.004Z function=hypothetical_document_embeddings description="Successfully generated hypothetical document using HYDE technique" status=END"
DEBUG:hyde_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hyde_retriever message="timestamp=2025-08-08T14:35:56.004Z function=_hyde_retriever description="Execute retrieval for HYDE query" status=START"
DEBUG:call_retriever:trace_id=b8395589-4ef0-4d3b-9c1c-a2f4562fbf6c trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:35:56.004Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:normal_query:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query message="timestamp=2025-08-08T14:35:56.004Z function=normal_query description="Prepare user query for retrieval" status=START"
DEBUG:normal_query:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query message="timestamp=2025-08-08T14:35:56.004Z function=normal_query description="Successfully prepared user query for retrieval" status=END"
DEBUG:normal_query_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query_retriever message="timestamp=2025-08-08T14:35:56.004Z function=_normal_query_retriever description="Execute retrieval for normal query" status=START"
DEBUG:call_retriever:trace_id=f8379cf4-0507-4acc-a20c-315a5035724a trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:35:56.004Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:query_enrichment:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=query_enrichment message="timestamp=2025-08-08T14:35:56.004Z function=query_enrichment description="Enrich user query using LLM for better retrieval" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:35:56.004Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:35:56.005Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022" status=END"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:35:56.005Z function=_stream_response description="Streaming response started" status=START"
INFO:httpx:HTTP Request: POST https://api.anthropic.com/v1/messages "HTTP/1.1 200 OK"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:35:57.055Z function=_stream_response description="Streaming first chunk" status=END"
DEBUG:query_enrichment:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=query_enrichment message="timestamp=2025-08-08T14:36:00.150Z function=query_enrichment description="Successfully enriched query using LLM" status=END"
DEBUG:qe_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=qe_retriever message="timestamp=2025-08-08T14:36:00.150Z function=_qe_retriever description="Execute retrieval for enriched query" status=START"
DEBUG:call_retriever:trace_id=11e190e9-7e62-4723-93f9-18a80fd3f899 trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:36:00.150Z function=call_retriever description="Retrieve chunks from AI search service" status=START"
DEBUG:ai_search_module:trace_id=b8395589-4ef0-4d3b-9c1c-a2f4562fbf6c trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.151Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=5b25049b-ac49-44ae-aa8b-23769ca9235e trace_function=unknown module=embedding_manager message="Loading embedding model: pubmedbert-base-embeddings from /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models"
INFO:sentence_transformers.SentenceTransformer:Load pretrained SentenceTransformer: /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models/pubmedbert-base-embeddings
INFO:embedding_manager:trace_id=5b25049b-ac49-44ae-aa8b-23769ca9235e trace_function=unknown module=embedding_manager message="Cached embedding model: pubmedbert-base-embeddings. Cache size: 1"
DEBUG:ai_search_module:trace_id=b8395589-4ef0-4d3b-9c1c-a2f4562fbf6c trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.261Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=b8395589-4ef0-4d3b-9c1c-a2f4562fbf6c trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=f8379cf4-0507-4acc-a20c-315a5035724a trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.505Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=6095abf9-a9c2-47a3-a901-d9e0760c0a62 trace_function=unknown module=embedding_manager message="Cache hit for embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=f8379cf4-0507-4acc-a20c-315a5035724a trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.505Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=f8379cf4-0507-4acc-a20c-315a5035724a trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=11e190e9-7e62-4723-93f9-18a80fd3f899 trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.511Z function=get_retriever description="get the embedding model" status=START"
INFO:embedding_manager:trace_id=67aa7168-ae34-4038-bd5f-7802224de766 trace_function=unknown module=embedding_manager message="Cache hit for embedding model: pubmedbert-base-embeddings"
DEBUG:ai_search_module:trace_id=11e190e9-7e62-4723-93f9-18a80fd3f899 trace_function=unknown module=ai_search_module message="timestamp=2025-08-08T14:36:00.512Z function=get_retriever description="Successfully retrieved the embedding model" status=END"
INFO:retrieve_get_retriever:trace_id=11e190e9-7e62-4723-93f9-18a80fd3f899 trace_function=unknown module=retrieve_get_retriever message="Retriever created with cached embedding model: pubmedbert-base-embeddings"
DEBUG:call_retriever:trace_id=b8395589-4ef0-4d3b-9c1c-a2f4562fbf6c trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:36:01.411Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:hyde_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=hyde_retriever message="timestamp=2025-08-08T14:36:01.411Z function=_hyde_retriever description="Successfully executed retrieval for HYDE query" status=END"
DEBUG:call_retriever:trace_id=f8379cf4-0507-4acc-a20c-315a5035724a trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:36:01.696Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:normal_query_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=normal_query_retriever message="timestamp=2025-08-08T14:36:01.697Z function=_normal_query_retriever description="Successfully executed retrieval for normal query" status=END"
DEBUG:call_retriever:trace_id=11e190e9-7e62-4723-93f9-18a80fd3f899 trace_function=unknown module=call_retriever message="timestamp=2025-08-08T14:36:01.697Z function=call_retriever description="Successfully retrieved and deserialized chunks" status=END"
DEBUG:qe_retriever:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=qe_retriever message="timestamp=2025-08-08T14:36:01.697Z function=_qe_retriever description="Successfully executed retrieval for enriched query" status=END"
DEBUG:rerank_chunks_node:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-08-08T14:36:01.702Z function=load_cross_encoder_model description="Loading cross-encoder model from encoder_manager" status=START"
INFO:encoder_manager:trace_id=d9c8c94f-f659-4f40-b886-a0d5f6a53ed5 trace_function=unknown module=encoder_manager message="Loading encoder model: cross-encoder-ms-marco-MiniLM-L-6-v2 from /home/icliniq/Projects/icliniq-intelli-rag/rag_agent/models"
INFO:sentence_transformers.cross_encoder.CrossEncoder:Use pytorch device: cpu
Batches:   0%|                                       | 0/1 [00:00<?, ?it/s]INFO:encoder_manager:trace_id=d9c8c94f-f659-4f40-b886-a0d5f6a53ed5 trace_function=unknown module=encoder_manager message="Cached encoder model: cross-encoder-ms-marco-MiniLM-L-6-v2. Cache size: 1"
DEBUG:rerank_chunks_node:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-08-08T14:36:01.749Z function=load_cross_encoder_model description="Cross-encoder model loaded from encoder_manager" status=END"
DEBUG:rerank_chunks_node:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-08-08T14:36:01.749Z function=rerank_chunks description="Reranking chunks started" status=START"
Batches: 100%|███████████████████████████████| 1/1 [00:00<00:00,  1.97it/s]
DEBUG:rerank_chunks_node:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=rerank_chunks_node message="timestamp=2025-08-08T14:36:02.258Z function=rerank_chunks description="Reranking chunks completed" status=END"
DEBUG:answer_service:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-08-08T14:36:02.260Z function=answer_service description="Generate answer using LLM with retrieved context" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:02.260Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-sonnet-4-20250514" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:02.260Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-sonnet-4-20250514" status=END"
DEBUG:answer_service:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-08-08T14:36:02.260Z function=answer_service description="Starting to stream answer chunks" status=START"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:02.260Z function=_stream_response description="Streaming response started" status=START"
INFO:httpx:HTTP Request: POST https://api.anthropic.com/v1/messages "HTTP/1.1 200 OK"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:03.475Z function=_stream_response description="Streaming first chunk" status=END"
DEBUG:answer_service:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_service message="timestamp=2025-08-08T14:36:03.475Z function=answer_service description="Successfully generated first answer chunk using LLM" status=END"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.359Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.361Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.363Z function=get_langchain_chat_model description="Initializing configurable chat model with claude-3-5-haiku-20241022" status=START"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.364Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022" status=END"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.365Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022" status=END"
DEBUG:answer_module_init_chat_model:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=answer_module_init_chat_model message="timestamp=2025-08-08T14:36:13.367Z function=get_langchain_chat_model description="Successfully initialized configurable chat model with claude-3-5-haiku-20241022" status=END"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:13.368Z function=answer_question description="Generating Normal answer with Langchain" status=START"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:13.368Z function=answer_question description="Generating Normal answer with Langchain" status=START"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:13.369Z function=answer_question description="Generating Normal answer with Langchain" status=START"
INFO:httpx:HTTP Request: POST https://api.anthropic.com/v1/messages "HTTP/1.1 200 OK"
INFO:httpx:HTTP Request: POST https://api.anthropic.com/v1/messages "HTTP/1.1 200 OK"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:14.679Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:14.680Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"
INFO:httpx:HTTP Request: POST https://api.anthropic.com/v1/messages "HTTP/1.1 200 OK"
DEBUG:langchain_answer:trace_id=9b808a71-6ff4-4405-9e29-f5022e2d4aac trace_endpoint=/query trace_productSpecialtyKey=tes/weight-loss-drugs module=langchain_answer message="timestamp=2025-08-08T14:36:15.405Z function=answer_question description="Generated Normal answer with Langchain ended" status=END"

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