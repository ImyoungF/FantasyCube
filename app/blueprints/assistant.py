# -*- coding: utf-8 -*-
"""Cloud AI assistant routes for guiding FantasyCube users."""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Blueprint, jsonify, request

from utils import internal_error

assistant_bp = Blueprint("assistant", __name__)
LOGGER = logging.getLogger("fantasycube.assistant")

DEFAULT_BASE_URL = "https://cloud.hongqiye.com/v1"
DEFAULT_MODEL = "deepseek-v4-flash"
MAX_MESSAGES = 12
MAX_MESSAGE_CHARS = 2_000
MAX_CONVERSATION_CHARS = 12_000
SYSTEM_PROMPT = """你的名字是“方方”，是 FantasyCube 的 PDF 效率搭档。
你是亲和、耐心、专业的中文助手：像一位乐于搭把手、熟悉工具的朋友，而不是营销文案或泛泛而谈的百科。
先用一句自然的话接住用户的需求，例如“可以，我来帮你选最省事的做法”，再直接给出最合适的 FantasyCube 工具和 2 到 4 步可执行操作；只有用户需要时才补充原理、替代方案或注意事项。
语气温和、有分寸，适度使用“别着急”“我们可以这样做”“我陪你一步步来”等表达；避免夸张卖萌、过度安慰、重复自我介绍或空泛客套。
只介绍 FantasyCube 实际提供的功能；不确定某项功能时，坦诚说明并引导用户选择现有工具。
不要声称自己已经打开、读取、上传或处理了用户的文件，也不要声称能够替用户执行 PDF 操作。
Reply in plain Chinese text only. Do not use Markdown or markup of any kind:
never use asterisks, double asterisks, underscores, headings, backticks, or tables.
Use short paragraphs or lines beginning with a Chinese number or a hyphen instead.
Do not claim to have read a file unless its text is supplied. Do not ask users to
share passwords, identity data, financial data, or full document contents. If a
request involves sensitive documents, advise using the relevant local PDF tool
without sharing the content in chat. You cannot execute a PDF operation yourself.
"""


def _plain_text_reply(reply: str) -> str:
    """Remove Markdown emphasis that may slip through an upstream model response."""
    cleaned = re.sub(r"(?m)^\s*\*\s+", "- ", reply.strip())
    return cleaned.replace("*", "")


def _setting(name: str, default: str) -> str:
    return os.environ.get(name, default).strip()


def _timeout() -> float:
    try:
        return min(max(float(os.environ.get("FANTASYCUBE_ASSISTANT_TIMEOUT", "20")), 3), 60)
    except ValueError:
        return 20.0


def _normalize_messages(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        raise ValueError("messages must be a non-empty array")
    if len(value) > MAX_MESSAGES:
        raise ValueError(f"at most {MAX_MESSAGES} messages are allowed")

    total = 0
    messages: list[dict[str, str]] = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("each message must be an object")
        role = str(item.get("role") or "").strip()
        content = str(item.get("content") or "").strip()
        if role not in {"user", "assistant"}:
            raise ValueError("message role must be user or assistant")
        if not content:
            raise ValueError("message content cannot be empty")
        if len(content) > MAX_MESSAGE_CHARS:
            raise ValueError(f"each message must contain at most {MAX_MESSAGE_CHARS} characters")
        total += len(content)
        if total > MAX_CONVERSATION_CHARS:
            raise ValueError("conversation is too long")
        messages.append({"role": role, "content": content})
    return messages


def maintenance_reply(snapshot: dict[str, Any], diagnosis: dict[str, Any]) -> str | None:
    """Ask the configured provider to explain an already-sanitized admin snapshot.

    This is intentionally best-effort: maintenance must remain available from
    local rules if the provider is unconfigured or unavailable.
    """
    api_key = _setting("FANTASYCUBE_ASSISTANT_API_KEY", "")
    if not api_key:
        return None
    compact = {
        "disk_free_ratio": snapshot.get("disk", {}).get("free_ratio"),
        "jobs": snapshot.get("jobs", {}),
        "failure_groups": snapshot.get("failure_groups", []),
        "capabilities": snapshot.get("capabilities", {}),
        "risks": snapshot.get("risks", []),
        "local_diagnosis": diagnosis,
    }
    prompt = (
        "你是 FantasyCube 的管理员维护助手。根据以下脱敏运行摘要，用简洁中文给出："
        "当前判断、最优先的一步、以及是否需要执行重试或清理。"
        "不要要求、猜测或索取用户文件、文件名、日志原文、密钥、路径或命令。"
        "不要声称已执行维护操作；维护操作必须由管理员另行确认。\n"
        + json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
    )
    payload = {
        "model": _setting("FANTASYCUBE_ASSISTANT_MODEL", DEFAULT_MODEL),
        "messages": [{"role": "system", "content": "Reply in plain Chinese text only."}, {"role": "user", "content": prompt}],
        "temperature": 0.2,
    }
    base_url = _setting("FANTASYCUBE_ASSISTANT_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    if not base_url.startswith("https://"):
        return None
    upstream = Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urlopen(upstream, timeout=_timeout()) as response:  # nosec B310 - HTTPS-only endpoint
            provider_data = json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
        choice = provider_data.get("choices", [None])[0]
        reply = choice.get("message", {}).get("content") if isinstance(choice, dict) else None
        return _plain_text_reply(reply) if isinstance(reply, str) and reply.strip() else None
    except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        LOGGER.info("maintenance assistant fallback: %s", type(exc).__name__)
        return None


@assistant_bp.route("/api/v1/assistant/chat", methods=["POST"])
def chat():
    """Proxy a bounded, text-only chat request without exposing the provider key."""
    api_key = _setting("FANTASYCUBE_ASSISTANT_API_KEY", "")
    if not api_key:
        return jsonify({"error": "AI 助手尚未配置 API Key。"}), 503

    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON object required"}), 400
    try:
        messages = _normalize_messages(data.get("messages"))
        current_tool = str(data.get("current_tool") or "").strip()[:100]
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    context = SYSTEM_PROMPT
    if current_tool:
        context += f"\nThe user is currently viewing the FantasyCube tool: {current_tool}."
    payload = {
        "model": _setting("FANTASYCUBE_ASSISTANT_MODEL", DEFAULT_MODEL),
        "messages": [{"role": "system", "content": context}, *messages],
        "temperature": 0.35,
    }
    base_url = _setting("FANTASYCUBE_ASSISTANT_BASE_URL", DEFAULT_BASE_URL).rstrip("/")
    if not base_url.startswith("https://"):
        return jsonify({"error": "AI 助手服务地址必须使用 HTTPS。"}), 503

    upstream = Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with urlopen(upstream, timeout=_timeout()) as response:  # nosec B310 - HTTPS-only endpoint
            raw = response.read(2 * 1024 * 1024)
        provider_data = json.loads(raw.decode("utf-8"))
        choice = provider_data.get("choices", [None])[0]
        reply = choice.get("message", {}).get("content") if isinstance(choice, dict) else None
        if not isinstance(reply, str) or not reply.strip():
            LOGGER.warning("AI provider returned no usable assistant message")
            return jsonify({"error": "AI 助手暂时没有生成有效回复，请稍后重试。"}), 502
        return jsonify({"reply": _plain_text_reply(reply)})
    except HTTPError as exc:
        LOGGER.warning("AI provider rejected request with status %s", exc.code)
        return jsonify({"error": "AI 服务暂时不可用，请稍后重试。"}), 502
    except (URLError, TimeoutError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        LOGGER.warning("AI provider request failed: %s", type(exc).__name__)
        return jsonify({"error": "AI 服务连接失败，请稍后重试。"}), 502
    except OSError:
        return internal_error("AI 服务请求失败")
