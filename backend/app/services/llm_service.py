import json
import os
import re
from datetime import datetime
from typing import Optional

import httpx
from openai import OpenAI

from ..models import InvoiceLLMOutput


EXTRACTION_PROMPT = """
You are extracting invoice data from OCR text.
Return STRICT JSON with keys: vendor_name, amount, date.
Rules:
- vendor_name: company/vendor name as string
- amount: numeric total amount (no currency symbol)
- date: ISO date string YYYY-MM-DD

OCR_TEXT:
{text}
""".strip()


def _regex_fallback(text: str) -> InvoiceLLMOutput:
    vendor = "Unknown Vendor"
    amount = 0.0
    date_value = datetime.utcnow().date().isoformat()

    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if lines:
        vendor = lines[0][:100]

    amount_match = re.search(r"(?:total|amount|due)\D{0,10}(\d+[\.,]?\d{0,2})", text, re.IGNORECASE)
    if amount_match:
        amount = float(amount_match.group(1).replace(",", ""))

    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4})", text)
    if date_match:
        raw = date_match.group(1)
        if "/" in raw:
            parsed = datetime.strptime(raw, "%d/%m/%Y").date().isoformat()
            date_value = parsed
        else:
            date_value = raw

    return InvoiceLLMOutput(vendor_name=vendor, amount=max(amount, 0.01), date=date_value)


def _extract_json(payload_text: str) -> Optional[dict]:
    try:
        return json.loads(payload_text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", payload_text, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


def extract_invoice_fields(text: str) -> InvoiceLLMOutput:
    provider = os.getenv("LLM_PROVIDER", "openai").lower()

    if provider == "ollama":
        return _extract_with_ollama(text)
    if provider == "openai":
        return _extract_with_openai(text)

    return _regex_fallback(text)


def _extract_with_openai(text: str) -> InvoiceLLMOutput:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return _regex_fallback(text)

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    client = OpenAI(api_key=api_key)

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": "You extract structured invoice data only."},
            {"role": "user", "content": EXTRACTION_PROMPT.format(text=text)},
        ],
        temperature=0,
    )

    content = response.choices[0].message.content or "{}"
    data = _extract_json(content)
    if not data:
        return _regex_fallback(text)

    return InvoiceLLMOutput(
        vendor_name=data.get("vendor_name", "Unknown Vendor"),
        amount=float(data.get("amount", 0.01)),
        date=data.get("date", datetime.utcnow().date().isoformat()),
    )


def _extract_with_ollama(text: str) -> InvoiceLLMOutput:
    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    model = os.getenv("OLLAMA_MODEL", "llama3.1")

    payload = {
        "model": model,
        "prompt": EXTRACTION_PROMPT.format(text=text),
        "stream": False,
    }

    try:
        response = httpx.post(f"{ollama_url}/api/generate", json=payload, timeout=60)
        response.raise_for_status()
        data = response.json()
        raw_text = data.get("response", "{}")
        parsed = _extract_json(raw_text)
        if not parsed:
            return _regex_fallback(text)

        return InvoiceLLMOutput(
            vendor_name=parsed.get("vendor_name", "Unknown Vendor"),
            amount=float(parsed.get("amount", 0.01)),
            date=parsed.get("date", datetime.utcnow().date().isoformat()),
        )
    except Exception:
        return _regex_fallback(text)
