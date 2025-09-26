# Stage 1: Node.js Builder
FROM node:20-slim AS builder

WORKDIR /app

# Install system dependencies for native compilation
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy package files
COPY package*.json ./

# Install dependencies
RUN npm ci --omit=dev

# Copy source code
COPY . .

# Build Next.js application
RUN npm run build

# Stage 2: Python Runtime for Backend
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    git \
    build-essential \
    cmake \
    sqlite3 \
    libsqlite3-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Node.js 20
RUN curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs

# Copy Python requirements and install
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir --timeout=120 -r requirements.txt

# Copy built Next.js app from builder stage
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/package*.json ./
COPY --from=builder /app/node_modules ./node_modules
COPY --from=builder /app/next.config.js ./

# Rebuild native modules to match the runtime environment
RUN npm rebuild better-sqlite3 --build-from-source && \
    npm cache clean --force

# Copy Python backend code
COPY cli/ ./cli/
COPY core/ ./core/
COPY generators/ ./generators/
COPY processors/ ./processors/
COPY quality/ ./quality/
COPY services/ ./services/
COPY utils/ ./utils/
COPY config/ ./config/
COPY .env ./


# Copy Next.js source files
COPY app/ ./app/
COPY components/ ./components/
COPY lib/ ./lib/
COPY tsconfig.json ./
COPY tailwind.config.js ./
COPY postcss.config.js ./

# Create directories
RUN mkdir -p config logs data database uploads tests && \
    chmod -R 755 database uploads data

# Environment variables
ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV PYTHONIOENCODING=utf-8
ENV NODE_ENV=production
ENV PORT=3000

# Health check
HEALTHCHECK --interval=30s --timeout=30s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:3000/api/health || exit 1

# Port
EXPOSE 3000

# Entrypoint
RUN echo '#!/bin/bash\n\
case "$1" in\n\
    "nextjs")\n\
        echo "Starting Next.js application..."\n\
        npm start\n\
        ;;\n\
    "cli")\n\
        shift\n\
        echo "Starting CLI..."\n\
        python cli/main.py "$@"\n\
        ;;\n\
    *)\n\
        echo "Usage: docker run <image> [nextjs|cli]"\n\
        exit 1\n\
        ;;\n\
esac' > /app/entrypoint.sh && chmod +x /app/entrypoint.sh

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["nextjs"]