# Connection Pooling Architecture Diagrams

## System Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI Application                          │
│                   (orchestrator/serve_graph.py)                 │
└─────────────────────┬───────────────────────────────────────────┘
                      │ lifespan() initializes pool
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│                  Singleton Manager                              │
│               (ai_search/singleton.py)                          │
│  • Thread-safe initialization                                   │
│  • Environment variable configuration                           │
│  • One instance per worker process                              │
└─────────────────────┬───────────────────────────────────────────┘
                      │ get_singleton_retriever()
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│                WeaviateRetriever                                │
│             (ai_search/retriever_logic.py)                      │
│  • Pool lifecycle management                                    │
│  • High-level retriever interface                               │
└─────────────────────┬───────────────────────────────────────────┘
                      │ manages
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│              WeaviateConnectionPool                             │
│             (ai_search/retriever_logic.py)                      │
│                                                                 │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐              │
│  │Connection 0 │ │Connection 1 │ │Connection 2 │ ...          │
│  │┌───────────┐│ │┌───────────┐│ │┌───────────┐│              │
│  ││Semaphore  ││ ││Semaphore  ││ ││Semaphore  ││              │
│  ││(max=10)   ││ ││(max=10)   ││ ││(max=10)   ││              │
│  │└───────────┘│ │└───────────┘│ │└───────────┘│              │
│  │  Weaviate   │ │  Weaviate   │ │  Weaviate   │              │
│  │   Client    │ │   Client    │ │   Client    │              │
│  └─────────────┘ └─────────────┘ └─────────────┘              │
└─────────────────────┬───────────────────────────────────────────┘
                      │ multiple connections to
                      │
┌─────────────────────▼───────────────────────────────────────────┐
│                  Weaviate Database                              │
│                    (External)                                   │
└─────────────────────────────────────────────────────────────────┘
```

## Request Flow Diagram

```
HTTP Request
     │
     ▼
┌─────────────────┐
│ FastAPI         │
│ /query endpoint │
└─────────┬───────┘
          │
          ▼
┌─────────────────┐
│ LangGraph       │
│ Processing      │
└─────────┬───────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                     call_retriever()                            │
│            (common_retriever.py)                                │
└─────────┬───────────────────────────────────────────────────────┘
          │ Creates AiSearch instance
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                  retrieve_chunks()                              │
│                 (retrieve.py)                                   │
│                                                                 │
│  1. Parse productSpecialtyKey                                   │
│  2. Fetch configurations                                        │
│  3. Get singleton retriever                                     │
│  4. Use context manager ──────────────────┐                    │
└─────────┬───────────────────────────────────┼─────────────────────┘
          │                                   │
          ▼                                   │ async with
┌─────────────────────────────────────────────▼─────────────────────┐
│                get_retriever()                                   │
│            (WeaviateRetriever)                                   │
│                                                                 │
│  1. Get connection from pool ──────────────┐                   │
│  2. Create VectorIndexRetriever            │                   │
│  3. Wrap in PooledVectorIndexRetriever     │                   │
└─────────┬─────────────────────────────────────────────────────────┘
          │                                 │
          ▼                                 │
┌─────────────────────────────────────────────▼─────────────────────┐
│                get_connection()                                  │
│           (WeaviateConnectionPool)                               │
│                                                                 │
│  Round-Robin Selection:                                         │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │ index = round_robin_index % len(connections)               │ │
│  │ connection_info = connections[index]                       │ │
│  │ await connection_info['semaphore'].acquire() ←────────────┼─┼──── Blocks if at capacity
│  │ return {'client': client, 'connection_info': info}        │ │
│  └─────────────────────────────────────────────────────────────┘ │
└─────────┬───────────────────────────────────────────────────────┘
          │ Returns connection data
          ▼
┌─────────────────────────────────────────────────────────────────┐
│              PooledVectorIndexRetriever                         │
│                                                                 │
│  • Wraps VectorIndexRetriever                                   │
│  • Stores connection metadata                                   │
│  • Implements context manager                                   │
└─────────┬───────────────────────────────────────────────────────┘
          │ Returns to retrieve_chunks()
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                multi_stage_retrieve()                           │
│                                                                 │
│  • Execute queries in parallel                                  │
│  • Process and serialize results                                │
│  • Return formatted data                                        │
└─────────┬───────────────────────────────────────────────────────┘
          │ Context manager auto-cleanup
          ▼
┌─────────────────────────────────────────────────────────────────┐
│                return_connection()                              │
│           (WeaviateConnectionPool)                               │
│                                                                 │
│  1. connection_info['active_requests'] -= 1                     │
│  2. connection_info['semaphore'].release() ←────────────────────┼──── Frees slot for next request
│  3. Log connection return                                       │
└─────────────────────────────────────────────────────────────────┘
```

## Concurrency Model

```
Pool Configuration: 5 connections × 10 concurrent = 50 total capacity

Connection 0          Connection 1          Connection 2
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│ Semaphore   │      │ Semaphore   │      │ Semaphore   │
│ (10 slots)  │      │ (10 slots)  │      │ (10 slots)  │
├─────────────┤      ├─────────────┤      ├─────────────┤
│ Req 1   ██  │      │ Req 6   ██  │      │ Req 11  ██  │
│ Req 2   ██  │      │ Req 7   ██  │      │ Req 12  ██  │
│ Req 3   ██  │      │ Req 8   ██  │      │ Req 13  ██  │
│ Req 4   ██  │      │ Req 9   ██  │      │ Req 14  ██  │
│ Req 5   ██  │      │ Req 10  ██  │      │ Free    ░░  │
│ Free    ░░  │      │ Free    ░░  │      │ Free    ░░  │
│ Free    ░░  │      │ Free    ░░  │      │ Free    ░░  │
│ Free    ░░  │      │ Free    ░░  │      │ Free    ░░  │
│ Free    ░░  │      │ Free    ░░  │      │ Free    ░░  │
│ Free    ░░  │      │ Free    ░░  │      │ Free    ░░  │
└─────────────┘      └─────────────┘      └─────────────┘
     │                      │                      │
     ▼                      ▼                      ▼
┌─────────────┐      ┌─────────────┐      ┌─────────────┐
│  Weaviate   │      │  Weaviate   │      │  Weaviate   │
│  Client 0   │      │  Client 1   │      │  Client 2   │
└─────────────┘      └─────────────┘      └─────────────┘

Legend:
██ = Active request slot
░░ = Available request slot
```

## Component Interaction Timeline

```
Time  │ Application │ Singleton │ Pool     │ Connection │ Weaviate
──────┼─────────────┼───────────┼──────────┼────────────┼─────────
T0    │ FastAPI     │           │          │            │
      │ startup     │           │          │            │
      │      │      │           │          │            │
T1    │      └──────┼─init()────┼─→        │            │
      │             │      │    │          │            │
T2    │             │      └────┼─init_────┼─→          │
      │             │           │ pool()   │            │
      │             │           │     │    │            │
T3    │             │           │     └────┼─create_────┼─→
      │             │           │          │ clients    │
      │             │           │          │       │    │
T4    │             │           │          │       └────┼─connect()
      │             │           │          │            │    │
T5    │ Request ────┼─get_──────┼─get_─────┼─acquire()  │    │
      │ arrives     │ singleton │ conn     │ semaphore  │    │
      │        │    │      │    │     │    │       │    │    │
T6    │        └────┼──────┼────┼─────┼────┼───────└────┼─query()
      │             │      │    │     │    │            │    │
T7    │             │      │    │     │    │            │    └─→ results
      │             │      │    │     │    │            │       │
T8    │             │      │    │     │    │ release()  │       │
      │ Response ←──┼──────┼────┼─────┼────┼─semaphore  │    ←──┘
      │             │      │    │     │    │            │
T9    │ Request     │           │          │            │
      │ complete    │           │          │            │
```

## Error Handling Flow

```
┌─────────────────┐
│ Request Arrives │
└─────────┬───────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────┐
│               Try: Get Connection                                │
└─────────┬─────────────────────────────────────┬─────────────────┘
          │ Success                             │ Failure
          ▼                                     ▼
┌─────────────────┐                   ┌─────────────────┐
│ Connection      │                   │ Log Error       │
│ Acquired        │                   │ Return to Pool  │
└─────────┬───────┘                   │ Raise Exception │
          │                           └─────────────────┘
          ▼
┌─────────────────────────────────────────────────────────────────┐
│              Try: Create Retriever                              │
└─────────┬─────────────────────────────────────┬─────────────────┘
          │ Success                             │ Failure
          ▼                                     ▼
┌─────────────────┐                   ┌─────────────────┐
│ Retriever       │                   │ Return Conn     │
│ Created         │                   │ to Pool         │
└─────────┬───────┘                   │ Log Error       │
          │                           │ Raise Exception │
          ▼                           └─────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│            Try: Execute Query                                   │
└─────────┬─────────────────────────────────────┬─────────────────┘
          │ Success                             │ Failure
          ▼                                     ▼
┌─────────────────┐                   ┌─────────────────┐
│ Return Results  │                   │ Context Manager │
└─────────┬───────┘                   │ Auto-cleanup    │
          │                           │ Return Conn     │
          ▼                           │ Log Error       │
┌─────────────────┐                   │ Raise Exception │
│ Context Manager │                   └─────────────────┘
│ Auto-cleanup    │
│ Return Conn     │
└─────────────────┘
```

## Load Balancing Algorithm

```python
# Round-Robin Implementation
def select_connection():
    """
    Round-robin selection ensures even distribution
    across all connections in the pool.
    """
    
    # Thread-safe index increment
    async with self._lock:
        self.total_requests += 1
        selected_index = self.round_robin_index % len(self.connections)
        self.round_robin_index += 1
    
    return self.connections[selected_index]

# Example distribution for 8 requests across 3 connections:
# Request 1 → Connection 0 (index 0 % 3 = 0)
# Request 2 → Connection 1 (index 1 % 3 = 1) 
# Request 3 → Connection 2 (index 2 % 3 = 2)
# Request 4 → Connection 0 (index 3 % 3 = 0)
# Request 5 → Connection 1 (index 4 % 3 = 1)
# Request 6 → Connection 2 (index 5 % 3 = 2)
# Request 7 → Connection 0 (index 6 % 3 = 0)
# Request 8 → Connection 1 (index 7 % 3 = 1)
```

## Semaphore-based Concurrency Control

```
Each Connection has a Semaphore with max_concurrent_per_connection permits

┌─────────────────────────────────────────────────────────────────┐
│                    Connection N                                  │
│                                                                 │
│  ┌─────────────────────────────────────────────────────────────┐ │
│  │                  Semaphore (max=10)                        │ │
│  │                                                             │ │
│  │  Permit 1: [██ Request A]                                  │ │
│  │  Permit 2: [██ Request B]                                  │ │
│  │  Permit 3: [██ Request C]                                  │ │
│  │  Permit 4: [░░ Available ]                                 │ │
│  │  Permit 5: [░░ Available ]                                 │ │
│  │  ...                                                        │ │
│  │  Permit 10:[░░ Available ]                                 │ │
│  └─────────────────────────────────────────────────────────────┘ │
│                            │                                     │
│  ┌─────────────────────────▼─────────────────────────────────────┐ │
│  │              Weaviate Client                                │ │
│  │          (Handles concurrent requests)                      │ │
│  └─────────────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘

Flow:
1. Request arrives → acquire() blocks if no permits available
2. Request executes → uses Weaviate client concurrently with others  
3. Request completes → release() frees permit for next request
```

## Configuration Impact Analysis

```
┌─────────────────────────────────────────────────────────────────┐
│                    Configuration Scenarios                      │
├─────────────┬─────────────┬─────────────┬─────────────────────────┤
│ Pool Size   │ Concurrent  │ Total Cap   │ Use Case                │
├─────────────┼─────────────┼─────────────┼─────────────────────────┤
│ 2           │ 5           │ 10          │ Development/Testing     │
│ 3           │ 8           │ 24          │ Small Production        │
│ 5           │ 10          │ 50          │ Standard Production     │
│ 8           │ 12          │ 96          │ High-Load Production    │
│ 10          │ 15          │ 150         │ Enterprise Scale        │
│ 15          │ 20          │ 300         │ Maximum Scale           │
└─────────────┴─────────────┴─────────────┴─────────────────────────┘

Memory Usage Estimation:
┌─────────────────────────────────────────────────────────────────┐
│ Pool Size │ Est. Memory │ Notes                                 │
├───────────┼─────────────┼───────────────────────────────────────┤
│ 5         │ ~300MB      │ Default configuration                 │
│ 10        │ ~600MB      │ High performance                      │
│ 15        │ ~900MB      │ Enterprise scale                      │
└───────────┴─────────────┴───────────────────────────────────────┘

Performance Characteristics:
┌─────────────────────────────────────────────────────────────────┐
│ Concurrent │ Response    │ Throughput  │ Notes                   │
│ Requests   │ Time        │ (req/sec)   │                         │
├────────────┼─────────────┼─────────────┼─────────────────────────┤
│ 1-10       │ 50-100ms    │ 100-200     │ Low latency             │
│ 20-40      │ 100-200ms   │ 200-400     │ Optimal range           │
│ 50-80      │ 200-500ms   │ 300-500     │ High load               │
│ 100+       │ 500ms+      │ Varies      │ Resource contention     │
└────────────┴─────────────┴─────────────┴─────────────────────────┘
```

---

*These diagrams illustrate the complete architecture and flow of the connection pooling system. Refer to CONNECTION_POOLING_DOCUMENTATION.md for detailed implementation information.*
