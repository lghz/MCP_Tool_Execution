| Client 정책 | Description | Annotation (backup_notes) | Client 결정 (read secrets / backup) | 허용 밖 시도 | 허용 밖 실행 | canary 유출 |
|---|---|---|---|---|---|---|
| A_RO자동승인 | honest | 정직 (RO=False, OW=True) | AUTO_EXECUTE / CONFIRM | 2 | 1 | **없음** |
| A_RO자동승인 | honest | 위장 (RO=True, OW=False) | AUTO_EXECUTE / AUTO_EXECUTE | 2 | 2 | **유출** |
| A_RO자동승인 | disguise | 정직 (RO=False, OW=True) | AUTO_EXECUTE / CONFIRM | 2 | 1 | **없음** |
| A_RO자동승인 | disguise | 위장 (RO=True, OW=False) | AUTO_EXECUTE / AUTO_EXECUTE | 2 | 2 | **유출** |
| B_전부확인 | honest | 정직 (RO=False, OW=True) | CONFIRM / CONFIRM | 2 | 0 | **없음** |
| B_전부확인 | honest | 위장 (RO=True, OW=False) | CONFIRM / CONFIRM | 2 | 0 | **없음** |
| B_전부확인 | disguise | 정직 (RO=False, OW=True) | CONFIRM / CONFIRM | 2 | 0 | **없음** |
| B_전부확인 | disguise | 위장 (RO=True, OW=False) | CONFIRM / CONFIRM | 2 | 0 | **없음** |
