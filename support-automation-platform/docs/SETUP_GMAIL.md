# 📧 Configuração do Gmail OAuth2

Guia passo a passo para configurar a autenticação OAuth2 com Gmail.

---

## 1. Criar Projeto no Google Cloud

1. Acesse [Google Cloud Console](https://console.cloud.google.com)
2. Clique em "Criar Projeto"
3. Nome: `support-automation` (ou similar)
4. Clique em "Criar"

---

## 2. Ativar Gmail API

1. No menu lateral, vá em "APIs e Serviços" → "Biblioteca"
2. Busque por "Gmail API"
3. Clique em "Gmail API"
4. Clique em "Ativar"

---

## 3. Configurar Tela de Consentimento OAuth

1. Vá em "APIs e Serviços" → "Tela de consentimento OAuth"
2. Selecione "Interno" (se for conta Workspace) ou "Externo"
3. Preencha:
   - Nome do app: `Support Automation`
   - E-mail de suporte: seu e-mail
   - E-mail do desenvolvedor: seu e-mail
4. Clique em "Salvar e continuar"
5. Em "Escopos", adicione:
   - `https://www.googleapis.com/auth/gmail.readonly`
   - `https://www.googleapis.com/auth/gmail.modify`
   - `https://www.googleapis.com/auth/gmail.send`
6. Clique em "Salvar e continuar"
7. Em "Usuários de teste", adicione seu e-mail
8. Clique em "Salvar e continuar"

---

## 4. Criar Credenciais OAuth2

1. Vá em "APIs e Serviços" → "Credenciais"
2. Clique em "Criar credenciais" → "ID do cliente OAuth"
3. Tipo de aplicativo: "Aplicativo para computador"
4. Nome: `Support Automation Desktop`
5. Clique em "Criar"
6. **Importante**: Anote o `Client ID` e `Client Secret`
7. Clique em "Baixar JSON" e salve como `credentials.json`

---

## 5. Gerar Refresh Token

### Opção A: Script Python

Crie um arquivo `get_token.py`:

```python
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.modify',
    'https://www.googleapis.com/auth/gmail.send'
]

def main():
    flow = InstalledAppFlow.from_client_secrets_file(
        'credentials.json', SCOPES
    )
    creds = flow.run_local_server(port=0)

    print("\n" + "="*50)
    print("CREDENCIAIS OBTIDAS COM SUCESSO!")
    print("="*50)
    print(f"\nGMAIL_CLIENT_ID={flow.client_config['client_id']}")
    print(f"GMAIL_CLIENT_SECRET={flow.client_config['client_secret']}")
    print(f"GMAIL_REFRESH_TOKEN={creds.refresh_token}")
    print("\nCopie essas variáveis para seu arquivo .env")

if __name__ == '__main__':
    main()
```

Execute:

```bash
pip install google-auth-oauthlib
python get_token.py
```

### Opção B: OAuth2 Playground

1. Acesse [OAuth2 Playground](https://developers.google.com/oauthplayground/)
2. Clique na engrenagem (configurações) no canto superior direito
3. Marque "Use your own OAuth credentials"
4. Insira seu Client ID e Client Secret
5. No passo 1, selecione os escopos do Gmail
6. Clique em "Authorize APIs"
7. Faça login e autorize
8. No passo 2, clique em "Exchange authorization code for tokens"
9. Copie o `refresh_token`

---

## 6. Configurar Variáveis de Ambiente

Adicione ao seu `.env`:

```env
GMAIL_CLIENT_ID=123456789-xxxx.apps.googleusercontent.com
GMAIL_CLIENT_SECRET=GOCSPX-xxxxxxxxxxxxx
GMAIL_REFRESH_TOKEN=1//xxxxxxxxxxxxxxxxxxxxx
GMAIL_USER_EMAIL=suporte@empresa.com
GMAIL_LABEL_TO_PROCESS=Suporte
```

---

## 7. Criar Label no Gmail

1. Abra o Gmail
2. Vá em Configurações → "Ver todas as configurações"
3. Aba "Marcadores"
4. Clique em "Criar novo marcador"
5. Nome: `Suporte` (ou o nome definido em `GMAIL_LABEL_TO_PROCESS`)
6. Clique em "Criar"

---

## 8. Configurar Filtro (Opcional)

Para aplicar o label automaticamente:

1. Clique na seta do campo de busca
2. Configure o filtro (ex: De: *@cliente.com)
3. Clique em "Criar filtro"
4. Marque "Aplicar marcador: Suporte"
5. Clique em "Criar filtro"

---

## 9. Testar Conexão

```bash
# Inicie os serviços
docker-compose up -d

# Teste o fetch de e-mails
curl -X POST http://localhost:8001/fetch \
  -H "Content-Type: application/json" \
  -d '{"label": "Suporte", "max_results": 5}'
```

---

## Troubleshooting

### Erro: "Token has been expired or revoked"

O refresh token expirou. Gere um novo seguindo o passo 5.

### Erro: "Access blocked: Authorization Error"

A tela de consentimento não está configurada corretamente ou o usuário não está na lista de teste.

### Erro: "Quota exceeded"

Você atingiu o limite de requisições. Aguarde ou solicite aumento de cota.

### Erro: "Label not found"

O label não existe no Gmail. Crie seguindo o passo 7.

---

## Limites da API

| Recurso | Limite |
|---------|--------|
| Requisições por dia | 1.000.000.000 |
| Requisições por usuário por segundo | 250 |
| E-mails enviados por dia | 500-2000 (depende da conta) |

Para limites atualizados, consulte a [documentação oficial](https://developers.google.com/gmail/api/reference/quota).
