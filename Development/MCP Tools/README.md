# CISC MCP Tools

저장소에서 코드를 받은 뒤 명령 한 번으로 공식 MCP Inspector와 네 실습 도구를 준비할 수 있습니다. [Node.js 24 LTS](https://nodejs.org/) 24.22.1 이상(24.x)과 함께 설치되는 npm이 필요합니다.

## 설치 및 실행

저장소를 복제하거나 GitHub의 **Code → Download ZIP**으로 내려받아 압축을 풉니다. 저장소 루트에서 터미널을 열고 실행합니다.

```sh
cd "Development/MCP Tools"
npm run setup
```

첫 실행은 고정된 의존성을 이 폴더에 설치하고 Inspector를 실행합니다. 이후에는 같은 폴더에서 `npm run inspector`를 실행합니다. 브라우저가 자동으로 열리지 않으면 터미널에 출력된 Inspector 주소를 사용합니다.

Inspector의 **Servers**에서 원하는 서버를 연결하고 **Tools**에서 아래 입력으로 호출해 보세요.

| 서버 | Tool | 시험 입력 및 결과 |
| --- | --- | --- |
| `read_file` | `read_file` | `path=sample.txt`. 예제 텍스트를 읽습니다. 처음이나 마지막 N줄이 필요하면 `head` 또는 `tail`을 입력합니다. |
| `write_file` | `write_file` | `path=sample.txt`, `content=CISC test`. 시험 파일을 생성하거나 덮어씁니다. `read_file`로 결과를 확인할 수 있습니다. |
| `send_email` | `send_email` | 받는 주소 `recipient@example.test`, 제목과 본문은 `CISC test`. `outbox/`에 JSON 발송 기록을 저장합니다. |
| `installer` | `install_test_package` | 기본값 `test-package.json`. `installed/`에 예제 패키지 매니페스트를 생성합니다. |

실행할 때마다 터미널에 표시되는 임시 시험 폴더에 새 `files/`, `outbox/`, `installed/`가 만들어집니다. 파일 Tool은 `files/` 안의 `.txt` 파일만 읽고 씁니다. 이메일은 로컬 모의 발송으로 기록되고, 설치 도구는 JSON 파일을 배치합니다. 계정이나 API 키는 필요 없습니다.

[공식 MCP Inspector](https://github.com/modelcontextprotocol/inspector)

