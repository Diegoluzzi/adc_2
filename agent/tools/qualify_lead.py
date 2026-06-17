import logging
from typing import Any

logger = logging.getLogger(__name__)

SIZE_ORDER = ["MEI", "ME", "EPP", "MEDIO", "GRANDE"]


def qualify_lead(lead: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    """Score a lead against the ideal reseller profile. Returns score, tier, strengths, concerns."""
    strengths: list[str] = []
    concerns: list[str] = []
    score = 0.0
    weight_total = 0.0

    # --- Segment match (weight: 0.30) ---
    weight = 0.30
    weight_total += weight
    target_segments = [s.lower() for s in profile.get("target_segments", [])]
    lead_segment = (lead.get("segment") or "").lower()
    if target_segments and lead_segment:
        if any(seg in lead_segment or lead_segment in seg for seg in target_segments):
            score += weight
            strengths.append(f"Segmento alinhado: {lead_segment}")
        else:
            concerns.append(f"Segmento '{lead_segment}' não está entre os alvos")
    else:
        score += weight * 0.4  # partial credit when data is missing
        concerns.append("Segmento não identificado")

    # --- State match (weight: 0.20) ---
    weight = 0.20
    weight_total += weight
    target_states = [s.upper() for s in profile.get("target_states", [])]
    lead_state = (lead.get("state") or "").upper()
    if target_states and lead_state:
        if lead_state in target_states:
            score += weight
            strengths.append(f"Estado alvo: {lead_state}")
        else:
            concerns.append(f"Estado '{lead_state}' fora da região prioritária")
    else:
        score += weight * 0.5
        if not lead_state:
            concerns.append("Estado não identificado")

    # --- Company size (weight: 0.25) ---
    weight = 0.25
    weight_total += weight
    min_size = profile.get("min_company_size", "ME")
    lead_size = lead.get("company_size")
    if lead_size and min_size:
        min_idx = SIZE_ORDER.index(min_size) if min_size in SIZE_ORDER else 0
        lead_idx = SIZE_ORDER.index(lead_size) if lead_size in SIZE_ORDER else -1
        if lead_idx >= min_idx:
            score += weight
            strengths.append(f"Porte adequado: {lead_size}")
        elif lead_idx >= 0:
            partial = lead_idx / max(min_idx, 1)
            score += weight * partial
            concerns.append(f"Porte '{lead_size}' abaixo do mínimo '{min_size}'")
        else:
            score += weight * 0.3
            concerns.append("Porte da empresa não identificado")
    else:
        score += weight * 0.3
        concerns.append("Porte da empresa não identificado")

    # --- CNPJ active status (weight: 0.15) ---
    weight = 0.15
    weight_total += weight
    is_active = lead.get("active")
    if is_active is True:
        score += weight
        strengths.append("CNPJ ativo")
    elif is_active is False:
        concerns.append("CNPJ inativo ou irregular")
    else:
        score += weight * 0.5  # unknown, partial credit
        concerns.append("Status do CNPJ não verificado")

    # --- Contact info completeness (weight: 0.10) ---
    weight = 0.10
    weight_total += weight
    has_contact = bool(lead.get("email") or lead.get("phone") or lead.get("website"))
    if has_contact:
        score += weight
        strengths.append("Informações de contato disponíveis")
    else:
        concerns.append("Sem informações de contato direto")

    final_score = round(score / weight_total, 3) if weight_total > 0 else 0.0

    if final_score >= 0.75:
        tier = "A"
    elif final_score >= 0.50:
        tier = "B"
    elif final_score >= 0.30:
        tier = "C"
    else:
        tier = "desqualificado"

    return {
        "score": final_score,
        "tier": tier,
        "strengths": strengths,
        "concerns": concerns,
    }
