# How to Install shared-kernel for Health Monitor

There are several ways to install the shared-kernel dependency for the health monitor service:

## Method 1: Using pip (Recommended for Development)

### Step 1: Install shared-kernel first
```bash
cd /path/to/icliniq-intelli-rag/shared_kernel
pip install -e .
```

### Step 2: Install health monitor
```bash
cd /path/to/icliniq-intelli-rag/health_monitor
pip install -e .
```

## Method 2: Using requirements.txt (Partial Installation)

This will install all dependencies except shared-kernel:

```bash
cd /path/to/icliniq-intelli-rag/health_monitor
pip install -r requirements.txt
```

Then manually install shared-kernel as shown in Method 1, Step 1.

## Method 3: Using uv (If available)

If you have `uv` package manager installed:

```bash
cd /path/to/icliniq-intelli-rag/health_monitor
uv pip install -e .
```

This should automatically handle the shared-kernel dependency through the path reference in `pyproject.toml`.

## Verification

Test that everything is installed correctly:

```bash
cd /path/to/icliniq-intelli-rag/health_monitor
python -c "from shared_kernel.error_logger import log_info; print('shared-kernel installed successfully!')"
```

## Configuration in pyproject.toml

The health monitor is already configured to use shared-kernel as a local dependency:

```toml
[tool.uv.sources]
shared-kernel = { path = "../shared_kernel" }
```

## Running the Service

After installation, you can run the health monitor:

```bash
cd /path/to/icliniq-intelli-rag/health_monitor
uvicorn src.main:app --reload --port 8000
```

The service will be available at:
- **Health check**: http://localhost:8000/health
- **API docs**: http://localhost:8000/docs
- **Ping**: http://localhost:8000/ping

## Troubleshooting

### ImportError: No module named 'shared_kernel'

This means shared-kernel isn't installed. Follow Method 1 above.

### Module import errors in main.py

Make sure you're running from the health_monitor directory and that the package was installed with `-e` flag for editable installation.

### Build errors with hatchling

If you get build errors, make sure your pyproject.toml includes:

```toml
[tool.hatch.build.targets.wheel]
packages = ["src"]
```
