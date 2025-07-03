FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

COPY pyproject.toml download_models.py ./
COPY src/ /app/src/
# COPY secrets/ /app/secrets/

COPY sources/ /app/sources/

# Set up virtual environment
RUN uv venv .venv
ENV UV_HTTP_TIMEOUT=120
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Install dependencies and download models
RUN uv pip install . && \
    python download_models.py
EXPOSE 8080

CMD ["uvicorn", "serve_graph:app", "--host", "0.0.0.0", "--port", "8001", "--app-dir", "/app/src"]