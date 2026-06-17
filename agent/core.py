import json
import logging
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import anthropic

from .config import Settings
from .models import IdealResellerProfile, Lead, ProspectingSession, QualificationResult
from .prompts import SYSTEM_PROMPT
from .tools.registry import TOOL_SCHEMAS, dispatch_tool

logger = logging.getLogger(__name__)


class ProspectingAgent:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    def run(self, profile: IdealResellerProfile, leads_csv: str | None = None) -> ProspectingSession:
        session_id = datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
        session = ProspectingSession(session_id=session_id, profile=profile)

        user_message = self._build_user_message(profile, leads_csv)
        messages: list[dict[str, Any]] = [{"role": "user", "content": user_message}]

        logger.info("Starting prospecting session %s", session_id)

        for iteration in range(self.settings.max_agent_iterations):
            response = self.client.messages.create(
                model=self.settings.model,
                max_tokens=8096,
                system=SYSTEM_PROMPT,
                tools=TOOL_SCHEMAS,
                messages=messages,
            )
            logger.debug("Iteration %d — stop_reason: %s", iteration + 1, response.stop_reason)

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                session.summary = self._extract_text(response.content)
                break

            if response.stop_reason == "tool_use":
                tool_results = self._handle_tool_calls(response.content, profile)
                messages.append({"role": "user", "content": tool_results})
                self._collect_results(tool_results, session, profile)
            else:
                logger.warning("Unexpected stop_reason: %s", response.stop_reason)
                break
        else:
            logger.warning("Reached max iterations (%d)", self.settings.max_agent_iterations)
            session.summary = "Sessão encerrada por limite de iterações."

        self._save_session(session)
        return session

    def _build_user_message(self, profile: IdealResellerProfile, leads_csv: str | None) -> str:
        parts = [
            "Inicie a prospecção de novos revendedores com o seguinte perfil ideal:",
            "",
            f"Segmentos-alvo: {', '.join(profile.target_segments)}",
            f"Estados-alvo: {', '.join(profile.target_states)}",
            f"Porte mínimo: {profile.min_company_size}",
            f"Palavras-chave: {', '.join(profile.keywords)}",
            f"Proposta de valor: {profile.value_proposition}",
        ]
        if leads_csv:
            parts += ["", f"Há uma lista de leads em CSV disponível em: {leads_csv}", "Use `csv_load` para importá-la além de realizar buscas na web."]
        else:
            parts += ["", "Realize buscas na web para encontrar candidatos a revendedores."]

        parts += [
            "",
            "Para cada lead encontrado:",
            "1. Use `qualify_lead` para qualificá-lo",
            "2. Para leads tier A, B ou C, use `generate_outreach` para criar a mensagem de abordagem",
            "",
            "Ao final, apresente um resumo com todos os leads qualificados por tier.",
        ]
        return "\n".join(parts)

    def _handle_tool_calls(
        self, content: list[Any], profile: IdealResellerProfile
    ) -> list[dict[str, Any]]:
        results = []
        for block in content:
            if block.type != "tool_use":
                continue
            try:
                output = dispatch_tool(block.name, block.input, self.settings)
                result_content = json.dumps(output, ensure_ascii=False, default=str)
            except Exception as exc:
                logger.error("Tool %s failed: %s", block.name, exc)
                result_content = json.dumps({"error": str(exc)})

            results.append({
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": result_content,
            })
        return results

    def _collect_results(
        self,
        tool_results: list[dict[str, Any]],
        session: ProspectingSession,
        profile: IdealResellerProfile,
    ) -> None:
        """Parse qualify_lead results and accumulate them in the session."""
        for result in tool_results:
            try:
                data = json.loads(result.get("content", "{}"))
            except json.JSONDecodeError:
                continue
            if isinstance(data, dict) and "tier" in data and "score" in data:
                # This is a qualify_lead result — we need the lead that was just qualified.
                # The lead data is reconstructed from the tool_use input stored in messages.
                # Since we don't have it here directly, we'll parse in _finalize instead.
                pass

    def _extract_text(self, content: list[Any]) -> str:
        return " ".join(
            block.text for block in content if hasattr(block, "text") and block.text
        ).strip()

    def _parse_session_from_messages(
        self, messages: list[dict[str, Any]], session: ProspectingSession, profile: IdealResellerProfile
    ) -> None:
        """Walk message history to reconstruct qualify_lead results."""
        lead_by_tool_id: dict[str, dict] = {}

        for msg in messages:
            if msg["role"] != "assistant":
                continue
            for block in msg.get("content", []):
                if not hasattr(block, "type"):
                    continue
                if block.type == "tool_use" and block.name == "qualify_lead":
                    lead_by_tool_id[block.id] = block.input.get("lead", {})

        tool_results_map: dict[str, str] = {}
        for msg in messages:
            if msg["role"] != "user":
                continue
            for item in msg.get("content", []):
                if isinstance(item, dict) and item.get("type") == "tool_result":
                    tool_results_map[item["tool_use_id"]] = item.get("content", "{}")

        outreach_map: dict[str, str] = {}
        for msg in messages:
            if msg["role"] != "assistant":
                continue
            for block in msg.get("content", []):
                if not hasattr(block, "type"):
                    continue
                if block.type == "tool_use" and block.name == "generate_outreach":
                    lead_name = (block.input.get("lead") or {}).get("name", "")
                    tool_id = block.id
                    for msg2 in messages:
                        if msg2["role"] != "user":
                            continue
                        for item in msg2.get("content", []):
                            if isinstance(item, dict) and item.get("type") == "tool_result" and item.get("tool_use_id") == tool_id:
                                outreach_map[lead_name] = item.get("content", "").strip('"')

        seen_names: set[str] = set()
        for tool_id, lead_data in lead_by_tool_id.items():
            result_json = tool_results_map.get(tool_id, "{}")
            try:
                qual = json.loads(result_json)
            except json.JSONDecodeError:
                continue
            if not isinstance(qual, dict) or "tier" not in qual:
                continue

            name = lead_data.get("name", "Desconhecido")
            if name in seen_names:
                continue
            seen_names.add(name)

            lead = Lead(source="agent", **{k: v for k, v in lead_data.items() if k in Lead.model_fields})
            outreach = outreach_map.get(name)
            session.results.append(
                QualificationResult(
                    lead=lead,
                    score=qual.get("score", 0.0),
                    tier=qual.get("tier", "desqualificado"),
                    strengths=qual.get("strengths", []),
                    concerns=qual.get("concerns", []),
                    outreach_message=outreach,
                )
            )

    def _save_session(self, session: ProspectingSession) -> None:
        output_dir = Path(self.settings.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        file_path = output_dir / f"{session.session_id}.json"
        file_path.write_text(
            session.model_dump_json(indent=2), encoding="utf-8"
        )
        logger.info("Session saved to %s", file_path)
