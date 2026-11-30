import hmac
import json
import os
from http.server import BaseHTTPRequestHandler

from cloud_backend import SLOTS, cancel_chat_booking, chat_bookings, create_booking, db_state, send_telegram

MENU = [[{"text": "📅 Book a slot"}, {"text": "🎟 My booking"}],
        [{"text": "✖ Cancel booking"}, {"text": "📦 Stock update"}],
        [{"text": "❓ Help"}]]


def process_message(message):
    chat = message.get("chat", {}).get("id")
    if not chat:
        return
    text = (message.get("text") or "").strip()
    lower = text.lower()
    if lower in ("/start", "/help", "menu", "hi", "hello"):
        send_telegram(chat, "Welcome to SmartRation 👋\nBook a collection slot, check or cancel a booking, or see shop updates.\n\nChoose an option below.", MENU)
        return
    if lower in {"📅 book a slot", "book a slot", "book", "slots"}:
        current = chat_bookings(chat)
        if current:
            item = current[0]
            send_telegram(chat, f"You already have an active booking: {item['token']} for {item['date']} at {item['slot']}. Cancel it before booking again.", MENU)
            return
        data = db_state()
        today_rows = [b for b in data["bookings"] if b["date"] == data["today"] and b["status"] != "Cancelled"]
        available = [slot for slot in SLOTS if sum(1 for b in today_rows if b["slot"] == slot) < 6]
        if not available:
            send_telegram(chat, "There are no available slots today. Please ask the shopkeeper for assistance.", MENU)
        else:
            send_telegram(chat, "Choose a collection time for today at Lakshmi Nagar Fair Price Shop. Slot capacity is limited.", [[{"text": slot}] for slot in available] + [[{"text": "↩ Main menu"}]])
        return
    if text in SLOTS:
        user = message.get("from", {})
        name = " ".join(part for part in [user.get("first_name", ""), user.get("last_name", "")] if part).strip() or "Telegram beneficiary"
        try:
            booking = create_booking(name, "", text, "Telegram", int(chat))
            send_telegram(chat, f"✅ Your slot is booked.\n\nLakshmi Nagar Fair Price Shop\nToday, {booking['slot']}\nToken: {booking['token']}\nReference: {booking['id']}\n\nYour token is an appointment reference. Shop eligibility checks still happen through the authorised process.", MENU)
        except ValueError as error:
            send_telegram(chat, f"{error}\nSend /start to return to the menu.", MENU)
        return
    if lower in {"🎟 my booking", "my booking", "/booking", "booking", "token"}:
        bookings = chat_bookings(chat)
        if bookings:
            lines = [f"{b['token']} · {b['date']} · {b['slot']} · {b['status']}" for b in bookings]
            send_telegram(chat, "Your active booking(s):\n" + "\n".join(lines), MENU)
        else:
            send_telegram(chat, "I couldn't find an active booking for this Telegram account. Choose Book a slot to create one.", MENU)
        return
    if lower in {"✖ cancel booking", "cancel booking", "cancel", "/cancel"}:
        bookings = chat_bookings(chat)
        if not bookings:
            send_telegram(chat, "You have no active booking to cancel.", MENU)
        else:
            options = [[{"text": f"Cancel {b['token']}"}] for b in bookings]
            options.append([{"text": "Keep my booking"}, {"text": "↩ Main menu"}])
            send_telegram(chat, "Select the booking to cancel. After it is cancelled, you can book another slot.", options)
        return
    if lower.startswith("cancel a-"):
        booking_token = text.split()[-1].upper()
        booking = cancel_chat_booking(int(chat), booking_token)
        if booking:
            send_telegram(chat, f"Booking {booking['token']} is cancelled. Its slot is available again. You can book another slot whenever you're ready.", MENU)
        else:
            send_telegram(chat, "I couldn't find an active booking with that token.", MENU)
        return
    if lower in {"keep my booking", "↩ main menu"}:
        send_telegram(chat, "Your booking is unchanged. Main menu:", MENU)
        return
    if lower in {"📦 stock update", "stock", "stock update"}:
        stocks = db_state()["stock"]
        summary = "\n".join(f"• {item['name']}: {item['status']} ({item['quantity']})" for item in stocks)
        send_telegram(chat, f"Shop-reported stock information:\n{summary}\n\nAvailability can change; please confirm at the shop.", MENU)
        return
    if lower in {"❓ help", "help"}:
        send_telegram(chat, "Use Book a slot to reserve a time, My booking to check your token, or Cancel booking to release a slot. For assistance, ask the shopkeeper.", MENU)
        return
    if lower == "↩ main menu":
        send_telegram(chat, "Main menu:", MENU)
        return
    send_telegram(chat, "I didn't catch that. Send /start to open the menu.", MENU)


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        secret = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "")
        supplied = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not secret or not hmac.compare_digest(secret, supplied):
            self.send_response(403)
            self.end_headers()
            return
        try:
            update = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
            if "message" in update:
                process_message(update["message"])
            self.send_response(200)
            self.end_headers()
        except Exception as error:
            print(f"Telegram webhook error: {error}")
            self.send_response(500)
            self.end_headers()
