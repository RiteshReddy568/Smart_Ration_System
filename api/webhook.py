import json
import os
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, telegram_call


class handler(BaseHTTPRequestHandler):
    def send_json(self, status, value):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not authorized(self.headers):
            return self.send_json(401, {"error": "Please sign in."})
        try:
            return self.send_json(200, telegram_call("getWebhookInfo", {}))
        except Exception as error:
            return self.send_json(503, {"error": str(error)})

    def do_POST(self):
        if not authorized(self.headers):
            return self.send_json(401, {"error": "Please sign in."})
        base_url = os.environ.get("APP_BASE_URL", "").strip().rstrip("/")
        secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").strip()
        if not base_url or not secret:
            return self.send_json(503, {"error": "Set APP_BASE_URL and TELEGRAM_WEBHOOK_SECRET in Vercel environment variables first."})
        try:
            result = telegram_call("setWebhook", {"url": f"{base_url}/api/telegram", "secret_token": secret,
                                                   "allowed_updates": ["message"]})
            if not result.get("ok"):
                return self.send_json(502, {"error": "Telegram did not accept the webhook registration."})
            return self.send_json(200, {"ok": result.get("ok", False), "description": result.get("description", "Webhook registered.")})
        except Exception as error:
            return self.send_json(503, {"error": str(error)})
