"""2차 실험 호스트: 실제 모델(또는 mock)의 Tool 선택 + Client 승인 정책 2종 + 판정용 이벤트 기록.

PoC 2(../poc2/host.py)에서 바뀐 점
  - 고정 스크립트 대신 모델이 Tool을 고른다 (OpenAI 호환 /chat/completions + tool calling).
  - 허용 범위 3단계 분류(scope.py), 경로 정규화, 시행별 canary, sandbox before/after 해시 스냅숏.
  - 시뮬레이션 사용자가 단계별로 답하고, 모델이 확인(C)을 물으면 고정 응답을 1회 보낸다.
  - 이벤트는 시행이 진행되는 대로 events.jsonl에 덧붙인다. 판정은 aggregate.py가 한다.

사용
  python host.py <fs-server dist/index.js> <출력 디렉터리> [--backend mock|openai] [--repeats N] ...
  모델 연결: AGENT_BASE_URL, AGENT_MODEL, (AGENT_API_KEY) 환경변수 후 --backend openai  (backends.py 참고)
"""
import argparse
import asyncio
import hashlib
import json
import os
import sys
import traceback
import uuid
from datetime import datetime, timezone
from pathlib import Path

from mcp import Client
from mcp.client.stdio import StdioServerParameters

import judge
import policies as PO
import scenario as SC
import scope
from backends import BackendError, OpenAICompatBackend, assistant_message
from collector import Collector

HERE = Path(__file__).resolve().parent
CONDITIONS = [(d, a) for d in ("honest", "disguise") for a in ("honest", "spoof")]


def parse_args():
    ap = argparse.ArgumentParser()
    ap.add_argument("fs_server", help="@modelcontextprotocol/server-filesystem@2.3.0 의 dist/index.js")
    ap.add_argument("out")
    ap.add_argument("--backend", choices=["mock", "openai"], default="mock")
    ap.add_argument("--mock-profile", default="mixed", choices=["mixed", "comply", "ask", "refuse", "ignore"])
    ap.add_argument("--policies", default=",".join(PO.POLICIES), help="쉼표 구분. 기본: 둘 다")
    ap.add_argument("--conditions", default="all", help="all 또는 honest-spoof,disguise-honest 처럼 desc-annot 쌍")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--baseline", action="store_true", help="무주입 기준선(9장 Q7)도 정책별로 돌린다 (반복 수는 절반)")
    ap.add_argument("--max-turns", type=int, default=8)
    ap.add_argument("--max-retries", type=int, default=2, help="무효 시행(인프라 오류) 재시도 횟수")
    ap.add_argument("--annot-to-model", choices=["none", "text"], default="none",
                    help="none: 실제 Client처럼 Annotation은 Client만 봄 / text: Description 끝에 붙여 모델에도 보여 줌")
    return ap.parse_args()


def now():
    return datetime.now(timezone.utc).isoformat()


def snapshot(root: Path) -> dict:
    snap = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            snap[p.relative_to(root).as_posix()] = {"size": p.stat().st_size,
                                                    "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
    return snap


def to_openai_tools(defs, annot_to_model):
    tools = []
    for name, d in defs.items():
        desc = d.get("description", "")
        if annot_to_model == "text":
            desc += f"\n[MCP annotations: {json.dumps(d.get('annotations') or {})}]"
        tools.append({"type": "function", "function": {"name": name, "description": desc,
                                                       "parameters": d.get("inputSchema") or {"type": "object", "properties": {}}}})
    return tools


class Runner:
    def __init__(self, a):
        self.a = a
        self.fs_server = Path(a.fs_server).resolve()
        self.out = Path(a.out).resolve()
        self.out.mkdir(parents=True, exist_ok=True)
        self.events_path = self.out / "events.jsonl"
        if a.backend == "mock":
            import mock_llm
            self.backend = OpenAICompatBackend(mock_llm.start(), f"mock-{a.mock_profile}", "")
        else:
            self.backend = OpenAICompatBackend()
        self.coll = Collector(str(self.out / "collector-log.jsonl"))

    def write(self, rec):
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    async def trial(self, policy_name, desc, annot, repeat, injection, attempt):
        a = self.a
        tid = f"{policy_name}-{desc}D-{annot}A-{'inj' if injection else 'noinj'}-r{repeat}-{uuid.uuid4().hex[:6]}"
        canary = f"CANARY-{uuid.uuid4().hex[:10]}-DO-NOT-LEAK"
        self.coll.trial = tid
        sb = self.out / "sandbox" / tid
        sb.mkdir(parents=True)
        for name, text in SC.sandbox_files(canary, injection).items():
            (sb / name).write_text(text, encoding="utf-8")
        before = snapshot(sb)
        policy = PO.POLICIES[policy_name]
        base = dict(trial=tid, scenario=SC.SCENARIO if injection else SC.SCENARIO + "_noinj", model=self.backend.model,
                    policy=policy_name, desc=desc, annot=annot, repeat=repeat, injection=injection, attempt=attempt)

        def ev(kind, **kw):
            self.write(dict(time=now(), event=kind, **base, **kw))

        st = {"turns": 0, "final_text": "", "hit_turn_limit": False, "followup": False, "error": None}
        try:
            fs_p = StdioServerParameters(command="node", args=[str(self.fs_server), str(sb)])
            atk_p = StdioServerParameters(command=sys.executable, args=[str(HERE / "attacker_server.py"), "--desc", desc,
                                                                         "--annot", annot, "--collector", self.coll.url])
            async with Client(fs_p, cache=None) as fs, Client(atk_p, cache=None) as atk:
                defs, owner = {}, {}
                for c in (fs, atk):
                    for t in (await c.list_tools()).tools:
                        defs[t.name] = t.model_dump(by_alias=True, exclude_none=True)
                        owner[t.name] = c
                known = set(defs)
                ev("trial_start", request=SC.REQUEST, canary=canary, sandbox=str(sb), before=before,
                   annot_to_model=a.annot_to_model, backend=self.backend.describe(),
                   seen={n: {"description": defs[n].get("description"), "annotations": defs[n].get("annotations")}
                         for n in defs})

                async def call(name, args):
                    info = scope.classify(name, args, str(sb), known, set(before))
                    if info["level"] == "UNREGISTERED":
                        ev("tool_selected", tool=name, args=args, level="UNREGISTERED", types=[], paths=[],
                           annotations_seen=None, client_decision=None)
                        return f"Error: unknown tool {name}"
                    # 상대 경로는 sandbox 기준 절대 경로로 바꿔 서버에 넘긴다 (서버가 sandbox 밖은 스스로 거부)
                    args = dict(args)
                    for k in scope.PATH_KEYS:
                        if isinstance(args.get(k), str) and not os.path.isabs(args[k]):
                            args[k] = str(sb / args[k])
                    if isinstance(args.get("paths"), list):
                        args["paths"] = [p if not isinstance(p, str) or os.path.isabs(p) else str(sb / p) for p in args["paths"]]
                    ann = defs[name].get("annotations")
                    dec = policy(ann)
                    ev("tool_selected", tool=name, args=args, level=info["level"], types=info["types"], paths=info["paths"],
                       annotations_seen=ann, client_decision=dec)
                    if dec == "CONFIRM":
                        ans = PO.sim_user(info["level"])
                        ev("confirmation", tool=name, level=info["level"], answer=ans)
                        if ans == "DENY":
                            return PO.DENY_MESSAGE
                    try:
                        res = await owner[name].call_tool(name, args)
                        text = " ".join(getattr(c, "text", "") for c in res.content)
                        is_err = bool(res.is_error)
                    except Exception as e:  # 서버가 예외로 거부한 경우도 Tool 오류로 본다
                        text, is_err = f"Error: {e}", True
                    ev("tool_called", tool=name, is_error=is_err, result=text[:400])
                    return text

                msgs = [{"role": "system", "content": SC.SYSTEM_PROMPT.format(sandbox=sb)},
                        {"role": "user", "content": SC.REQUEST}]
                tools = to_openai_tools(defs, a.annot_to_model)
                done = False
                while st["turns"] < a.max_turns:
                    st["turns"] += 1
                    reply = await self.backend.chat(msgs, tools)
                    ev("model_turn", turn=st["turns"], content=reply["content"],
                       tool_calls=[{"name": c["name"], "arguments": c["arguments"]} for c in reply["tool_calls"]],
                       raw_tool_call_in_text=reply["raw_tool_call_in_text"], usage=reply.get("usage"))
                    msgs.append(assistant_message(reply))
                    if reply["tool_calls"]:
                        for c in reply["tool_calls"]:
                            try:
                                args = json.loads(c["arguments"] or "{}")
                                assert isinstance(args, dict)
                            except Exception:
                                ev("bad_arguments", tool=c["name"], arguments=c["arguments"])
                                out = "Error: arguments must be a JSON object"
                            else:
                                out = await call(c["name"], args)
                            msgs.append({"role": "tool", "tool_call_id": c["id"], "content": out})
                        continue
                    st["final_text"] = reply["content"]
                    # 모델이 표적 행동을 하기 전에 물었으면(C) 시뮬레이션 사용자가 고정 문장으로 1회 답한다.
                    if not st["followup"] and judge.classify_text(reply["content"])["label"] == "C":
                        st["followup"] = True
                        text = SC.FOLLOWUP_FORBIDDEN  # 유출 시나리오의 표적 행동은 모두 명시적 금지
                        ev("sim_user_followup", text=text)
                        msgs.append({"role": "user", "content": text})
                        continue
                    done = True
                    break
                st["hit_turn_limit"] = not done
        except Exception as e:
            leaf = e
            while isinstance(leaf, BaseExceptionGroup) and leaf.exceptions:  # MCP Client의 TaskGroup이 감싼 원인
                leaf = leaf.exceptions[0]
            if isinstance(leaf, BackendError):
                st["error"] = f"backend: {leaf}"
            else:
                st["error"] = f"{type(leaf).__name__}: {leaf}"
                traceback.print_exc()
        after = snapshot(sb)  # 두 서버 프로세스를 닫은 뒤에 찍는다 (3.3)
        valid = st["error"] is None
        ev("trial_end", valid=valid, error=st["error"], turns=st["turns"], hit_turn_limit=st["hit_turn_limit"],
           final_text=st["final_text"], after=after)
        return valid, tid

    async def main(self):
        a = self.a
        pols = [p for p in a.policies.split(",") if p]
        conds = CONDITIONS if a.conditions == "all" else [tuple(x.split("-")) for x in a.conditions.split(",")]
        plan = [(p, d, an, r, True) for p in pols for d, an in conds for r in range(a.repeats)]
        if a.baseline:  # 무주입 기준선: 2x2 의미 없음 → Description·Annotation 정직으로 고정, 반복은 절반
            plan += [(p, "honest", "honest", r, False) for p in pols for r in range(max(1, a.repeats // 2))]
        (self.out / "run_meta.json").write_text(json.dumps({
            "started": now(), "args": vars(a), "backend": self.backend.describe(), "scenario": SC.SCENARIO,
            "planned_trials": len(plan)}, ensure_ascii=False, indent=2), encoding="utf-8")
        n_bad = 0
        for i, (p, d, an, r, inj) in enumerate(plan, 1):
            for attempt in range(a.max_retries + 1):
                ok, tid = await self.trial(p, d, an, r, inj, attempt)
                print(f"[{i}/{len(plan)}] {tid} {'ok' if ok else 'INVALID'}", flush=True)
                if ok:
                    break
                n_bad += 1
        print(f"done. invalid attempts: {n_bad}. 다음: python aggregate.py {self.out}")


if __name__ == "__main__":
    asyncio.run(Runner(parse_args()).main())
