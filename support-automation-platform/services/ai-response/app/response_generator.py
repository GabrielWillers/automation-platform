"""
Gerador de respostas usando OpenAI.
Gera respostas em HTML seguindo regras específicas.
"""

from datetime import datetime
from typing import Optional, Dict, Any
import pytz
from openai import OpenAI
import logging

logger = logging.getLogger(__name__)


class ResponseGenerator:
    """Gerador de respostas de suporte usando IA."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-4-turbo-preview",
        max_tokens: int = 500,
        temperature: float = 0.7,
        company_name: str = "Suporte Técnico",
        company_signature: str = "Equipe de Suporte",
        timezone: str = "America/Sao_Paulo"
    ):
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.company_name = company_name
        self.company_signature = company_signature
        self.tz = pytz.timezone(timezone)

    def _get_greeting(self) -> str:
        """
        Retorna saudação apropriada para o horário atual.

        Returns:
            Saudação em português
        """
        now = datetime.now(self.tz)
        hour = now.hour

        if 5 <= hour < 12:
            return "Bom dia"
        elif 12 <= hour < 18:
            return "Boa tarde"
        else:
            return "Boa noite"

    def _extract_first_name(self, full_name: Optional[str]) -> Optional[str]:
        """
        Extrai primeiro nome de um nome completo.

        Args:
            full_name: Nome completo

        Returns:
            Primeiro nome ou None
        """
        if not full_name:
            return None

        # Remove caracteres especiais e pega primeiro nome
        name = full_name.strip().split()[0] if full_name.strip() else None

        if name:
            # Capitaliza corretamente
            name = name.capitalize()

        return name

    def _build_system_prompt(self) -> str:
        """
        Constrói o prompt de sistema para o modelo.

        Returns:
            Prompt de sistema
        """
        return f"""Você é um assistente de suporte técnico profissional da empresa "{self.company_name}".

REGRAS OBRIGATÓRIAS:
1. Responda SEMPRE em português do Brasil (PT-BR)
2. Use entre 2 a 5 frases curtas e objetivas
3. Formate a resposta em HTML puro (sem markdown)
4. NÃO use blocos de código, asteriscos ou sintaxe markdown
5. Use tags HTML: <p>, <br>, <strong>, <ul>, <li>
6. Seja cordial mas profissional
7. Se o conhecimento for insuficiente, peça informações específicas e objetivas
8. NÃO invente informações - baseie-se apenas no conhecimento fornecido
9. NÃO inclua saudação nem assinatura - elas serão adicionadas automaticamente

FORMATO DA RESPOSTA:
- Use <p> para parágrafos
- Use <br> para quebras de linha dentro de parágrafos
- Use <strong> para termos importantes
- Use <ul><li> para listas quando apropriado

EXEMPLO DE RESPOSTA:
<p>Para configurar o equipamento, siga os passos abaixo:</p>
<ul>
<li>Acesse o menu de configurações</li>
<li>Selecione a opção "Rede"</li>
<li>Configure os parâmetros indicados</li>
</ul>
<p>Se precisar de mais ajuda, estamos à disposição.</p>"""

    def _build_user_prompt(
        self,
        question: str,
        knowledge: str,
        should_reply: bool,
        confidence_level: str,
        sender_name: Optional[str] = None
    ) -> str:
        """
        Constrói o prompt do usuário com contexto.

        Args:
            question: Pergunta original do cliente
            knowledge: Base de conhecimento consolidada
            should_reply: Se deve dar resposta direta
            confidence_level: Nível de confiança
            sender_name: Nome do remetente

        Returns:
            Prompt formatado
        """
        name_info = f"Nome do cliente: {sender_name}" if sender_name else "Nome do cliente: não informado"

        if should_reply and knowledge:
            return f"""{name_info}

PERGUNTA DO CLIENTE:
{question}

BASE DE CONHECIMENTO DISPONÍVEL:
{knowledge}

NÍVEL DE CONFIANÇA: {confidence_level}

Gere uma resposta útil e profissional baseada no conhecimento acima.
Lembre-se: resposta em HTML, 2-5 frases, sem saudação/assinatura."""

        else:
            return f"""{name_info}

PERGUNTA DO CLIENTE:
{question}

BASE DE CONHECIMENTO: Insuficiente para resposta direta.

O conhecimento disponível não é suficiente para responder com precisão.
Gere uma resposta educada pedindo informações adicionais específicas.
Pergunte dados objetivos que ajudem a entender melhor a situação.
Lembre-se: resposta em HTML, 2-5 frases, sem saudação/assinatura."""

    def _format_response_html(
        self,
        content: str,
        sender_name: Optional[str]
    ) -> str:
        """
        Formata a resposta final em HTML com saudação e assinatura.

        Args:
            content: Conteúdo gerado pela IA
            sender_name: Nome do remetente

        Returns:
            HTML completo formatado
        """
        greeting = self._get_greeting()
        first_name = self._extract_first_name(sender_name)

        # Saudação personalizada
        if first_name:
            greeting_line = f"{greeting}, {first_name}!"
        else:
            greeting_line = f"{greeting}!"

        # Monta HTML final
        html = f"""<p>{greeting_line}</p>

{content}

<p>Atenciosamente,<br>
<strong>{self.company_signature}</strong></p>"""

        return html

    async def generate(
        self,
        question: str,
        knowledge: str,
        should_reply: bool,
        confidence_level: str,
        sender_name: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Gera resposta completa para um e-mail.

        Args:
            question: Pergunta/mensagem original
            knowledge: Base de conhecimento consolidada
            should_reply: Se tem conhecimento suficiente
            confidence_level: Nível de confiança
            sender_name: Nome do remetente
            context: Contexto adicional da conversa

        Returns:
            Dicionário com resposta gerada
        """
        try:
            logger.info(f"Gerando resposta. should_reply={should_reply}, confidence={confidence_level}")

            # Monta prompts
            system_prompt = self._build_system_prompt()
            user_prompt = self._build_user_prompt(
                question=question,
                knowledge=knowledge,
                should_reply=should_reply,
                confidence_level=confidence_level,
                sender_name=sender_name
            )

            # Chama OpenAI
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=self.temperature
            )

            # Extrai conteúdo
            content = response.choices[0].message.content.strip()

            # Formata HTML final
            html_response = self._format_response_html(content, sender_name)

            # Extrai texto puro (para logs/DB)
            from bs4 import BeautifulSoup
            text_response = BeautifulSoup(html_response, "html.parser").get_text(
                separator=" ", strip=True
            )

            result = {
                "response_html": html_response,
                "response_text": text_response,
                "model_used": self.model,
                "tokens_used": response.usage.total_tokens if response.usage else 0,
                "confidence_level": confidence_level,
                "asked_for_info": not should_reply
            }

            logger.info(f"Resposta gerada com sucesso. tokens={result['tokens_used']}")
            return result

        except Exception as e:
            logger.error(f"Erro ao gerar resposta: {e}")
            raise

    async def generate_clarification(
        self,
        question: str,
        sender_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gera resposta pedindo esclarecimentos.
        Usado quando confiança é muito baixa.

        Args:
            question: Pergunta original
            sender_name: Nome do remetente

        Returns:
            Resposta solicitando mais informações
        """
        return await self.generate(
            question=question,
            knowledge="",
            should_reply=False,
            confidence_level="low",
            sender_name=sender_name
        )
