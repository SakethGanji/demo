"""Tiny reference app used by verifier qualification probes (and by tests). Rule: amount >= 1000 -> fee = amount // 100, else 0.
python verifier_probe_app.py [--bug] cli AMOUNT        prints 'fee=N'
python verifier_probe_app.py [--bug] serve PORT        GET /fee?amount=N -> 200 'fee=N'
--bug seeds a wrong rewrite (uses > instead of >=: differs at exactly 1000)."""
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

args = sys.argv[1:]
BUG = "--bug" in args
args = [a for a in args if a != "--bug"]


def fee(a):
    return a // 100 if ((a > 1000) if BUG else (a >= 1000)) else 0


if args and args[0] == "cli":
    try:
        print(f"fee={fee(int(args[1]))}")
    except (IndexError, ValueError):
        print("usage error", file=sys.stderr)
        sys.exit(2)
elif args and args[0] == "serve":
    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            q = parse_qs(urlparse(self.path).query)
            try:
                body, code = f"fee={fee(int(q['amount'][0]))}", 200
            except (KeyError, ValueError):
                body, code = "bad request", 400
            self.send_response(code)
            self.end_headers()
            self.wfile.write(body.encode())

        def log_message(self, *a):
            pass
    HTTPServer(("127.0.0.1", int(args[1])), H).serve_forever()
else:
    print(__doc__)
    sys.exit(2)
