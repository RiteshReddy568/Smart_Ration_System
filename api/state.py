import json
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, db_state


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if not authorized(self.headers):
            self.send_response(401)
            self.end_headers()
            return
        try:
            body = json.dumps(db_state()).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except Exception as error:
            body = json.dumps({"error": str(error)}).encode()
            self.send_response(503)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
