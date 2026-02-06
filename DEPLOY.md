# Guia de Deploy - Microserviço de Automação de Suporte

## 📋 Pré-requisitos

### Contas Necessárias
- ✅ OpenAI API (https://platform.openai.com)
- ✅ Pinecone (https://www.pinecone.io)
- ✅ Servidor de e-mail com IMAP/SMTP

### Ferramentas
- Python 3.9+ (para deploy local)
- Docker + Docker Compose (para deploy containerizado)
- Git (opcional)

---

## 🚀 Deploy Local (Desenvolvimento)

### 1. Preparar Ambiente

```bash
# Clonar/criar diretório
mkdir support-automation
cd support-automation

# Criar ambiente virtual
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows
```

### 2. Instalar Dependências

```bash
pip install -r requirements.txt
```

### 3. Configurar Variáveis de Ambiente

```bash
# Copiar template
cp .env.example .env

# Editar .env com suas credenciais
nano .env  # ou use seu editor favorito
```

Exemplo de `.env`:
```env
# OpenAI
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxx
OPENAI_CHAT_MODEL=gpt-4
OPENAI_EMBEDDING_MODEL=text-embedding-3-small

# Pinecone
PINECONE_API_KEY=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
PINECONE_INDEX=support-kb

# Email
EMAIL_HOST=imap.gmail.com
EMAIL_PORT=993
EMAIL_USER=suporte@empresa.com
EMAIL_PASS=xxxx xxxx xxxx xxxx  # App Password do Gmail
EMAIL_FOLDER=INBOX

# SMTP
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587

# Configurações
SIMILARITY_THRESHOLD=0.75
TOP_K_RESULTS=5
AUTO_REPLY_ENABLED=false
```

### 4. Inicializar Pinecone

```bash
python setup_pinecone.py
```

Saída esperada:
```
==================================================
INICIALIZAÇÃO DO PINECONE
==================================================

📝 Criando índice 'support-kb'...
✓ Índice criado com sucesso!

📊 Informações do índice:
   Nome: support-kb
   Dimensão: 1536
   Métrica: cosine
   Status: Ready
```

### 5. Testar Instalação

```bash
python example_usage.py
```

### 6. Executar Manualmente

```bash
python support_automation.py
```

### 7. Agendar Execução (Cron)

```bash
# Editar crontab
crontab -e

# Adicionar linha (executar a cada 5 minutos)
*/5 * * * * cd /caminho/para/support-automation && /caminho/para/venv/bin/python support_automation.py >> /var/log/support-automation.log 2>&1
```

---

## 🐳 Deploy com Docker

### Entendendo o Dockerfile (Multi-Stage Build)

O Dockerfile utiliza **multi-stage build** para otimizar o tamanho da imagem final:

```
┌─────────────────────────────────────────────────────────┐
│  ESTAGIO 1: builder                                     │
│  - Imagem: python:3.11-alpine                           │
│  - Instala: gcc, musl-dev, libffi-dev, openssl-dev      │
│  - Cria: /opt/venv com todas as dependencias Python     │
└─────────────────────────────────────────────────────────┘
                          │
                          ▼ COPY --from=builder /opt/venv
┌─────────────────────────────────────────────────────────┐
│  ESTAGIO 2: final                                       │
│  - Imagem: python:3.11-alpine (limpa)                   │
│  - Copia: apenas /opt/venv do estagio anterior          │
│  - NAO inclui: ferramentas de compilacao                │
│  - Resultado: imagem muito menor e mais segura          │
└─────────────────────────────────────────────────────────┘
```

**Vantagens:**
- Imagem final ~70% menor
- Sem ferramentas de compilacao expostas
- Menos vulnerabilidades de seguranca
- Usuario nao-root (appuser)

### 1. Build da Imagem

```bash
docker build -t support-automation:latest .
```

### 2. Executar Container

#### Modo Single-Shot (executa uma vez)

```bash
docker run --rm \
  --env-file .env \
  support-automation:latest
```

#### Modo Daemon (executa continuamente)

```bash
docker run -d \
  --name support-automation \
  --restart unless-stopped \
  --env-file .env \
  support-automation:latest
```

### 3. Usar Docker Compose

#### Iniciar

```bash
# Executar serviço principal
docker-compose up -d

# OU executar worker com loop
docker-compose --profile worker up -d

# OU executar com stack de monitoramento (Prometheus + Grafana)
docker-compose --profile metrics up -d

# OU executar tudo (worker + monitoramento)
docker-compose --profile worker --profile metrics up -d
```

#### Verificar Logs

```bash
# Ver logs em tempo real
docker-compose logs -f

# Ver últimas 100 linhas
docker-compose logs --tail=100
```

#### Parar

```bash
docker-compose down
```

#### Reiniciar

```bash
docker-compose restart
```

---

## ☁️ Deploy em Cloud

### AWS EC2

#### 1. Provisionar Instância

```bash
# Lançar EC2 (t3.small recomendado)
# Usar Amazon Linux 2 ou Ubuntu 22.04
# Configurar Security Group: permitir SSH (22)
```

#### 2. Conectar e Configurar

```bash
# SSH na instância
ssh -i sua-chave.pem ec2-user@ip-publico

# Instalar Docker
sudo yum update -y
sudo yum install docker -y
sudo systemctl start docker
sudo systemctl enable docker
sudo usermod -a -G docker ec2-user

# Instalar Docker Compose
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

# Relogar para aplicar grupo docker
exit
```

#### 3. Deploy da Aplicação

```bash
# SSH novamente
ssh -i sua-chave.pem ec2-user@ip-publico

# Criar diretório
mkdir ~/support-automation
cd ~/support-automation

# Transferir arquivos (do seu local)
# Execute no SEU computador:
scp -i sua-chave.pem * ec2-user@ip-publico:~/support-automation/

# De volta no EC2, criar .env
nano .env
# Cole suas credenciais

# Build e executar
docker-compose up -d --build

# Verificar
docker-compose logs -f
```

#### 4. Configurar Systemd (opcional)

```bash
# Criar service
sudo nano /etc/systemd/system/support-automation.service
```

Conteúdo:
```ini
[Unit]
Description=Support Automation Service
Requires=docker.service
After=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/home/ec2-user/support-automation
ExecStart=/usr/local/bin/docker-compose up -d
ExecStop=/usr/local/bin/docker-compose down
User=ec2-user

[Install]
WantedBy=multi-user.target
```

Habilitar:
```bash
sudo systemctl daemon-reload
sudo systemctl enable support-automation
sudo systemctl start support-automation
```

### Google Cloud Platform (GCP)

#### 1. Criar VM

```bash
# Via Console Cloud ou CLI
gcloud compute instances create support-automation \
  --machine-type=e2-small \
  --zone=us-central1-a \
  --image-family=ubuntu-2204-lts \
  --image-project=ubuntu-os-cloud \
  --boot-disk-size=20GB
```

#### 2. Configurar e Deploy

Similar ao AWS EC2, seguir passos 2-4.

### Azure

#### 1. Criar VM

```bash
az vm create \
  --resource-group MeuGrupo \
  --name support-automation \
  --image UbuntuLTS \
  --size Standard_B1s \
  --admin-username azureuser \
  --generate-ssh-keys
```

#### 2. Configurar e Deploy

Similar ao AWS EC2, seguir passos 2-4.

---

## 🔄 Deploy como Cron/Scheduled Task

### Linux (Systemd Timer)

#### 1. Criar Service

```bash
sudo nano /etc/systemd/system/support-automation.service
```

```ini
[Unit]
Description=Support Automation Processor

[Service]
Type=oneshot
User=seu-usuario
WorkingDirectory=/caminho/para/support-automation
ExecStart=/caminho/para/venv/bin/python support_automation.py
StandardOutput=journal
StandardError=journal
```

#### 2. Criar Timer

```bash
sudo nano /etc/systemd/system/support-automation.timer
```

```ini
[Unit]
Description=Run Support Automation every 5 minutes

[Timer]
OnBootSec=5min
OnUnitActiveSec=5min
Unit=support-automation.service

[Install]
WantedBy=timers.target
```

#### 3. Ativar

```bash
sudo systemctl daemon-reload
sudo systemctl enable support-automation.timer
sudo systemctl start support-automation.timer

# Verificar status
sudo systemctl status support-automation.timer
sudo systemctl list-timers
```

### Windows (Task Scheduler)

```powershell
# Criar tarefa agendada
$action = New-ScheduledTaskAction -Execute "C:\caminho\para\venv\Scripts\python.exe" -Argument "C:\caminho\para\support_automation.py"
$trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 5)
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

Register-ScheduledTask -TaskName "SupportAutomation" -Action $action -Trigger $trigger -Settings $settings -User "SYSTEM"
```

---

## 📊 Monitoramento

### Stack de Monitoramento (Prometheus + Grafana)

O projeto inclui uma stack completa de monitoramento com Prometheus e Grafana.

#### Arquitetura

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│  support-app    │────▶│ metrics-server  │◀────│   prometheus    │
│  (aplicacao)    │     │   (porta 9090)  │     │   (porta 9091)  │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                                                         ▼
                                                ┌─────────────────┐
                                                │     grafana     │
                                                │   (porta 3000)  │
                                                └─────────────────┘
```

#### Portas Expostas

| Servico          | Porta | URL                          | Descricao                    |
|------------------|-------|------------------------------|------------------------------|
| Metricas da App  | 9090  | http://localhost:9090/metrics| Endpoint Prometheus          |
| Prometheus       | 9091  | http://localhost:9091        | Interface do Prometheus      |
| Grafana          | 3000  | http://localhost:3000        | Dashboards de visualizacao   |

#### Subir Stack de Monitoramento

```bash
# Subir todos os servicos de monitoramento
docker-compose --profile metrics up -d

# Verificar se todos subiram
docker-compose --profile metrics ps
```

#### Acessar Grafana

1. Acesse http://localhost:3000
2. Login com credenciais padrao:
   - **Usuario:** admin
   - **Senha:** admin
3. Sera solicitado alterar a senha no primeiro acesso

#### Configurar Prometheus como Data Source no Grafana

1. Acesse **Configuration** > **Data Sources**
2. Clique em **Add data source**
3. Selecione **Prometheus**
4. Configure:
   - **URL:** `http://prometheus:9090`
   - **Access:** Server (default)
5. Clique em **Save & Test**

#### Metricas Disponiveis

O endpoint `/metrics` expoe as seguintes metricas no formato Prometheus:

```prometheus
# Emails processados
support_automation_emails_processed_total
support_automation_emails_success_total
support_automation_emails_failed_total

# Documentos indexados
support_automation_documents_indexed_total

# Cache
support_automation_cache_hits_total

# Chamadas de API
support_automation_api_calls_total{service="openai"}
support_automation_api_calls_total{service="pinecone"}
```

#### Queries Prometheus Uteis

```promql
# Taxa de sucesso
rate(support_automation_emails_success_total[5m]) / rate(support_automation_emails_processed_total[5m])

# Emails processados por minuto
rate(support_automation_emails_processed_total[1m]) * 60

# Cache hit ratio
support_automation_cache_hits_total / (support_automation_cache_hits_total + support_automation_cache_misses_total)
```

#### Arquivo de Configuracao do Prometheus

O arquivo `prometheus/prometheus.yml` configura o scraping:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'prometheus'
    static_configs:
      - targets: ['localhost:9090']

  - job_name: 'support-automation'
    static_configs:
      - targets: ['support-metrics:9090']
    metrics_path: '/metrics'
    scrape_interval: 30s
```

### Logs

#### Ver logs do sistema

```bash
# Docker
docker logs -f support-automation

# Docker Compose
docker-compose logs -f

# Logs especificos do Prometheus
docker logs -f prometheus

# Logs especificos do Grafana
docker logs -f grafana

# Systemd
sudo journalctl -u support-automation -f

# Arquivo
tail -f /var/log/support-automation.log
```

### Verificar Metricas via CLI

```bash
# Ver metricas raw
curl http://localhost:9090/metrics

# Verificar se Prometheus esta coletando
curl http://localhost:9091/api/v1/targets
```

---

## 🔧 Troubleshooting

### Container não inicia

```bash
# Verificar logs
docker logs support-automation

# Verificar configuração
docker run --rm --env-file .env support-automation:latest python -c "from support_automation import Config; Config.validate()"
```

### Erro de autenticação de e-mail

- Gmail: Use App Password, não senha normal
- Verifique se IMAP está habilitado
- Verifique firewall/security groups

### Erro no Pinecone

```bash
# Verificar índice
python setup_pinecone.py info

# Recriar se necessário
python setup_pinecone.py delete
python setup_pinecone.py
```

---

## 🔐 Segurança em Produção

### 1. Secrets Management

**AWS Secrets Manager:**
```python
import boto3
import json

def get_secret(secret_name):
    client = boto3.client('secretsmanager', region_name='us-east-1')
    response = client.get_secret_value(SecretId=secret_name)
    return json.loads(response['SecretString'])

# Usar no Config
Config.OPENAI_API_KEY = get_secret('support-automation/openai')['api_key']
```

### 2. Network Security

- Use VPC privada
- Configure Security Groups restritos
- Use VPN/Bastion para acesso SSH

### 3. Atualizações

```bash
# Atualizar dependências
pip list --outdated
pip install --upgrade openai pinecone-client

# Rebuild container
docker-compose build --no-cache
docker-compose up -d
```

---

## 📈 Escalabilidade

### Múltiplos Workers

```yaml
# docker-compose.yml
services:
  worker-1:
    extends: support-automation
    container_name: support-worker-1
  
  worker-2:
    extends: support-automation
    container_name: support-worker-2
```

### Queue-based (futuro)

```python
# Adicionar suporte a Celery/RabbitMQ
# para processamento distribuído
```

---

## ✅ Checklist de Deploy

### Basico
- [ ] Variaveis de ambiente configuradas (.env)
- [ ] Pinecone inicializado (`python setup_pinecone.py`)
- [ ] Email de teste enviado e processado
- [ ] Logs configurados

### Docker
- [ ] Build da imagem (`docker build -t support-automation .`)
- [ ] Container rodando (`docker-compose up -d`)
- [ ] Health check passando

### Monitoramento
- [ ] Stack de metricas ativa (`docker-compose --profile metrics up -d`)
- [ ] Prometheus coletando (`http://localhost:9091/targets`)
- [ ] Grafana acessivel (`http://localhost:3000`)
- [ ] Data source Prometheus configurado no Grafana
- [ ] Dashboard criado com metricas principais

### Producao
- [ ] Backup da configuracao
- [ ] Secrets em gerenciador seguro (AWS Secrets Manager, Vault, etc.)
- [ ] Alertas configurados
- [ ] Documentacao atualizada
- [ ] Equipe treinada

---

## 📁 Estrutura de Arquivos

```
projeto-rag/
├── support_automation.py    # Aplicacao principal
├── setup_pinecone.py        # Script de inicializacao do Pinecone
├── example_usage.py         # Exemplos de uso
├── requirements.txt         # Dependencias Python
├── Dockerfile               # Multi-stage build
├── docker-compose.yml       # Orquestracao de containers
├── .env                     # Variaveis de ambiente (nao committar!)
├── .env.example             # Template de variaveis
├── prometheus/
│   └── prometheus.yml       # Configuracao do Prometheus
├── cache/                   # Cache de embeddings (volume)
└── metrics/                 # Metricas persistidas (volume)
```

---

**Duvidas?** Consulte README.md ou execute `python example_usage.py`
