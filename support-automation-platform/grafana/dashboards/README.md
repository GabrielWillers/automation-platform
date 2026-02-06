# Grafana Dashboards

Este diretório contém dashboards pré-configurados para o Support Automation Platform.

## Dashboards Disponíveis

Os dashboards podem ser criados através da interface web do Grafana ou importados como JSON.

### Dashboards Recomendados:

1. **Overview Dashboard** - Visão geral do sistema
   - Status de saúde de todos os serviços
   - Total de emails processados
   - Taxa de requisições por serviço
   - Latência (p95, p99)
   - Taxa de erro

2. **Queue Monitoring Dashboard** - Monitoramento de filas
   - Profundidade de cada fila
   - Taxa de publicação/consumo de mensagens
   - Tempo de processamento
   - Mensagens em DLQ (com alertas)
   - Número de consumidores por fila

3. **Business Metrics Dashboard** - Métricas de negócio
   - Emails processados (sucesso/falha)
   - Distribuição de scores RAG
   - Uso de tokens de IA por modelo
   - Níveis de confiança das respostas
   - Chamadas de APIs externas

4. **External APIs Dashboard** - Monitoramento de APIs externas
   - OpenAI (embeddings, chat)
   - Pinecone (queries)
   - Gmail (fetch, send)
   - Latência e rate limits

## Como Criar Dashboards

### Via Interface Web (Recomendado)

1. Acesse Grafana: http://localhost:3000
2. Login: admin / admin_grafana_2026
3. Navegue para "Dashboards" → "New" → "New Dashboard"
4. Adicione painéis com as queries Prometheus abaixo

### Queries Prometheus Úteis

**Service Health:**
```promql
up{job=~"email-ingest|preprocessing|rag-retrieval|knowledge-filter|ai-response|conversation-memory|email-response"}
```

**Request Rate:**
```promql
rate(http_requests_total[5m])
```

**Latency (p95):**
```promql
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))
```

**Queue Depth:**
```promql
rabbitmq_queue_messages{queue!~".*dlq.*"}
```

**DLQ Messages:**
```promql
rabbitmq_queue_messages{queue=~".*dlq.*"}
```

**Error Rate:**
```promql
rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m])
```

**Emails Processed:**
```promql
rate(emails_processed_total{status="success"}[5m])
```

**AI Tokens Used:**
```promql
rate(ai_tokens_used_total[5m])
```

## Exportar/Importar Dashboards

### Exportar
1. Abra o dashboard
2. Clique em "Dashboard settings" (ícone de engrenagem)
3. "JSON Model" → Copie o JSON
4. Salve como arquivo neste diretório

### Importar
1. "Dashboards" → "New" → "Import"
2. Cole o JSON ou faça upload do arquivo
3. Selecione "Prometheus" como datasource

## Alertas

Alertas são configurados no Prometheus (ver `prometheus/alerts.yml`).
Grafana pode visualizar os alertas ativos:
- "Alerting" → "Alert rules" no menu lateral
