# 🤖 Support Automation Platform

Sistema de suporte automatizado baseado em microserviços com IA e RAG (Retrieval Augmented Generation).

## 📋 Visão Geral

Esta plataforma substitui fluxos n8n para processamento automatizado de e-mails de suporte, utilizando:

- **Gmail API** para monitoramento de e-mails
- **OpenAI** para geração de embeddings e respostas
- **Pinecone** para busca vetorial (RAG)
- **PostgreSQL** para histórico de conversas
- **Docker/Kubernetes** para containerização

## 🏗️ Arquitetura

```
┌─────────────────────────────────────────────────────────────────────────┐
│                     SUPPORT AUTOMATION PLATFORM                          │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  Gmail ──▶ Email Ingest ──▶ Preprocessing ──▶ RAG Retrieval             │
│            :8001            :8002              :8003                     │
│                                                   │                      │
│                                                   ▼                      │
│  Gmail ◀── Email Response ◀── Conv. Memory ◀── AI Response              │
│            :8007              :8006             :8005                    │
│                                 │                 ▲                      │
│                                 ▼                 │                      │
│                            PostgreSQL    Knowledge Filter                │
│                              :5432           :8004                       │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

## 🚀 Quick Start

### 1. Clone e Configure

```bash
# Clone o repositório
cd support-automation-platform

# Copie o arquivo de ambiente
cp .env.example .env

# Configure as variáveis obrigatórias no .env
```

### 2. Configure as Credenciais

Edite o arquivo `.env` com suas credenciais:

```env
# Gmail OAuth2
GMAIL_CLIENT_ID=your-client-id.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=your-client-secret
GMAIL_REFRESH_TOKEN=your-refresh-token
GMAIL_USER_EMAIL=suporte@empresa.com

# OpenAI
OPENAI_API_KEY=sk-your-openai-api-key

# Pinecone
PINECONE_API_KEY=your-pinecone-api-key
PINECONE_INDEX_NAME=support-knowledge
```

### 3. Inicie com Docker Compose

```bash
# Build e start de todos os serviços
docker-compose up -d --build

# Verifique os logs
docker-compose logs -f

# Verifique health de todos os serviços
curl http://localhost:8001/health  # Email Ingest
curl http://localhost:8002/health  # Preprocessing
curl http://localhost:8003/health  # RAG Retrieval
curl http://localhost:8004/health  # Knowledge Filter
curl http://localhost:8005/health  # AI Response
curl http://localhost:8006/health  # Conversation Memory
curl http://localhost:8007/health  # Email Response
```

## 📦 Microserviços

| Serviço | Porta | Descrição |
|---------|-------|-----------|
| **email-ingest** | 8001 | Monitora Gmail, extrai e-mails não lidos |
| **preprocessing** | 8002 | Normaliza texto, expande termos técnicos |
| **rag-retrieval** | 8003 | Gera embeddings, consulta Pinecone |
| **knowledge-filter** | 8004 | Filtra, deduplica, decide se responde |
| **ai-response** | 8005 | Gera respostas em HTML via OpenAI |
| **conversation-memory** | 8006 | Armazena histórico em PostgreSQL |
| **email-response** | 8007 | Envia respostas via Gmail API |

## 🔧 API Endpoints

### Email Ingest Service (:8001)

```bash
# Buscar e-mails não lidos
POST /fetch
{
  "label": "Suporte",
  "max_results": 10
}

# Processar e-mails (pipeline completo)
POST /process
```

### RAG Retrieval Service (:8003)

```bash
# Busca simples
POST /search
{
  "query": "como configurar o VHF",
  "top_k": 5
}

# Inserir documentos na base
POST /upsert
{
  "documents": [
    {"id": "doc1", "content": "...", "source": "manual.pdf"}
  ]
}
```

### AI Response Service (:8005)

```bash
# Gerar resposta simples
POST /generate-simple
{
  "question": "Como resetar o equipamento?",
  "knowledge": "Para resetar, pressione...",
  "sender_name": "João"
}
```

### Conversation Memory Service (:8006)

```bash
# Buscar histórico de thread
GET /thread/{thread_id}

# Buscar contexto resumido
GET /thread/{thread_id}/context

# Estatísticas
GET /stats
```

## 📊 Fluxo de Processamento

1. **Email Ingest**: Busca e-mails com label "Suporte"
2. **Preprocessing**: Normaliza texto, expande termos (VHF → radio vhf...)
3. **RAG Retrieval**: Gera embedding, busca TOP 5 no Pinecone
4. **Knowledge Filter**: Filtra score ≥ 0.50, deduplica, decide resposta
5. **AI Response**: Gera resposta em HTML (PT-BR, 2-5 frases)
6. **Conversation Memory**: Salva no PostgreSQL
7. **Email Response**: Envia resposta, marca como lido, remove label

## 🛡️ Segurança

- ✅ Secrets via variáveis de ambiente
- ✅ OAuth2 para Gmail
- ✅ Usuário não-root nos containers
- ✅ Health checks em todos serviços
- ✅ Logs estruturados (JSON)
- ✅ Sem dados sensíveis em logs

## 📁 Estrutura do Projeto

```
support-automation-platform/
├── docker-compose.yml
├── .env.example
├── README.md
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API_CONTRACTS.md
│   └── SECURITY.md
├── shared/
│   ├── models/
│   │   ├── email.py
│   │   ├── knowledge.py
│   │   └── conversation.py
│   └── utils/
│       ├── logging_config.py
│       └── http_client.py
├── services/
│   ├── email-ingest/
│   ├── preprocessing/
│   ├── rag-retrieval/
│   ├── knowledge-filter/
│   ├── ai-response/
│   ├── conversation-memory/
│   └── email-response/
└── infrastructure/
    ├── docker/
    └── kubernetes/
```

## 🔄 Melhorias Futuras

- [ ] Message Queue (RabbitMQ/Kafka) para desacoplamento
- [ ] Redis para cache de embeddings
- [ ] Prometheus + Grafana para métricas
- [ ] Jaeger para distributed tracing
- [ ] Circuit breaker pattern
- [ ] Auto-scaling baseado em carga
- [ ] A/B testing de prompts
- [ ] Feedback loop para melhoria contínua
- [ ] Interface web para administração

## 📄 Licença

Proprietário - Uso interno apenas.

## 👥 Contato

Equipe de Desenvolvimento - suporte@empresa.com
