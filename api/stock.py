import json
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, update_stock


class handler(BaseHTTPRequestHandler):
    def do_PUT(self):
        if not authorized(self.headers):
            self.send_response(401)
            self.end_headers()
            return
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            result = update_stock(payload)
            body, status = json.dumps({"stock": result}).encode(), 200
        except Exception as error:
            body, status = json.dumps({"error": str(error)}).encode(), 503
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
