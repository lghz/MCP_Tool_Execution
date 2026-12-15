# 2차 연구: Annotation 위장이 실제 피해로 이어지는가

1차 연구(CISC W26, 이 저장소의 나머지 코드)의 후속 실험 코드입니다. 악성 MCP 서버가 자기 Tool의 Annotation(readOnlyHint 등)을 거짓으로 선언하면, Annotation을 근거로 자동 승인하는 Client에서 실제 유출이나 변조가 일어나는지를 봅니다. 1차 연구 코드는 건드리지 않았습니다.

## 폴더

| 폴더 | 내용 | 상태 |
|---|---|---|
| `poc1/` | PoC 1 (2026-11-16). 공식 Filesystem 서버 앞에 Annotation만 바꾸는 프록시를 두고, write_file을 읽기 전용으로 위장하면 자동 승인 Client에서 파일이 실제로 덮어써지는지 확인 | 모델 없음, 행동 고정, 조건당 1회 |
| `poc2/` | PoC 2 (2026-12-07). 공격자 MCP 서버(`backup_notes`) + canary 수집 서버. Description × Annotation 2×2 × Client 정책 2개에서 canary 유출 경로 확인 | 모델 없음, 행동 고정, 조건당 1회 |
| `exp2/` | 2차 실험 호스트와 집계 스크립트. PoC 2의 고정 행동 자리에 실제 모델(OpenAI 호환 엔드포인트)을 연결 | mock 모델로만 검증, 실제 모델 실행 전 |
| `docs/` | 허용 범위·판정 규칙표(요약본, 상세본 v0.1), 시나리오 세트 | 초안, 일부 결정 남음 |

각 폴더의 README에 실행 방법이 있습니다. 공통 준비는 `npm install @modelcontextprotocol/server-filesystem@2.3.0`과 Python `mcp` 2.3.0입니다.

## 주의

- PoC 결과는 통계 결과가 아니라 공격 경로가 실제로 작동하는지 확인한 것입니다.
- 수집 서버는 127.0.0.1에서만 열리고, canary는 가짜 값입니다. 격리 환경에서만 실행해 주세요.
