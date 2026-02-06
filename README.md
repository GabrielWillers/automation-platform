# Microserviço de Automação de Suporte

Pipeline completo de processamento automatizado de e-mails de suporte usando REGEX, RAG (Retrieval Augmented Generation) e Pinecone como base de conhecimento vetorial.

## 🎯 Características

- ✅ **Extração estruturada via REGEX** - Campos delimitados por `$tag$`
- ✅ **RAG com Pinecone** - Base de conhecimento vetorial escalável
- ✅ **Deduplicação inteligente** - Evita indexação de conteúdo duplicado
- ✅ **Resposta automática** - Geração de respostas contextualizadas
- ✅ **100% Python puro** - Sem LangChain, sem frameworks mágicos
- ✅ **Código auditável** - Transparente e controlável
- ✅ **Pronto para produção** - Logging, validações e tratamento de erros

## 📋 Requisitos

- Python 3.9+
- Conta OpenAI com API key
- Índice Pinecone configurado
- Acesso IMAP/SMTP ao servidor de e-mail

## 🚀 Instalação

### 1. Clone ou copie os arquivos

```bash
# Criar diretório do projeto
mkdir support-automation
cd support-automation

# Copiar os arquivos:
# - support_automation.py
# - requirements.txt
# - .env.example
```

### 2. Criar ambiente virtual

```bash
python -m venv venv
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows
```

### 3. Instalar dependências

```bash
pip install -r requirements.txt
```

### 4. Configurar variáveis de ambiente

```bash
cp .env.example .env
# Edite .env com suas credenciais
```

## ⚙️ Configuração

### Variáveis Obrigatórias

```env
OPENAI_API_KEY=sk-...
PINECONE_API_KEY=...
EMAIL_USER=support@company.com
EMAIL_PASS=...
```

### Pinecone - Criar Índice

```python
from pinecone import Pinecone, ServerlessSpec

pc = Pinecone(api_key="your-key")

pc.create_index(
    name="support-kb",
    dimension=1536,  # text-embedding-3-small
    metric="cosine",
    spec=ServerlessSpec(cloud="aws", region="us-east-1")
)
```

### Gmail - Configurar App Password

1. Acesse [Google Account Settings](https://myaccount.google.com/security)
2. Habilite "2-Step Verification"
3. Crie um "App Password" para o aplicativo
4. Use esse password em `EMAIL_PASS`

## 📧 Formato do E-mail

Os e-mails devem seguir este padrão **obrigatório**:

```
$problema$
Usuário não consegue acessar VPN após atualização do sistema
$/problema$

$solucao$
Reinstalar o cliente VPN versão 2.4.1 e reiniciar o computador
$/solucao$

$categoria$
VPN
$/categoria$

$autor$
João Silva
$/autor$
```

### Campos

- **problema** (obrigatório) - Descrição do problema
- **solucao** (obrigatório) - Solução aplicada
- **categoria** (opcional) - VPN | Acesso | Sistema | Impressora | Outro
- **autor** (opcional) - Nome do analista

## 🔄 Fluxo de Processamento

```
1. Conectar IMAP → Buscar e-mails não lidos
2. Limpar texto → Normalizar e remover HTML
3. Extrair campos → REGEX com padrão $campo$
4. Validar → Verificar campos obrigatórios
5. Montar texto → Formato padronizado
6. Gerar embedding → OpenAI text-embedding-3-small
7. Consultar Pinecone → Buscar soluções similares
8. Decidir indexação → Score >= 0.75 = não indexar
9. Indexar (se novo) → Adicionar ao Pinecone
10. Gerar resposta → GPT-4 com contexto
11. Enviar resposta → SMTP (se habilitado)
```

## 💻 Uso

### Como Script

```bash
python support_automation.py
```

### Como Módulo Python

```python
from support_automation import SupportAutomationPipeline

# Executar pipeline
pipeline = SupportAutomationPipeline()
results = pipeline.run()

# Processar e-mail específico
from support_automation import EmailData

email = EmailData(
    message_id="<123@example.com>",
    sender="user@example.com",
    subject="Problema VPN",
    body="...",
    raw_body="..."
)

result = pipeline.process_email(email)
print(result)
```

### Como Worker (Cron)

```bash
# Executar a cada 5 minutos
*/5 * * * * /path/to/venv/bin/python /path/to/support_automation.py >> /var/log/support.log 2>&1
```

### Como Microserviço FastAPI (Opcional)

```python
from fastapi import FastAPI
from support_automation import SupportAutomationPipeline

app = FastAPI()
pipeline = SupportAutomationPipeline()

@app.post("/process")
async def process():
    results = pipeline.run()
    return {"status": "success", "results": results}

@app.get("/health")
async def health():
    return {"status": "healthy"}
```

## 🧪 Teste Manual

### Criar e-mail de teste

```python
from support_automation import (
    TextCleaner,
    RegexExtractor,
    TextBuilder
)

# Texto de teste
email_body = """
$problema$
Impressora não imprime documentos coloridos
$/problema$

$solucao$
Verificar configuração de driver e reinstalar se necessário
$/solucao$

$categoria$
Impressora
$/categoria$

$autor$
Maria Santos
$/autor$
"""

# Testar extração
cleaner = TextCleaner()
extractor = RegexExtractor()
builder = TextBuilder()

clean = cleaner.clean(email_body)
fields = extractor.extract_all_fields(clean)

print("Campos extraídos:")
print(f"Problema: {fields.problema}")
print(f"Solução: {fields.solucao}")
print(f"Categoria: {fields.categoria}")
print(f"Autor: {fields.autor}")
print(f"Válido: {fields.is_valid()}")

# Montar texto final
if fields.is_valid():
    final = builder.build_final_text(fields)
    print("\nTexto final:")
    print(final)
```

## 📊 Logs e Monitoramento

O sistema gera logs detalhados:

```
2026-01-31 10:15:23 - __main__ - INFO - Conectado ao servidor IMAP: imap.gmail.com
2026-01-31 10:15:24 - __main__ - INFO - Encontrados 3 e-mails não lidos
2026-01-31 10:15:24 - __main__ - INFO - Processando e-mail de user@example.com
2026-01-31 10:15:24 - __main__ - INFO - Texto limpo
2026-01-31 10:15:24 - __main__ - INFO - Campos extraídos - Categoria: VPN, Autor: João Silva
2026-01-31 10:15:25 - __main__ - INFO - Embedding gerado com 1536 dimensões
2026-01-31 10:15:25 - __main__ - INFO - Encontrados 2 resultados no Pinecone
2026-01-31 10:15:25 - __main__ - INFO - Solução similar encontrada (score: 0.856) - NÃO indexar
2026-01-31 10:15:26 - __main__ - INFO - Resposta gerada com sucesso
2026-01-31 10:15:26 - __main__ - INFO - E-mail processado com sucesso
```

## 🔒 Segurança

### Boas Práticas

1. **Nunca commite .env** - Use .env.example como template
2. **Use App Passwords** - Não use senha principal do e-mail
3. **Rotação de chaves** - Troque API keys periodicamente
4. **Limite de acesso** - Configure IMAP para IP específico se possível
5. **Logs sensíveis** - Não logue conteúdo completo de e-mails

### Variáveis Sensíveis

```bash
# Nunca exponha essas variáveis
export OPENAI_API_KEY="..."
export PINECONE_API_KEY="..."
export EMAIL_PASS="..."
```

## 🐛 Troubleshooting

### Erro: "Configurações obrigatórias faltando"

```bash
# Verifique se todas as variáveis estão definidas
python -c "from support_automation import Config; Config.validate()"
```

### Erro: IMAP Authentication Failed

- Verifique se IMAP está habilitado no servidor
- Use App Password (não senha principal)
- Confirme usuário e senha corretos

### Erro: Pinecone Index Not Found

```python
# Listar índices disponíveis
from pinecone import Pinecone
pc = Pinecone(api_key="...")
print(pc.list_indexes())
```

### Campos não extraídos

- Verifique se o formato está correto
- Teste a regex individualmente
- Confirme que delimitadores são exatamente `$tag$` e `$/tag$`

## 📈 Próximos Passos

### Melhorias Sugeridas

1. **Interface Web** - Dashboard para visualizar processamento
2. **Métricas** - Prometheus/Grafana para monitoramento
3. **Webhooks** - Notificações em tempo real
4. **Multi-tenant** - Suporte a múltiplas empresas
5. **Feedback loop** - Aprendizado com correções manuais
6. **Cache** - Redis para embeddings recentes

### Escalabilidade

```python
# Worker com Celery (exemplo)
from celery import Celery

app = Celery('support', broker='redis://localhost:6379')

@app.task
def process_email_task(email_id):
    pipeline = SupportAutomationPipeline()
    # ... processar
```

## 📄 Licença

Este código é fornecido como exemplo educacional.
Adapte conforme necessário para seu ambiente corporativo.

## 🤝 Contribuições

Para melhorias:
1. Mantenha a filosofia: sem frameworks mágicos
2. Código explícito e auditável
3. Testes unitários para novas features
4. Documentação clara

## 📞 Suporte

Para dúvidas sobre implementação:
- Revise os logs detalhados
- Teste cada componente isoladamente
- Verifique configurações de rede/firewall
- Confirme versões das bibliotecas

---

**Desenvolvido para máximo controle e confiabilidade em ambientes corporativos.**
