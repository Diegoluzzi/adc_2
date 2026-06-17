import csv
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

COLUMN_ALIASES: dict[str, list[str]] = {
    "name": ["name", "nome", "empresa", "razao_social", "company"],
    "cnpj": ["cnpj"],
    "website": ["website", "site", "url"],
    "email": ["email", "e-mail", "contato"],
    "phone": ["phone", "telefone", "fone", "cel"],
    "segment": ["segment", "segmento", "ramo", "atividade"],
    "city": ["city", "cidade", "municipio"],
    "state": ["state", "estado", "uf"],
    "company_size": ["company_size", "porte", "size"],
    "description": ["description", "descricao", "observacoes", "obs"],
}


def csv_load(file_path: str) -> list[dict[str, Any]]:
    """Load leads from a CSV file. Returns a list of normalized lead dicts."""
    path = Path(file_path)
    if not path.exists():
        return [{"error": f"Arquivo não encontrado: {file_path}"}]
    if path.stat().st_size == 0:
        return [{"error": "Arquivo CSV está vazio"}]

    try:
        leads = []
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            col_map = _build_column_map(reader.fieldnames or [])
            for row in reader:
                lead = _map_row(row, col_map)
                lead["source"] = "csv"
                leads.append(lead)
        logger.debug("CSV loaded %d leads from %s", len(leads), file_path)
        return leads
    except Exception as exc:
        logger.error("Failed to load CSV %s: %s", file_path, exc)
        return [{"error": str(exc)}]


def _build_column_map(fieldnames: list[str]) -> dict[str, str]:
    """Map canonical field names to actual CSV column headers."""
    mapping: dict[str, str] = {}
    lower_fields = {f.lower().strip(): f for f in fieldnames}
    for canonical, aliases in COLUMN_ALIASES.items():
        for alias in aliases:
            if alias in lower_fields:
                mapping[canonical] = lower_fields[alias]
                break
    return mapping


def _map_row(row: dict, col_map: dict[str, str]) -> dict[str, Any]:
    lead: dict[str, Any] = {}
    for canonical, col in col_map.items():
        value = row.get(col, "").strip()
        lead[canonical] = value if value else None
    if not lead.get("name"):
        lead["name"] = "Lead sem nome"
    return lead
