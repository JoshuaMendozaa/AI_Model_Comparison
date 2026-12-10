FROM python:3.11-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1

# Dependencies first: this layer is cached until requirements.txt changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only what the running app needs
COPY app ./app
COPY frontend ./frontend

# Hosting platforms tell the app which port to use through $PORT; default to 8000 locally
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]