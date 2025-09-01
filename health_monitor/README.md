# Health Monitor Service

A FastAPI-based health monitoring service for the iCliniq intelligent RAG system. This service provides health check endpoints for various RAG components and external dependencies.

## Features

- **Self Health Check**: Basic health endpoint for the monitor service itself
- **Configuration-driven**: Health checks defined via JSON configuration files
- **Structured Logging**: Integrated with shared_kernel for consistent logging
- **Trace Correlation**: Request tracing with correlation IDs
- **Docker Support**: Containerized deployment
- **GCP Monitoring**: Automated uptime check setup for Google Cloud Platform

## Endpoints

- `GET /health` - Basic health check for the monitor service itself
- Additional endpoints will be dynamically generated based on configuration

## Configuration

Health checks are configured via JSON files in `src/shared/config/`:
- `health.config.json` - Basic health check configurations
- `fitness.config.json` - Fitness function health check configurations

## Running the Service

### Development
```bash
uvicorn src.main:app --reload --port 8000
```

### Production
```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

### Docker
```bash
docker build -t health-monitor .
docker run -p 8000:8000 health-monitor
```

## Environment Variables

- `HEALTH_MONITOR_PORT` - Port to run the service on (default: 8000)
- `LOG_LEVEL` - Logging level (default: INFO)
- Additional service-specific environment variables for health checks

## GCP Monitoring Setup

Use the provided script to set up automated uptime checks and alerting:

```bash
./scripts/gcp/setupUptimeChecks.sh <project_id> <service_name> <region> <emails> <service_url>
```
