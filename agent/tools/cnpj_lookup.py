import logging
import re
import httpx

logger = logging.getLogger(__name__)

BRASILAPI_URL = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"

SIZE_MAP = {
    "MEI": "MEI",
    "ME": "ME",
    "EPP": "EPP",
    "EMPRESA DE PEQUENO PORTE": "EPP",
    "MICRO EMPRESA": "ME",
    "MICROEMPREENDEDOR INDIVIDUAL": "MEI",
    "MEDIO PORTE": "MEDIO",
    "GRANDE PORTE": "GRANDE",
}


def cnpj_lookup(cnpj: str) -> dict:
    """Look up company data from BrasilAPI by CNPJ."""
    clean = re.sub(r"\D", "", cnpj)
    if len(clean) != 14:
        return {"error": f"CNPJ inválido: {cnpj}"}

    url = BRASILAPI_URL.format(cnpj=clean)
    try:
        response = httpx.get(url, timeout=15.0)
        response.raise_for_status()
        data = response.json()
        return _normalize(data)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            return {"error": f"CNPJ {cnpj} não encontrado"}
        logger.warning("BrasilAPI HTTP error for CNPJ %s: %s", cnpj, exc)
        return {"error": str(exc)}
    except Exception as exc:
        logger.error("CNPJ lookup failed for %s: %s", cnpj, exc)
        return {"error": str(exc)}


def _normalize(data: dict) -> dict:
    porte_raw = (data.get("porte") or "").upper()
    porte = SIZE_MAP.get(porte_raw, porte_raw or None)

    return {
        "name": data.get("razao_social", ""),
        "trade_name": data.get("nome_fantasia", ""),
        "cnpj": data.get("cnpj", ""),
        "status": data.get("descricao_situacao_cadastral", ""),
        "segment": data.get("cnae_fiscal_descricao", ""),
        "city": data.get("municipio", ""),
        "state": data.get("uf", ""),
        "company_size": porte,
        "legal_nature": data.get("natureza_juridica", ""),
        "address": f"{data.get('logradouro', '')} {data.get('numero', '')}, {data.get('municipio', '')}/{data.get('uf', '')}".strip(),
        "phone": data.get("ddd_telefone_1", ""),
        "email": data.get("email", ""),
        "capital": data.get("capital_social", None),
        "active": (data.get("descricao_situacao_cadastral") or "").upper() == "ATIVA",
    }
