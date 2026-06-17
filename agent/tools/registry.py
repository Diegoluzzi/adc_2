"""Central registry of Claude tool schemas and dispatcher."""
import logging
import json
from typing import Any

logger = logging.getLogger(__name__)

TOOL_SCHEMAS: list[dict] = [
    {
        "name": "web_search",
        "description": (
            "Pesquisa na web por empresas candidatas a revendedores. "
            "Use consultas específicas como 'distribuidora de X em SP' ou 'revendedor de Y CNPJ'. "
            "Retorna lista de resultados com título, URL e trecho de conteúdo."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Consulta de busca em português, ex: 'distribuidora de materiais de construção São Paulo'",
                },
                "max_results": {
                    "type": "integer",
                    "description": "Número máximo de resultados (padrão: 10, máx: 20)",
                    "default": 10,
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "cnpj_lookup",
        "description": (
            "Consulta dados cadastrais de uma empresa pelo CNPJ via BrasilAPI (gratuito). "
            "Retorna razão social, situação cadastral, porte, CNAE, localização, e-mail e telefone. "
            "Use para enriquecer dados de um lead que já tem CNPJ."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "cnpj": {
                    "type": "string",
                    "description": "CNPJ com ou sem formatação, ex: '11.222.333/0001-44' ou '11222333000144'",
                },
            },
            "required": ["cnpj"],
        },
    },
    {
        "name": "csv_load",
        "description": (
            "Carrega uma lista de leads a partir de um arquivo CSV local. "
            "O CSV pode ter colunas: nome/name, cnpj, website/site, email, telefone/phone, "
            "segmento/segment, cidade/city, estado/state, porte/company_size. "
            "Retorna lista de dicts com os dados normalizados."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Caminho para o arquivo CSV, ex: 'data/leads.csv'",
                },
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "qualify_lead",
        "description": (
            "Qualifica um lead contra o perfil ideal de revendedor. "
            "Calcula um score de 0 a 1, classifica em tier A/B/C/desqualificado, "
            "e retorna pontos fortes e preocupações. "
            "Chame esta ferramenta para cada lead antes de gerar a abordagem."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "lead": {
                    "type": "object",
                    "description": "Dados do lead (name, cnpj, segment, state, company_size, etc.)",
                },
                "profile": {
                    "type": "object",
                    "description": "Perfil ideal do revendedor (target_segments, target_states, min_company_size, value_proposition)",
                },
            },
            "required": ["lead", "profile"],
        },
    },
    {
        "name": "generate_outreach",
        "description": (
            "Gera uma mensagem de primeiro contato personalizada para um lead qualificado. "
            "Cria um texto profissional em português com proposta de valor relevante para o perfil. "
            "Chame apenas para leads tier A, B ou C."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "lead": {
                    "type": "object",
                    "description": "Dados do lead",
                },
                "profile": {
                    "type": "object",
                    "description": "Perfil ideal do revendedor",
                },
                "qualification": {
                    "type": "object",
                    "description": "Resultado da qualificação (score, tier, strengths, concerns)",
                },
            },
            "required": ["lead", "profile", "qualification"],
        },
    },
]


def dispatch_tool(
    tool_name: str,
    tool_input: dict[str, Any],
    settings: Any,
) -> Any:
    """Route a tool call to the correct implementation."""
    from .web_search import web_search
    from .cnpj_lookup import cnpj_lookup
    from .csv_load import csv_load
    from .qualify_lead import qualify_lead
    from .generate_outreach import generate_outreach

    logger.info("Tool call: %s | input: %s", tool_name, json.dumps(tool_input, ensure_ascii=False)[:200])

    if tool_name == "web_search":
        return web_search(
            query=tool_input["query"],
            max_results=tool_input.get("max_results", 10),
            tavily_api_key=settings.tavily_api_key,
        )

    if tool_name == "cnpj_lookup":
        return cnpj_lookup(cnpj=tool_input["cnpj"])

    if tool_name == "csv_load":
        return csv_load(file_path=tool_input["file_path"])

    if tool_name == "qualify_lead":
        return qualify_lead(
            lead=tool_input["lead"],
            profile=tool_input["profile"],
        )

    if tool_name == "generate_outreach":
        return generate_outreach(
            lead=tool_input["lead"],
            profile=tool_input["profile"],
            qualification=tool_input.get("qualification", {}),
            api_key=settings.anthropic_api_key,
            model=settings.model,
        )

    raise ValueError(f"Ferramenta desconhecida: {tool_name}")
