"""
Claude Vision extraction pipeline.

Sends a captured card-back image to the Anthropic API and returns a dict
of structured card fields.  When no API key is configured the pipeline
returns empty fields immediately so the UI degrades gracefully.
"""

import base64
import json
import re
import sys

import config

_PROMPT = """\
You are analyzing the back of a hockey trading card photograph.
Extract the following information and return ONLY a valid JSON object — \
no explanation, no markdown, no code block, just the raw JSON.

Required JSON keys (use null if a field cannot be determined):
{
  "player":      "full player name exactly as printed on the card",
  "card_number": "card number as printed (e.g. '247', 'RC-14', 'SP-7'). \
Usually in a corner, sometimes preceded by '#'.",
  "season":      "hockey season in YYYY-YY format (e.g. '1991-92', '2005-06'). \
Look for stat table headers like '1991-92 STATISTICS' or a year range on the card.",
  "brand":       "manufacturer and set/series name (e.g. 'Upper Deck', \
'O-Pee-Chee Premier', 'Topps Stadium Club Series 2')",
  "team":        "team name as printed (e.g. 'Edmonton Oilers', 'Detroit Red Wings')"
}

Rules:
- Return ONLY the JSON object above.  No extra keys, no surrounding text.
- Use null (not empty string) when a field cannot be determined.
- For brand, include both manufacturer and series/set name when visible.
- Season must be in YYYY-YY format even if only a single year is visible on the card.
"""

_EMPTY: dict = {
    "player": "",
    "card_number": "",
    "season": "",
    "brand": "",
    "team": "",
}


class ExtractionPipeline:
    def __init__(self, api_key: str | None = None):
        self._api_key = api_key or config.API_KEY
        self._client = None
        if self._api_key:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self._api_key)
            except ImportError:
                print("[extraction] anthropic package not installed", file=sys.stderr)

    def is_available(self) -> bool:
        return self._client is not None

    def extract(self, image_path: str) -> tuple[dict, str | None]:
        """
        Analyse *image_path* and return (fields_dict, raw_json_str).
        *raw_json_str* is the verbatim Claude response (for storage/debugging).
        Returns empty fields and None raw if the pipeline is not available.
        """
        if not self.is_available():
            return dict(_EMPTY), None

        try:
            b64 = self._encode_image(image_path)
            raw = self._call_claude(b64)
            fields = self._parse_response(raw)
            return fields, raw
        except Exception as exc:
            print(f"[extraction] error: {exc}", file=sys.stderr)
            return dict(_EMPTY), None

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _encode_image(self, path: str) -> str:
        with open(path, "rb") as f:
            return base64.standard_b64encode(f.read()).decode("utf-8")

    def _call_claude(self, b64_image: str) -> str:
        response = self._client.messages.create(
            model="claude-opus-4-5",
            max_tokens=512,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/jpeg",
                                "data": b64_image,
                            },
                        },
                        {
                            "type": "text",
                            "text": _PROMPT,
                        },
                    ],
                }
            ],
        )
        return response.content[0].text.strip()

    def _parse_response(self, raw: str) -> dict:
        # Attempt 1: direct parse
        try:
            data = json.loads(raw)
            return self._normalise(data)
        except json.JSONDecodeError:
            pass

        # Attempt 2: extract first {...} block from surrounding text
        match = re.search(r"\{.*?\}", raw, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
                return self._normalise(data)
            except json.JSONDecodeError:
                pass

        print(f"[extraction] could not parse response: {raw!r}", file=sys.stderr)
        return dict(_EMPTY)

    def _normalise(self, data: dict) -> dict:
        """Ensure all expected keys exist; convert null/None to empty string."""
        result = {}
        for key in _EMPTY:
            val = data.get(key)
            if val is None or (isinstance(val, str) and val.lower() == "null"):
                result[key] = ""
            else:
                result[key] = str(val).strip()
        return result
