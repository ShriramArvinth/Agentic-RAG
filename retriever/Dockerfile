FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

# Copy necessary files first
COPY pyproject.toml download_models.py ./
COPY src/ /app/src/
COPY configs/ /app/configs/

# Set up virtual environment
RUN uv venv .venv
ENV UV_HTTP_TIMEOUT=120
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"

# Install dependencies and download models
RUN uv pip install . && \
    python download_models.py

EXPOSE 8080

# run the server from the same directory, to make use of relative imports in the code.
WORKDIR /app/src
CMD ["uvicorn", "retrieve:app", "--host", "0.0.0.0", "--port", "8080"]
