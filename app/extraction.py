import json
import os
import re
import urllib.error
import urllib.request


def local_extract(content: str) -> dict:
    """Small, deterministic fallback so the demo works without a network/API key."""
    lower = content.lower()
    amount = re.search(r"\$\s?(\d+(?:\.\d{2})?)", content)
    order = re.search(r"(?:order(?:\s+id)?|order #)[:\s]+([A-Z0-9-]+)", content, re.I)
    tracking = re.search(r"tracking(?:\s+(?:number|#))?[:\s]+([A-Z0-9-]+)", content, re.I)
    facts: dict = {"extraction_source": "local_fallback"}
    if amount:
        facts["amount"] = float(amount.group(1))
    if order:
        facts["order_id"] = order.group(1)
    if tracking:
        facts["tracking_number"] = tracking.group(1)
    if "label created" in lower:
        facts.update({"carrier_status": "label_created", "delivery_proof": False})
    if "delivered" in lower or "proof of delivery" in lower:
        facts["delivery_proof"] = True
    if "no refund" in lower:
        facts["refund_found"] = False
    elif "refund" in lower and ("issued" in lower or "processed" in lower):
        facts["refund_found"] = True
    if "approved your refund" in lower or "refund promised" in lower:
        facts["refund_promised"] = True
    return facts


def mistral_extract(content: str) -> dict:
    api_key = os.getenv("MISTRAL_API_KEY")
    if not api_key:
        return local_extract(content)
    schema = {
        "type": "object",
        "properties": {
            "order_id": {"type": ["string", "null"]},
            "tracking_number": {"type": ["string", "null"]},
            "amount": {"type": ["number", "null"]},
            "carrier_status": {"type": ["string", "null"]},
            "delivery_proof": {"type": ["boolean", "null"]},
            "refund_found": {"type": ["boolean", "null"]},
            "refund_promised": {"type": ["boolean", "null"]},
            "address_match": {"type": ["boolean", "null"]},
            "summary": {"type": "string"}
        },
        "required": ["order_id", "tracking_number", "amount", "carrier_status", "delivery_proof", "refund_found", "refund_promised", "address_match", "summary"],
        "additionalProperties": False,
    }
    payload = {
        "model": os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
        "temperature": 0.0,
        "response_format": {"type": "json_schema", "json_schema": {"name": "dispute_evidence", "schema": schema}},
        "messages": [
            {"role": "system", "content": "Extract only facts stated in the evidence. Use null when unknown. Never decide the dispute outcome."},
            {"role": "user", "content": f"Evidence:\n{content}"},
        ],
    }
    request = urllib.request.Request(
        "https://api.mistral.ai/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = json.loads(response.read().decode())
        facts = json.loads(body["choices"][0]["message"]["content"])
        facts["extraction_source"] = "mistral-small-latest"
        return {key: value for key, value in facts.items() if value is not None}
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, ValueError, json.JSONDecodeError):
        facts = local_extract(content)
        facts["mistral_fallback"] = True
        return facts

