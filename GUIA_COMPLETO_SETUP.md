# 📘 Guia Completo de Setup - Support Automation Platform

Documentação passo a passo para configurar e executar todo o projeto desde o início.

---

## 📋 Índice

1. [Visão Geral do Sistema](#visão-geral-do-sistema)
2. [Pré-requisitos](#pré-requisitos)
3. [Estrutura do Projeto](#estrutura-do-projeto)
4. [Configuração Inicial](#configuração-inicial)
5. [Setup de Serviços Externos](#setup-de-serviços-externos)
6. [Deployment Local](#deployment-local)
7. [Verificação e Testes](#verificação-e-testes)
8. [Monitoramento](#monitoramento)
9. [Troubleshooting](#troubleshooting)
10. [Próximos Passos](#próximos-passos)

---

## 🎯 Visão Geral do Sistema

### Arquitetura

```
┌─────────────────────────────────────────────────────────────────┐
│                  SUPPORT AUTOMATION PLATFORM                     │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  Gmail ──▶ Email Ingest ──▶ Preprocessing ──▶ RAG Retrieval     │
│            :8001            :8002              :8003             │
│                                                   │              │
│                                                   ▼              │
│  Gmail ◀── Email Response ◀── Conv Memory ◀── AI Response       │
│            :8007              :8006            :8005             │
│                                 │                ▲               │
│                                 ▼                │               │
│                            PostgreSQL    Knowledge Filter        │
│                              :5432           :8004               │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Message Queue: RabbitMQ :5672 (Management :15672)       │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
│  ┌──────────────────────────────────────────────────────────┐  │
│  │  Monitoring: Prometheus :9090 + Grafana :3000            │  │
│  └──────────────────────────────────────────────────────────┘  │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

### Componentes Principais

1. **Microserviços (7)**:
   - **Email Ingest** - Monitora Gmail e extrai emails
   - **Preprocessing** - Normaliza e expande texto
   - **RAG Retrieval** - Busca vetorial em Pinecone
   - **Knowledge Filter** - Filtra e decide respostas
   - **AI Response** - Gera respostas com GPT-4
   - **Conversation Memory** - Armazena histórico
   - **Email Response** - Envia respostas via Gmail

2. **Infraestrutura**:
   - **RabbitMQ** - Message broker para comunicação assíncrona
   - **PostgreSQL** - Banco de dados para conversações
   - **Prometheus** - Coleta de métricas
   - **Grafana** - Dashboards e visualização

3. **APIs Externas**:
   - **OpenAI** - Embeddings (text-embedding-ada-002) + Chat (GPT-4)
   - **Pinecone** - Banco vetorial para RAG
   - **Gmail API** - Recebimento e envio de emails

---

## ⚙️ Pré-requisitos

### Software Necessário

| Software | Versão Mínima | Download |
|----------|---------------|----------|
| Docker | 20.10+ | https://docs.docker.com/get-docker/ |
| Docker Compose | 2.0+ | Incluído no Docker Desktop |
| Git | 2.30+ | https://git-scm.com/downloads |
| Python | 3.11+ | https://www.python.org/downloads/ (opcional, para dev) |

**Verificar instalação:**
```bash
docker --version
docker-compose --version
git --version
python --version  # opcional
```

### Contas e Credenciais Necessárias

1. **Google Cloud Platform** (Gmail API)
   - Conta Google Workspace ou Gmail
   - Projeto no Google Cloud Console
   - OAuth 2.0 configurado

2. **OpenAI**
   - Conta OpenAI
   - API Key ativa
   - Créditos disponíveis

3. **Pinecone**
   - Conta Pinecone (Free tier funciona)
   - API Key
   - Índice criado (1536 dimensões)

---

## 📁 Estrutura do Projeto

```
automation-platform/
├── support-automation-platform/          # Microserviços
│   ├── services/
│   │   ├── email-ingest/
│   │   │   ├── app/
│   │   │   │   ├── main.py
│   │   │   │   ├── config.py
│   │   │   │   └── gmail_client.py
│   │   │   ├── Dockerfile
│   │   │   └── requirements.txt
│   │   ├── preprocessing/
│   │   ├── rag-retrieval/
│   │   ├── knowledge-filter/
│   │   ├── ai-response/
│   │   ├── conversation-memory/
│   │   └── email-response/
│   ├── shared/
│   │   ├── models/
│   │   │   ├── email.py
│   │   │   ├── knowledge.py
│   │   │   ├── conversation.py
│   │   │   └── messages.py          # ✨ Novo
│   │   └── utils/
│   │       ├── logging_config.py
│   │       ├── http_client.py
│   │       ├── message_broker.py    # ✨ Novo
│   │       └── prometheus_metrics.py # ✨ Novo
│   ├── infrastructure/
│   │   ├── docker/
│   │   │   └── init-db.sql
│   │   └── rabbitmq/                # ✨ Novo
│   │       └── definitions.json
│   ├── docs/
│   ├── scripts/
│   ├── docker-compose.yml           # ✨ Atualizado
│   ├── .env.example                 # ✨ Atualizado
│   └── IMPLEMENTACAO_STATUS.md      # ✨ Novo
│
├── prometheus/
│   ├── prometheus.yml               # ✨ Atualizado
│   └── alerts.yml                   # ✨ Novo
│
├── grafana/                         # ✨ Novo
│   ├── provisioning/
│   │   ├── datasources/
│   │   │   └── prometheus.yml
│   │   └── dashboards/
│   │       └── dashboards.yml
│   └── dashboards/
│       └── README.md
│
├── README.md
├── TECHNICAL.md
├── DEPLOY.md
└── GUIA_COMPLETO_SETUP.md          # ✨ Este arquivo
```

---

## 🔧 Configuração Inicial

### Passo 1: Clonar/Obter o Projeto

```bash
# Se estiver em um repositório Git
git clone <url-do-repo>
cd automation-platform

# Ou se você já tem os arquivos
cd c:\Users\ADM-INF02\Desktop\automation-platform
```

### Passo 2: Criar Arquivo de Ambiente

```bash
cd support-automation-platform
cp .env.example .env
```

**Editar o arquivo `.env`** com suas credenciais (veja seção de configuração de cada serviço abaixo).

---

## 🌐 Setup de Serviços Externos

### 1. Google Cloud Platform (Gmail API)

#### Passo 1.1: Criar Projeto no Google Cloud

1. Acesse: https://console.cloud.google.com/
2. Clique em "Selecionar projeto" → "Novo projeto"
3. Nome: `Support Automation` (ou outro)
4. Clique em "Criar"

#### Passo 1.2: Habilitar Gmail API

1. No menu lateral: "APIs e serviços" → "Biblioteca"
2. Busque por "Gmail API"
3. Clique em "Ativar"

#### Passo 1.3: Configurar OAuth 2.0

1. "APIs e serviços" → "Credenciais"
2. "Criar credenciais" → "ID do cliente OAuth 2.0"
3. Tipo de aplicativo: "Aplicativo da Web"
4. Nome: `Support Automation Client`
5. URIs de redirecionamento autorizados:
   - `http://localhost:8080`
   - `https://developers.google.com/oauthplayground`
6. Clique em "Criar"
7. **Copie o Client ID e Client Secret** (guardar para o .env)

#### Passo 1.4: Gerar Refresh Token

**Opção A: Via OAuth Playground (Mais Fácil)**

1. Acesse: https://developers.google.com/oauthplayground
2. Clique no ícone de engrenagem (⚙️) no canto superior direito
3. Marque "Use your own OAuth credentials"
4. Cole seu Client ID e Client Secret
5. No lado esquerdo, em "Step 1":
   - Busque "Gmail API v1"
   - Marque: `https://www.googleapis.com/auth/gmail.modify`
   - Marque: `https://www.googleapis.com/auth/gmail.send`
6. Clique em "Authorize APIs"
7. Faça login com sua conta Gmail
8. Autorize as permissões
9. Em "Step 2", clique em "Exchange authorization code for tokens"
10. **Copie o Refresh Token** (guardar para o .env)

**Opção B: Via Script Python**

```python
# Criar arquivo: get_gmail_token.py
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send'
]

# Baixe o credentials.json do Google Cloud Console
flow = InstalledAppFlow.from_client_secrets_file(
    'credentials.json', SCOPES)

creds = flow.run_local_server(port=8080)
print(f"Refresh Token: {creds.refresh_token}")
```

```bash
pip install google-auth-oauthlib
python get_gmail_token.py
```

#### Passo 1.5: Configurar Label no Gmail

1. Acesse seu Gmail
2. Crie uma label chamada "Suporte" (ou outro nome)
3. Emails com essa label serão processados pelo sistema

#### Passo 1.6: Atualizar .env

```bash
GMAIL_CLIENT_ID=seu-client-id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=seu-client-secret
GMAIL_REFRESH_TOKEN=seu-refresh-token
GMAIL_USER_EMAIL=seu-email@gmail.com
GMAIL_LABEL_TO_PROCESS=Suporte
```

---

### 2. OpenAI API

#### Passo 2.1: Criar Conta e Obter API Key

1. Acesse: https://platform.openai.com/signup
2. Crie uma conta (ou faça login)
3. Vá para: https://platform.openai.com/api-keys
4. Clique em "Create new secret key"
5. Nome: `Support Automation`
6. **Copie a API Key** (só aparece uma vez!)

#### Passo 2.2: Adicionar Créditos

1. "Settings" → "Billing"
2. Adicione método de pagamento
3. Adicione créditos (mínimo $5 recomendado para testes)

#### Passo 2.3: Verificar Modelos Disponíveis

```bash
# Testar API Key
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer sua-api-key"
```

#### Passo 2.4: Atualizar .env

```bash
OPENAI_API_KEY=sk-proj-seu-api-key-aqui
OPENAI_MODEL=gpt-4-turbo-preview  # ou gpt-4, gpt-3.5-turbo
```

---

### 3. Pinecone (Base Vetorial)

#### Passo 3.1: Criar Conta

1. Acesse: https://www.pinecone.io/
2. Clique em "Start Free"
3. Crie uma conta

#### Passo 3.2: Criar API Key

1. Após login, vá para "API Keys"
2. Copie a API Key existente (ou crie uma nova)

#### Passo 3.3: Criar Índice

**Via Interface Web:**
1. Clique em "Create Index"
2. Configurações:
   - **Name**: `support-knowledge`
   - **Dimensions**: `1536` (para text-embedding-ada-002)
   - **Metric**: `cosine`
   - **Cloud**: `AWS`
   - **Region**: `us-east-1` (ou mais próximo de você)
3. Clique em "Create Index"

**Via Python Script:**

```python
# Criar arquivo: setup_pinecone.py
from pinecone import Pinecone, ServerlessSpec

# Substitua com sua API Key
pc = Pinecone(api_key="sua-pinecone-api-key")

# Criar índice
pc.create_index(
    name="support-knowledge",
    dimension=1536,  # text-embedding-ada-002 da OpenAI
    metric="cosine",
    spec=ServerlessSpec(
        cloud="aws",
        region="us-east-1"
    )
)

print("Índice criado com sucesso!")

# Verificar
print(f"Índices disponíveis: {pc.list_indexes()}")
```

```bash
pip install pinecone-client
python setup_pinecone.py
```

#### Passo 3.4: Atualizar .env

```bash
PINECONE_API_KEY=sua-pinecone-api-key
PINECONE_ENVIRONMENT=us-east-1  # ou sua região
PINECONE_INDEX_NAME=support-knowledge
```

---

### 4. Configuração Completa do .env

Após configurar todos os serviços, seu `.env` deve estar assim:

```bash
# ============================================
# Support Automation Platform
# Environment Variables
# ============================================

# Ambiente
ENVIRONMENT=development

# ============================================
# Gmail OAuth2 (obrigatório)
# ============================================
GMAIL_CLIENT_ID=123456789.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=GOCSPX-abc123def456
GMAIL_REFRESH_TOKEN=1//abc123def456...
GMAIL_USER_EMAIL=suporte@empresa.com
GMAIL_LABEL_TO_PROCESS=Suporte

# ============================================
# OpenAI API (obrigatório)
# ============================================
OPENAI_API_KEY=sk-proj-abc123def456...
OPENAI_MODEL=gpt-4-turbo-preview

# ============================================
# Pinecone (obrigatório)
# ============================================
PINECONE_API_KEY=abc123-def456-ghi789
PINECONE_ENVIRONMENT=us-east-1
PINECONE_INDEX_NAME=support-knowledge

# ============================================
# PostgreSQL (default via docker-compose)
# ============================================
# DATABASE_URL=postgresql+asyncpg://postgres:postgres@postgres:5432/support_db

# ============================================
# Configurações da Empresa
# ============================================
COMPANY_NAME=Suporte Técnico
COMPANY_SIGNATURE=Equipe de Suporte

# ============================================
# RabbitMQ Configuration
# ============================================
RABBITMQ_USER=support
RABBITMQ_PASS=support_queue_2026
RABBITMQ_VHOST=/support
RABBITMQ_EXCHANGE=support.events
QUEUE_MODE=dual  # Opções: http, queue, dual
RABBITMQ_PREFETCH_COUNT=1

# ============================================
# Monitoring & Metrics
# ============================================
ENABLE_METRICS=true
METRICS_PORT=9000
GRAFANA_PASSWORD=admin_grafana_2026
```

---

## 🚀 Deployment Local

### Opção 1: Iniciar TUDO de Uma Vez

```bash
cd support-automation-platform

# Build e start de todos os containers
docker-compose up -d --build

# Ver logs em tempo real
docker-compose logs -f
```

### Opção 2: Iniciar em Etapas (Recomendado para Primeira Vez)

#### Etapa 1: Infraestrutura (PostgreSQL + RabbitMQ + Monitoring)

```bash
# Iniciar apenas infra
docker-compose up -d postgres rabbitmq prometheus grafana rabbitmq-exporter

# Verificar logs
docker-compose logs -f postgres rabbitmq prometheus grafana

# Aguardar até todos ficarem healthy
docker-compose ps
```

**Verificação:**
- PostgreSQL: `docker exec -it support-postgres psql -U postgres -c "\l"`
- RabbitMQ: Abrir http://localhost:15672 (login: support/support_queue_2026)
- Prometheus: Abrir http://localhost:9090
- Grafana: Abrir http://localhost:3000 (login: admin/admin_grafana_2026)

#### Etapa 2: Microserviços (ordem reversa do pipeline)

**Por que ordem reversa?**
- Evita dependências falhando
- email-response não depende de ninguém (mais seguro começar por ele)
- Cada serviço depende do próximo já estar UP

```bash
# 1. Email Response (nenhuma dependência de serviço)
docker-compose up -d --build email-response
docker-compose logs -f email-response

# Verificar health
curl http://localhost:8007/health
# Deve retornar: {"status":"healthy","service":"email-response",...}

# 2. Conversation Memory (depende de postgres + email-response)
docker-compose up -d --build conversation-memory
docker-compose logs -f conversation-memory
curl http://localhost:8006/health

# 3. AI Response
docker-compose up -d --build ai-response
docker-compose logs -f ai-response
curl http://localhost:8005/health

# 4. Knowledge Filter
docker-compose up -d --build knowledge-filter
docker-compose logs -f knowledge-filter
curl http://localhost:8004/health

# 5. RAG Retrieval
docker-compose up -d --build rag-retrieval
docker-compose logs -f rag-retrieval
curl http://localhost:8003/health

# 6. Preprocessing
docker-compose up -d --build preprocessing
docker-compose logs -f preprocessing
curl http://localhost:8002/health

# 7. Email Ingest (entry point)
docker-compose up -d --build email-ingest
docker-compose logs -f email-ingest
curl http://localhost:8001/health
```

#### Etapa 3: Verificar Todos os Serviços

```bash
# Script para verificar health de todos
for port in 8001 8002 8003 8004 8005 8006 8007; do
  echo "Checking port $port..."
  curl -s http://localhost:$port/health | jq '.status'
done

# Verificar containers
docker-compose ps

# Deve mostrar todos como "Up" e "healthy"
```

---

## ✅ Verificação e Testes

### 1. Verificar RabbitMQ

**Via Management UI:**
1. Abrir: http://localhost:15672
2. Login: `support` / `support_queue_2026`
3. Aba "Exchanges": Verificar `support.events`, `support.dlq`, `support.retry`
4. Aba "Queues": Verificar 6 filas principais + 6 DLQs
5. Aba "Connections": Verificar conexões dos serviços (quando instrumentados)

**Via CLI:**
```bash
# Listar queues
docker exec support-rabbitmq rabbitmqctl list_queues

# Listar exchanges
docker exec support-rabbitmq rabbitmqctl list_exchanges

# Status geral
docker exec support-rabbitmq rabbitmqctl status
```

### 2. Verificar Prometheus

**Via Web UI:**
1. Abrir: http://localhost:9090
2. Menu "Status" → "Targets"
3. Verificar:
   - `prometheus`: UP
   - `rabbitmq`: UP
   - `email-ingest` até `email-response`: UP (quando instrumentados)

**Queries de teste:**
```promql
# Serviços UP
up

# Métricas RabbitMQ
rabbitmq_queue_messages

# Quando instrumentado: HTTP requests
rate(http_requests_total[5m])
```

### 3. Verificar Grafana

1. Abrir: http://localhost:3000
2. Login: `admin` / `admin_grafana_2026`
3. Menu lateral: "Connections" → "Data sources"
4. Verificar: "Prometheus" está conectado (verde)
5. Clicar em "Test" → Deve mostrar "Data source is working"

**Criar dashboard de teste:**
1. "Dashboards" → "New" → "New Dashboard"
2. "Add visualization"
3. Query: `up`
4. Deve mostrar gráfico com serviços UP

### 4. Verificar Métricas dos Serviços

**Quando os serviços estiverem instrumentados:**

```bash
# Verificar endpoint /metrics de cada serviço
for port in 9001 9002 9003 9004 9005 9006 9007; do
  echo "=== Metrics port $port ==="
  curl -s http://localhost:$port/metrics | head -20
  echo ""
done
```

Deve retornar métricas no formato Prometheus:
```
# HELP http_requests_total Total de requisições HTTP recebidas
# TYPE http_requests_total counter
http_requests_total{endpoint="/health",method="GET",service="email-ingest",status="200"} 42.0
```

### 5. Teste de Fluxo Completo (Modo HTTP)

**Enviar email de teste:**

1. Envie um email para a conta configurada em `GMAIL_USER_EMAIL`
2. Adicione a label "Suporte" (ou a configurada)
3. Aguarde ~1 minuto

**Verificar processamento:**

```bash
# Logs do email-ingest
docker-compose logs email-ingest | grep "Processando"

# Verificar PostgreSQL
docker exec -it support-postgres psql -U postgres -d support_db -c "SELECT * FROM conversations ORDER BY created_at DESC LIMIT 5;"
```

**Monitorar no Grafana:**
- Query: `rate(emails_processed_total[5m])`
- Deve mostrar incremento quando emails são processados

---

## 📊 Monitoramento

### Prometheus - Queries Úteis

```promql
# Saúde dos serviços
up{job=~"email-ingest|preprocessing|rag-retrieval|knowledge-filter|ai-response|conversation-memory|email-response"}

# Taxa de requisições HTTP por serviço
rate(http_requests_total[5m])

# Latência p95
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Profundidade das filas
rabbitmq_queue_messages{queue!~".*dlq.*"}

# Mensagens em DLQ (deve ser 0)
rabbitmq_queue_messages{queue=~".*dlq.*"}

# Taxa de erro
rate(http_requests_total{status=~"5.."}[5m]) / rate(http_requests_total[5m])

# Emails processados
rate(emails_processed_total{status="success"}[5m])

# Tokens OpenAI usados
rate(ai_tokens_used_total[5m])
```

### Alertas Configurados

Ver todos os alertas em: http://localhost:9090/alerts

**Principais alertas:**
- **ServiceDown**: Serviço parado por >2min
- **QueueDepthHigh**: Fila com >1000 mensagens
- **DeadLetterQueueNotEmpty**: Mensagens em DLQ
- **HighRequestLatency**: p95 > 2s
- **HighHTTPErrorRate**: Taxa de erro > 5%
- **OpenAIAPIErrors**: Erros na API OpenAI

### Grafana - Dashboards Recomendados

**Dashboard 1: System Overview**
- Status de todos os serviços (UP/DOWN)
- Total de emails processados (24h)
- Taxa de requisições por serviço
- Latência p95/p99
- Taxa de erro

**Dashboard 2: Queue Health**
- Profundidade de cada fila (gráfico de linha)
- Mensagens em DLQ (com alerta vermelho se > 0)
- Taxa de publicação/consumo
- Tempo de processamento por fila
- Número de consumidores

**Dashboard 3: Business Metrics**
- Emails: success vs failed (pie chart)
- Distribuição de scores RAG (histogram)
- Tokens OpenAI por modelo (stacked area)
- Nível de confiança das respostas
- Chamadas de APIs externas

**Importar dashboards:**
1. Salve o JSON do dashboard em `grafana/dashboards/`
2. Grafana detecta automaticamente (provisioning)
3. Ou importe via UI: "Dashboards" → "New" → "Import"

---

## 🔍 Troubleshooting

### Problema: Containers não sobem

**Sintomas:**
```bash
docker-compose ps
# Mostra status "Restarting" ou "Exit 1"
```

**Solução:**
```bash
# Ver logs detalhados
docker-compose logs <nome-do-serviço>

# Verificar recursos do Docker
docker system df
docker system prune  # Remove containers/images não usados

# Verificar .env
cat .env | grep -v "^#" | grep -v "^$"  # Mostrar apenas variáveis definidas
```

### Problema: RabbitMQ não conecta

**Sintomas:**
- Serviços logam: "Erro ao conectar ao RabbitMQ"
- RabbitMQ Management UI não abre

**Solução:**
```bash
# Verificar se RabbitMQ está rodando
docker-compose ps rabbitmq

# Ver logs do RabbitMQ
docker-compose logs rabbitmq

# Reiniciar RabbitMQ
docker-compose restart rabbitmq

# Verificar portas
netstat -an | grep 5672
netstat -an | grep 15672
```

### Problema: Prometheus não coleta métricas

**Sintomas:**
- Targets aparecem como "DOWN" em http://localhost:9090/targets

**Solução:**
```bash
# Verificar se serviços expõem métricas
curl http://localhost:9001/metrics  # email-ingest
curl http://localhost:9002/metrics  # preprocessing
# ... para todos os serviços

# Verificar config do Prometheus
docker exec support-prometheus cat /etc/prometheus/prometheus.yml

# Reload config (se alterou prometheus.yml)
curl -X POST http://localhost:9090/-/reload

# Ver logs do Prometheus
docker-compose logs prometheus
```

### Problema: Gmail API retorna erro de autenticação

**Sintomas:**
- Logs: "Error 401: Unauthorized"
- Emails não são buscados

**Solução:**
```bash
# Verificar credenciais no .env
grep GMAIL .env

# Testar refresh token (criar teste.py):
```

```python
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

creds = Credentials(
    token=None,
    refresh_token="SEU_REFRESH_TOKEN",
    client_id="SEU_CLIENT_ID",
    client_secret="SEU_CLIENT_SECRET",
    token_uri="https://oauth2.googleapis.com/token"
)

service = build('gmail', 'v1', credentials=creds)
results = service.users().labels().list(userId='me').execute()
print("Labels:", results.get('labels', []))
```

```bash
pip install google-api-python-client google-auth
python teste.py
```

### Problema: OpenAI retorna erro 429 (Rate Limit)

**Sintomas:**
- Logs: "Rate limit exceeded"
- Respostas não são geradas

**Solução:**
1. Verificar tier da conta OpenAI: https://platform.openai.com/account/limits
2. Adicionar delay entre requisições (implementar rate limiting)
3. Considerar upgrade de tier
4. Usar modelo mais barato (gpt-3.5-turbo) para testes

### Problema: Pinecone retorna erro de dimensão

**Sintomas:**
- Logs: "Dimension mismatch: expected 1536, got X"

**Solução:**
```bash
# Verificar dimensão do índice
python
>>> from pinecone import Pinecone
>>> pc = Pinecone(api_key="sua-key")
>>> pc.describe_index("support-knowledge")
# Deve mostrar: dimension=1536

# Se estiver errado, deletar e recriar
>>> pc.delete_index("support-knowledge")
>>> pc.create_index(name="support-knowledge", dimension=1536, metric="cosine", ...)
```

### Problema: PostgreSQL - tabelas não existem

**Sintomas:**
- Logs: `relation "conversations" does not exist`

**Solução:**
```bash
# Verificar se init-db.sql foi executado
docker exec -it support-postgres psql -U postgres -d support_db -c "\dt"

# Se vazio, executar manualmente
docker exec -i support-postgres psql -U postgres -d support_db < infrastructure/docker/init-db.sql

# Ou recriar container
docker-compose down -v
docker-compose up -d postgres
```

### Problema: Containers consumindo muita memória

**Solução:**
```bash
# Ver uso de recursos
docker stats

# Limitar no docker-compose.yml (já está configurado)
# Cada serviço tem:
# deploy.resources.limits.memory: 512M

# Ajustar se necessário
# Reiniciar
docker-compose down
docker-compose up -d
```

### Logs Úteis

```bash
# Todos os serviços
docker-compose logs -f

# Serviço específico
docker-compose logs -f email-ingest

# Últimas 100 linhas
docker-compose logs --tail=100 preprocessing

# Desde timestamp
docker-compose logs --since 2024-01-01T10:00:00

# Filtrar por texto
docker-compose logs email-ingest | grep ERROR
```

---

## 🎯 Próximos Passos

### 1. Instrumentar os Microserviços (Fase 2)

Atualmente, apenas a infraestrutura está completa. Para ativar RabbitMQ e métricas nos serviços:

📄 **Consulte: [IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md)**

Esse arquivo contém:
- Padrão de código para cada serviço
- Exemplos completos
- Mapeamento de filas
- Ordem de implementação

### 2. Popular Base de Conhecimento

```python
# Criar script: populate_knowledge.py
import json
from pinecone import Pinecone
from openai import OpenAI

openai_client = OpenAI(api_key="sua-key")
pc = Pinecone(api_key="sua-pinecone-key")
index = pc.Index("support-knowledge")

# Exemplos de problemas/soluções
knowledge_base = [
    {
        "id": "vpn-001",
        "problema": "VPN não conecta após atualização do Windows",
        "solucao": "Reinstalar cliente VPN versão 2.4.1 e verificar firewall",
        "categoria": "VPN"
    },
    {
        "id": "printer-001",
        "problema": "Impressora não imprime documentos coloridos",
        "solucao": "Verificar configuração de driver e reinstalar se necessário",
        "categoria": "Impressora"
    },
    # ... adicione mais
]

for doc in knowledge_base:
    texto = f"Problema: {doc['problema']}\n\nSolução: {doc['solucao']}"

    # Gerar embedding
    response = openai_client.embeddings.create(
        model="text-embedding-ada-002",
        input=texto
    )
    embedding = response.data[0].embedding

    # Indexar no Pinecone
    index.upsert(vectors=[{
        "id": doc['id'],
        "values": embedding,
        "metadata": {
            "problema": doc['problema'],
            "solucao": doc['solucao'],
            "categoria": doc['categoria'],
            "texto": texto[:1000]  # Primeiros 1000 chars
        }
    }])
    print(f"Indexado: {doc['id']}")

print("Base de conhecimento populada!")
```

```bash
pip install pinecone-client openai
python populate_knowledge.py
```

### 3. Criar Dashboards Grafana

Use as queries da seção [Monitoramento](#monitoramento) para criar dashboards visuais.

**Template de dashboard básico:**
1. "Dashboards" → "New" → "New Dashboard"
2. "Add visualization"
3. Selecionar "Prometheus" como datasource
4. Adicionar painéis:
   - **Service Status**: `up{job=~"email-.*"}`
   - **Request Rate**: `rate(http_requests_total[5m])`
   - **Queue Depth**: `rabbitmq_queue_messages`
   - **Error Rate**: `rate(http_requests_total{status=~"5.."}[5m])`

### 4. Configurar Alertas

Os alertas já estão configurados em `prometheus/alerts.yml`. Para receber notificações:

**Opção 1: Email (via Alertmanager)**
```yaml
# Criar: prometheus/alertmanager.yml
global:
  smtp_smarthost: 'smtp.gmail.com:587'
  smtp_from: 'alertas@empresa.com'
  smtp_auth_username: 'seu-email@gmail.com'
  smtp_auth_password: 'app-password'

route:
  receiver: 'email-alerts'

receivers:
  - name: 'email-alerts'
    email_configs:
      - to: 'admin@empresa.com'
```

**Opção 2: Slack**
```yaml
receivers:
  - name: 'slack-alerts'
    slack_configs:
      - api_url: 'https://hooks.slack.com/services/...'
        channel: '#alertas'
```

### 5. Backup e Disaster Recovery

**PostgreSQL:**
```bash
# Backup
docker exec support-postgres pg_dump -U postgres support_db > backup_$(date +%Y%m%d).sql

# Restore
docker exec -i support-postgres psql -U postgres support_db < backup_20240101.sql
```

**Pinecone:**
```python
# Exportar todos os vetores
index = pc.Index("support-knowledge")
results = index.query(vector=[0]*1536, top_k=10000, include_metadata=True)

import json
with open("pinecone_backup.json", "w") as f:
    json.dump(results, f)
```

**RabbitMQ:**
```bash
# Backup definitions
docker exec support-rabbitmq rabbitmqctl export_definitions /tmp/definitions.json
docker cp support-rabbitmq:/tmp/definitions.json ./rabbitmq_backup.json
```

### 6. Otimizações de Performance

**Cache de Embeddings:**
- Implementar Redis para cachear embeddings recentes
- Reduz custos da API OpenAI
- Acelera queries repetidas

**Batch Processing:**
- Processar múltiplos emails de uma vez
- Reduz overhead de conexões

**Connection Pooling:**
- Já implementado no PostgreSQL (via SQLAlchemy)
- Configurar pool size adequado ao volume

---

## 📚 Referências

### Documentação Oficial

- **Docker**: https://docs.docker.com/
- **Docker Compose**: https://docs.docker.com/compose/
- **FastAPI**: https://fastapi.tiangolo.com/
- **OpenAI API**: https://platform.openai.com/docs/
- **Pinecone**: https://docs.pinecone.io/
- **Gmail API**: https://developers.google.com/gmail/api
- **RabbitMQ**: https://www.rabbitmq.com/documentation.html
- **Prometheus**: https://prometheus.io/docs/
- **Grafana**: https://grafana.com/docs/

### Arquivos do Projeto

- **README.md**: Visão geral e features
- **TECHNICAL.md**: Arquitetura técnica detalhada
- **DEPLOY.md**: Guia de deployment
- **IMPLEMENTACAO_STATUS.md**: Status da implementação RabbitMQ + Prometheus

### Suporte

Para dúvidas:
1. Verificar logs: `docker-compose logs <serviço>`
2. Consultar seção [Troubleshooting](#troubleshooting)
3. Revisar documentação oficial dos serviços

---

**Última atualização:** 2026-02-05
**Versão:** 2.0 (com RabbitMQ + Prometheus)
**Status:** Infraestrutura completa, serviços aguardando instrumentação

✅ Tudo pronto para começar! Siga os passos em ordem e você terá o sistema rodando.
