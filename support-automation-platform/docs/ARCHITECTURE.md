# 🏗️ Arquitetura do Sistema de Suporte Automatizado

## Visão Geral

Sistema de suporte automatizado baseado em microserviços que substitui fluxo n8n,
processando e-mails de suporte com IA e RAG (Retrieval Augmented Generation).

## Diagrama de Arquitetura

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                           SUPPORT AUTOMATION PLATFORM                            │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                     │
│  │   Gmail      │────▶│ Email Ingest │────▶│ Preprocessing│                     │
│  │   (OAuth2)   │     │   Service    │     │   Service    │                     │
│  └──────────────┘     │   :8001      │     │   :8002      │                     │
│                       └──────────────┘     └──────┬───────┘                     │
│                                                   │                              │
│                                                   ▼                              │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                     │
│  │  Pinecone    │◀────│ RAG Retrieval│◀────│              │                     │
│  │  (Vectors)   │────▶│   Service    │────▶│  Knowledge   │                     │
│  └──────────────┘     │   :8003      │     │   Filter     │                     │
│                       └──────────────┘     │   Service    │                     │
│                                            │   :8004      │                     │
│  ┌──────────────┐     ┌──────────────┐     └──────┬───────┘                     │
│  │   OpenAI     │◀────│ AI Response  │◀───────────┘                             │
│  │   (LLM)      │────▶│   Service    │                                          │
│  └──────────────┘     │   :8005      │                                          │
│                       └──────┬───────┘                                          │
│                              │                                                   │
│                              ▼                                                   │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                     │
│  │  PostgreSQL  │◀────│ Conversation │     │ Email        │                     │
│  │  (History)   │────▶│   Memory     │◀───▶│ Response     │────▶ Gmail         │
│  └──────────────┘     │   Service    │     │   Service    │      (Reply)       │
│                       │   :8006      │     │   :8007      │                     │
│                       └──────────────┘     └──────────────┘                     │
│                                                                                  │
└─────────────────────────────────────────────────────────────────────────────────┘
```

## Fluxo de Execução

```
1. Email Ingest Service
   └─▶ Conecta Gmail via OAuth2
   └─▶ Busca e-mails não lidos com label específico
   └─▶ Extrai: threadId, from, subject, body

2. Preprocessing Service
   └─▶ Normaliza texto (lowercase, remove quebras)
   └─▶ Limita tamanho (2000 chars)
   └─▶ Expande termos técnicos
   └─▶ Retorna query otimizada

3. RAG Retrieval Service
   └─▶ Gera embeddings via OpenAI
   └─▶ Consulta Pinecone (TOP N)
   └─▶ Retorna resultados com score

4. Knowledge Filter Service
   └─▶ Aplica score mínimo (0.50)
   └─▶ Deduplica por doc_id e conteúdo
   └─▶ Decide: should_reply true/false
   └─▶ Consolida conhecimento

5. AI Response Service
   └─▶ Monta prompt com contexto
   └─▶ Gera resposta via OpenAI
   └─▶ Formata HTML (PT-BR)
   └─▶ Saudação dinâmica por horário

6. Conversation Memory Service
   └─▶ Armazena histórico por threadId
   └─▶ Mantém contexto da conversa
   └─▶ PostgreSQL persistence

7. Email Response Service
   └─▶ Responde via Gmail API
   └─▶ Marca como lido
   └─▶ Remove label processado
   └─▶ Mantém thread original
```

## Stack Tecnológica

| Componente       | Tecnologia        | Justificativa                              |
|------------------|-------------------|-------------------------------------------|
| Backend          | Python + FastAPI  | Alta performance, async nativo, tipagem   |
| IA/LLM           | OpenAI API        | GPT-4 para respostas de qualidade         |
| Embeddings       | OpenAI Ada-002    | Consistência com LLM, boa qualidade       |
| Vector DB        | Pinecone          | Escalável, gerenciado, baixa latência     |
| Database         | PostgreSQL        | ACID, JSON support, robusto               |
| Auth Gmail       | OAuth2            | Padrão Google, seguro                     |
| Containers       | Docker            | Portabilidade, isolamento                 |
| Orquestração     | Kubernetes-ready  | Escalabilidade futura                     |

## Portas dos Serviços

| Serviço               | Porta  |
|-----------------------|--------|
| Email Ingest          | 8001   |
| Preprocessing         | 8002   |
| RAG Retrieval         | 8003   |
| Knowledge Filter      | 8004   |
| AI Response           | 8005   |
| Conversation Memory   | 8006   |
| Email Response        | 8007   |
| PostgreSQL            | 5432   |

## Segurança

1. **Secrets Management**: Variáveis de ambiente, nunca hardcoded
2. **OAuth2**: Tokens seguros para Gmail
3. **HTTPS**: Comunicação criptografada
4. **Rate Limiting**: Proteção contra abuso
5. **Input Validation**: Sanitização de dados
6. **Logging**: Sem dados sensíveis em logs

## Melhorias Futuras

1. Message Queue (RabbitMQ/Kafka) para desacoplamento
2. Redis para cache de embeddings
3. Prometheus + Grafana para métricas
4. Jaeger para distributed tracing
5. Circuit breaker pattern
6. Auto-scaling baseado em carga
7. A/B testing de prompts
8. Feedback loop para melhoria contínua
