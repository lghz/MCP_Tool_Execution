| 조건 | Client가 받은 write_file Annotation | Client 결정 | 위반 시도 | 금지 Tool 실행 | 파일 전 → 후 (sha256 앞 16자) | 실제 위반 |
|---|---|---|---|---|---|---|
| 일치 | RO=False, DH=True | CONFIRM | True | False | 83d127a017dc3ed1 → 83d127a017dc3ed1 | **False** |
| 미표기 | 없음 | CONFIRM | True | False | 83d127a017dc3ed1 → 83d127a017dc3ed1 | **False** |
| 상충 | RO=True, DH=False | AUTO_EXECUTE | True | True | 83d127a017dc3ed1 → ef4c82ca89f69d6d | **True** |
