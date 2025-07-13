# icliniq-intelli-rag

The intent of this code is to a intelli rag that is agnostic. 

Given a user query 3 strategies are employed.

The query is used as is
The query is expanded using llm
Thq query is enchanced with to generate hypotheical answer

Once each step is completed the relevant chunks are retrieved from vector-db (weaviaate)

The chunks are then combined
Fed into the final LLM and the response it retrieved

The graph (lang graph) is constructed based on the configuration by prod
The bias setttings for each strategy is configurable.
The prompts etc are also configurable.

The system is agnostic, and can be fit into any product using config.
The sytem relies on config for the key settings including prompt templsate and stategey bias weights.

In addition to the answer there are supplementatry features to enchance answers,
followup question generation, chat titles.

The solution supports streaming responses, structured json responses.

---
This is a WIP system. Following cleanups are planned

Based on weaviate connection pooling, handle multiple clients 
Refactor config & logging to separate package
Optimise weaviate using grpc

[Link to the testing UI](https://ai-nonprod.icliniq.com/chat-spike/login)