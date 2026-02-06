#!/bin/bash
# ============================================
# Script para iniciar ambiente de desenvolvimento
# ============================================

set -e

echo "🚀 Iniciando Support Automation Platform..."

# Verifica se .env existe
if [ ! -f .env ]; then
    echo "⚠️  Arquivo .env não encontrado!"
    echo "   Copie .env.example para .env e configure as credenciais."
    exit 1
fi

# Carrega variáveis
source .env

# Verifica credenciais obrigatórias
if [ -z "$OPENAI_API_KEY" ]; then
    echo "❌ OPENAI_API_KEY não configurada!"
    exit 1
fi

if [ -z "$GMAIL_CLIENT_ID" ]; then
    echo "❌ GMAIL_CLIENT_ID não configurada!"
    exit 1
fi

# Build e start
echo "📦 Construindo containers..."
docker-compose build

echo "🐳 Iniciando serviços..."
docker-compose up -d

# Aguarda serviços
echo "⏳ Aguardando serviços iniciarem..."
sleep 10

# Health check
echo "🔍 Verificando health dos serviços..."

services=("8001" "8002" "8003" "8004" "8005" "8006" "8007")
for port in "${services[@]}"; do
    if curl -s "http://localhost:$port/health" > /dev/null; then
        echo "   ✅ Serviço na porta $port está saudável"
    else
        echo "   ⚠️  Serviço na porta $port não respondeu"
    fi
done

echo ""
echo "✅ Plataforma iniciada!"
echo ""
echo "📊 URLs dos serviços:"
echo "   Email Ingest:        http://localhost:8001"
echo "   Preprocessing:       http://localhost:8002"
echo "   RAG Retrieval:       http://localhost:8003"
echo "   Knowledge Filter:    http://localhost:8004"
echo "   AI Response:         http://localhost:8005"
echo "   Conversation Memory: http://localhost:8006"
echo "   Email Response:      http://localhost:8007"
echo ""
echo "📝 Para ver logs: docker-compose logs -f"
echo "🛑 Para parar: docker-compose down"
