# 📚 Índice Geral da Documentação

Guia de navegação de toda a documentação do Support Automation Platform.

---

## 🗂️ Documentação Disponível

### 📘 Guias Principais

#### 1. **[README.md](README.md)**
- **Descrição**: Visão geral do sistema
- **Para quem**: Todos
- **Conteúdo**:
  - Características do sistema
  - Arquitetura simplificada
  - Instalação rápida
  - Uso básico
- **Quando usar**: Primeira leitura, entender o projeto

#### 2. **[GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md)** ⭐
- **Descrição**: Tutorial passo a passo completo
- **Para quem**: Quem vai montar o projeto do zero
- **Conteúdo**:
  - Pré-requisitos e instalação
  - Setup de Google Cloud (Gmail API)
  - Setup de OpenAI
  - Setup de Pinecone
  - Configuração do `.env`
  - Deployment local (passo a passo)
  - Verificação e testes
  - Troubleshooting completo
- **Quando usar**: Montando o projeto pela primeira vez

#### 3. **[EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md)** ⭐
- **Descrição**: Exemplo prático de instrumentação
- **Para quem**: Desenvolvedores implementando Fase 2
- **Conteúdo**:
  - Como instrumentar serviço preprocessing completo
  - Código antes/depois
  - Testes detalhados
  - Template para outros serviços
- **Quando usar**: Implementando RabbitMQ + Prometheus nos serviços

---

### 📖 Documentação Técnica

#### 4. **[TECHNICAL.md](TECHNICAL.md)**
- **Descrição**: Arquitetura técnica detalhada
- **Para quem**: Arquitetos, tech leads, desenvolvedores avançados
- **Conteúdo**:
  - Diagramas de arquitetura
  - Fluxo de dados completo
  - Componentes principais
  - Estruturas de dados
  - Performance benchmarks
  - Convenções de código
- **Quando usar**: Entender decisões arquiteturais

#### 5. **[support-automation-platform/IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md)**
- **Descrição**: Status da implementação RabbitMQ + Prometheus
- **Para quem**: Desenvolvedores
- **Conteúdo**:
  - O que foi completado (Fase 1)
  - O que falta (Fase 2)
  - Padrão de código para cada serviço
  - Mapeamento de filas
  - Como testar
- **Quando usar**: Verificar progresso da implementação

---

### 🚀 Deployment

#### 6. **[DEPLOY.md](DEPLOY.md)**
- **Descrição**: Guia de deployment original
- **Para quem**: DevOps, deployment em produção
- **Conteúdo**:
  - Deployment em diferentes ambientes
  - Configurações de produção
  - Escalabilidade
  - Backup e recovery
- **Quando usar**: Fazendo deploy em produção

---

### 📊 Monitoramento

#### 7. **[prometheus/prometheus.yml](prometheus/prometheus.yml)**
- **Descrição**: Configuração do Prometheus
- **Conteúdo**:
  - Scrape configs de todos os serviços
  - Intervalos de coleta
  - Labels globais

#### 8. **[prometheus/alerts.yml](prometheus/alerts.yml)**
- **Descrição**: Regras de alerta do Prometheus
- **Conteúdo**:
  - 30+ regras de alerta
  - Categorias: services, queues, performance, errors, APIs, database
  - Severidades: warning, critical
  - Ações recomendadas

#### 9. **[grafana/dashboards/README.md](support-automation-platform/grafana/dashboards/README.md)**
- **Descrição**: Guia de dashboards Grafana
- **Conteúdo**:
  - Dashboards recomendados
  - Queries Prometheus úteis
  - Como criar/importar dashboards

---

### 🏗️ Arquitetura de Microserviços

#### 10. **[support-automation-platform/docs/ARCHITECTURE.md](support-automation-platform/docs/ARCHITECTURE.md)**
- **Descrição**: Arquitetura dos microserviços
- **Conteúdo**:
  - Visão detalhada de cada serviço
  - Contratos de API
  - Fluxo de processamento

#### 11. **[support-automation-platform/docs/API_CONTRACTS.md](support-automation-platform/docs/API_CONTRACTS.md)**
- **Descrição**: Contratos de API de todos os serviços
- **Conteúdo**:
  - Endpoints de cada serviço
  - Request/Response schemas
  - Exemplos de uso

#### 12. **[support-automation-platform/docs/SECURITY.md](support-automation-platform/docs/SECURITY.md)**
- **Descrição**: Documentação de segurança
- **Conteúdo**:
  - Boas práticas
  - Configuração OAuth2
  - Proteção de credenciais

---

### 📁 Configurações

#### 13. **[support-automation-platform/.env.example](support-automation-platform/.env.example)**
- **Descrição**: Template de variáveis de ambiente
- **Conteúdo**:
  - Todas as variáveis necessárias
  - Valores de exemplo
  - Comentários explicativos
- **Quando usar**: Criar arquivo `.env` inicial

#### 14. **[support-automation-platform/docker-compose.yml](support-automation-platform/docker-compose.yml)**
- **Descrição**: Orquestração de containers
- **Conteúdo**:
  - Definição de 7 microserviços
  - RabbitMQ + PostgreSQL
  - Prometheus + Grafana
  - Networks e volumes

---

## 🎯 Roteiros de Uso

### Para Iniciantes

**"Quero montar o projeto do zero"**
1. Ler: [README.md](README.md)
2. Seguir: [GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md)
3. Testar com Seção "Verificação e Testes"

### Para Desenvolvedores

**"Preciso instrumentar os serviços"**
1. Ler: [IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md)
2. Seguir: [EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md)
3. Aplicar aos outros serviços

### Para Arquitetos

**"Quero entender a arquitetura"**
1. Ler: [TECHNICAL.md](TECHNICAL.md)
2. Ler: [docs/ARCHITECTURE.md](support-automation-platform/docs/ARCHITECTURE.md)
3. Revisar: [docs/API_CONTRACTS.md](support-automation-platform/docs/API_CONTRACTS.md)

### Para DevOps

**"Preciso fazer deploy em produção"**
1. Ler: [DEPLOY.md](DEPLOY.md)
2. Configurar: [prometheus/alerts.yml](prometheus/alerts.yml)
3. Revisar: [docs/SECURITY.md](support-automation-platform/docs/SECURITY.md)

### Para SRE/Monitoramento

**"Preciso monitorar o sistema"**
1. Estudar: [prometheus/prometheus.yml](prometheus/prometheus.yml)
2. Revisar: [prometheus/alerts.yml](prometheus/alerts.yml)
3. Criar dashboards usando: [grafana/dashboards/README.md](support-automation-platform/grafana/dashboards/README.md)

---

## 🔍 Busca Rápida

### Por Tópico

#### Setup Inicial
- [GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md) - Setup completo
- [.env.example](support-automation-platform/.env.example) - Configuração de variáveis

#### Gmail API
- [GUIA_COMPLETO_SETUP.md#setup-de-serviços-externos](GUIA_COMPLETO_SETUP.md#setup-de-serviços-externos) - Seção Gmail
- [docs/SETUP_GMAIL.md](support-automation-platform/docs/SETUP_GMAIL.md) - Guia detalhado Gmail

#### OpenAI
- [GUIA_COMPLETO_SETUP.md#2-openai-api](GUIA_COMPLETO_SETUP.md#2-openai-api)
- [TECHNICAL.md](TECHNICAL.md) - Uso de embeddings e chat

#### Pinecone
- [GUIA_COMPLETO_SETUP.md#3-pinecone-base-vetorial](GUIA_COMPLETO_SETUP.md#3-pinecone-base-vetorial)
- [setup_pinecone.py](setup_pinecone.py) - Script de setup

#### RabbitMQ
- [EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md) - Uso prático
- [infrastructure/rabbitmq/definitions.json](support-automation-platform/infrastructure/rabbitmq/definitions.json) - Topologia

#### Prometheus
- [prometheus/prometheus.yml](prometheus/prometheus.yml) - Configuração
- [prometheus/alerts.yml](prometheus/alerts.yml) - Alertas
- [GUIA_COMPLETO_SETUP.md#monitoramento](GUIA_COMPLETO_SETUP.md#monitoramento) - Queries úteis

#### Grafana
- [grafana/dashboards/README.md](support-automation-platform/grafana/dashboards/README.md)
- [grafana/provisioning/](support-automation-platform/grafana/provisioning/) - Auto-config

#### Troubleshooting
- [GUIA_COMPLETO_SETUP.md#troubleshooting](GUIA_COMPLETO_SETUP.md#troubleshooting) - Problemas comuns
- Logs: `docker-compose logs -f <serviço>`

---

## 📝 Arquivos de Código Importantes

### Utilitários Compartilhados (Novos)

```
support-automation-platform/shared/
├── utils/
│   ├── message_broker.py       ⭐ Cliente RabbitMQ
│   ├── prometheus_metrics.py   ⭐ Métricas Prometheus
│   ├── http_client.py          HTTP com retry
│   └── logging_config.py       Logging estruturado
└── models/
    ├── messages.py             ⭐ Modelos de fila
    ├── email.py                Modelos de email
    ├── knowledge.py            Modelos RAG
    └── conversation.py         Modelos DB
```

### Microserviços

```
support-automation-platform/services/
├── email-ingest/app/
│   ├── main.py                 Entry point
│   ├── config.py               Configurações
│   └── gmail_client.py         Cliente Gmail
├── preprocessing/app/
│   ├── main.py
│   ├── config.py
│   └── text_processor.py       Processamento de texto
├── rag-retrieval/app/
│   ├── main.py
│   ├── config.py
│   ├── embedding_service.py    OpenAI embeddings
│   └── pinecone_client.py      Pinecone queries
├── knowledge-filter/app/
│   ├── main.py
│   ├── config.py
│   └── filter_engine.py        Lógica de filtragem
├── ai-response/app/
│   ├── main.py
│   ├── config.py
│   └── response_generator.py   GPT-4 responses
├── conversation-memory/app/
│   ├── main.py
│   ├── config.py
│   ├── database.py             SQLAlchemy
│   └── repository.py           CRUD operations
└── email-response/app/
    ├── main.py
    ├── config.py
    └── gmail_sender.py         Envio de emails
```

---

## 🆘 Suporte e Recursos

### Documentação Externa

- **FastAPI**: https://fastapi.tiangolo.com/
- **Docker**: https://docs.docker.com/
- **RabbitMQ**: https://www.rabbitmq.com/documentation.html
- **Prometheus**: https://prometheus.io/docs/
- **Grafana**: https://grafana.com/docs/
- **OpenAI API**: https://platform.openai.com/docs/
- **Pinecone**: https://docs.pinecone.io/
- **Gmail API**: https://developers.google.com/gmail/api

### Comandos Úteis

```bash
# Ver todos os logs
docker-compose logs -f

# Ver log de um serviço
docker-compose logs -f preprocessing

# Status de todos os containers
docker-compose ps

# Rebuild e restart
docker-compose up -d --build

# Verificar health checks
for port in 8001 8002 8003 8004 8005 8006 8007; do
  curl http://localhost:$port/health
done

# Verificar métricas
for port in 9001 9002 9003 9004 9005 9006 9007; do
  curl http://localhost:$port/metrics | head
done

# Acessar RabbitMQ UI
open http://localhost:15672

# Acessar Prometheus
open http://localhost:9090

# Acessar Grafana
open http://localhost:3000
```

---

## 📌 Quick Links

| Recurso | URL Local | Credenciais |
|---------|-----------|-------------|
| RabbitMQ Management | http://localhost:15672 | support / support_queue_2026 |
| Prometheus | http://localhost:9090 | - |
| Grafana | http://localhost:3000 | admin / admin_grafana_2026 |
| Email Ingest | http://localhost:8001 | - |
| Preprocessing | http://localhost:8002 | - |
| RAG Retrieval | http://localhost:8003 | - |
| Knowledge Filter | http://localhost:8004 | - |
| AI Response | http://localhost:8005 | - |
| Conversation Memory | http://localhost:8006 | - |
| Email Response | http://localhost:8007 | - |

---

## 🎓 Glossário

- **RAG**: Retrieval Augmented Generation
- **DLQ**: Dead Letter Queue (fila de mensagens falhadas)
- **Embedding**: Representação vetorial de texto
- **p95/p99**: Percentil 95/99 (latência)
- **OAuth2**: Protocolo de autenticação
- **AMQP**: Advanced Message Queuing Protocol
- **Scrape**: Coleta de métricas pelo Prometheus

---

**Última atualização:** 2026-02-05
**Versão:** 2.0 (com RabbitMQ + Prometheus)
