# Production Dockerfile for Narrator TTS Studio
FROM python:3.11-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860 \
    SERVER_NAME=0.0.0.0

# Install system dependencies (ffmpeg is essential for audio merging & normalization)
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    ca-certificates \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Create a non-root user with UID 1000 (standard for Hugging Face Spaces & security)
RUN useradd -m -u 1000 appuser

WORKDIR /app

# Install Python dependencies first for caching
COPY --chown=appuser:appuser requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy application source code
COPY --chown=appuser:appuser . .

# Ensure cache and output directories exist and are writable
RUN mkdir -p /app/.cache_tts /app/out && chown -R appuser:appuser /app

USER appuser

EXPOSE 7860

# Container healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD curl -f http://127.0.0.1:${PORT:-7860}/ || exit 1

# Start the application
CMD ["python", "app.py"]

