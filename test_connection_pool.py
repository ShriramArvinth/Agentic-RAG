#!/usr/bin/env python3
"""
Test script to demonstrate the improved connection pooling implementation.
This shows how the variables are now properly declared and managed.
"""

import asyncio
import os
from typing import List

# Mock classes for demonstration (replace with actual imports in production)
class MockVectorIndexRetriever:
    def __init__(self, similarity_top_k=5):
        self.similarity_top_k = similarity_top_k
    
    async def aretrieve(self, query: str):
        # Mock retrieval
        return [f"result_{i}" for i in range(self.similarity_top_k)]

class MockConnectionPool:
    def __init__(self, pool_size=5, max_concurrent=10):
        self.pool_size = pool_size
        self.max_concurrent = max_concurrent
        self.connections = []
        self.stats = {"active": 0, "total": 0}
    
    async def get_connection(self):
        self.stats["active"] += 1
        self.stats["total"] += 1
        return {
            "client": f"mock_client_{self.stats['total']}",
            "connection_info": {"id": self.stats["total"]}
        }
    
    async def return_connection(self, connection_data):
        self.stats["active"] -= 1
        print(f"Returned connection: {connection_data['connection_info']['id']}, active: {self.stats['active']}")

class PooledVectorIndexRetriever:
    """
    Properly declared wrapper class with type hints and clear variable management.
    """
    
    def __init__(self, retriever: MockVectorIndexRetriever, connection_data: dict, connection_pool: MockConnectionPool):
        # These variables are now properly declared as instance attributes
        self.retriever = retriever
        self._pooled_connection_data = connection_data  # ✅ Properly declared
        self._connection_pool = connection_pool          # ✅ Properly declared
    
    async def aretrieve(self, query: str):
        """Delegate retrieval to the underlying retriever."""
        return await self.retriever.aretrieve(query)
    
    def __getattr__(self, name):
        """Delegate other attributes to the underlying retriever."""
        return getattr(self.retriever, name)
    
    async def __aenter__(self):
        """Context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - automatically return connection to pool."""
        if self._connection_pool and self._pooled_connection_data:
            await self._connection_pool.return_connection(self._pooled_connection_data)

class MockWeaviateRetriever:
    def __init__(self, pool_size=5, max_concurrent=10):
        self.connection_pool = MockConnectionPool(pool_size, max_concurrent)
    
    async def get_retriever(self, top_k: int, **kwargs) -> PooledVectorIndexRetriever:
        """Create properly wrapped retriever with declared variables."""
        connection_data = await self.connection_pool.get_connection()
        
        try:
            # Create underlying retriever
            retriever = MockVectorIndexRetriever(similarity_top_k=top_k)
            
            # Return properly wrapped retriever
            return PooledVectorIndexRetriever(retriever, connection_data, self.connection_pool)
        
        except Exception as e:
            # Return connection on error
            await self.connection_pool.return_connection(connection_data)
            raise

async def demonstrate_proper_variable_declaration():
    """Demonstrate how the improved implementation works."""
    
    print("🚀 Testing improved connection pool with properly declared variables\n")
    
    # Create retriever with connection pooling
    weaviate_retriever = MockWeaviateRetriever(pool_size=3, max_concurrent=5)
    
    # Test 1: Using context manager (recommended)
    print("📍 Test 1: Using context manager for automatic cleanup")
    async with await weaviate_retriever.get_retriever(top_k=5) as retriever:
        # Variables are properly declared as instance attributes
        print(f"✅ _pooled_connection_data: {type(retriever._pooled_connection_data)}")
        print(f"✅ _connection_pool: {type(retriever._connection_pool)}")
        
        # Use the retriever
        results = await retriever.aretrieve("test query")
        print(f"📊 Results: {results}")
    print("✅ Connection automatically returned to pool\n")
    
    # Test 2: Manual connection management
    print("📍 Test 2: Manual connection management")
    retriever = await weaviate_retriever.get_retriever(top_k=3)
    
    # Check that variables are properly accessible
    assert hasattr(retriever, '_pooled_connection_data'), "❌ _pooled_connection_data not found"
    assert hasattr(retriever, '_connection_pool'), "❌ _connection_pool not found"
    print("✅ All required attributes are properly declared")
    
    # Use the retriever
    results = await retriever.aretrieve("another query")
    print(f"📊 Results: {results}")
    
    # Manually return connection
    await retriever._connection_pool.return_connection(retriever._pooled_connection_data)
    print("✅ Connection manually returned to pool\n")
    
    # Test 3: Multiple concurrent requests
    print("📍 Test 3: Multiple concurrent requests")
    async def make_request(query_id: int):
        async with await weaviate_retriever.get_retriever(top_k=2) as retriever:
            results = await retriever.aretrieve(f"query_{query_id}")
            print(f"🔄 Query {query_id} completed with {len(results)} results")
    
    # Run 5 concurrent requests
    tasks = [make_request(i) for i in range(5)]
    await asyncio.gather(*tasks)
    print("✅ All concurrent requests completed successfully")

if __name__ == "__main__":
    # Set environment variables for demo
    os.environ.setdefault("WEAVIATE_POOL_SIZE", "3")
    os.environ.setdefault("WEAVIATE_MAX_CONCURRENT_PER_CONNECTION", "5")
    
    asyncio.run(demonstrate_proper_variable_declaration())
