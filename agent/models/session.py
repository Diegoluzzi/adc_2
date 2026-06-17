from datetime import datetime
from pydantic import BaseModel, Field
from .lead import QualificationResult


class IdealResellerProfile(BaseModel):
    target_segments: list[str] = Field(
        description="Segmentos-alvo, ex: ['varejo', 'distribuidora', 'e-commerce']"
    )
    target_states: list[str] = Field(
        description="Estados-alvo, ex: ['SP', 'RJ', 'MG']"
    )
    min_company_size: str = Field(
        default="ME",
        description="Porte mínimo aceito: MEI, ME, EPP, MEDIO, GRANDE",
    )
    keywords: list[str] = Field(
        description="Palavras-chave usadas nas buscas"
    )
    value_proposition: str = Field(
        description="Proposta de valor da OnMotus ao revendedor"
    )


class ProspectingSession(BaseModel):
    session_id: str
    created_at: datetime = Field(default_factory=datetime.now)
    profile: IdealResellerProfile
    results: list[QualificationResult] = Field(default_factory=list)
    summary: str = ""

    def tier_a(self) -> list[QualificationResult]:
        return [r for r in self.results if r.tier == "A"]

    def tier_b(self) -> list[QualificationResult]:
        return [r for r in self.results if r.tier == "B"]

    def tier_c(self) -> list[QualificationResult]:
        return [r for r in self.results if r.tier == "C"]
