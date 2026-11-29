FROM python:3.12-slim

# Python configuration
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Copy dependency file
COPY requirements.txt .

# Install Python dependencies
RUN python -m pip install --upgrade pip \
    && pip install -r requirements.txt

# Install spaCy model required by Presidio
RUN python -m spacy download en_core_web_lg

# Copy TripWise application
COPY . .

EXPOSE 8000

# Initialize database tables and start FastAPI
CMD ["sh", "-c", "python create_table.py && exec uvicorn main:app --host 0.0.0.0 --port 8000"]