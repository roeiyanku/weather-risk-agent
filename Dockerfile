# Container for deploying the agent (works on Render, Hugging Face Spaces, Fly.io, Railway, ...).
# The data (weather.db) is built in: run fetch_data.py locally before building to refresh it.
# Set ANTHROPIC_API_KEY (and optionally ACCESS_CODE) in the host's environment settings, never here.
FROM python:3.11-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Most hosts tell the app which port to use through $PORT.
CMD ["sh", "-c", "python -m uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
