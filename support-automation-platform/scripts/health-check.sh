#!/bin/bash
# ============================================
# Script para verificar health de todos os serviços
# ============================================

echo "🔍 Verificando health dos serviços..."
echo ""

services=(
    "8001:email-ingest"
    "8002:preprocessing"
    "8003:rag-retrieval"
    "8004:knowledge-filter"
    "8005:ai-response"
    "8006:conversation-memory"
    "8007:email-response"
)

all_healthy=true

for service in "${services[@]}"; do
    port="${service%%:*}"
    name="${service##*:}"

    response=$(curl -s "http://localhost:$port/health" 2>/dev/null)

    if [ $? -eq 0 ] && [ -n "$response" ]; then
        status=$(echo "$response" | grep -o '"status":"[^"]*"' | cut -d'"' -f4)
        if [ "$status" = "healthy" ]; then
            echo "✅ $name (:$port) - healthy"
        else
            echo "⚠️  $name (:$port) - $status"
            all_healthy=false
        fi
    else
        echo "❌ $name (:$port) - não respondeu"
        all_healthy=false
    fi
done

echo ""
if [ "$all_healthy" = true ]; then
    echo "✅ Todos os serviços estão saudáveis!"
    exit 0
else
    echo "⚠️  Alguns serviços não estão saudáveis"
    exit 1
fi
