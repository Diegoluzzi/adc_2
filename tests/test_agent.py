"""End-to-end agent test using mocked Anthropic API."""
import json
import pytest
from unittest.mock import MagicMock, patch

from agent.config import Settings
from agent.core import ProspectingAgent
from agent.models import IdealResellerProfile


PROFILE = IdealResellerProfile(
    target_segments=["varejo"],
    target_states=["SP"],
    min_company_size="ME",
    keywords=["material construção"],
    value_proposition="Parceria exclusiva OnMotus",
)


def _make_settings(tmp_path) -> Settings:
    return Settings(
        anthropic_api_key="sk-ant-test-000",
        output_dir=str(tmp_path),
        log_level="DEBUG",
    )


def _tool_use_block(tool_id: str, name: str, input_data: dict):
    block = MagicMock()
    block.type = "tool_use"
    block.id = tool_id
    block.name = name
    block.input = input_data
    return block


def _text_block(text: str):
    block = MagicMock()
    block.type = "text"
    block.text = text
    return block


def test_agent_end_to_end(tmp_path):
    lead_data = {
        "name": "Distribuidora Alfa",
        "segment": "material de construção",
        "state": "SP",
        "company_size": "EPP",
        "active": True,
        "email": "alfa@exemplo.com",
    }
    qual_data = {
        "score": 0.85,
        "tier": "A",
        "strengths": ["Segmento alinhado", "Estado alvo: SP"],
        "concerns": [],
    }

    # First response: qualify a lead
    resp1 = MagicMock()
    resp1.stop_reason = "tool_use"
    resp1.content = [
        _tool_use_block("tu_001", "qualify_lead", {"lead": lead_data, "profile": PROFILE.model_dump()}),
    ]

    # Second response: generate outreach
    resp2 = MagicMock()
    resp2.stop_reason = "tool_use"
    resp2.content = [
        _tool_use_block(
            "tu_002",
            "generate_outreach",
            {"lead": lead_data, "profile": PROFILE.model_dump(), "qualification": qual_data},
        ),
    ]

    # Third response: end
    resp3 = MagicMock()
    resp3.stop_reason = "end_turn"
    resp3.content = [_text_block("Prospecção concluída. 1 lead Tier A encontrado.")]

    settings = _make_settings(tmp_path)

    with patch("agent.core.anthropic.Anthropic") as mock_anthropic_cls, \
         patch("agent.core.dispatch_tool") as mock_dispatch:

        mock_client = MagicMock()
        mock_anthropic_cls.return_value = mock_client
        mock_client.messages.create.side_effect = [resp1, resp2, resp3]

        mock_dispatch.side_effect = lambda name, inp, s: (
            qual_data if name == "qualify_lead" else "Olá Distribuidora Alfa, gostaríamos de apresentar..."
        )

        agent = ProspectingAgent(settings=settings)
        session = agent.run(profile=PROFILE)

    assert session.session_id
    assert "Prospecção concluída" in session.summary
    assert mock_client.messages.create.call_count == 3

    # Session file should be saved
    import os
    files = list(tmp_path.glob("*.json"))
    assert len(files) == 1


def test_agent_max_iterations(tmp_path):
    """Agent should stop gracefully when max iterations is reached."""
    always_tool = MagicMock()
    always_tool.stop_reason = "tool_use"
    always_tool.content = [
        _tool_use_block("tu_x", "web_search", {"query": "test"})
    ]

    settings = _make_settings(tmp_path)
    settings.max_agent_iterations = 3

    with patch("agent.core.anthropic.Anthropic") as mock_cls, \
         patch("agent.core.dispatch_tool") as mock_dispatch:

        mock_client = MagicMock()
        mock_cls.return_value = mock_client
        mock_client.messages.create.return_value = always_tool
        mock_dispatch.return_value = []

        agent = ProspectingAgent(settings=settings)
        session = agent.run(profile=PROFILE)

    assert mock_client.messages.create.call_count == 3
    assert "limite" in session.summary.lower()
