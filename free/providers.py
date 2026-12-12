import json

import requests


def _parse_args(value):
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return {}
    return value if isinstance(value, dict) else {}

REQUEST_TIMEOUT = 180
DEFAULT_CHAT_PATH = "/chat/completions"
DEFAULT_MODELS_PATH = "/models"

PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "kind": "openai",
        "base": "https://api.openai.com/v1",
        "key_url": "https://platform.openai.com/api-keys",
    },
    "anthropic": {
        "label": "Anthropic (Claude)",
        "kind": "anthropic",
        "base": "https://api.anthropic.com/v1",
        "key_url": "https://console.anthropic.com/settings/keys",
    },
    "gemini": {
        "label": "Google Gemini",
        "kind": "gemini",
        "base": "https://generativelanguage.googleapis.com/v1beta",
        "key_url": "https://aistudio.google.com/app/apikey",
    },
    "deepseek": {
        "label": "DeepSeek",
        "kind": "openai",
        "base": "https://api.deepseek.com",
        "key_url": "https://platform.deepseek.com/api_keys",
    },
    "groq": {
        "label": "Groq",
        "kind": "openai",
        "base": "https://api.groq.com/openai/v1",
        "key_url": "https://console.groq.com/keys",
    },
    "openrouter": {
        "label": "OpenRouter",
        "kind": "openai",
        "base": "https://api.openrouter.ai/api/v1",
        "key_url": "https://openrouter.ai/keys",
    },
}

PROVIDER_ORDER = ["openai", "anthropic", "gemini", "deepseek", "groq", "openrouter"]


class ProviderError(Exception):
    pass


def build_provider(provider_id):
    info = PROVIDERS[provider_id]
    kind = info["kind"]
    if kind == "openai":
        return OpenAICompatProvider(provider_id)
    if kind == "anthropic":
        return AnthropicProvider(provider_id)
    if kind == "gemini":
        return GeminiProvider(provider_id)
    raise ProviderError(f"Bilinmeyen saglayici turu: {kind}")


class OpenAICompatProvider:
    def __init__(self, provider_id):
        self.id = provider_id
        info = PROVIDERS[provider_id]
        self.label = info["label"]
        self.base = info["base"].rstrip("/")
        self.chat_path = info.get("chat_path", DEFAULT_CHAT_PATH)
        self.models_path = info.get("models_path", DEFAULT_MODELS_PATH)
        self._api_key = None

    def bind_key(self, api_key):
        self._api_key = api_key

    def _headers(self):
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    def list_models(self):
        try:
            r = requests.get(
                self.base + self.models_path,
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as e:
            raise ProviderError(f"Model listesi alinamadi: {e}") from e
        if r.status_code in (401, 403):
            raise ProviderError(f"API anahtari reddedildi (HTTP {r.status_code}).")
        if r.status_code != 200:
            raise ProviderError(f"Model listesi hatasi HTTP {r.status_code}: {r.text[:300]}")
        data = r.json().get("data", [])
        ids = sorted({m["id"] for m in data if isinstance(m, dict) and m.get("id")})
        if not ids:
            raise ProviderError("Saglayici bos model listesi dondu.")
        return ids

    def chat(self, model, messages, tool_specs):
        payload = {"model": model, "messages": messages}
        if tool_specs:
            payload["tools"] = tool_specs
            payload["tool_choice"] = "auto"
        try:
            r = requests.post(
                self.base + self.chat_path,
                headers=self._headers(),
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as e:
            raise ProviderError(f"Chat istegi basarisiz: {e}") from e
        if r.status_code != 200:
            raise ProviderError(f"Chat hatasi HTTP {r.status_code}: {r.text[:300]}")
        try:
            message = r.json()["choices"][0]["message"]
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            raise ProviderError(f"Beklenmeyen yanit formati: {e}") from e
        return self._normalize(message)

    def _normalize(self, message):
        text = message.get("content")
        if not isinstance(text, str):
            text = None
        tool_calls = []
        for call in message.get("tool_calls") or []:
            try:
                fn = call["function"]
                args = fn.get("arguments") or "{}"
                parsed = json.loads(args) if isinstance(args, str) else dict(args)
            except (KeyError, json.JSONDecodeError, TypeError):
                continue
            tool_calls.append(
                {
                    "id": call.get("id") or f"call_{len(tool_calls)}",
                    "name": fn.get("name"),
                    "arguments": parsed if isinstance(parsed, dict) else {},
                }
            )
        return {"text": text, "tool_calls": tool_calls}


class AnthropicProvider:
    def __init__(self, provider_id):
        self.id = provider_id
        self.label = PROVIDERS[provider_id]["label"]
        self.base = PROVIDERS[provider_id]["base"].rstrip("/")
        self._api_key = None

    def bind_key(self, api_key):
        self._api_key = api_key

    def _headers(self):
        return {
            "x-api-key": self._api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }

    def list_models(self):
        try:
            r = requests.get(
                self.base + "/models?limit=100",
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as e:
            raise ProviderError(f"Model listesi alinamadi: {e}") from e
        if r.status_code in (401, 403):
            raise ProviderError(f"API anahtari reddedildi (HTTP {r.status_code}).")
        if r.status_code != 200:
            raise ProviderError(f"Model listesi hatasi HTTP {r.status_code}: {r.text[:300]}")
        data = r.json().get("data", [])
        ids = sorted({m["id"] for m in data if isinstance(m, dict) and m.get("id")})
        if not ids:
            raise ProviderError("Saglayici bos model listesi dondu.")
        return ids

    def chat(self, model, messages, tool_specs):
        system_parts = []
        for m in messages:
            if m.get("role") == "system":
                system_parts.append(m.get("content") or "")
        system = "\n\n".join(p for p in system_parts if p)
        converted = [self._convert(m) for m in messages if m.get("role") != "system"]
        converted = [m for m in converted if m is not None]
        payload = {
            "model": model,
            "max_tokens": 8192,
            "messages": converted,
        }
        if system:
            payload["system"] = system
        if tool_specs:
            payload["tools"] = [
                {
                    "name": spec["function"]["name"],
                    "description": spec["function"].get("description", ""),
                    "input_schema": spec["function"].get("parameters", {"type": "object"}),
                }
                for spec in tool_specs
            ]
        try:
            r = requests.post(
                self.base + "/messages",
                headers=self._headers(),
                json=payload,
                timeout=REQUEST_TIMEOUT,
            )
        except requests.RequestException as e:
            raise ProviderError(f"Chat istegi basarisiz: {e}") from e
        if r.status_code != 200:
            raise ProviderError(f"Chat hatasi HTTP {r.status_code}: {r.text[:300]}")
        try:
            blocks = r.json()["content"]
        except (KeyError, json.JSONDecodeError) as e:
            raise ProviderError(f"Beklenmeyen yanit formati: {e}") from e
        text = None
        tool_calls = []
        for block in blocks:
            btype = block.get("type")
            if btype == "text" and block.get("text"):
                text = (text + "\n" + block["text"]) if text else block["text"]
            elif btype == "tool_use":
                tool_calls.append(
                    {
                        "id": block.get("id") or f"call_{len(tool_calls)}",
                        "name": block.get("name"),
                        "arguments": block.get("input") or {},
                    }
                )
        return {"text": text, "tool_calls": tool_calls}

    def _convert(self, message):
        role = message.get("role")
        content = message.get("content")
        if role == "tool":
            return {
                "role": "user",
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": message.get("tool_call_id", ""),
                        "content": str(content or ""),
                    }
                ],
            }
        if role == "assistant" and message.get("tool_calls"):
            blocks = []
            if content:
                blocks.append({"type": "text", "text": content})
            for call in message["tool_calls"]:
                fn = call.get("function", call)
                blocks.append(
                    {
                        "type": "tool_use",
                        "id": call.get("id", ""),
                        "name": fn.get("name"),
                        "input": _parse_args(fn.get("arguments")),
                    }
                )
            return {"role": "assistant", "content": blocks}
        return {"role": role, "content": [{"type": "text", "text": str(content or "")}]}


class GeminiProvider:
    def __init__(self, provider_id):
        self.id = provider_id
        self.label = PROVIDERS[provider_id]["label"]
        self.base = PROVIDERS[provider_id]["base"].rstrip("/")
        self._api_key = None

    def bind_key(self, api_key):
        self._api_key = api_key

    def list_models(self):
        url = f"{self.base}/models?key={self._api_key}"
        try:
            r = requests.get(url, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as e:
            raise ProviderError(f"Model listesi alinamadi: {e}") from e
        if r.status_code in (401, 403):
            raise ProviderError(f"API anahtari reddedildi (HTTP {r.status_code}).")
        if r.status_code != 200:
            raise ProviderError(f"Model listesi hatasi HTTP {r.status_code}: {r.text[:300]}")
        ids = []
        for m in r.json().get("models", []):
            name = m.get("name", "")
            methods = m.get("supportedGenerationMethods", [])
            if name.startswith("models/") and "generateContent" in methods:
                ids.append(name.split("/", 1)[1])
        ids = sorted(set(ids))
        if not ids:
            raise ProviderError("Saglayici bos model listesi dondu.")
        return ids

    def chat(self, model, messages, tool_specs):
        system_parts = []
        for m in messages:
            if m.get("role") == "system":
                system_parts.append(m.get("content") or "")
        system = "\n\n".join(p for p in system_parts if p)
        contents = [self._convert(m) for m in messages if m.get("role") != "system"]
        contents = [c for c in contents if c is not None]
        payload = {
            "contents": contents,
            "generationConfig": {"maxOutputTokens": 8192},
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        if tool_specs:
            payload["tools"] = [
                {
                    "functionDeclarations": [
                        {
                            "name": spec["function"]["name"],
                            "description": spec["function"].get("description", ""),
                            "parameters": self._clean_schema(
                                spec["function"].get("parameters", {"type": "object"})
                            ),
                        }
                        for spec in tool_specs
                    ]
                }
            ]
        url = f"{self.base}/models/{model}:generateContent?key={self._api_key}"
        try:
            r = requests.post(url, json=payload, timeout=REQUEST_TIMEOUT)
        except requests.RequestException as e:
            raise ProviderError(f"Chat istegi basarisiz: {e}") from e
        if r.status_code != 200:
            raise ProviderError(f"Chat hatasi HTTP {r.status_code}: {r.text[:300]}")
        try:
            parts = r.json()["candidates"][0]["content"]["parts"]
        except (KeyError, IndexError, json.JSONDecodeError) as e:
            raise ProviderError(f"Beklenmeyen yanit formati: {e}") from e
        text = None
        tool_calls = []
        for part in parts:
            if "text" in part and part["text"]:
                text = (text + "\n" + part["text"]) if text else part["text"]
            elif "functionCall" in part:
                fc = part["functionCall"]
                tool_calls.append(
                    {
                        "id": f"call_{len(tool_calls)}",
                        "name": fc.get("name"),
                        "arguments": fc.get("args") or {},
                    }
                )
        return {"text": text, "tool_calls": tool_calls}

    def _convert(self, message):
        role = message.get("role")
        content = message.get("content")
        if role == "tool":
            return {
                "role": "user",
                "parts": [
                    {
                        "functionResponse": {
                            "name": message.get("name", "tool"),
                            "response": {"result": str(content or "")},
                        }
                    }
                ],
            }
        if role == "assistant" and message.get("tool_calls"):
            parts = []
            if content:
                parts.append({"text": content})
            for call in message["tool_calls"]:
                fn = call.get("function", call)
                parts.append(
                    {
                        "functionCall": {
                            "name": fn.get("name"),
                            "args": _parse_args(fn.get("arguments")),
                        }
                    }
                )
            return {"role": "model", "parts": parts}
        gemini_role = "model" if role == "assistant" else "user"
        return {"role": gemini_role, "parts": [{"text": str(content or "")}]}

    def _clean_schema(self, schema):
        if isinstance(schema, dict):
            skip = {"additionalProperties", "$schema", "$id", "default", "examples"}
            return {k: self._clean_schema(v) for k, v in schema.items() if k not in skip}
        if isinstance(schema, list):
            return [self._clean_schema(item) for item in schema]
        return schema
