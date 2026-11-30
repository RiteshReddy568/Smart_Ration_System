import json
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, create_booking


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        if not authorized(self.headers):
            self.send_response(401)
            self.end_headers()
            return
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            booking = create_booking(str(payload.get("name", "")), str(payload.get("phone", "")), str(payload.get("slot", "")), "Assisted")
            body, status = json.dumps({"booking": booking}).encode(), 201
        except ValueError as error:
            body, status = json.dumps({"error": str(error)}).encode(), 400
        except Exception as error:
            body, status = json.dumps({"error": str(error)}).encode(), 503
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
