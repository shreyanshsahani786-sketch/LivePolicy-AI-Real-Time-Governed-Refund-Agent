FROM python:3.11-slim

WORKDIR /app

# Copy requirements first for Docker layer caching.
COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/

EXPOSE 8000

# Shell form expands Render's dynamic $PORT at container startup.
CMD uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}
