FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

COPY pyproject.toml pyproject.toml
COPY src/ /app/src/
COPY secrets/ /app/secrets/

COPY sources/ /app/sources/


# Create a virtual environment with uv and install dependencies
RUN uv venv .venv
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
RUN uv pip install .

EXPOSE 8080

CMD ["uvicorn", "serve_graph:app", "--host", "0.0.0.0", "--port", "8001", "--app-dir", "/app/src"]