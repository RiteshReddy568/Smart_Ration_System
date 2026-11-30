import json
from http.server import BaseHTTPRequestHandler

from cloud_backend import authorized, update_booking


class handler(BaseHTTPRequestHandler):
    def do_PATCH(self):
        if not authorized(self.headers):
            self.send_response(401)
            self.end_headers()
            return
        booking_id = self.path.rsplit("/", 1)[-1].split("?", 1)[0]
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            booking = update_booking(booking_id, str(payload.get("status", "")))
            if not booking:
                body, status = json.dumps({"error": "Booking not found"}).encode(), 404
            else:
                body, status = json.dumps({"booking": booking}).encode(), 200
                if booking.get("chatId") and booking["status"] in {"Arrived", "Serving", "Completed", "Missed", "Cancelled"}:
                    from cloud_backend import send_telegram
                    messages = {"Arrived": f"You are checked in for token {booking['token']}.", "Serving": f"Your turn is approaching. Token {booking['token']} is now being served.", "Completed": f"Distribution recorded for token {booking['token']}. Thank you.", "Missed": f"Token {booking['token']} was marked missed. Please contact the shop for help.", "Cancelled": f"Booking for token {booking['token']} was cancelled."}
                    send_telegram(booking["chatId"], messages[booking["status"]])
        except ValueError as error:
            body, status = json.dumps({"error": str(error)}).encode(), 400
        except Exception as error:
            body, status = json.dumps({"error": str(error)}).encode(), 503
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
