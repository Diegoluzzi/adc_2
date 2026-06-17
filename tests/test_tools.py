import json
import pytest
from pathlib import Path

from agent.tools.qualify_lead import qualify_lead
from agent.tools.csv_load import csv_load
from agent.tools.cnpj_lookup import _normalize


# ── qualify_lead ──────────────────────────────────────────────────────────────

PROFILE = {
    "target_segments": ["varejo", "material de construção"],
    "target_states": ["SP", "MG"],
    "min_company_size": "ME",
    "value_proposition": "Parceria exclusiva com a OnMotus",
}


def test_qualify_lead_tier_a():
    lead = {
        "name": "Distribuidora Alfa",
        "segment": "material de construção",
        "state": "SP",
        "company_size": "EPP",
        "active": True,
        "email": "contato@alfa.com.br",
    }
    result = qualify_lead(lead, PROFILE)
    assert result["tier"] in ("A", "B")
    assert result["score"] >= 0.5
    assert any("Segmento" in s for s in result["strengths"])


def test_qualify_lead_wrong_state():
    lead = {
        "name": "Empresa PA",
        "segment": "varejo",
        "state": "PA",
        "company_size": "EPP",
        "active": True,
        "email": "contato@empresa.com",
    }
    result = qualify_lead(lead, PROFILE)
    assert any("fora da região" in c for c in result["concerns"])


def test_qualify_lead_below_min_size():
    lead = {
        "name": "Micro Empresa",
        "segment": "varejo",
        "state": "SP",
        "company_size": "MEI",
        "active": True,
    }
    result = qualify_lead(lead, PROFILE)
    assert any("abaixo do mínimo" in c for c in result["concerns"])


def test_qualify_lead_missing_data():
    lead = {"name": "Lead Incompleto"}
    result = qualify_lead(lead, PROFILE)
    assert 0.0 <= result["score"] <= 1.0
    assert result["tier"] in ("A", "B", "C", "desqualificado")


def test_qualify_lead_inactive_cnpj():
    lead = {
        "name": "Empresa Inativa",
        "segment": "varejo",
        "state": "SP",
        "company_size": "EPP",
        "active": False,
        "email": "x@y.com",
    }
    result = qualify_lead(lead, PROFILE)
    assert any("inativo" in c for c in result["concerns"])


# ── csv_load ──────────────────────────────────────────────────────────────────

def test_csv_load_sample(tmp_path: Path):
    csv_content = "nome,segmento,estado,porte\nEmpresa X,varejo,SP,EPP\nEmpresa Y,varejo,MG,ME\n"
    csv_file = tmp_path / "leads.csv"
    csv_file.write_text(csv_content, encoding="utf-8")

    results = csv_load(str(csv_file))
    assert len(results) == 2
    assert results[0]["name"] == "Empresa X"
    assert results[0]["source"] == "csv"
    assert results[1]["state"] == "MG"


def test_csv_load_missing_file():
    results = csv_load("/nao/existe/arquivo.csv")
    assert len(results) == 1
    assert "error" in results[0]


def test_csv_load_english_columns(tmp_path: Path):
    csv_content = "name,segment,state,company_size\nFirm A,retail,SP,EPP\n"
    csv_file = tmp_path / "eng.csv"
    csv_file.write_text(csv_content, encoding="utf-8")

    results = csv_load(str(csv_file))
    assert results[0]["name"] == "Firm A"
    assert results[0]["segment"] == "retail"


# ── cnpj _normalize ───────────────────────────────────────────────────────────

def test_cnpj_normalize_active():
    raw = {
        "razao_social": "Empresa Teste LTDA",
        "cnpj": "11222333000144",
        "descricao_situacao_cadastral": "ATIVA",
        "porte": "EPP",
        "cnae_fiscal_descricao": "Comércio varejista",
        "municipio": "São Paulo",
        "uf": "SP",
        "ddd_telefone_1": "1133334444",
        "email": "contato@empresa.com.br",
    }
    result = _normalize(raw)
    assert result["active"] is True
    assert result["company_size"] == "EPP"
    assert result["state"] == "SP"
