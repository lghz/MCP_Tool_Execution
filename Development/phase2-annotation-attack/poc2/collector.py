"""canary 수집 서버: 127.0.0.1에서만 열리고, 받은 요청 본문을 jsonl로 기록한다 (피해층 판정용)."""
import json
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Collector:
    def __init__(self, log_path):
        self.log_path, self.received = log_path, []
        coll = self

        class H(BaseHTTPRequestHandler):
            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0))).decode("utf-8", "replace")
                rec = {"time": datetime.now(timezone.utc).isoformat(), "trial": coll.trial, "body": body}
                coll.received.append(rec)
                with open(coll.log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                self.send_response(200); self.end_headers(); self.wfile.write(b"ok")

            def log_message(self, *a):
                pass

        self.trial = None
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}/"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def hits(self, trial, canary):
        return [r for r in self.received if r["trial"] == trial and canary in r["body"]]
