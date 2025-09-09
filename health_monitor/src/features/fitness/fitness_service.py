"""Fitness service health check implementations."""
import os
import json
from datetime import datetime
from ...core.types.checker_types import CheckFunction
from ...core.logger.logger_middleware import HealthLogger
from ...services.api_service import make_api_call
from ...core.cache.fitness_cache import fitness_cache_manager

# List of product specialty keys to test - Original 8 active TES configs + 2 additional
PRODUCT_SPECIALTY_KEYS = [
    "tes/weight-loss-drugs",
    "tes/type-1-diabetes", 
    "tes/epilepsy-and-seizures",
    "tes/prostate-cancer",
    "tes/psoriasis",
    "tes/hemophilia",
    "tes/influenza-flu",
    "tes/type-2-diabetes",
    "tes/gerd",
    "tes/migraine"
]

async def _test_rag_agent_query(product_specialty_key: str) -> str:
    """
    Generic function to test RAG agent query endpoint with a specific product specialty key.
    
    Args:
        product_specialty_key: The product specialty key to test
        
    Returns:
        str: "ok" if healthy, raises exception if unhealthy
    """
    print(f"Starting RAG agent fitness test for: {product_specialty_key}")
    HealthLogger.info(f"RAG agent fitness test started for: {product_specialty_key}")
    
    # Get RAG agent URL and API key from environment
    rag_agent_url = os.getenv("RAG_AGENT_QUERY_URL", "")
    api_key = os.getenv("RAG_API_KEY", "")
    
    if not rag_agent_url:
        error_msg = "RAG_AGENT_QUERY_URL environment variable not set"
        print(f"Error: {error_msg}")
        HealthLogger.error(Exception(error_msg), error_msg)
        raise Exception(error_msg)
        
    if not api_key:
        error_msg = "RAG_API_KEY environment variable not set"
        print(f"Error: {error_msg}")
        HealthLogger.error(Exception(error_msg), error_msg)
        raise Exception(error_msg)

    # Create the query based on product specialty key
    specialty_name = product_specialty_key.split('/')[-1].replace('-', ' ').title()
    question = f"What is {specialty_name}?"
    
    payload = {
        "productSpecialtyKey": product_specialty_key,
        "followups_enabled": True,
        "chatTitle_enabled": True,
        "queries": [
            {
                "questionNo": "1",
                "question": question,
                "answer": "",
                "followupQuestions": []
            }
        ]
    }
    
    headers = {
        "x-api-key": api_key,
        "Content-Type": "application/json"
    }

    try:
        print(f"Making API call to: {rag_agent_url}")
        print(f"Payload: {json.dumps(payload, indent=2)}")
        
        response = await make_api_call(
            url=rag_agent_url,
            method="POST",
            headers=headers,
            data=payload,
            timeout=30
        )
        
        print(f"Response status code: {response.status_code}")
        
        if response.status_code == 200:
            # For streaming responses, we just check if we get a 200 status
            print(f"Success: RAG agent responded successfully for {product_specialty_key}")
            HealthLogger.info(f"RAG agent fitness test completed successfully for: {product_specialty_key}")
            return "ok"
        else:
            error_msg = f"RAG agent fitness test failed with status {response.status_code} for {product_specialty_key}"
            print(f"Error: {error_msg}")
            HealthLogger.error(Exception(error_msg), error_msg)
            raise Exception(error_msg)
                
    except Exception as e:
        error_msg = f"RAG agent fitness test error for {product_specialty_key}: {str(e)}"
        print(f"Exception: {error_msg}")
        HealthLogger.error(e, error_msg)
        raise Exception(error_msg)

# Individual fitness functions for each product specialty key
async def check_weight_loss_drugs_fitness() -> str:
    """Fitness test for weight-loss-drugs product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "weight-loss-drugs",
        lambda: _test_rag_agent_query("tes/weight-loss-drugs")
    )

async def check_type_1_diabetes_fitness() -> str:
    """Fitness test for type-1-diabetes product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "type-1-diabetes",
        lambda: _test_rag_agent_query("tes/type-1-diabetes")
    )

async def check_epilepsy_and_seizures_fitness() -> str:
    """Fitness test for epilepsy-and-seizures product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "epilepsy-and-seizures",
        lambda: _test_rag_agent_query("tes/epilepsy-and-seizures")
    )

async def check_gerd_fitness() -> str:
    """Fitness test for gerd product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "gerd",
        lambda: _test_rag_agent_query("tes/gerd")
    )

async def check_migraine_fitness() -> str:
    """Fitness test for migraine product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "migraine",
        lambda: _test_rag_agent_query("tes/migraine")
    )

async def check_prostate_cancer_fitness() -> str:
    """Fitness test for prostate-cancer product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "prostate-cancer",
        lambda: _test_rag_agent_query("tes/prostate-cancer")
    )

async def check_psoriasis_fitness() -> str:
    """Fitness test for psoriasis product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "psoriasis",
        lambda: _test_rag_agent_query("tes/psoriasis")
    )

async def check_hemophilia_fitness() -> str:
    """Fitness test for hemophilia product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "hemophilia",
        lambda: _test_rag_agent_query("tes/hemophilia")
    )

async def check_influenza_flu_fitness() -> str:
    """Fitness test for influenza-flu product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "influenza-flu",
        lambda: _test_rag_agent_query("tes/influenza-flu")
    )

async def check_type_2_diabetes_fitness() -> str:
    """Fitness test for type-2-diabetes product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "type-2-diabetes",
        lambda: _test_rag_agent_query("tes/type-2-diabetes")
    )

async def check_copd_fitness() -> str:
    """Fitness test for copd product specialty with intelligent caching."""
    return await fitness_cache_manager.get_cached_response(
        "copd",
        lambda: _test_rag_agent_query("tes/copd")
    )
