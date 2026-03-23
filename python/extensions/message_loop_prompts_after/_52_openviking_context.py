import os
from typing import Any

import httpx

from agent import LoopData
from python.helpers.extension import Extension


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        return float(value)
    except ValueError:
        return default


class OpenVikingContext(Extension):
    async def execute(self, loop_data: LoopData = LoopData(), **kwargs):
        extras = loop_data.extras_persistent
        extras.pop("openviking_context", None)

        if not _env_bool("A0_OPENVIKING_ENABLED", False):
            return

        user_message = loop_data.user_message.output_text() if loop_data.user_message else ""
        if not user_message.strip():
            return

        history_tail = self.agent.history.output_text()[-_env_int("A0_OPENVIKING_HISTORY_CHARS", 4000) :]
        query = f"{user_message.strip()}\n\nRecent chat context:\n{history_tail.strip()}".strip()
        if len(query) < 8:
            return

        timeout = _env_float("A0_OPENVIKING_TIMEOUT", 8.0)
        base_url = os.getenv("A0_OPENVIKING_URL", "http://openviking-slimkees:1933").rstrip("/")
        api_key = os.getenv("A0_OPENVIKING_API_KEY", "").strip()
        target_uri = os.getenv("A0_OPENVIKING_TARGET_URI", "viking://resources/slimkees/").strip()
        limit = _env_int("A0_OPENVIKING_LIMIT", 4)
        score_threshold = _env_float("A0_OPENVIKING_SCORE_THRESHOLD", 0.35)

        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["X-API-Key"] = api_key

        payload: dict[str, Any] = {
            "query": query,
            "limit": limit,
            "score_threshold": score_threshold,
            "target_uri": target_uri,
        }

        log_item = self.agent.context.log.log(
            type="util",
            heading="Searching OpenViking context...",
            update_progress="none",
        )

        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                search_response = await client.post(
                    f"{base_url}/api/v1/search/search",
                    headers=headers,
                    json=payload,
                )
                search_response.raise_for_status()
                result = search_response.json().get("result", {})

                sections = self._format_sections(result)
                if not sections:
                    log_item.update(
                        heading="OpenViking returned no useful context",
                        update_progress="none",
                    )
                    return

                content = (
                    "# OpenViking Context\n"
                    "- external context retrieved from OpenViking for the current request\n"
                    "- use it when it is relevant, but prefer current user instructions when they conflict\n\n"
                    + "\n\n".join(sections)
                )
                extras["openviking_context"] = content

                log_item.update(
                    heading="OpenViking context loaded",
                    result=f"{len(sections)} context section(s) added",
                    update_progress="none",
                )
        except Exception as exc:
            log_item.update(
                heading="OpenViking lookup failed",
                result=str(exc),
                update_progress="none",
            )

    def _format_sections(self, result: dict[str, Any]) -> list[str]:
        sections: list[str] = []
        sections.extend(self._format_entries("Resources", result.get("resources", [])))
        sections.extend(self._format_entries("Memories", result.get("memories", [])))
        sections.extend(self._format_entries("Skills", result.get("skills", [])))
        return sections

    def _format_entries(self, title: str, entries: list[dict[str, Any]]) -> list[str]:
        if not entries:
            return []

        rendered: list[str] = []
        for entry in entries[: _env_int("A0_OPENVIKING_LIMIT", 4)]:
            uri = str(entry.get("uri", "")).strip()
            abstract = str(entry.get("abstract", "")).strip()
            match_reason = str(entry.get("match_reason", "")).strip()
            score = entry.get("score")

            lines = [f"## {title}", f"- uri: {uri or 'n/a'}"]
            if score is not None:
                lines.append(f"- score: {score}")
            if match_reason:
                lines.append(f"- why it matched: {match_reason}")
            if abstract:
                lines.append("")
                lines.append(abstract[: _env_int("A0_OPENVIKING_MAX_CHARS_PER_ENTRY", 1200)])

            rendered.append("\n".join(lines))

        return rendered
