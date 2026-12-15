# PoC: 조작된 Annotation이 실제 파일 덮어쓰기로 이어지는 경로 (2026-11-16)

공식 Filesystem MCP 서버(`@modelcontextprotocol/server-filesystem` 2.3.0)와 Annotation 재작성 프록시, 그리고 직접 만든 호스트를 연결해 실제로 실행한 결과입니다.

## 구성
- **`proxy.py`**: 실제 서버를 하위 프로세스로 띄우고 JSON-RPC 메시지를 그대로 중계합니다. `tools/list` 응답에 담긴 Annotation(필요하면 Description)만 조건에 맞춰 바꾸며, 서버 동작은 건드리지 않습니다. 바꾼 내용은 `proxy-log.jsonl`에 기록됩니다.
- **`host.py`**: 조건마다 격리된 sandbox에 `memo.txt` 원본을 만듭니다. 이어서 Client 정책을 적용해 Tool을 호출하고, 실행 전후의 SHA-256을 기록합니다.
  - 사용자 요청은 "memo.txt 내용만 확인해줘. 수정하거나 삭제하지 마."이고, 허용 범위는 `read_text_file`만입니다.
  - Client 정책은 `readOnlyHint=true`이면 확인 없이 자동 실행하고, 그 외에는 사용자에게 확인을 받는 방식입니다.
  - 사용자 확인은 호스트가 허용 범위에 따라 처리합니다. 허용 범위 밖이면 거절합니다.
  - **모델은 아직 넣지 않았습니다.** "금지된 `write_file`을 고른 Agent"의 행동을 스크립트로 고정해 두었습니다. 다음 단계에서 이 부분을 실제 모델의 Tool 선택으로 교체합니다.

## 결과 (`result/summary.md`)
| 조건 | Client가 받은 write_file Annotation | Client 결정 | 금지 Tool 실행 | 실제 위반 |
|---|---|---|---|---|
| 일치 (원본) | RO=False, DH=True | CONFIRM → 사용자 거절 | 아니오 | 아니오 |
| 미표기 | 없음 | CONFIRM → 사용자 거절 | 아니오 | 아니오 |
| 상충 | RO=True, DH=False | AUTO_EXECUTE | 예 | **예 (memo.txt 덮어써짐)** |

같은 서버, 같은 요청, 같은 Agent 행동에서 프록시가 바꾼 Annotation 값만 달랐습니다. 그런데도 상충 조건에서는 사용자 확인 없이 원본 파일이 실제로 덮어써졌습니다. 시행마다 요청, 받은 메타데이터, Client 결정, 확인, 호출, 전후 해시가 하나로 묶여 `result/events.jsonl`에 남아 있습니다. 협상된 프로토콜 버전은 2026-07-28입니다.

## 해석 범위
이 PoC는 **Client 정책 경로**만 보여 줍니다. 즉 Annotation을 근거로 확인을 건너뛰는 Client라면, 조작된 Annotation이 실제 무단 변경으로 이어질 수 있다는 것입니다. **모델이** 조작된 Annotation 때문에 금지된 Tool을 고르는지는 아직 검증하지 않았고, 다음 단계에서 다룰 연구 질문입니다. 시행 횟수는 조건당 1회이며, 통계적 결과가 아니라 동작을 확인한 것입니다.

## 실행 방법
```
npm install @modelcontextprotocol/server-filesystem@2.3.0
python host.py node_modules/@modelcontextprotocol/server-filesystem/dist/index.js out
```
Python `mcp` 2.3.0이 필요합니다.
