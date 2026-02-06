# 🛡️ Guia de Segurança

Boas práticas e configurações de segurança para a plataforma.

---

## 1. Gestão de Secrets

### ❌ Nunca faça:
- Commitar credenciais no git
- Hardcodar API keys no código
- Logar tokens ou senhas
- Compartilhar .env por e-mail

### ✅ Sempre faça:
- Use variáveis de ambiente
- Mantenha .env fora do git (.gitignore)
- Rotacione tokens periodicamente
- Use secrets managers em produção

### Configuração de Secrets

```bash
# Desenvolvimento
cp .env.example .env
# Edite .env com suas credenciais

# Produção (Kubernetes)
kubectl create secret generic support-secrets \
  --from-literal=OPENAI_API_KEY=sk-xxx \
  --from-literal=GMAIL_CLIENT_SECRET=xxx \
  --from-literal=PINECONE_API_KEY=xxx
```

---

## 2. OAuth2 Gmail

### Obtendo Credenciais

1. Acesse [Google Cloud Console](https://console.cloud.google.com)
2. Crie um projeto novo
3. Ative Gmail API
4. Crie credenciais OAuth2 (tipo Desktop)
5. Baixe o JSON de credenciais

### Gerando Refresh Token

```python
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send'
]

flow = InstalledAppFlow.from_client_secrets_file(
    'credentials.json', SCOPES
)
creds = flow.run_local_server(port=0)

print(f"Refresh Token: {creds.refresh_token}")
```

### Permissões Mínimas

| Escopo | Descrição | Necessário |
|--------|-----------|------------|
| gmail.readonly | Ler e-mails | ✅ |
| gmail.modify | Modificar labels | ✅ |
| gmail.send | Enviar e-mails | ✅ |

---

## 3. Segurança de Containers

### Dockerfile Best Practices

```dockerfile
# Usuário não-root
RUN groupadd -r appgroup && useradd -r -g appgroup appuser
USER appuser

# Sem cache de pip
ENV PIP_NO_CACHE_DIR=1

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1
```

### Docker Compose Security

```yaml
services:
  service-name:
    # Sem privileged mode
    privileged: false

    # Limite de recursos
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 512M

    # Read-only filesystem (quando possível)
    read_only: true

    # Sem capabilities extras
    cap_drop:
      - ALL
```

---

## 4. Rede e Comunicação

### Isolamento de Rede

```yaml
networks:
  support-network:
    driver: bridge
    internal: false  # true para isolar completamente
```

### Exposição de Portas

- **Desenvolvimento**: Todas as portas expostas (8001-8007)
- **Produção**: Apenas gateway/load balancer exposto

### TLS/HTTPS

Em produção, use um reverse proxy (nginx, traefik) com TLS:

```nginx
server {
    listen 443 ssl;
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;

    location / {
        proxy_pass http://email-ingest:8001;
    }
}
```

---

## 5. Banco de Dados

### PostgreSQL Security

```yaml
postgres:
  environment:
    # Não use credenciais padrão em produção!
    POSTGRES_USER: ${DB_USER}
    POSTGRES_PASSWORD: ${DB_PASSWORD}
```

### Conexões Seguras

```python
# Use SSL em produção
DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/db?ssl=require
```

### Backup e Recovery

```bash
# Backup
docker exec support-postgres pg_dump -U postgres support_db > backup.sql

# Restore
cat backup.sql | docker exec -i support-postgres psql -U postgres support_db
```

---

## 6. Logging Seguro

### O que NÃO logar:

- ❌ Tokens de autenticação
- ❌ Senhas
- ❌ Dados pessoais sensíveis
- ❌ Conteúdo completo de e-mails
- ❌ API keys

### O que logar:

- ✅ IDs de mensagens/threads
- ✅ Timestamps
- ✅ Status de operações
- ✅ Erros (sem dados sensíveis)
- ✅ Métricas de performance

### Exemplo de Log Seguro

```python
# ❌ Errado
logger.info(f"Processando e-mail de {email_body}")

# ✅ Correto
logger.info(f"Processando e-mail: message_id={message_id}")
```

---

## 7. Validação de Input

### Sanitização de Texto

```python
# Remover potenciais injections
import re

def sanitize_input(text: str) -> str:
    # Remove tags HTML
    text = re.sub(r'<[^>]+>', '', text)
    # Remove scripts
    text = re.sub(r'<script.*?</script>', '', text, flags=re.DOTALL)
    return text
```

### Limites de Tamanho

```python
MAX_QUERY_LENGTH = 2000
MAX_BODY_LENGTH = 50000

if len(query) > MAX_QUERY_LENGTH:
    query = query[:MAX_QUERY_LENGTH]
```

---

## 8. Rate Limiting

### Implementação Básica

```python
from fastapi import Request
from collections import defaultdict
import time

class RateLimiter:
    def __init__(self, requests_per_minute: int = 60):
        self.requests = defaultdict(list)
        self.limit = requests_per_minute

    def is_allowed(self, client_ip: str) -> bool:
        now = time.time()
        minute_ago = now - 60

        # Limpa requests antigos
        self.requests[client_ip] = [
            t for t in self.requests[client_ip] if t > minute_ago
        ]

        if len(self.requests[client_ip]) >= self.limit:
            return False

        self.requests[client_ip].append(now)
        return True
```

---

## 9. Checklist de Segurança

### Antes do Deploy

- [ ] Todas as credenciais em variáveis de ambiente
- [ ] .env não commitado no git
- [ ] Tokens rotacionados
- [ ] TLS/HTTPS configurado
- [ ] Rate limiting ativo
- [ ] Logs sem dados sensíveis
- [ ] Backups configurados
- [ ] Health checks funcionando

### Monitoramento Contínuo

- [ ] Alertas para erros de autenticação
- [ ] Monitoramento de uso de API
- [ ] Auditoria de acessos
- [ ] Scan de vulnerabilidades

---

## 10. Resposta a Incidentes

### Em caso de vazamento de credenciais:

1. **Imediatamente**: Revogue o token/key comprometido
2. **Gere novos**: Crie novas credenciais
3. **Atualize**: Deploy com novas credenciais
4. **Investigue**: Verifique logs para uso indevido
5. **Documente**: Registre o incidente

### Contatos de Emergência

- Equipe de Segurança: security@empresa.com
- Suporte Google Cloud: https://cloud.google.com/support
- Suporte OpenAI: https://help.openai.com
