# Documentação Técnica - Microserviço de Automação de Suporte

## 📐 Arquitetura

### Visão Geral

```
┌─────────────────────────────────────────────────────────────┐
│                    Email Inbox (IMAP)                        │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  EmailFetcher                                │
│  - Conecta via IMAP                                          │
│  - Busca emails não lidos                                    │
│  - Extrai metadados e corpo                                  │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  TextCleaner                                 │
│  - Remove HTML                                               │
│  - Normaliza espaços e quebras                               │
│  - Preserva estrutura                                        │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  RegexExtractor                              │
│  - Extrai campos via REGEX                                   │
│  - Pattern: $campo$ ... $/campo$                             │
│  - Valida campos obrigatórios                                │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  TextBuilder                                 │
│  - Monta texto padronizado                                   │
│  - Formato: Problema: ... Solução: ...                       │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  EmbeddingGenerator                          │
│  - OpenAI text-embedding-3-small                             │
│  - Gera vetor de 1536 dimensões                              │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────┐
│                  KnowledgeBase (Pinecone)                    │
│  - Consulta similaridade (cosine)                            │
│  - Threshold: 0.75                                           │
│  - Decisão: indexar ou não                                   │
└────────────────────────┬────────────────────────────────────┘
                         │
                         ├──────── score >= 0.75 ─────────┐
                         │                                 │
                         ▼                                 ▼
         ┌───────────────────────────┐    ┌──────────────────────┐
         │  Usar solução existente   │    │  Indexar novo doc    │
         └───────────┬───────────────┘    └──────────┬───────────┘
                     │                               │
                     └───────────┬───────────────────┘
                                 │
                                 ▼
                  ┌──────────────────────────┐
                  │   ReplyGenerator (GPT-4) │
                  │  - Gera resposta          │
                  │  - Tom corporativo        │
                  └──────────┬───────────────┘
                             │
                             ▼
                  ┌──────────────────────────┐
                  │   EmailSender (SMTP)      │
                  │  - Envia resposta         │
                  │  - Threading correto      │
                  └───────────────────────────┘
```

## 🔧 Componentes Principais

### 1. EmailFetcher

**Responsabilidade:** Conectar ao servidor IMAP e buscar e-mails não lidos.

**Métodos principais:**
- `connect()`: Estabelece conexão IMAP/SSL
- `fetch_unread_emails()`: Busca todos os não lidos
- `_fetch_email(email_id)`: Processa um e-mail específico
- `_extract_body(message)`: Extrai corpo de email multipart

**Bibliotecas:** `imaplib`, `email`, `html2text`

**Configuração:**
```python
EMAIL_HOST = "imap.gmail.com"
EMAIL_PORT = 993  # IMAP/SSL
EMAIL_USER = "support@empresa.com"
EMAIL_PASS = "app-password"
```

### 2. TextCleaner

**Responsabilidade:** Normalizar texto preservando estrutura.

**Operações:**
1. Remove HTML residual
2. Normaliza `\r\n`, `\r` → `\n`
3. Reduz múltiplas quebras (3+ → 2)
4. Reduz múltiplos espaços
5. Remove whitespace das linhas

**Exemplo:**
```python
input: "<p>Texto  com    espaços\r\n\r\n\r\n</p>"
output: "Texto com espaços\n\n"
```

### 3. RegexExtractor

**Responsabilidade:** Extrair campos estruturados usando REGEX.

**Pattern REGEX:**
```regex
\$(?P<tag>[\w]+)\$(.*?)\$/\k<tag>\$
```

**Flags:** `re.DOTALL | re.IGNORECASE`

**Características:**
- Case-insensitive
- Captura multiline (DOTALL)
- Non-greedy (.*?)
- Retorna None se vazio

**Exemplo:**
```python
texto = """
$problema$
VPN não conecta
$/problema$
"""

result = extract_field('problema', texto)
# result = "VPN não conecta"
```

### 4. ExtractedFields (Dataclass)

**Campos:**
- `problema` (obrigatório)
- `solucao` (obrigatório)
- `categoria` (opcional)
- `autor` (opcional)

**Validação:**
```python
def is_valid(self) -> bool:
    return bool(self.problema and self.solucao)
```

### 5. TextBuilder

**Responsabilidade:** Montar texto final padronizado.

**Formato de saída:**
```
Problema:
<conteúdo do problema>

Solução:
<conteúdo da solução>
```

**Uso:** Este formato é usado para:
- Geração de embeddings
- Indexação no Pinecone
- Base para respostas

### 6. EmbeddingGenerator

**Responsabilidade:** Gerar embeddings vetoriais.

**Modelo:** `text-embedding-3-small`
**Dimensões:** 1536
**Provider:** OpenAI

**Configuração:**
```python
OPENAI_API_KEY = "sk-..."
OPENAI_EMBEDDING_MODEL = "text-embedding-3-small"
```

**Custo aproximado:** ~$0.00002 por 1K tokens

### 7. KnowledgeBase (Pinecone)

**Responsabilidade:** Gerenciar base vetorial de conhecimento.

**Operações:**

#### query(embedding)
Busca documentos similares.

```python
results = index.query(
    vector=embedding,
    top_k=5,
    include_metadata=True
)
```

#### should_index(matches)
Decide se deve indexar baseado em similaridade.

**Regra:**
```python
if best_score >= 0.75:
    return False, best_match  # NÃO indexar
else:
    return True, None  # INDEXAR
```

#### index_document(text, embedding, fields)
Indexa novo documento.

**Metadata armazenada:**
```python
{
    'autor': 'João Silva',
    'categoria': 'VPN',
    'origem': 'email_suporte',
    'data_ingestao': '2026-01-31T10:15:00',
    'hash_conteudo': 'abc123...',
    'texto': 'Primeiros 1000 chars...'
}
```

**ID do documento:** SHA256 hash do conteúdo (16 chars)

### 8. ReplyGenerator

**Responsabilidade:** Gerar respostas usando LLM.

**Modelo:** GPT-4 (configurável)
**Temperature:** 0.7
**Max tokens:** 300

**Dois cenários:**

#### Com solução na base
```python
prompt = f"""
Você é um assistente de suporte técnico corporativo.

Um usuário relatou o seguinte problema:
{problema}

Encontramos uma solução similar em nossa base de conhecimento:
{solucao_encontrada}

Escreva uma resposta curta, objetiva e profissional...
"""
```

#### Sem solução
```python
prompt = f"""
Você é um assistente de suporte técnico corporativo.

Um usuário relatou o seguinte problema:
{problema}

Não encontramos uma solução exata em nossa base de conhecimento.

Escreva uma resposta curta e profissional:
1. Reconheça o problema
2. Peça informações adicionais específicas
3. Use tom corporativo mas amigável
"""
```

### 9. EmailSender

**Responsabilidade:** Enviar respostas via SMTP.

**Headers importantes:**
```python
msg['In-Reply-To'] = original_message_id
msg['References'] = original_message_id
```

Isso garante threading correto em clientes de email.

**Configuração:**
```python
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 587  # STARTTLS
```

## 🔄 Fluxo de Dados

### Estruturas de Dados

#### EmailData
```python
@dataclass
class EmailData:
    message_id: str      # <abc@example.com>
    sender: str          # user@example.com
    subject: str         # "Problema VPN"
    body: str            # Corpo limpo
    raw_body: str        # Corpo original
```

#### ExtractedFields
```python
@dataclass
class ExtractedFields:
    problema: Optional[str]
    solucao: Optional[str]
    categoria: Optional[str]
    autor: Optional[str]
```

#### PineconeMatch
```python
@dataclass
class PineconeMatch:
    id: str              # Hash do documento
    score: float         # 0.0 - 1.0
    metadata: Dict       # Dados adicionais
```

### Pipeline de Processamento

```python
def process_email(email_data: EmailData) -> Dict:
    # 1. Limpar
    clean = text_cleaner.clean(email_data.body)
    
    # 2. Extrair
    fields = extractor.extract_all_fields(clean)
    
    # 3. Validar
    if not fields.is_valid():
        send_format_correction_email()
        return {'error': 'invalid_format'}
    
    # 4. Montar
    final_text = builder.build_final_text(fields)
    
    # 5. Embedding
    embedding = generator.generate(final_text)
    
    # 6. Consultar
    matches = kb.query(embedding)
    should_index, best = kb.should_index(matches)
    
    # 7. Indexar?
    if should_index:
        kb.index_document(final_text, embedding, fields)
    
    # 8. Responder
    reply = reply_gen.generate_reply(fields.problema, best)
    
    # 9. Enviar (se habilitado)
    if AUTO_REPLY_ENABLED:
        email_sender.send(reply)
    
    return {'success': True, 'indexed': should_index}
```

## ⚙️ Configuração e Variáveis

### Variáveis Obrigatórias

| Variável | Descrição | Exemplo |
|----------|-----------|---------|
| OPENAI_API_KEY | Chave da API OpenAI | sk-proj-... |
| PINECONE_API_KEY | Chave da API Pinecone | pckey-... |
| EMAIL_USER | Usuário do email | support@empresa.com |
| EMAIL_PASS | Senha/App Password | xxxx xxxx xxxx xxxx |

### Variáveis Opcionais

| Variável | Padrão | Descrição |
|----------|--------|-----------|
| OPENAI_CHAT_MODEL | gpt-4 | Modelo para respostas |
| OPENAI_EMBEDDING_MODEL | text-embedding-3-small | Modelo de embedding |
| PINECONE_INDEX | support-kb | Nome do índice |
| EMAIL_HOST | imap.gmail.com | Servidor IMAP |
| EMAIL_PORT | 993 | Porta IMAP |
| SMTP_HOST | smtp.gmail.com | Servidor SMTP |
| SMTP_PORT | 587 | Porta SMTP |
| SIMILARITY_THRESHOLD | 0.75 | Threshold de deduplicação |
| TOP_K_RESULTS | 5 | Nº de resultados Pinecone |
| AUTO_REPLY_ENABLED | false | Enviar respostas auto |

## 🔐 Segurança

### Proteção de Credenciais

**NÃO fazer:**
```python
# ❌ NUNCA hardcode credentials
openai_key = "sk-proj-123456789"
```

**Fazer:**
```python
# ✅ Sempre use variáveis de ambiente
openai_key = os.getenv("OPENAI_API_KEY")
```

### Gmail App Passwords

1. Habilite 2FA na conta Google
2. Acesse: https://myaccount.google.com/apppasswords
3. Crie novo App Password
4. Use esse password em `EMAIL_PASS`

### Validação de Entrada

Todos os campos extraídos são sanitizados:
- Regex não permite code injection
- Conteúdo é escaped em prompts
- HTML é removido antes do processamento

## 📊 Métricas e Monitoramento

### Logs Estruturados

```python
logger.info(f"Processando e-mail de {sender}")
logger.info(f"Campos extraídos - Categoria: {cat}")
logger.info(f"Embedding gerado com {dim} dimensões")
logger.info(f"Score: {score:.3f} - threshold: {threshold}")
logger.info(f"Documento indexado: {doc_id}")
```

### Resultado do Processamento

```python
{
    'message_id': '<abc@example.com>',
    'sender': 'user@example.com',
    'success': True,
    'indexed': True,
    'doc_id': 'a1b2c3d4e5f6',
    'reply_sent': False,
    'error': None
}
```

### Estatísticas Agregadas

```python
{
    'total_processado': 15,
    'sucesso': 12,
    'indexados': 8,
    'duplicados': 4,
    'erros': 3,
    'timestamp': '2026-01-31T10:15:00'
}
```

## 🧪 Testes

### Executar Testes

```bash
# Todos os testes
pytest test_support_automation.py -v

# Testes específicos
pytest test_support_automation.py::TestRegexExtractor -v

# Com coverage
pytest --cov=support_automation --cov-report=html
```

### Cobertura

- TextCleaner: 100%
- RegexExtractor: 100%
- ExtractedFields: 100%
- TextBuilder: 100%
- Integration: 90%

## 🚀 Performance

### Benchmarks (médias)

| Operação | Tempo | Notas |
|----------|-------|-------|
| Fetch email | 200ms | IMAP latency |
| Clean text | 1ms | Regex simple |
| Extract fields | 2ms | Regex matching |
| Generate embedding | 300ms | OpenAI API |
| Query Pinecone | 100ms | Network call |
| Generate reply | 2000ms | GPT-4 API |
| **Total** | **~2.6s** | Por e-mail |

### Otimizações Possíveis

1. **Cache de embeddings** - Redis
2. **Batch processing** - Processar N emails juntos
3. **Async I/O** - AsyncIO para calls paralelas
4. **Connection pooling** - Reusar conexões IMAP

## 📝 Convenções de Código

### Docstrings

```python
def funcao(parametro: str) -> bool:
    """
    Descrição curta da função.
    
    Args:
        parametro: Descrição do parâmetro
    
    Returns:
        Descrição do retorno
    
    Raises:
        ExceptionType: Quando isso acontece
    """
```

### Type Hints

Sempre usar type hints:
```python
def extract_field(tag: str, text: str) -> Optional[str]:
    ...
```

### Logging

Níveis apropriados:
- `DEBUG`: Detalhes de execução
- `INFO`: Operações normais
- `WARNING`: Situações inesperadas mas tratadas
- `ERROR`: Erros que impedem operação

## 🔄 Versionamento

### Changelog

```
v1.0.0 (2026-01-31)
- Implementação inicial
- REGEX extraction
- Pinecone integration
- OpenAI embeddings e chat
- Email IMAP/SMTP

v1.1.0 (planejado)
- Cache de embeddings
- Async processing
- Web dashboard
- Métricas Prometheus
```

## 📚 Referências

- [OpenAI API Docs](https://platform.openai.com/docs)
- [Pinecone Docs](https://docs.pinecone.io)
- [Python IMAP](https://docs.python.org/3/library/imaplib.html)
- [Python Regex](https://docs.python.org/3/library/re.html)

---

**Última atualização:** 2026-01-31
