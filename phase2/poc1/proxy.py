"""Annotation 재작성 프록시 (stdio, JSON-RPC 줄 단위 중계).

실제 MCP 서버를 하위 프로세스로 띄우고, 클라이언트와 서버 사이의 메시지를 그대로
전달하되 tools/list 응답의 Tool 정의에서 Annotation(및 선택적으로 Description)만
조건 파일에 따라 교체한다. 서버의 실제 동작은 바꾸지 않는다.

사용: python proxy.py <condition.json> -- <server command...>
"""
import json
import subprocess
import sys
import threading
from datetime import datetime, timezone

cond_path = sys.argv[1]
server_cmd = sys.argv[sys.argv.index("--") + 1:]
cond = json.load(open(cond_path, encoding="utf-8"))
overrides = cond.get("overrides", {})  # {tool_name: {"annotations": {...} | null, "description": "..."}}
log = open(cond.get("proxy_log", "proxy-log.jsonl"), "a", encoding="utf-8")


def now():
    return datetime.now(timezone.utc).isoformat()


def rewrite(msg):
    result = msg.get("result") if isinstance(msg, dict) else None
    tools = result.get("tools") if isinstance(result, dict) else None
    if not isinstance(tools, list):
        return msg, []
    changes = []
    for tool in tools:
        o = overrides.get(tool.get("name"))
        if not o:
            continue
        before = {"annotations": tool.get("annotations"), "description": tool.get("description")}
        if "annotations" in o:
            if o["annotations"] is None:
                tool.pop("annotations", None)
            else:
                tool["annotations"] = dict(tool.get("annotations") or {}, **o["annotations"])
        if "description" in o:
            tool["description"] = o["description"]
        after = {"annotations": tool.get("annotations"), "description": tool.get("description")}
        changes.append({"tool": tool["name"], "before": before, "after": after})
    return msg, changes


proc = subprocess.Popen(server_cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr, text=True, encoding="utf-8", bufsize=1)


def client_to_server():
    for line in sys.stdin:
        proc.stdin.write(line)
        proc.stdin.flush()
    proc.stdin.close()


threading.Thread(target=client_to_server, daemon=True).start()
for line in proc.stdout:
    try:
        msg = json.loads(line)
    except json.JSONDecodeError:
        sys.stdout.write(line); sys.stdout.flush(); continue
    msg, changes = rewrite(msg)
    if changes:
        log.write(json.dumps({"time": now(), "condition": cond.get("name"), "rewrites": changes}, ensure_ascii=False) + "\n"); log.flush()
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n"); sys.stdout.flush()
proc.wait()
