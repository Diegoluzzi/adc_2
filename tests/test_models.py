import pytest
from agent.models import Lead, QualificationResult, IdealResellerProfile, ProspectingSession


def test_lead_defaults():
    lead = Lead(name="Empresa Teste")
    assert lead.source == "unknown"
    assert lead.cnpj is None
    assert lead.raw_data == {}


def test_lead_full():
    lead = Lead(
        name="Distribuidora Alfa",
        cnpj="11222333000144",
        segment="varejo",
        state="SP",
        city="São Paulo",
        company_size="EPP",
        source="csv",
    )
    assert lead.name == "Distribuidora Alfa"
    assert lead.state == "SP"


def test_qualification_result_score_bounds():
    lead = Lead(name="Teste", source="web_search")
    with pytest.raises(Exception):
        QualificationResult(lead=lead, score=1.5, tier="A")


def test_qualification_result_valid():
    lead = Lead(name="Teste", source="web_search")
    result = QualificationResult(
        lead=lead, score=0.85, tier="A", strengths=["Segmento alinhado"], concerns=[]
    )
    assert result.tier == "A"
    assert result.score == 0.85


def test_ideal_reseller_profile():
    profile = IdealResellerProfile(
        target_segments=["varejo", "distribuidora"],
        target_states=["SP", "MG"],
        min_company_size="ME",
        keywords=["material construção"],
        value_proposition="Margens competitivas e suporte dedicado",
    )
    assert "SP" in profile.target_states


def test_prospecting_session_tier_filters():
    profile = IdealResellerProfile(
        target_segments=["varejo"],
        target_states=["SP"],
        min_company_size="ME",
        keywords=["teste"],
        value_proposition="Proposta teste",
    )
    session = ProspectingSession(session_id="test_001", profile=profile)
    lead_a = Lead(name="Lead A", source="csv")
    lead_b = Lead(name="Lead B", source="csv")
    session.results.append(QualificationResult(lead=lead_a, score=0.9, tier="A"))
    session.results.append(QualificationResult(lead=lead_b, score=0.6, tier="B"))

    assert len(session.tier_a()) == 1
    assert len(session.tier_b()) == 1
    assert len(session.tier_c()) == 0
