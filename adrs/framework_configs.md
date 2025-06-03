## **Context**

We are building a **production-grade, core framework** designed to process user queries against domain-specific knowledge sources. This framework will operate across multiple **products and subdomains**, necessitating an adaptable and product-agnostic architecture.

The system comprises three core services:

* **Orchestrator**: Handles incoming queries, coordinates with retriever and answer services, enriches queries using prompts.
* **Retriever**: Interfaces with a Weaviate instance to fetch relevant chunks/nodes based on the query.
* **Answer Service**: Uses prompt templates and user queries to generate final responses.

The solution must support **dynamic configuration per product/subdomain** and must remain **scalable, modular, and easily extensible** for future domains.

## **Decision**

We will adopt a **config-driven architecture** that separates static (code-level) and dynamic (runtime) configurations.

### 1. **Config Types**

#### a. **Code-based Configs (Static)**

Stored within the codebase. Includes:

* Retry limits
* Timeout values
* API rate limits
* Weaviate instance config
* Logging configs

#### b. **Runtime Configs (Dynamic via GCP)**

Stored in **Google Cloud Storage (GCS)** buckets, one per product. Each bucket will contain three main folders, one for each service:

* **retriever/**
* **orchestrator/**
* **answer\_service/**

Each folder will contain configuration files relevant to that service for various subdomains of the product.

Each subdomain folder inside these service folders will contain a JSON config file in the following format:

```json
[
    {
        "config_type": "inline",
        "description": "<description of this config>",
        "value": "<actual-value>"
    },
    {
        "config_type": "filename",
        "description": "<description of this config>",
        "value": "prompts/hyde_prompt.txt"
    },
    {
        "config_type": "secret",
        "description": "<description of this config>",
        "value": "gcs secrets manager key"
    }
]
```

* These configs include prompts (query enrichment, Hyde, final templates) which may be prompt templates compatible with LangChain.
* Dependency service credentials.
* Collection metadata (e.g., Weaviate class names).

### 2. **Service Configuration Load**

#### At Application Startup:

* All three services (orchestrator, retriever, answer) will:

  * Read service-level configs from local (code-based) config
  * Load product and service-specific configs from the corresponding GCS bucket folder (e.g., `product_name/retriever/subdomain/`)
  * Cache the relevant values (e.g., API keys, prompt templates)

#### During Request Processing:

* Requests will include a path string: product/subdomain (e.g., tes/wld)
* This string will:

  * Determine which GCS bucket and service folder to read config from
  * Select the appropriate prompt set, including LangChain-compatible prompt templates which vary based on product and subdomain
  * Resolve collection names in Weaviate (in retriever)
  * Determine routing logic and dependencies

### 3. **Product Registration Flow**

* When a new product is onboarded:

  1. Create a GCS bucket named after the product.
  2. Create the three service folders inside the bucket: `retriever/`, `orchestrator/`, and `answer_service/`.
  3. Populate each service folder with subfolders per subdomain, containing JSON config files with inline/secret/filename entries and descriptions.
  4. Add prompt templates compatible with LangChain for query enrichment and final prompt generation.
  5. Add collection and service dependency metadata.
  6. Services auto-load new configs without restart (optional hot-reload mechanism).

### 4. **Followups and Citations Support**

* Citation metadata will be added in the retriever response.
* The answer service will include this in the final output.
* Both citation and follow-up logic will be configurable via prompt templates.

## **Consequences**

### Pros:

* **Highly modular and scalable** across many product domains.
* **Supports runtime customization** without service restarts.
* **Secure and centralized config management** using GCP.
* **Product-agnostic core framework**, enabling shared infrastructure.
* **Clear config documentation via descriptions** ensures easier maintenance.
* **LangChain prompt templates integration** allows flexible and powerful query enrichment and response generation.
* **Separation of configs per service** facilitates easier management and clarity in responsibilities.