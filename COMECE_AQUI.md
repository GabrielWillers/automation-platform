# 🚀 COMECE AQUI - Support Automation Platform

## Bem-vindo!

Este é um sistema completo de automação de suporte usando IA, RAG (Retrieval Augmented Generation) e processamento assíncrono.

---

## 🎯 O Que Você Quer Fazer?

### Opção 1: Montar o Projeto do Zero

**Você está começando agora e quer rodar o sistema?**

👉 **Siga este caminho:**

1. **Leia primeiro**: [README.md](README.md) (5 minutos)
   - Entenda o que o sistema faz
   - Veja a arquitetura geral

2. **Siga o guia completo**: [GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md) (1-2 horas)
   - Passo a passo detalhado
   - Setup de Gmail, OpenAI, Pinecone
   - Deployment local
   - Testes e verificação

3. **Teste o sistema**: Execute o checklist de verificação
   - RabbitMQ: http://localhost:15672
   - Prometheus: http://localhost:9090
   - Grafana: http://localhost:3000

---

### Opção 2: Instrumentar os Serviços (Desenvolvedor)

**Você já tem o projeto rodando e quer adicionar RabbitMQ + Prometheus aos serviços?**

👉 **Siga este caminho:**

1. **Veja o status**: [support-automation-platform/IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md)
   - O que está pronto
   - O que falta fazer

2. **Siga o exemplo**: [EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md)
   - Código completo do serviço preprocessing
   - Template para outros serviços
   - Testes detalhados

3. **Implemente nos 7 serviços**:
   - email-ingest
   - preprocessing (exemplo pronto)
   - rag-retrieval
   - knowledge-filter
   - ai-response
   - conversation-memory
   - email-response

---

### Opção 3: Entender a Arquitetura

**Você quer entender como o sistema funciona?**

👉 **Siga este caminho:**

1. [TECHNICAL.md](TECHNICAL.md)
   - Arquitetura técnica detalhada
   - Componentes e fluxos
   - Performance

2. [support-automation-platform/docs/ARCHITECTURE.md](support-automation-platform/docs/ARCHITECTURE.md)
   - Arquitetura de microserviços
   - APIs e contratos

3. [support-automation-platform/docs/API_CONTRACTS.md](support-automation-platform/docs/API_CONTRACTS.md)
   - Endpoints de cada serviço
   - Schemas de request/response

---

### Opção 4: Deploy em Produção

**Você quer fazer deploy do sistema?**

👉 **Siga este caminho:**

1. [DEPLOY.md](DEPLOY.md)
   - Configurações de produção
   - Escalabilidade
   - Backup

2. [support-automation-platform/docs/SECURITY.md](support-automation-platform/docs/SECURITY.md)
   - Boas práticas de segurança
   - OAuth2 setup

3. [prometheus/alerts.yml](prometheus/alerts.yml)
   - Configure alertas para produção

---

## 📚 Índice Completo de Documentação

**Para ver TODA a documentação disponível**, consulte:

### 👉 [INDICE_DOCUMENTACAO.md](INDICE_DOCUMENTACAO.md)

Este arquivo lista:
- Todos os documentos
- Para quem é cada um
- Quando usar cada um
- Roteiros de uso por perfil (iniciante, desenvolvedor, arquiteto, DevOps)

---

## 🏗️ Estrutura do Projeto

```
automation-platform/
├── 📘 COMECE_AQUI.md              ← Você está aqui!
├── 📘 INDICE_DOCUMENTACAO.md       ← Índice completo
├── 📘 GUIA_COMPLETO_SETUP.md       ← Setup passo a passo ⭐
├── 📘 EXEMPLO_INSTRUMENTACAO.md    ← Como instrumentar serviços ⭐
├── 📘 README.md                    ← Visão geral
├── 📘 TECHNICAL.md                 ← Arquitetura técnica
├── 📘 DEPLOY.md                    ← Deploy em produção
│
├── support-automation-platform/    ← Código dos microserviços
│   ├── services/                   ← 7 microserviços
│   ├── shared/                     ← Código compartilhado
│   ├── infrastructure/             ← Configs (RabbitMQ, DB)
│   ├── grafana/                    ← Dashboards
│   ├── docs/                       ← Docs específicas
│   ├── docker-compose.yml          ← Orquestração
│   └── .env.example                ← Template de variáveis
│
├── prometheus/                     ← Configuração Prometheus
│   ├── prometheus.yml              ← Scrape configs
│   └── alerts.yml                  ← Regras de alerta
│
└── grafana/                        ← Provisioning Grafana
```

---

## ⚡ Quick Start (3 Minutos)

**Para quem só quer ver o sistema rodando rapidamente:**

```bash
# 1. Clone/navegue até o projeto
cd automation-platform/support-automation-platform

# 2. Configure variáveis (edite com suas credenciais)
cp .env.example .env
nano .env  # ou seu editor preferido

# 3. Suba a infraestrutura
docker-compose up -d rabbitmq postgres prometheus grafana

# 4. Aguarde ~30 segundos e verifique
docker-compose ps

# 5. Acesse as UIs
open http://localhost:15672  # RabbitMQ (support/support_queue_2026)
open http://localhost:9090   # Prometheus
open http://localhost:3000   # Grafana (admin/admin_grafana_2026)
```

**⚠️ Nota**: Os microserviços precisam ser instrumentados antes de processar emails via RabbitMQ. Veja [EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md).

---

## 🆘 Problemas Comuns

### Docker não sobe os containers

```bash
# Verificar logs
docker-compose logs

# Limpar e tentar novamente
docker-compose down -v
docker-compose up -d --build
```

### Credenciais não funcionam

- Verifique se o arquivo `.env` está na pasta correta
- Verifique se as credenciais estão corretas (sem espaços extras)
- Consulte: [GUIA_COMPLETO_SETUP.md → Troubleshooting](GUIA_COMPLETO_SETUP.md#troubleshooting)

### RabbitMQ não conecta

```bash
# Verificar se está rodando
docker-compose ps rabbitmq

# Ver logs
docker-compose logs rabbitmq

# Reiniciar
docker-compose restart rabbitmq
```

**Para mais soluções**: [GUIA_COMPLETO_SETUP.md → Troubleshooting](GUIA_COMPLETO_SETUP.md#troubleshooting)

---

## 📊 Status da Implementação

✅ **Completo (Fase 1 - Infraestrutura)**:
- RabbitMQ configurado
- Prometheus + Grafana configurados
- Utilitários compartilhados criados (MessageBroker, Metrics)
- Docker Compose atualizado
- 30+ alertas configurados
- Documentação completa

⏳ **Pendente (Fase 2 - Instrumentação)**:
- Instrumentar 7 microserviços
- Testar fluxo end-to-end via queues
- Criar dashboards Grafana

**Ver detalhes**: [support-automation-platform/IMPLEMENTACAO_STATUS.md](support-automation-platform/IMPLEMENTACAO_STATUS.md)

---

## 🎓 Próximos Passos

1. **Se você está começando**:
   - Leia [README.md](README.md)
   - Siga [GUIA_COMPLETO_SETUP.md](GUIA_COMPLETO_SETUP.md)

2. **Se você já tem o básico rodando**:
   - Leia [EXEMPLO_INSTRUMENTACAO_SERVICO.md](EXEMPLO_INSTRUMENTACAO_SERVICO.md)
   - Instrumente um serviço por vez
   - Teste cada um antes de passar para o próximo

3. **Quando tudo estiver rodando**:
   - Popule a base de conhecimento
   - Configure alertas
   - Crie dashboards Grafana
   - Faça testes de carga

---

## 📞 Recursos Úteis

### Documentação Oficial
- Docker: https://docs.docker.com/
- FastAPI: https://fastapi.tiangolo.com/
- RabbitMQ: https://www.rabbitmq.com/documentation.html
- Prometheus: https://prometheus.io/docs/
- Grafana: https://grafana.com/docs/
- OpenAI: https://platform.openai.com/docs/
- Pinecone: https://docs.pinecone.io/

### Comandos Úteis

```bash
# Ver logs de todos os serviços
docker-compose logs -f

# Ver log de um serviço específico
docker-compose logs -f preprocessing

# Status de todos os containers
docker-compose ps

# Rebuild e restart de tudo
docker-compose up -d --build

# Parar tudo
docker-compose down

# Parar e remover volumes (⚠️ perde dados)
docker-compose down -v
```

### Quick Links (quando rodando)

| Serviço | URL | Credenciais |
|---------|-----|-------------|
| RabbitMQ | http://localhost:15672 | support / support_queue_2026 |
| Prometheus | http://localhost:9090 | - |
| Grafana | http://localhost:3000 | admin / admin_grafana_2026 |
| Email Ingest | http://localhost:8001/docs | - |
| Preprocessing | http://localhost:8002/docs | - |

---

## 📖 Glossário Rápido

- **RAG**: Retrieval Augmented Generation (busca + geração de IA)
- **Queue**: Fila de mensagens (RabbitMQ)
- **DLQ**: Dead Letter Queue (fila de mensagens falhadas)
- **Embedding**: Representação vetorial de texto
- **Scrape**: Coleta de métricas pelo Prometheus
- **p95**: Percentil 95 de latência (95% das requisições)

---

## ✅ Checklist de Verificação

Após seguir o setup, use este checklist:

- [ ] Docker e Docker Compose instalados
- [ ] Arquivo `.env` criado e configurado
- [ ] RabbitMQ rodando (http://localhost:15672 acessível)
- [ ] Prometheus rodando (http://localhost:9090 acessível)
- [ ] Grafana rodando (http://localhost:3000 acessível)
- [ ] PostgreSQL rodando (`docker-compose ps postgres` mostra "healthy")
- [ ] Credenciais Gmail configuradas e testadas
- [ ] API Key OpenAI configurada
- [ ] Índice Pinecone criado

**Se todos estão OK**: Você está pronto para instrumentar os serviços! 🎉

---

**Última atualização**: 2026-02-05
**Versão**: 2.0 (com RabbitMQ + Prometheus)

**Bom trabalho e boa sorte! 🚀**
