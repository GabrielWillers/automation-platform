# 📋 Contratos de API

Documentação detalhada de todos os endpoints dos microserviços.

---

## 1. Email Ingest Service (:8001)

### GET /health
Verifica saúde do serviço.

**Response:**
```json
{
  "status": "healthy",
  "service": "email-ingest",
  "environment": "development"
}
```

### POST /fetch
Busca e-mails não lidos com label específico.

**Request:**
```json
{
  "label": "Suporte",
  "max_results": 10
}
```

**Response:**
```json
{
  "success": true,
  "count": 5,
  "emails": [
    {
      "message_id": "18abc123def456",
      "thread_id": "18abc123def456",
      "sender": "cliente@empresa.com",
      "sender_name": "João Silva",
      "subject": "Dúvida sobre VHF",
      "body": "Olá, gostaria de saber...",
      "snippet": "Olá, gostaria...",
      "labels": ["INBOX", "UNREAD", "Label_Suporte"],
      "received_at": "2024-01-15T10:30:00Z"
    }
  ]
}
```

### POST /process
Busca e processa e-mails através do pipeline completo.

**Request:**
```json
{
  "label": "Suporte",
  "max_results": 10
}
```

**Response:**
```json
{
  "success": true,
  "message": "Processamento iniciado para 5 e-mails",
  "count": 5
}
```

---

## 2. Preprocessing Service (:8002)

### POST /normalize
Normaliza texto simples.

**Request:**
```json
{
  "text": "Olá! Como faço para configurar o VHF?"
}
```

**Response:**
```json
{
  "normalized_query": "como faço para configurar o vhf",
  "expanded_query": "como faço para configurar o vhf radio vhf very high frequency",
  "expanded_terms": ["vhf"],
  "language": "pt-br",
  "original_length": 42,
  "processed_length": 65,
  "is_valid": true
}
```

### POST /preprocess
Preprocessa e-mail para pipeline de suporte.

**Request:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "sender": "cliente@empresa.com",
  "sender_name": "João",
  "subject": "Dúvida VHF",
  "body": "Como configuro o VHF?",
  "process_full_pipeline": true
}
```

**Response:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "sender": "cliente@empresa.com",
  "sender_name": "João",
  "subject": "Dúvida VHF",
  "original_body": "Como configuro o VHF?",
  "normalized_query": "dúvida vhf como configuro o vhf",
  "expanded_query": "dúvida vhf como configuro o vhf radio vhf...",
  "expanded_terms": ["vhf"],
  "language": "pt-br",
  "is_valid": true,
  "validation_error": null,
  "pipeline_completed": true
}
```

---

## 3. RAG Retrieval Service (:8003)

### POST /search
Busca simples no RAG.

**Request:**
```json
{
  "query": "como configurar o VHF",
  "top_k": 5,
  "namespace": null,
  "filter": null
}
```

**Response:**
```json
{
  "query": "como configurar o VHF",
  "matches": [
    {
      "doc_id": "doc_vhf_001",
      "content": "Para configurar o VHF, acesse o menu...",
      "score": 0.87,
      "metadata": {"category": "radio"},
      "source": "manual_vhf.pdf"
    }
  ],
  "total_matches": 5,
  "processing_time_ms": 245.5
}
```

### POST /upsert
Insere documentos na base de conhecimento.

**Request:**
```json
{
  "documents": [
    {
      "id": "doc_001",
      "content": "Texto do documento...",
      "source": "manual.pdf",
      "metadata": {"category": "instalação"}
    }
  ],
  "namespace": null
}
```

**Response:**
```json
{
  "success": true,
  "documents_inserted": 1,
  "namespace": null
}
```

---

## 4. Knowledge Filter Service (:8004)

### POST /filter
Filtra conhecimento com contexto de e-mail.

**Request:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "sender": "cliente@empresa.com",
  "sender_name": "João",
  "subject": "Dúvida VHF",
  "original_body": "Como configuro?",
  "query": "como configuro vhf radio vhf",
  "language": "pt-br",
  "matches": [
    {"doc_id": "doc1", "content": "...", "score": 0.87}
  ],
  "process_full_pipeline": true
}
```

**Response:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "should_reply": true,
  "best_score": 0.87,
  "consolidated_knowledge": "[Fonte 1] (Relevância: 87%)...",
  "sources": ["manual_vhf.pdf"],
  "confidence_level": "high",
  "reason": null,
  "filtered_count": 3,
  "original_count": 5,
  "pipeline_completed": true
}
```

---

## 5. AI Response Service (:8005)

### POST /generate
Gera resposta com contexto de e-mail.

**Request:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "sender": "cliente@empresa.com",
  "sender_name": "João",
  "subject": "Dúvida VHF",
  "original_body": "Como configuro o VHF?",
  "query": "como configuro vhf",
  "language": "pt-br",
  "should_reply": true,
  "knowledge": "Para configurar o VHF...",
  "confidence_level": "high",
  "sources": ["manual_vhf.pdf"],
  "best_score": 0.87,
  "process_full_pipeline": true
}
```

**Response:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "response_html": "<p>Bom dia, João!</p><p>Para configurar...</p>",
  "response_text": "Bom dia, João! Para configurar...",
  "model_used": "gpt-4-turbo-preview",
  "tokens_used": 150,
  "confidence_level": "high",
  "asked_for_info": false,
  "pipeline_completed": true
}
```

---

## 6. Conversation Memory Service (:8006)

### POST /store
Armazena conversa no banco.

**Request:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "sender": "cliente@empresa.com",
  "sender_name": "João",
  "subject": "Dúvida VHF",
  "question": "Como configuro o VHF?",
  "response": "Para configurar o VHF...",
  "response_html": "<p>Para configurar...</p>",
  "score": 0.87,
  "knowledge_sources": ["manual_vhf.pdf"],
  "send_email": true,
  "process_full_pipeline": true
}
```

**Response:**
```json
{
  "id": 42,
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "status": "replied",
  "pipeline_completed": true
}
```

### GET /thread/{thread_id}/context
Retorna contexto resumido de uma thread.

**Response:**
```json
{
  "thread_id": "18abc123",
  "total_messages": 3,
  "last_question": "Como configuro o VHF?",
  "last_response": "Para configurar o VHF...",
  "summary": "Cliente: Como configuro... | Suporte: Para configurar...",
  "topics": ["vhf", "radio"]
}
```

---

## 7. Email Response Service (:8007)

### POST /send
Envia resposta de e-mail.

**Request:**
```json
{
  "message_id": "18abc123",
  "thread_id": "18abc123",
  "to": "cliente@empresa.com",
  "subject": "Re: Dúvida VHF",
  "body_html": "<p>Bom dia!</p><p>Para configurar...</p>",
  "mark_original_read": true,
  "remove_label": true
}
```

**Response:**
```json
{
  "success": true,
  "sent_message_id": "18xyz789",
  "thread_id": "18abc123",
  "original_marked_read": true,
  "label_removed": true,
  "error": null
}
```

---

## Códigos de Status HTTP

| Código | Descrição |
|--------|-----------|
| 200 | Sucesso |
| 400 | Request inválido |
| 404 | Recurso não encontrado |
| 500 | Erro interno do servidor |
| 503 | Serviço indisponível |

## Headers

Todos os endpoints aceitam e retornam `Content-Type: application/json`.
