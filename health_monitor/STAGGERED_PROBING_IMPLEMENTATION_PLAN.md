# Staggered Probing Implementation Plan

## Overview
This document outlines the implementation plan for introducing staggered probing and caching mechanism for the health-monitor service to reduce backend load and improve efficiency.

## Current State Analysis

### Existing Architecture
- **Multiple specialty endpoints**: 8 individual endpoints for RAG agent specialties
- **Direct API calls**: Each endpoint makes real API calls to RAG agent backend services
- **Uptime checker frequency**: Every 15 minutes from 3 regions
- **Current load**: 24+ API calls every 15 minutes (8 specialties × 3 regions)

### Current Endpoints
```
/rag-agent/weight-loss-drugs
/rag-agent/type-1-diabetes
/rag-agent/epilepsy-and-seizures
/rag-agent/prostate-cancer
/rag-agent/psoriasis
/rag-agent/hemophilia
/rag-agent/influenza-flu
/rag-agent/type-2-diabetes
```

### Current Product Specialty Keys
```
tes/weight-loss-drugs
tes/type-1-diabetes
tes/epilepsy-and-seizures
tes/gerd
tes/migraine
tes/prostate-cancer
tes/psoriasis
tes/copd
tes/hemophilia
tes/influenza-flu
tes/type-2-diabetes
```

## Proposed Solution

### Architecture Changes

#### 1. Smart Cache-Sharing Between Individual Endpoints
**Maintain all existing specialty endpoints:**
- **Keep all 8 endpoints**: Each specialty retains its individual endpoint for uptime monitoring
- **Shared cache logic**: All endpoints share intelligent caching with time-based rotation
- **Staggered real checks**: Only one specialty performs actual API call per 15-minute cycle

#### 2. Time-Based Specialty Rotation
- **Group-based rotation**: 2-3 specialties per group, deterministic time-based rotation
- **15-minute cycles**: One group gets "live checks" per cycle, others use cache
- **Predictable schedule**: Each group checked every 1 hour (4 groups × 15 minutes)
- **Parallel checking**: 2-3 specialties checked simultaneously within active group
- **Instance coordination**: Time-based rotation ensures all instances follow same schedule

#### 3. Intelligent Response Strategy
- **Live responses**: Fresh API calls for the active specialty of current cycle
- **Cached responses**: Return cached results for recently checked specialties
- **Unknown responses**: Graceful handling for specialties not yet checked in current rotation cycle

## Implementation Details

### In-Memory Storage Schema

#### Data Structure
```python
# Global application state
specialty_cache = {
    "weight-loss-drugs": {
        "result": "ok",
        "status": "healthy",
        "timestamp": "2025-09-04T10:30:00Z",
        "ttl_expires": "2025-09-04T10:44:00Z",
        "check_type": "live"
    },
    "type-1-diabetes": {
        "result": "ok", 
        "status": "healthy",
        "timestamp": "2025-09-04T10:15:00Z",
        "ttl_expires": "2025-09-04T10:29:00Z",
        "check_type": "cached"
    }
}

# Time-based rotation schedule with specialty groups
rotation_schedule = {
    0: ["weight-loss-drugs", "type-1-diabetes"],                # Group 0: 00:00, 00:15, 00:30, 00:45
    1: ["epilepsy-and-seizures", "prostate-cancer"],            # Group 1: 00:15, 00:30, 00:45, 01:00
    2: ["psoriasis", "hemophilia"],                             # Group 2: 00:30, 00:45, 01:00, 01:15
    3: ["influenza-flu", "type-2-diabetes"],                    # Group 3: 00:45, 01:00, 01:15, 01:30
    # Full rotation cycle = 4 groups × 15 minutes = 1 hour (60 minutes)
}
```

#### Specialty List
```python
specialties = [
    "weight-loss-drugs",
    "type-1-diabetes", 
    "epilepsy-and-seizures",
    "prostate-cancer",
    "psoriasis",
    "hemophilia",
    "influenza-flu",
    "type-2-diabetes"
]
```

### Core Components

#### 1. Time-Based Rotation Manager
```python
# File: src/core/rotation/time_based_rotation.py
from datetime import datetime, timedelta
from typing import Dict, List

class TimeBasedRotationManager:
    def __init__(self):
        self.specialty_groups = {
            0: ["weight-loss-drugs", "type-1-diabetes"],
            1: ["epilepsy-and-seizures", "prostate-cancer"],
            2: ["psoriasis", "hemophilia"],
            3: ["influenza-flu", "type-2-diabetes"]
        }
        
    def get_active_group_for_cycle(self) -> List[str]:
        """Determine which specialty group should get fresh checks this cycle"""
        current_time = datetime.utcnow()
        minutes_since_midnight = (current_time.hour * 60 + current_time.minute)
        cycle_number = minutes_since_midnight // 15  # 15-minute cycles
        group_index = cycle_number % len(self.specialty_groups)
        return self.specialty_groups[group_index]
        
    def is_specialty_active(self, specialty: str) -> bool:
        """Check if specialty is in currently active group"""
        active_group = self.get_active_group_for_cycle()
        return specialty in active_group
        
    def get_next_check_time(self, specialty: str) -> datetime:
        """Calculate when specialty will next get live check"""
        for group_index, specialties in self.specialty_groups.items():
            if specialty in specialties:
                current_cycle = self.get_current_cycle_number()
                cycles_until_group = (group_index - current_cycle) % len(self.specialty_groups)
                minutes_until_check = cycles_until_group * 15
                return datetime.utcnow() + timedelta(minutes=minutes_until_check)
        return None
        
    def get_current_cycle_number(self) -> int:
        """Get current cycle number"""
        current_time = datetime.utcnow()
        minutes_since_midnight = (current_time.hour * 60 + current_time.minute)
        return minutes_since_midnight // 15
```

#### 2. Smart Cache Manager
```python
# File: src/core/cache/smart_cache.py
from datetime import datetime, timedelta
from typing import Dict, Optional
import json

class SmartCacheManager:
    def __init__(self):
        self.cache: Dict[str, Dict] = {}
        self.cache_ttl = 840  # 14 minutes
        
    def get_cached_result(self, specialty: str) -> Optional[Dict]:
        """Get cached result for specialty if valid"""
        if specialty in self.cache:
            cached_data = self.cache[specialty]
            if not self.is_expired(cached_data):
                return cached_data
        return None
        
    def cache_result(self, specialty: str, result: Dict, check_type: str) -> None:
        """Cache result with metadata"""
        self.cache[specialty] = {
            **result,
            "timestamp": datetime.utcnow().isoformat(),
            "ttl_expires": (datetime.utcnow() + timedelta(seconds=self.cache_ttl)).isoformat(),
            "check_type": check_type
        }
        
    def cleanup_expired_cache(self) -> None:
        """Remove expired cache entries"""
        expired_keys = [
            key for key, value in self.cache.items()
            if self.is_expired(value)
        ]
        f{
    "answer": "Customize how the URL will respond. You can also use the Modify Response Custom Action to change the response dynamically."
}or key in expired_keys:
            del self.cache[key]
            
    def is_expired(self, cached_data: Dict) -> bool:
        """Check if cached data is expired"""
        if "ttl_expires" not in cached_data:
            return True
        expires_at = datetime.fromisoformat(cached_data["ttl_expires"].replace('Z', '+00:00'))
        return datetime.utcnow() > expires_at.replace(tzinfo=None)
        
    def get_cache_stats(self) -> Dict:
        """Get cache statistics"""
        total_entries = len(self.cache)
        expired_entries = sum(1 for value in self.cache.values() if self.is_expired(value))
        return {
            "total_entries": total_entries,
            "valid_entries": total_entries - expired_entries,
            "expired_entries": expired_entries
        }
```

#### 3. Smart Specialty Checker
```python
# File: src/core/checker/smart_checker.py
from datetime import datetime
from typing import Dict, Optional
import uuid
from ...core.logger.logger_middleware import HealthLogger
from ...services.api_service import make_api_call

class SmartSpecialtyChecker:
    def __init__(self, rotation_manager, cache_manager):
        self.rotation_manager = rotation_manager
        self.cache_manager = cache_manager
        
    async def check_specialty_fitness(self, specialty_name: str) -> Dict:
        """Smart endpoint that either does real check or returns cache"""
        
        # Clean up expired cache entries
        self.cache_manager.cleanup_expired_cache()
        
        # Get the active specialty group for this cycle
        active_group = self.rotation_manager.get_active_group_for_cycle()
        
        # Check if we have valid cache for this specialty
        cached_result = self.cache_manager.get_cached_result(specialty_name)
        if cached_result and cached_result["check_type"] == "cached":
            return self.create_cached_response(specialty_name, cached_result)
        
        # If this specialty is in the "active" group for this cycle, do real check
        if self.rotation_manager.is_specialty_active(specialty_name):
            try:
                result = await self._test_rag_agent_query(specialty_name)
                result_data = {
                    "result": result,
                    "status": "healthy" if result == "ok" else "unhealthy"
                }
                self.cache_manager.cache_result(specialty_name, result_data, "live")
                return self.create_live_response(specialty_name, result_data)
            except Exception as e:
                return self.create_error_response(specialty_name, e)
        
        # For non-active specialties, return cached status or unknown
        if cached_result:
            return self.create_cached_response(specialty_name, cached_result)
        else:
            return self.create_unknown_response(specialty_name)
            
    async def _test_rag_agent_query(self, specialty_name: str) -> str:
        """Test RAG agent query for specific specialty"""
        from ..features.fitness.fitness_service import _test_rag_agent_query
        product_specialty_key = f"tes/{specialty_name}"
        return await _test_rag_agent_query(product_specialty_key)
        
    def create_live_response(self, specialty: str, result_data: Dict) -> Dict:
        """Create response for live check"""
        return {
            "service": f"RAG_AGENT_{specialty.upper().replace('-', '_')}",
            "status": result_data["status"],
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "check_type": "live",
            "specialty": specialty,
            "correlation_id": str(uuid.uuid4())
        }
        
    def create_cached_response(self, specialty: str, cached_data: Dict) -> Dict:
        """Create response for cached check"""
        return {
            "service": f"RAG_AGENT_{specialty.upper().replace('-', '_')}",
            "status": cached_data["status"],
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "check_type": "cached",
            "specialty": specialty,
            "last_live_check": cached_data["timestamp"],
            "cache_expires": cached_data["ttl_expires"],
            "correlation_id": str(uuid.uuid4())
        }
        
    def create_unknown_response(self, specialty: str) -> Dict:
        """Create response for unknown status"""
        next_check = self.rotation_manager.get_next_check_time(specialty)
        return {
            "service": f"RAG_AGENT_{specialty.upper().replace('-', '_')}",
            "status": "unknown",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "check_type": "pending",
            "specialty": specialty,
            "next_live_check_estimated": next_check.isoformat() + "Z" if next_check else None,
            "message": "Specialty not yet checked in current rotation cycle",
            "correlation_id": str(uuid.uuid4())
        }
        
    def create_error_response(self, specialty: str, error: Exception) -> Dict:
        """Create response for error case"""
        return {
            "service": f"RAG_AGENT_{specialty.upper().replace('-', '_')}",
            "status": "unhealthy",
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "check_type": "live",
            "specialty": specialty,
            "error": str(error),
            "correlation_id": str(uuid.uuid4())
        }
```

#### 4. Updated Fitness Service Functions
```python
# File: src/features/fitness/fitness_service.py

# Initialize global components
from ...core.rotation.time_based_rotation import TimeBasedRotationManager
from ...core.cache.smart_cache import SmartCacheManager
from ...core.checker.smart_checker import SmartSpecialtyChecker

rotation_manager = TimeBasedRotationManager()
cache_manager = SmartCacheManager()
specialty_checker = SmartSpecialtyChecker(rotation_manager, cache_manager)

# Updated specialty functions - each uses smart checking
async def check_weight_loss_drugs_fitness() -> str:
    """Weight-loss-drugs specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("weight-loss-drugs")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Weight-loss-drugs specialty check failed: {response.get('error', 'Unknown error')}")

async def check_type_1_diabetes_fitness() -> str:
    """Type-1-diabetes specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("type-1-diabetes")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Type-1-diabetes specialty check failed: {response.get('error', 'Unknown error')}")

async def check_epilepsy_and_seizures_fitness() -> str:
    """Epilepsy-and-seizures specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("epilepsy-and-seizures")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Epilepsy-and-seizures specialty check failed: {response.get('error', 'Unknown error')}")

async def check_prostate_cancer_fitness() -> str:
    """Prostate-cancer specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("prostate-cancer")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Prostate-cancer specialty check failed: {response.get('error', 'Unknown error')}")

async def check_psoriasis_fitness() -> str:
    """Psoriasis specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("psoriasis")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Psoriasis specialty check failed: {response.get('error', 'Unknown error')}")

async def check_hemophilia_fitness() -> str:
    """Hemophilia specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("hemophilia")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Hemophilia specialty check failed: {response.get('error', 'Unknown error')}")

async def check_influenza_flu_fitness() -> str:
    """Influenza-flu specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("influenza-flu")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Influenza-flu specialty check failed: {response.get('error', 'Unknown error')}")

async def check_type_2_diabetes_fitness() -> str:
    """Type-2-diabetes specialty fitness check with smart caching"""
    response = await specialty_checker.check_specialty_fitness("type-2-diabetes")
    if response["status"] == "healthy":
        return "ok"
    else:
        raise Exception(f"Type-2-diabetes specialty check failed: {response.get('error', 'Unknown error')}")
```

### Response Format

#### Live Check Response (Active Specialty)
```json
{
    "service": "RAG_AGENT_WEIGHT_LOSS_DRUGS",
    "status": "healthy",
    "timestamp": "2025-09-04T10:30:00Z",
    "check_type": "live",
    "specialty": "weight-loss-drugs",
    "correlation_id": "auto-generated"
}
```

#### Cached Response (Recently Checked Specialty)
```json
{
    "service": "RAG_AGENT_TYPE_1_DIABETES", 
    "status": "healthy",
    "timestamp": "2025-09-04T10:30:00Z",
    "check_type": "cached",
    "specialty": "type-1-diabetes",
    "last_live_check": "2025-09-04T10:15:00Z",
    "cache_expires": "2025-09-04T10:29:00Z",
    "correlation_id": "auto-generated"
}
```

#### Unknown Status Response (Not Yet Checked)
```json
{
    "service": "RAG_AGENT_EPILEPSY_AND_SEIZURES",
    "status": "unknown", 
    "timestamp": "2025-09-04T10:30:00Z",
    "check_type": "pending",
    "specialty": "epilepsy-and-seizures",
    "next_live_check_estimated": "2025-09-04T10:45:00Z",
    "message": "Specialty not yet checked in current rotation cycle",
    "correlation_id": "auto-generated"
}
```

#### Error Response (Live Check Failed)
```json
{
    "service": "RAG_AGENT_PROSTATE_CANCER",
    "status": "unhealthy",
    "timestamp": "2025-09-04T10:30:00Z", 
    "check_type": "live",
    "specialty": "prostate-cancer",
    "error": "Connection timeout to RAG agent service",
    "correlation_id": "auto-generated"
}
```

## Configuration Changes

### 1. Environment Variables
```bash
# Rotation Configuration  
RAG_ROTATION_INTERVAL=900  # 15 minutes in seconds
RAG_CACHE_TTL=840          # 14 minutes in seconds

# Feature Flags
ENABLE_RAG_ROTATION=true
ENABLE_SPECIALTY_CACHING=true
```

### 2. Updated fitness.config.json
```json
{
  "routes": [
    {
      "path": "rag-agent/weight-loss-drugs",
      "name": "RAG_AGENT_WEIGHT_LOSS_DRUGS",
      "description": "Smart cached health check for weight-loss-drugs specialty"
    },
    {
      "path": "rag-agent/type-1-diabetes",
      "name": "RAG_AGENT_TYPE_1_DIABETES",
      "description": "Smart cached health check for type-1-diabetes specialty"
    },
    {
      "path": "rag-agent/epilepsy-and-seizures",
      "name": "RAG_AGENT_EPILEPSY_SEIZURES",
      "description": "Smart cached health check for epilepsy-and-seizures specialty"
    },
    {
      "path": "rag-agent/prostate-cancer",
      "name": "RAG_AGENT_PROSTATE_CANCER",
      "description": "Smart cached health check for prostate-cancer specialty"
    },
    {
      "path": "rag-agent/psoriasis",
      "name": "RAG_AGENT_PSORIASIS",
      "description": "Smart cached health check for psoriasis specialty"
    },
    {
      "path": "rag-agent/hemophilia",
      "name": "RAG_AGENT_HEMOPHILIA",
      "description": "Smart cached health check for hemophilia specialty"
    },
    {
      "path": "rag-agent/influenza-flu",
      "name": "RAG_AGENT_INFLUENZA_FLU",
      "description": "Smart cached health check for influenza-flu specialty"
    },
    {
      "path": "rag-agent/type-2-diabetes",
      "name": "RAG_AGENT_TYPE_2_DIABETES",
      "description": "Smart cached health check for type-2-diabetes specialty"
    }
  ]
}
```

### 3. Dependencies Update
```python
# No additional dependencies required for in-memory implementation
# All functionality uses standard Python libraries
```

## Implementation Steps

### Phase 1: Infrastructure Setup
1. **Create time-based rotation manager** in `src/core/rotation/time_based_rotation.py`
2. **Implement smart cache manager** in `src/core/cache/smart_cache.py`
3. **Create smart specialty checker** in `src/core/checker/smart_checker.py`
4. **Update application startup** to initialize shared components

### Phase 2: Service Integration
1. **Modify fitness_service.py** to use smart checking for all specialty functions
2. **Keep existing service_registry.py** - no changes needed to endpoint mappings
3. **Keep existing fitness_routes.py** - no changes needed to route creation
4. **Update descriptions in fitness.config.json** to reflect smart caching

### Phase 3: Testing & Validation
1. **Unit tests** for time-based rotation and smart caching logic
2. **Integration tests** for individual endpoint responses
3. **Load testing** to verify reduced backend calls
4. **Monitoring setup** for cache hit rates and rotation cycles
5. **Uptime check validation** to ensure all endpoints respond correctly

### Phase 4: Deployment & Migration
1. **Deploy with feature flags** disabled initially
2. **Verify smart caching** initialization and time-based rotation
3. **Enable smart caching** gradually per specialty
4. **Monitor individual endpoint** responses and cache hit rates
5. **Validate uptime check** behavior across all specialties

## Timeline Estimation

### Development: 3-5 days
- Day 1-2: In-memory state and rotation manager
- Day 3-4: Cache manager and service integration  
- Day 5: Testing and configuration

### Testing: 2-3 days
- Unit and integration testing
- Load testing and performance validation
- Memory usage and state management validation

### Deployment: 1-2 days
- Staged rollout with monitoring
- Performance validation
- Old endpoint cleanup

## Expected Benefits

### Load Reduction
- **Before**: 24 API calls every 15 minutes (8 specialties × 3 regions)
- **After**: 2-3 API calls every 15 minutes (2-3 active specialties × 1 live check + cache hits per specialty)  
- **Reduction**: 87.5% decrease in backend API calls
- **Regional caching**: Only first region per specialty performs live check, other regions hit 14-minute cache

### System Efficiency
- **Predictable load**: One group (2-3 specialties) checked per 15-minute window
- **Distributed checking**: All specialties covered over 1-hour cycle (4 groups × 15 minutes)
- **Cache utilization**: 14 minutes of cached responses per specialty per cycle
- **Parallel processing**: 2-3 specialties checked simultaneously within active group
- **Individual monitoring**: Each specialty maintains its own endpoint for uptime checks

### Uptime Monitoring Benefits
- **Granular visibility**: Each specialty has dedicated uptime check
- **Clear status reporting**: Live/Cached/Unknown/Error status types
- **Predictable rotation**: Deterministic schedule for when each specialty gets checked
- **Graceful degradation**: Unknown status for pending checks vs failure indication

### Operational Benefits
- **Individual endpoint monitoring**: Each specialty maintains dedicated uptime check
- **Better resource utilization**: Reduced backend load with maintained visibility
- **Improved reliability**: Smart caching ensures consistent uptime reporting
- **No external dependencies**: Self-contained in-memory solution
- **Uptime dashboard clarity**: Clear identification of which specialty passed/failed

## Monitoring & Observability

### Metrics to Track
- **Group-based rotation cycles**: Verify each group gets checked every 1 hour
- **Cache hit rate per specialty**: Percentage of requests served from cache
- **Backend API call reduction**: Actual vs expected call reduction (87.5%)
- **Individual endpoint status distribution**: Live/Cached/Unknown/Error breakdown
- **Group check distribution**: Even distribution across all specialty groups
- **Error rates per specialty**: Track which specialties have issues
- **Parallel check performance**: Monitor performance of simultaneous checks within groups

### Uptime Check Behavior
- **Live check indicators**: Which specialty is currently getting real checks
- **Cache freshness tracking**: How long since each specialty was last checked live
- **Rotation schedule adherence**: Verify time-based rotation follows schedule
- **Individual specialty trends**: Track health patterns for each specialty

### Alerting
- **Time-based rotation issues**: Alert if rotation schedule becomes misaligned
- **Individual endpoint failures**: Alert on consecutive failures for specific specialty
- **Cache miss rate high**: Alert if cache hit rate drops below 85% for any specialty
- **Unknown status duration**: Alert if specialty shows "unknown" for > 2 hours
- **Backend load increase**: Alert if API calls exceed expected reduction targets

## Rollback Plan

### Immediate Rollback
1. **Disable feature flags**: Set `ENABLE_SMART_CACHING=false`
2. **Revert to direct API calls**: All endpoints make real API calls
3. **Monitor performance**: Verify system returns to normal operation
4. **Keep endpoints intact**: No endpoint changes needed for rollback

### Configuration Rollback
1. **Revert fitness_service.py**: Restore original specialty functions
2. **Keep fitness.config.json unchanged**: No endpoint path changes needed
3. **Remove smart caching components**: Clean up new caching logic if needed

## Risk Mitigation

### Time-Based Rotation Risk
- **Schedule validation**: Regular validation of rotation schedule accuracy
- **Manual override**: Ability to force check specific specialty outside schedule
- **Clock synchronization**: Ensure consistent time-based rotation across instances

### Smart Caching Risk
- **Cache corruption**: Validation and recovery mechanisms for cache integrity
- **Stale data**: TTL enforcement and cache expiration monitoring
- **Memory usage**: Monitor cache size and implement cleanup procedures

### Individual Endpoint Risk
- **Status inconsistency**: Monitoring for conflicting status across endpoints
- **Unknown status duration**: Alerts for specialties in unknown state too long
- **Performance impact**: Monitor individual endpoint response times

### Performance Risk
- **Gradual rollout**: Enable smart caching per specialty gradually
- **Performance monitoring**: Continuous monitoring during rollout
- **Load testing**: Validate under expected production load with all endpoints

## Example Timeline Behavior

### Rotation Schedule (Every 15 Minutes - Group-Based)
| Time | Active Group | Weight-Loss-Drugs | Type-1-Diabetes | Epilepsy-Seizures | Prostate-Cancer |
|------|--------------|-------------------|------------------|-------------------|-----------------|
| 10:00 | Group 0 [weight-loss-drugs, type-1-diabetes] | ✅ Live Check | ✅ Live Check | 💾 Cached | 💾 Cached |
| 10:15 | Group 1 [epilepsy-and-seizures, prostate-cancer] | 💾 Cached | 💾 Cached | ✅ Live Check | ✅ Live Check |
| 10:30 | Group 2 [psoriasis, hemophilia] | 💾 Cached | 💾 Cached | 💾 Cached | 💾 Cached |
| 10:45 | Group 3 [influenza-flu, type-2-diabetes] | 💾 Cached | 💾 Cached | 💾 Cached | 💾 Cached |
| 11:00 | Group 0 [weight-loss-drugs, type-1-diabetes] - **CYCLE REPEATS** | ✅ Live Check | ✅ Live Check | 💾 Cached | 💾 Cached |

### Response Examples by Endpoint
- **✅ Live Check**: Real API call, fresh result, 14-minute cache TTL
- **💾 Cached**: Cached result from previous live check, cache age < 14 minutes  
- **❓ Unknown**: Specialty not yet checked in current rotation cycle
- **❌ Error**: Live check failed, no cache available

### Load Distribution
- **Total Endpoints**: 8 individual specialty endpoints
- **Active per Cycle**: 2-3 specialties in active group perform real backend calls
- **Regional caching**: Only 1 live check per specialty (first region), others hit cache
- **Cache Serving**: 5-6 specialties + 2-3 regional cache hits serve cached responses
- **Backend Load**: 87.5% reduction (24 → 3 API calls per 15 minutes)
- **Cycle Duration**: 1 hour (60 minutes) for complete rotation

## Conclusion

This staggered probing implementation will significantly reduce the load on the RAG agent backend while maintaining comprehensive health monitoring for all specialties. The time-based rotation ensures predictable load distribution, and the smart caching mechanism provides efficient resource utilization without sacrificing monitoring granularity.

The implementation maintains all existing endpoints, ensuring no disruption to current uptime monitoring workflows while introducing intelligent load balancing and caching capabilities.
