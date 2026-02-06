# Dockerfile para Microserviço de Automação de Suporte
# ======================================================
# Otimizado para segurança e tamanho reduzido

# Usar Alpine para imagem menor e mais segura
FROM python:3.11-alpine AS builder

# Instalar dependências de build
RUN apk add --no-cache \
    gcc \
    musl-dev \
    libffi-dev \
    openssl-dev

# Criar ambiente virtual
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copiar e instalar dependências
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt


# Imagem final (multi-stage para reduzir tamanho)
FROM python:3.11-alpine

# Metadados
LABEL maintainer="support-automation"
LABEL description="Microserviço de automação de suporte com REGEX e RAG"
LABEL version="2.0.0"

# Instalar dependências de runtime apenas
RUN apk add --no-cache \
    ca-certificates \
    tzdata && \
    # Criar diretórios necessários
    mkdir -p /app/.cache /app/.metrics && \
    # Criar usuário não-root
    adduser -D -u 1000 appuser && \
    chown -R appuser:appuser /app

# Copiar ambiente virtual do builder
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Definir diretório de trabalho
WORKDIR /app

# Variáveis de ambiente
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    TZ=America/Sao_Paulo

# Copiar código da aplicação
COPY --chown=appuser:appuser support_automation.py .
COPY --chown=appuser:appuser setup_pinecone.py .
COPY --chown=appuser:appuser example_usage.py .

# Trocar para usuário não-root
USER appuser

# Volumes para persistência de cache e métricas
VOLUME ["/app/.cache", "/app/.metrics"]

# Healthcheck melhorado
HEALTHCHECK --interval=5m --timeout=10s --start-period=30s --retries=3 \
    CMD python -c "from support_automation import Config; Config.validate()" || exit 1

# Expor porta para métricas Prometheus (opcional)
EXPOSE 9090

# Comando padrão
CMD ["python", "support_automation.py"]
