FROM python:3.11-slim

WORKDIR /app

# Copy requirements first for layer caching
COPY requirements.txt .

# Install Python dependencies (psycopg2-binary doesn't need compilation)
RUN pip install --no-cache-dir anthropic pyttsx3 python-dotenv psycopg2-binary

# Copy application code
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY demo.py .

# Set Python path
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1

# Default command
CMD ["python", "-m", "src.agent", "--text-only"]
