from pydantic import BaseModel, Field


class Lead(BaseModel):
    name: str
    cnpj: str | None = None
    website: str | None = None
    email: str | None = None
    phone: str | None = None
    segment: str | None = None
    city: str | None = None
    state: str | None = None
    company_size: str | None = None  # "MEI", "ME", "EPP", "MEDIO", "GRANDE"
    annual_revenue: float | None = None
    description: str | None = None
    source: str = "unknown"  # "web_search" | "csv" | "cnpj_api"
    raw_data: dict = Field(default_factory=dict)


class QualificationResult(BaseModel):
    lead: Lead
    score: float = Field(ge=0.0, le=1.0)
    tier: str  # "A", "B", "C", "desqualificado"
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    outreach_message: str | None = None
