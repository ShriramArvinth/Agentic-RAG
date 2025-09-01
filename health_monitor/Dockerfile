# Use Python 3.11 image
FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

# Copy pyproject.toml and sources
COPY health_monitor/pyproject.toml ./
COPY health_monitor/sources/ ./sources/
COPY health_monitor/README.md ./
COPY health_monitor/src/ ./src/

# Create a virtual environment with uv and install dependencies
RUN uv venv .venv
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
RUN uv pip install .

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash appuser && \
    chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8080"]
