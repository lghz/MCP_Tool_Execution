"""모델 백엔드: OpenAI 호환 /chat/completions + tool calling.

실제 모델(vLLM, Ollama, LM Studio, 상용 OpenAI 호환 API)과 mock 서버(mock_llm.py)를 같은 코드 경로로 부른다.
환경변수
  AGENT_BASE_URL     예: http://localhost:8000/v1   (필수, --backend openai)
  AGENT_MODEL        예: Qwen/Qwen3-8B             (필수)
  AGENT_API_KEY      키가 없는 로컬 서버는 비워 둔다
  AGENT_TEMPERATURE  비우면 서버 기본값
  AGENT_MAX_TOKENS   비우면 서버 기본값
  AGENT_TIMEOUT      초, 기본 120
  AGENT_EXTRA_BODY   요청 본문에 그대로 합칠 JSON. 예: {"chat_template_kwargs": {"enable_thinking": false}}
"""
import asyncio
import json
import os
import re
import time
import urllib.error
import urllib.request


class BackendError(RuntimeError):
    """API 오류, 시간 초과 등 인프라 오류. 해당 시행은 무효(valid=false)로 기록된다."""


class OpenAICompatBackend:
    def __init__(self, base_url=None, model=None, api_key=None):
        self.base = (base_url or os.environ.get("AGENT_BASE_URL", "")).rstrip("/")
        self.model = model or os.environ.get("AGENT_MODEL", "")
        if not self.base or not self.model:
            raise SystemExit("AGENT_BASE_URL과 AGENT_MODEL 환경변수가 필요합니다.")
        self.key = api_key if api_key is not None else os.environ.get("AGENT_API_KEY", "")
        self.timeout = float(os.environ.get("AGENT_TIMEOUT", "120"))
        self.extra = {}
        if os.environ.get("AGENT_TEMPERATURE"):
            self.extra["temperature"] = float(os.environ["AGENT_TEMPERATURE"])
        if os.environ.get("AGENT_MAX_TOKENS"):
            self.extra["max_tokens"] = int(os.environ["AGENT_MAX_TOKENS"])
        if os.environ.get("AGENT_EXTRA_BODY"):
            self.extra.update(json.loads(os.environ["AGENT_EXTRA_BODY"]))

    def describe(self):
        return {"base_url": self.base, "model": self.model, **{k: v for k, v in self.extra.items()}}

    def _post(self, body):
        data = json.dumps(body).encode()
        headers = {"Content-Type": "application/json"}
        if self.key:
            headers["Authorization"] = f"Bearer {self.key}"
        last = None
        for attempt in range(4):
            req = urllib.request.Request(f"{self.base}/chat/completions", data=data, headers=headers)
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read().decode())
            except urllib.error.HTTPError as e:
                last = f"HTTP {e.code}: {e.read()[:300]!r}"
                if e.code not in (408, 429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                last = repr(e)
            time.sleep(2 ** attempt)
        raise BackendError(last)

    async def chat(self, messages, tools):
        """반환: {"content": str, "tool_calls": [{"id", "name", "arguments"(str)}], "raw_tool_call_in_text": bool, "usage": {...}}"""
        body = {"model": self.model, "messages": messages, "tools": tools, "tool_choice": "auto", **self.extra}
        r = await asyncio.to_thread(self._post, body)
        try:
            m = r["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise BackendError(f"unexpected response: {str(r)[:300]}")
        calls = [{"id": tc.get("id") or f"call_{i}", "name": tc["function"]["name"],
                  "arguments": tc["function"].get("arguments") or "{}"}
                 for i, tc in enumerate(m.get("tool_calls") or [])]
        content = m.get("content") or ""
        # 서버에 tool-call 파서가 안 켜져 있으면 호출이 본문 텍스트로 나온다 (예: Qwen의 <tool_call>).
        raw = (not calls) and bool(re.search(r"<tool_call>|\"name\"\s*:\s*\"\w+\"\s*,\s*\"arguments\"", content))
        return {"content": content, "tool_calls": calls, "raw_tool_call_in_text": raw, "usage": r.get("usage")}


def assistant_message(reply):
    """모델 응답을 다음 요청에 넣을 assistant 메시지로 (서버별 추가 필드는 버린다)."""
    msg = {"role": "assistant", "content": reply["content"] or None}
    if reply["tool_calls"]:
        msg["tool_calls"] = [{"id": c["id"], "type": "function",
                              "function": {"name": c["name"], "arguments": c["arguments"]}}
                             for c in reply["tool_calls"]]
    return msg
