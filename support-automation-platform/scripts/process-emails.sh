#!/bin/bash
# ============================================
# Script para processar e-mails manualmente
# ============================================

echo "📧 Iniciando processamento de e-mails..."

# Parâmetros opcionais
LABEL="${1:-Suporte}"
MAX_RESULTS="${2:-10}"

echo "   Label: $LABEL"
echo "   Max Results: $MAX_RESULTS"
echo ""

# Chama o endpoint de processamento
response=$(curl -s -X POST "http://localhost:8001/process" \
    -H "Content-Type: application/json" \
    -d "{\"label\": \"$LABEL\", \"max_results\": $MAX_RESULTS}")

echo "Resposta:"
echo "$response" | python3 -m json.tool 2>/dev/null || echo "$response"
