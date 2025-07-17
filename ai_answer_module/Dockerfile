FROM python:3.11

WORKDIR /app

# Install uv
RUN pip install uv

COPY pyproject.toml pyproject.toml
COPY src/ /app/src/
# COPY secrets/ /app/secrets/

# Create a virtual environment with uv and install dependencies
RUN uv venv .venv
ENV VIRTUAL_ENV=/app/.venv
ENV PATH="$VIRTUAL_ENV/bin:$PATH"
RUN uv pip install .

EXPOSE 8080

CMD ["uvicorn", "answer:app", "--host", "0.0.0.0", "--port", "8080", "--app-dir", "/app/src"]