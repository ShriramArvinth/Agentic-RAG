#!/usr/bin/env python3
"""
Test script to verify embedding caching optimization is working correctly.
This script validates that:
1. EmbeddingManager properly caches models
2. Subsequent requests use cached models (faster)
3. Cache statistics are tracked correctly
"""

import asyncio
import time
import sys
from pathlib import Path

# Add src directory to path
sys.path.insert(0, str(Path(__file__).resolve().parent / 'src'))

from ai_search.embedding_manager import EmbeddingManager

async def test_embedding_cache():
    """Test the embedding model caching functionality."""
    print("🔍 Testing Embedding Model Caching Optimization")
    print("=" * 50)
    
    # Test configuration
    test_model = "BAAI/bge-small-en-v1.5"  # Common embedding model
    test_model_dir = "/models"  # Adjust as needed
    
    # Get the singleton instance
    embedding_manager = EmbeddingManager()
    
    print(f"📊 Initial cache statistics:")
    stats = embedding_manager.get_cache_stats()
    print(f"   Cache hits: {stats['cache_hits']}")
    print(f"   Cache misses: {stats['cache_misses']}")
    print(f"   Cached models: {stats['cached_models']}")
    print()
    
    # Test 1: First load (should be slow - cache miss)
    print(f"🔄 Test 1: Loading model '{test_model}' (first time)")
    start_time = time.time()
    try:
        model1 = await embedding_manager.get_embedding_model(test_model, test_model_dir)
        load_time_1 = time.time() - start_time
        print(f"   ✅ Model loaded successfully in {load_time_1:.3f} seconds")
        print(f"   Model type: {type(model1).__name__}")
    except Exception as e:
        print(f"   ❌ Error loading model: {e}")
        print("   (This is expected if models are not available in this environment)")
        return
    
    # Test 2: Second load (should be fast - cache hit)
    print(f"\n🔄 Test 2: Loading same model '{test_model}' (cached)")
    start_time = time.time()
    try:
        model2 = await embedding_manager.get_embedding_model(test_model, test_model_dir)
        load_time_2 = time.time() - start_time
        print(f"   ✅ Model loaded successfully in {load_time_2:.3f} seconds")
        print(f"   Model type: {type(model2).__name__}")
        
        # Verify it's the same instance (object identity)
        if model1 is model2:
            print(f"   ✅ Same model instance returned (cached correctly)")
        else:
            print(f"   ❌ Different model instance returned (caching issue)")
        
    except Exception as e:
        print(f"   ❌ Error loading cached model: {e}")
        return
    
    # Test 3: Performance comparison
    print(f"\n📈 Performance Comparison:")
    if load_time_1 > 0 and load_time_2 > 0:
        speedup = load_time_1 / load_time_2
        print(f"   First load: {load_time_1:.3f} seconds")
        print(f"   Cached load: {load_time_2:.3f} seconds")
        print(f"   Speedup: {speedup:.1f}x faster")
        
        if speedup > 2:
            print(f"   ✅ Significant performance improvement achieved!")
        else:
            print(f"   ⚠️  Limited speedup (may be due to test environment)")
    
    # Test 4: Final cache statistics
    print(f"\n📊 Final cache statistics:")
    final_stats = embedding_manager.get_cache_stats()
    print(f"   Cache hits: {final_stats['cache_hits']}")
    print(f"   Cache misses: {final_stats['cache_misses']}")
    print(f"   Cached models: {final_stats['cached_models']}")
    
    if final_stats['cache_hits'] > stats['cache_hits']:
        print(f"   ✅ Cache hits increased as expected")
    
    if final_stats['cache_misses'] > stats['cache_misses']:
        print(f"   ✅ Cache misses increased for new model loads")
    
    # Test 5: Parallel loading (stress test)
    print(f"\n🔄 Test 5: Parallel loading stress test")
    start_time = time.time()
    try:
        # Try to load the same model 5 times in parallel
        models = await asyncio.gather(*[
            embedding_manager.get_embedding_model(test_model, test_model_dir)
            for _ in range(5)
        ])
        parallel_time = time.time() - start_time
        print(f"   ✅ 5 parallel loads completed in {parallel_time:.3f} seconds")
        
        # Verify all are the same instance
        if all(model is models[0] for model in models):
            print(f"   ✅ All parallel requests returned same cached instance")
        else:
            print(f"   ❌ Parallel requests returned different instances")
            
    except Exception as e:
        print(f"   ❌ Error in parallel loading: {e}")
    
    print(f"\n🎉 Embedding cache test completed!")
    print("=" * 50)

if __name__ == "__main__":
    print("Starting embedding cache verification...")
    try:
        asyncio.run(test_embedding_cache())
    except KeyboardInterrupt:
        print("\n❌ Test interrupted by user")
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
