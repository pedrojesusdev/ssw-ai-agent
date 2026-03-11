FROM python:3.11-slim

LABEL maintainer="TI Transportadora"
LABEL description="Agente de IA SSW — Correção de Imagens"

# ── Variáveis de build ────────────────────────────────────────
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# ── Dependências do sistema ───────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    # Tesseract OCR + idioma português
    tesseract-ocr \
    tesseract-ocr-por \
    tesseract-ocr-eng \
    # OpenCV
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libgomp1 \
    # Utilitários
    curl \
    && rm -rf /var/lib/apt/lists/*

# ── Diretório de trabalho ─────────────────────────────────────
WORKDIR /app

# ── Instalar dependências Python ──────────────────────────────
COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

# ── Copiar código da aplicação ────────────────────────────────
COPY . .

# ── Criar diretórios necessários ──────────────────────────────
RUN mkdir -p tmp/uploads tmp/processadas tmp/rejeitadas logs data

# ── Expor porta ───────────────────────────────────────────────
EXPOSE 8000

# ── Healthcheck ───────────────────────────────────────────────
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

# ── Comando de inicialização ──────────────────────────────────
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
