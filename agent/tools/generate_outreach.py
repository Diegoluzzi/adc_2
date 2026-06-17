import logging
from typing import Any

import anthropic

logger = logging.getLogger(__name__)

OUTREACH_PROMPT = """Você é um especialista em prospecção comercial B2B para a OnMotus, empresa de distribuição.

Crie uma mensagem de primeiro contato personalizada para o prospecto abaixo. A mensagem deve:
- Ser direta, profissional e calorosa (tom consultivo, não de venda agressiva)
- Ter no máximo 3 parágrafos curtos
- Mencionar algo específico sobre a empresa do prospecto que justifique o contato
- Apresentar a proposta de valor da OnMotus de forma relevante para o perfil deles
- Terminar com uma chamada para ação clara (ex: agendar uma conversa de 15 minutos)
- Estar em português brasileiro

Dados do prospecto:
{lead_info}

Proposta de valor da OnMotus para este perfil:
{value_proposition}

Pontos fortes identificados na qualificação:
{strengths}

Retorne APENAS o texto da mensagem, sem títulos ou metadados."""


def generate_outreach(
    lead: dict[str, Any],
    profile: dict[str, Any],
    qualification: dict[str, Any],
    api_key: str,
    model: str = "claude-sonnet-4-6",
) -> str:
    """Generate a personalized outreach message for a qualified lead."""
    lead_info = _format_lead_info(lead)
    value_prop = profile.get("value_proposition", "Parceria estratégica de distribuição com a OnMotus")
    strengths = "\n".join(f"- {s}" for s in qualification.get("strengths", []))

    prompt = OUTREACH_PROMPT.format(
        lead_info=lead_info,
        value_proposition=value_prop,
        strengths=strengths or "- Perfil promissor identificado",
    )

    try:
        client = anthropic.Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model,
            max_tokens=600,
            messages=[{"role": "user", "content": prompt}],
        )
        message = response.content[0].text.strip()
        logger.debug("Generated outreach for %s (%d chars)", lead.get("name"), len(message))
        return message
    except Exception as exc:
        logger.error("Failed to generate outreach for %s: %s", lead.get("name"), exc)
        return f"[Erro ao gerar mensagem: {exc}]"


def _format_lead_info(lead: dict[str, Any]) -> str:
    fields = [
        ("Empresa", lead.get("name")),
        ("CNPJ", lead.get("cnpj")),
        ("Segmento", lead.get("segment")),
        ("Cidade/Estado", f"{lead.get('city', '')}/{lead.get('state', '')}".strip("/")),
        ("Porte", lead.get("company_size")),
        ("Site", lead.get("website")),
        ("E-mail", lead.get("email")),
        ("Telefone", lead.get("phone")),
        ("Descrição", lead.get("description")),
    ]
    return "\n".join(f"{k}: {v}" for k, v in fields if v)
