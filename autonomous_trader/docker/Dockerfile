# Multi-stage Dockerfile for the autonomous trading system

# Stage 1: Base Python image
FROM python:3.10-slim AS base

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    postgresql-client \
    curl \
    redis-tools \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash trader && \
    chown -R trader:trader /app

# Stage 2: Dependencies installation
FROM base AS dependencies

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir --user -r requirements.txt

# Stage 3: Application code
FROM base AS application

# Copy installed dependencies from dependencies stage
COPY --from=dependencies /root/.local /home/trader/.local

# Set PATH to include pip packages
ENV PATH="/home/trader/.local/bin:${PATH}"

# Copy application code
COPY . .

# Create necessary directories with proper permissions
RUN mkdir -p logs backups data && \
    chown -R trader:trader logs backups data

# Create health check script
RUN echo '#!/bin/bash\n\
curl -f http://localhost:8000/health || exit 1\n\
echo "Health check passed"' > /app/healthcheck.sh && \
    chmod +x /app/healthcheck.sh

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD /app/healthcheck.sh

# Switch to non-root user
USER trader

# Expose ports
EXPOSE 8000 8050

# Start application
CMD ["python", "-m", "src.main"]
