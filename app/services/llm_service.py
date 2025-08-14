# app/services/llm_service.py
from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Optional

from flask import current_app

# --- SDK compatibility layer -------------------------------------------------
NEW_SDK = False
try:
    # New SDK (>=1.x)
    from openai import OpenAI  # type: ignore
    NEW_SDK = True
except Exception:
    import openai as _openai_legacy  # type: ignore

# -----------------------------------------------------------------------------

def _default_chat_model() -> str:
    """
    Default chat model, overridable via Flask config:
      current_app.config['OPENAI_MODEL']
    Falls back to a sensible default per SDK flavor.
    """
    cfg = (current_app.config.get("OPENAI_MODEL") if current_app else None)
    if cfg:
        return cfg
    return "gpt-4.1-mini" if NEW_SDK else "gpt-4-turbo"

def _default_embed_model() -> str:
    return (current_app.config.get("OPENAI_EMBED_MODEL")
            if current_app else None) or "text-embedding-3-small"

# New-SDK client (lazy)
_client: Optional["OpenAI"] = None

def _get_client():
    global _client
    if NEW_SDK:
        if _client is None:
            kwargs = {}
            base_url = os.getenv("OPENAI_BASE_URL")
            if base_url:
                kwargs["base_url"] = base_url
            _client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"), **kwargs)
        return _client
    else:
        # Old SDK uses global module state + env var OPENAI_API_KEY
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        _openai_legacy.api_key = api_key
        base_url = os.getenv("OPENAI_BASE_URL")
        if base_url:
            _openai_legacy.api_base = base_url
        return _openai_legacy

# --- helpers -----------------------------------------------------------------

def _extract_json_object(text: str) -> str:
    """
    Best-effort: find the first top-level {...} block.
    (Used only for legacy SDK when JSON mode isn't available.)
    """
    start = text.find("{")
    if start == -1:
        return text
    depth = 0
    in_str = False
    esc = False
    for i, ch in enumerate(text[start:], start=start):
        if in_str:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i+1]
    return text  # fallback

# --- public API --------------------------------------------------------------

def generate_whitepaper_content(user_input: Dict[str, str]) -> Dict[str, Any]:
    """
    Generate structured whitepaper sections and return a dict.

    Expected keys in user_input:
      title, industry, audience, problem_statement, solution_outline
    """
    required = ["title", "industry", "audience", "problem_statement", "solution_outline"]
    missing = [k for k in required if not user_input.get(k)]
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(missing)}")

    system_prompt = (
        "You are an expert whitepaper writer. Given input like title, audience, industry, "
        "and a summary of the problem and solution, generate a professional, structured "
        "whitepaper with the following sections. Each section should be detailed and "
        "sufficient to fill at least 1 page when printed:\n\n"
        "1. Abstract – 1 long paragraph\n"
        "2. Introduction – 2 to 3 paragraphs\n"
        "3. Problem Statement – 2 paragraphs\n"
        "4. Proposed Solution – 2 paragraphs\n"
        "5. Benefits – list at least 7 bullet points\n"
        "6. Case Study – 2 paragraphs\n"
        "7. Technical Overview – 2 paragraphs with subheadings (e.g., NLP, ML Models)\n"
        "8. Market Context – 2 paragraphs\n"
        "9. Future Outlook – 2 paragraphs with examples\n"
        "10. Conclusion – 1 long paragraph\n\n"
        "Return the output as valid JSON using this format:\n"
        "{\n"
        '  "Abstract": "...",\n'
        '  "Introduction": "...",\n'
        '  "Problem Statement": "...",\n'
        '  "Proposed Solution": "...",\n'
        '  "Benefits": "- Point 1\\n- Point 2\\n- ...",\n'
        "  ...\n"
        "}"
    )

    content_prompt = (
        f"Title: {user_input['title']}\n"
        f"Industry: {user_input['industry']}\n"
        f"Audience: {user_input['audience']}\n"
        f"Problem: {user_input['problem_statement']}\n"
        f"Solution: {user_input['solution_outline']}\n\n"
        "Generate the full whitepaper content in the format described above.\n"
        "Ensure the output is valid JSON."
    )

    client = _get_client()

    if NEW_SDK:
        # JSON mode available
        resp = client.chat.completions.create(
            model=_default_chat_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content_prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.7,
        )
        text_response = (resp.choices[0].message.content or "").strip()
    else:
        # Legacy SDK – no response_format. Ask nicely and parse.
        resp = client.ChatCompletion.create(
            model=_default_chat_model(),
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": content_prompt},
            ],
            temperature=0.7,
        )
        text_response = (resp["choices"][0]["message"]["content"] or "").strip()

    try:
        return json.loads(text_response)
    except json.JSONDecodeError:
        # Try to recover (mainly for legacy responses that include prose/fences)
        rescued = _extract_json_object(text_response)
        return json.loads(rescued)

def get_embedding(text: str) -> List[float]:
    """
    Generate a vector embedding for a given text.
    """
    client = _get_client()
    model = _default_embed_model()
    if NEW_SDK:
        resp = client.embeddings.create(input=[text], model=model)
        return resp.data[0].embedding
    else:
        resp = client.Embedding.create(input=[text], model=model)
        return resp["data"][0]["embedding"]

def generate_chat_completion(
    prompt: str,
    context: Optional[str] = None,
    system_instruction: Optional[str] = None,
    *,
    model: Optional[str] = None,
    temperature: float = 0.7,
) -> str:
    """
    Ask the LLM a question with optional context and system role.
    """
    messages: List[Dict[str, str]] = []
    if system_instruction:
        messages.append({"role": "system", "content": system_instruction})
    if context:
        messages.append({"role": "user", "content": f"Context:\n{context}"})
    messages.append({"role": "user", "content": prompt})

    client = _get_client()
    use_model = model or _default_chat_model()

    if NEW_SDK:
        resp = client.chat.completions.create(
            model=use_model,
            messages=messages,
            temperature=temperature,
        )
        return (resp.choices[0].message.content or "").strip()
    else:
        resp = client.ChatCompletion.create(
            model=use_model,
            messages=messages,
            temperature=temperature,
        )
        return (resp["choices"][0]["message"]["content"] or "").strip()
