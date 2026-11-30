"""SmartRation local prototype server and optional Telegram bot."""

from __future__ import annotations

import json
import os
import threading
import time
import urllib.parse
import urllib.request
from datetime import date
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
DATA_FILE = ROOT / "data.json"
LOCK = threading.Lock()
BOT_STEPS: dict[int, str] = {}
SLOT_OPTIONS = ["09:00–09:30", "09:30–10:00", "10:00–10:30", "10:30–11:00", "11:00–11:30", "11:30–12:00", "14:00–14:30", "14:30–15:00"]


def load_env() -> None:
    """Load simple KEY=VALUE entries from the local .env file."""
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for raw_line in env_file.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        if key:
            os.environ[key] = value


def seed_data() -> dict:
    today = date.today().isoformat()
    return {
        "shop": {"name": "Lakshmi Nagar Fair Price Shop", "code": "FPS-0472", "location": "Lakshmi Nagar, Ward 12", "hours": "08:00–17:00"},
        "stock": [
            {"name": "Rice", "quantity": "1,240 kg", "status": "Available"},
            {"name": "Wheat", "quantity": "860 kg", "status": "Available"},
            {"name": "Sugar", "quantity": "120 kg", "status": "Low stock"},
        ],
        "bookings": [
            {"id": "SR-2401", "token": "A-012", "name": "Anita Sharma", "phone": "•••• 2841", "slot": "09:00–09:30", "status": "Arrived", "channel": "Telegram", "date": today},
            {"id": "SR-2402", "token": "A-013", "name": "Ramesh Kumar", "phone": "•••• 7310", "slot": "09:00–09:30", "status": "Serving", "channel": "Assisted", "date": today},
            {"id": "SR-2403", "token": "A-014", "name": "Meena Devi", "phone": "•••• 5922", "slot": "09:30–10:00", "status": "Booked", "channel": "Telegram", "date": today},
            {"id": "SR-2404", "token": "A-015", "name": "Suresh Patel", "phone": "•••• 1184", "slot": "09:30–10:00", "status": "Booked", "channel": "Assisted", "date": today},
            {"id": "SR-2405", "token": "A-016", "name": "Farida Begum", "phone": "•••• 0039", "slot": "10:00–10:30", "status": "Booked", "channel": "Telegram", "date": today},
            {"id": "SR-2406", "token": "A-017", "name": "Joseph D'Souza", "phone": "•••• 6628", "slot": "10:00–10:30", "status": "Missed", "channel": "Telegram", "date": today},
            {"id": "SR-2407", "token": "A-018", "name": "Kavita Rao", "phone": "•••• 4502", "slot": "10:30–11:00", "status": "Completed", "channel": "Assisted", "date": today},
        ],
        "nextToken": 19,
    }


def load_data() -> dict:
    if not DATA_FILE.exists():
        save_data(seed_data())
    try:
        return json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return seed_data()


def save_data(data: dict) -> None:
    DATA_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")


def telegram_call(token: str, method: str, payload: dict | None = None) -> dict:
    body = json.dumps(payload or {}).encode()
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())


def telegram_send(token: str, chat_id: int, text: str, keyboard: list | None = None) -> None:
    payload = {"chat_id": chat_id, "text": text}
    if keyboard:
        payload["reply_markup"] = {"keyboard": keyboard, "resize_keyboard": True}
    telegram_call(token, "sendMessage", payload)


def bot_loop() -> None:
    token = os.environ.get("SMART_RATION_TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        return
    offset = 0
    print("Telegram bot polling is active. Keep this terminal open.")
    while True:
        try:
            result = telegram_call(token, "getUpdates", {"offset": offset, "timeout": 25, "allowed_updates": ["message"]})
            for update in result.get("result", []):
                offset = update["update_id"] + 1
                message = update.get("message", {})
                chat = message.get("chat", {}).get("id")
                text = (message.get("text") or "").strip().lower()
                if not chat:
                    continue
                if text in ("/start", "/help", "menu", "hi", "hello"):
                    reply = "Welcome to SmartRation 👋\nBook a collection slot, check your token, or see shop updates.\n\nChoose an option below."
                    buttons = [[{"text": "📅 Book a slot"}, {"text": "🎟 My booking"}], [{"text": "📦 Stock update"}, {"text": "❓ Help"}]]
                    telegram_send(token, chat, reply, buttons)
                elif ("book" in text or "slot" in text) and "booking" not in text and "token" not in text:
                    BOT_STEPS[chat] = "slot"
                    buttons = [[{"text": slot}] for slot in SLOT_OPTIONS]
                    telegram_send(token, chat, "Choose a collection time for today at Lakshmi Nagar Fair Price Shop. This prototype uses sample slot availability.", buttons)
                elif BOT_STEPS.get(chat) == "slot":
                    slot = next((candidate for candidate in SLOT_OPTIONS if candidate.lower() == text), None)
                    if not slot:
                        telegram_send(token, chat, "Please choose one of the displayed time slots, or send /start to return to the menu.")
                        continue
                    with LOCK:
                        data = load_data()
                        existing = next((booking for booking in data["bookings"] if booking.get("chatId") == chat and booking["status"] not in {"Cancelled", "Completed", "Missed"}), None)
                    if existing:
                        BOT_STEPS.pop(chat, None)
                        telegram_send(token, chat, f"You already have an active booking: {existing['token']} for {existing['date']} at {existing['slot']}. Send My booking to check its status.")
                        continue
                    with LOCK:
                        data = load_data()
                        # Prototype capacity is six bookings per shop and time slot.
                        count = sum(1 for booking in data["bookings"] if booking["date"] == date.today().isoformat() and booking["slot"] == slot and booking["status"] != "Cancelled")
                        if count >= 6:
                            remaining = [candidate for candidate in SLOT_OPTIONS if sum(1 for booking in data["bookings"] if booking["date"] == date.today().isoformat() and booking["slot"] == candidate and booking["status"] != "Cancelled") < 6]
                            BOT_STEPS.pop(chat, None)
                            telegram_send(token, chat, "That slot is full. Please choose another available time.", [[{"text": candidate}] for candidate in remaining] or [[{"text": "/start"}]])
                            continue
                        number = data["nextToken"]
                        data["nextToken"] += 1
                        user = message.get("from", {})
                        name = " ".join(part for part in [user.get("first_name", ""), user.get("last_name", "")] if part).strip() or "Telegram beneficiary"
                        booking = {"id": f"SR-{2400 + number}", "token": f"A-{number:03}", "name": name, "phone": "Telegram user", "slot": slot, "status": "Booked", "channel": "Telegram", "date": date.today().isoformat(), "chatId": chat}
                        data["bookings"].insert(0, booking)
                        save_data(data)
                    BOT_STEPS.pop(chat, None)
                    telegram_send(token, chat, f"✅ Your slot is booked.\n\n{data['shop']['name']}\nToday, {slot}\nToken: {booking['token']}\nReference: {booking['id']}\n\nYour token is an appointment reference. Shop eligibility checks still happen through the authorised process.", [[{"text": "🎟 My booking"}, {"text": "📅 Book a slot"}], [{"text": "📦 Stock update"}, {"text": "❓ Help"}]])
                elif "booking" in text or "token" in text:
                    bookings = [booking for booking in load_data()["bookings"] if booking.get("chatId") == chat and booking["status"] not in {"Cancelled", "Completed"}]
                    if bookings:
                        lines = [f"{booking['token']} · {booking['date']} · {booking['slot']} · {booking['status']}" for booking in bookings]
                        telegram_send(token, chat, "Your active booking(s):\n" + "\n".join(lines))
                    else:
                        telegram_send(token, chat, "I couldn't find an active booking for this Telegram account. Choose Book a slot to create one.")
                elif "stock" in text:
                    data = load_data()
                    summary = "\n".join(f"• {item['name']}: {item['status']} ({item['quantity']})" for item in data["stock"])
                    telegram_send(token, chat, f"Shop stock information (last updated by shopkeeper):\n{summary}\n\nAvailability can change; please confirm at the shop.")
                elif "help" in text:
                    telegram_send(token, chat, "Use Book a slot to reserve an available time, My booking to check your token, or Stock update to see shop-reported availability. For assistance, ask the shopkeeper.")
                else:
                    BOT_STEPS.pop(chat, None)
                    telegram_send(token, chat, "I didn't catch that. Send /start to open the menu.")
        except Exception as error:  # keep the local server running if Telegram is unavailable
            print(f"Telegram polling issue: {error}")
            time.sleep(5)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "static"), **kwargs)

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    def translate_path(self, path):
        # Keep the local preview working with the same /static/... URLs used by Vercel.
        parsed = urllib.parse.urlparse(path)
        if parsed.path.startswith("/static/"):
            path = parsed.path[len("/static"):]
        elif parsed.path == "/login":
            return str(ROOT / "static" / "login.html")
        return super().translate_path(path)

    def send_json(self, status: int, value: dict) -> None:
        encoded = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/api/state":
            with LOCK:
                data = load_data()
            data["telegramConnected"] = bool(os.environ.get("SMART_RATION_TELEGRAM_BOT_TOKEN"))
            data["telegramConfigured"] = data["telegramConnected"]
            data["localPreview"] = True
            return self.send_json(200, data)
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/bookings":
            return self.send_json(404, {"error": "Not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(size))
            name = str(payload.get("name", "")).strip()
            phone = str(payload.get("phone", "")).strip()
            slot = str(payload.get("slot", "")).strip()
            if not name or not slot:
                return self.send_json(400, {"error": "Name and time slot are required."})
            with LOCK:
                data = load_data()
                number = data["nextToken"]
                data["nextToken"] = number + 1
                booking = {"id": f"SR-{2400 + number}", "token": f"A-{number:03}", "name": name,
                           "phone": f"•••• {phone[-4:]}" if phone else "Not provided", "slot": slot,
                           "status": "Booked", "channel": "Assisted", "date": date.today().isoformat()}
                data["bookings"].insert(0, booking)
                save_data(data)
            return self.send_json(201, {"booking": booking})
        except (ValueError, OSError) as error:
            return self.send_json(400, {"error": str(error)})

    def do_PATCH(self):
        parts = self.path.strip("/").split("/")
        if len(parts) != 3 or parts[:2] != ["api", "bookings"]:
            return self.send_json(404, {"error": "Not found"})
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            with LOCK:
                data = load_data()
                booking = next((item for item in data["bookings"] if item["id"] == parts[2]), None)
                if not booking:
                    return self.send_json(404, {"error": "Booking not found"})
                if payload.get("status") not in {"Booked", "Arrived", "Serving", "Completed", "Missed", "Cancelled"}:
                    return self.send_json(400, {"error": "Invalid booking status"})
                booking["status"] = payload["status"]
                save_data(data)
                token = os.environ.get("SMART_RATION_TELEGRAM_BOT_TOKEN", "").strip()
                chat_id = booking.get("chatId")
                status = booking["status"]
                booking_token = booking["token"]
            if token and chat_id and status in {"Arrived", "Serving", "Completed", "Missed", "Cancelled"}:
                try:
                    messages = {"Arrived": f"You are checked in for token {booking_token}.", "Serving": f"Your turn is approaching. Token {booking_token} is now being served.", "Completed": f"Distribution recorded for token {booking_token}. Thank you.", "Missed": f"Token {booking_token} was marked missed. Please contact the shop for help.", "Cancelled": f"Booking for token {booking_token} was cancelled."}
                    telegram_send(token, chat_id, messages[status])
                except Exception as error:
                    print(f"Could not send Telegram booking update: {error}")
            return self.send_json(200, {"booking": booking})
        except (ValueError, OSError) as error:
            return self.send_json(400, {"error": str(error)})

    def do_PUT(self):
        if self.path != "/api/stock":
            return self.send_json(404, {"error": "Not found"})
        try:
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            with LOCK:
                data = load_data()
                for item in data["stock"]:
                    update = payload.get(item["name"], {})
                    if "quantity" in update:
                        item["quantity"] = str(update["quantity"])
                    if "status" in update:
                        item["status"] = str(update["status"])
                save_data(data)
            return self.send_json(200, {"stock": data["stock"]})
        except (ValueError, OSError) as error:
            return self.send_json(400, {"error": str(error)})


if __name__ == "__main__":
    load_env()
    if not (ROOT / "data.json").exists():
        save_data(seed_data())
    if os.environ.get("SMART_RATION_TELEGRAM_BOT_TOKEN"):
        threading.Thread(target=bot_loop, daemon=True).start()
    else:
        print("Telegram is in setup mode. Add SMART_RATION_TELEGRAM_BOT_TOKEN to enable the bot.")
    print("SmartRation is running at http://127.0.0.1:8000")
    ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
