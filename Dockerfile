# ── Stage 1: Build frontend ──────────────────────────────
FROM node:20-alpine AS frontend-build

WORKDIR /build/client

COPY client/package.json client/package-lock.json* ./
RUN npm ci --no-audit --no-fund

COPY client/ ./
RUN npm run build

# ── Stage 2: Python runtime ──────────────────────────────
FROM python:3.11-slim

WORKDIR /app

# Install production deps (no pytest/httpx)
COPY server/requirements.prod.txt ./
RUN pip install --no-cache-dir -r requirements.prod.txt

# Copy backend
COPY server/ ./

# Copy built frontend
COPY --from=frontend-build /build/client/dist /app/static

# Entrypoint
RUN chmod +x /app/entrypoint.sh

# Data dir for SQLite volume mount
RUN mkdir -p /app/data

EXPOSE 8000

ENV DB_URL=sqlite:////app/data/auth_unify.db

CMD ["/app/entrypoint.sh"]
