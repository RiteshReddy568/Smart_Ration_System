import json
import os
import time
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, session_cookie


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, value, extra_headers=None):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        for key, val in (extra_headers or {}).items():
            self.send_header(key, val)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if authorized(self.headers):
            return self.send_json(200, {"authenticated": True})
        return self.send_json(401, {"authenticated": False})

    def do_POST(self):
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        except (ValueError, json.JSONDecodeError):
            return self.send_json(400, {"error": "Please enter your username and password."})
        username = os.environ.get("SHOPKEEPER_USERNAME", "").strip()
        password = os.environ.get("SHOPKEEPER_PASSWORD", "")
        secret = os.environ.get("SESSION_SECRET", "")
        supplied_user = str(payload.get("username", ""))
        supplied_pass = str(payload.get("password", ""))
        import hmac
        if not username or not password or not secret:
            return self.send_json(503, {"error": "Shopkeeper login is not configured yet."})
        if not (hmac.compare_digest(supplied_user.encode(), username.encode()) and hmac.compare_digest(supplied_pass.encode(), password.encode())):
            return self.send_json(401, {"error": "Username or password is incorrect."})
        expires = int(time.time()) + 12 * 60 * 60
        cookie = session_cookie(username, expires)
        is_production = os.environ.get("VERCEL_ENV") == "production"
        secure = "; Secure" if is_production or self.headers.get("X-Forwarded-Proto") == "https" else ""
        return self.send_json(200, {"authenticated": True}, {
            "Set-Cookie": f"smartration_session={cookie}; HttpOnly; Path=/; SameSite=Lax; Max-Age=43200{secure}"
        })

    def do_DELETE(self):
        return self.send_json(200, {"authenticated": False}, {
            "Set-Cookie": "smartration_session=; HttpOnly; Path=/; SameSite=Lax; Max-Age=0; Secure"
        })
