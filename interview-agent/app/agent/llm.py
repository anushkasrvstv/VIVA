import json
import os
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import HTTPException, status

load_dotenv()

DEFAULT_MODEL = "gpt-4o-mini"

_client = None


def get_model() -> str:
    """Returns the OpenAI model name, defaulting to DEFAULT_MODEL."""
    return os.getenv("OPENAI_MODEL", DEFAULT_MODEL)


def _get_client() -> Any:
    """Lazily creates the OpenAI client so module import never requires a key."""
    global _client
    if _client is None:
        from openai import OpenAI

        _client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL") or None,
        )
    return _client


def call_openai_json(
    messages: List[Dict[str, Any]],
    model: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Calls the OpenAI Chat Completions API with JSON response format enabled and
    returns the parsed JSON object. Raises HTTP 503 with a clear message on any
    API or JSON parsing failure.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OPENAI_API_KEY is not set. Add it to your .env file.",
        )

    try:
        response = _get_client().chat.completions.create(
            model=model or get_model(),
            messages=messages,
            response_format={"type": "json_object"},
        )
    except Exception as exc:  # noqa: BLE001 - surface any provider error to the caller
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"OpenAI API call failed: {exc}",
        ) from exc

    content = response.choices[0].message.content
    if not content:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenAI returned an empty response.",
        )

    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"OpenAI returned invalid JSON: {content[:200]}",
        ) from exc
