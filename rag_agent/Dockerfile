FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

# Copy all necessary files
COPY pyproject.toml download_models.py ./
COPY src/ ./src/
COPY sources/ ./sources/
COPY secrets/ ./secrets/

# Set up virtual environment
RUN uv venv .venv
ENV UV_HTTP_TIMEOUT=120
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Install dependencies (this will install ai-search from the wheel)
RUN uv pip install .

# Download models
RUN python download_models.py

EXPOSE 8080

# Run from the app/src directory
WORKDIR /app/src
CMD ["uvicorn", "serve_graph:app", "--host", "0.0.0.0", "--port", "8001"]