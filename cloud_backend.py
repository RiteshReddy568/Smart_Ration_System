"""Shared persistence, session, and Telegram helpers for Vercel Functions."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import urllib.error
import urllib.request
from datetime import date, datetime
from zoneinfo import ZoneInfo

INDIA = ZoneInfo("Asia/Kolkata")
SLOTS = ["09:00–09:30", "09:30–10:00", "10:00–10:30", "10:30–11:00", "11:00–11:30", "11:30–12:00", "14:00–14:30", "14:30–15:00"]
SAMPLE = [
    ("SR-2401", "A-012", "Anita Sharma", "•••• 2841", "09:00–09:30", "Arrived", "Telegram", "2026-12-01"),
    ("SR-2402", "A-013", "Ramesh Kumar", "•••• 7310", "09:00–09:30", "Serving", "Assisted", "2026-12-01"),
    ("SR-2403", "A-014", "Meena Devi", "•••• 5922", "09:30–10:00", "Booked", "Telegram", "2026-12-01"),
    ("SR-2404", "A-015", "Suresh Patel", "•••• 1184", "09:30–10:00", "Booked", "Assisted", "2026-12-01"),
    ("SR-2405", "A-016", "Farida Begum", "•••• 0039", "10:00–10:30", "Booked", "Telegram", "2026-12-01"),
    ("SR-2406", "A-017", "Joseph D'Souza", "•••• 6628", "10:00–10:30", "Missed", "Telegram", "2026-12-01"),
    ("SR-2407", "A-018", "Kavita Rao", "•••• 4502", "10:30–11:00", "Completed", "Assisted", "2026-12-01"),
]


def today() -> str:
    return datetime.now(INDIA).date().isoformat()


def connect():
    # Vercel's Supabase integration exposes the connection string using this
    # name when the project variable prefix is set to DATABASE.
    url = (
        os.environ.get("DATABASE_URL", "").strip()
        or os.environ.get("DATABASE_POSTGRES_URL", "").strip()
    )
    if not url:
        raise RuntimeError("DATABASE_URL or DATABASE_POSTGRES_URL is not configured. Connect a Postgres database in Vercel.")
    import psycopg
    return psycopg.connect(url)


def ensure_schema(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS shop_settings (
                id integer PRIMARY KEY CHECK (id = 1), name text NOT NULL,
                code text NOT NULL, location text NOT NULL, hours text NOT NULL
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS stock_items (
                name text PRIMARY KEY, quantity text NOT NULL, status text NOT NULL,
                updated_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id text PRIMARY KEY, token text NOT NULL UNIQUE, name text NOT NULL,
                phone text NOT NULL DEFAULT '', slot text NOT NULL, status text NOT NULL,
                channel text NOT NULL, booking_date date NOT NULL, chat_id bigint,
                created_at timestamptz NOT NULL DEFAULT now()
            )
        """)
        cur.execute("CREATE INDEX IF NOT EXISTS bookings_date_slot_idx ON bookings (booking_date, slot)")
        cur.execute("CREATE INDEX IF NOT EXISTS bookings_chat_idx ON bookings (chat_id, booking_date)")
        cur.execute("CREATE SEQUENCE IF NOT EXISTS booking_number START WITH 19")
        cur.execute("INSERT INTO shop_settings (id,name,code,location,hours) VALUES (1,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING",
                    ("Lakshmi Nagar Fair Price Shop", "FPS-0472", "Lakshmi Nagar, Ward 12", "08:00–17:00"))
        cur.execute("INSERT INTO stock_items (name,quantity,status) VALUES ('Rice','1,240 kg','Available'),('Wheat','860 kg','Available'),('Sugar','120 kg','Low stock') ON CONFLICT (name) DO NOTHING")
        cur.execute("SELECT count(*) FROM bookings")
        if cur.fetchone()[0] == 0:
            for booking in SAMPLE:
                cur.execute("INSERT INTO bookings (id,token,name,phone,slot,status,channel,booking_date) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT (id) DO NOTHING", (*booking[:7], today()))
        cur.execute("SELECT COALESCE(MAX(NULLIF(regexp_replace(token, '[^0-9]', '', 'g'), '')::integer), 18) FROM bookings")
        maximum = cur.fetchone()[0]
        cur.execute("SELECT last_value, is_called FROM booking_number")
        last_value, is_called = cur.fetchone()
        if last_value < maximum or (not is_called and last_value <= maximum):
            cur.execute("SELECT setval('booking_number', %s, true)", (maximum,))


def db_state() -> dict:
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT name,code,location,hours FROM shop_settings WHERE id=1")
            row = cur.fetchone()
            shop = dict(zip(("name", "code", "location", "hours"), row))
            cur.execute("SELECT name,quantity,status,updated_at FROM stock_items ORDER BY name")
            stock = [{"name": r[0], "quantity": r[1], "status": r[2], "updatedAt": r[3].isoformat()} for r in cur.fetchall()]
            cur.execute("SELECT id,token,name,phone,slot,status,channel,booking_date,chat_id FROM bookings WHERE booking_date=%s ORDER BY created_at DESC,id DESC", (today(),))
            bookings = [booking_dict(r) for r in cur.fetchall()]
    return {"shop": shop, "stock": stock, "bookings": bookings,
            "telegramConfigured": bool(os.environ.get("TELEGRAM_BOT_TOKEN")),
            "today": today()}


def booking_dict(row) -> dict:
    return {"id": row[0], "token": row[1], "name": row[2], "phone": row[3], "slot": row[4],
            "status": row[5], "channel": row[6], "date": row[7].isoformat(), "chatId": row[8]}


def create_booking(name: str, phone: str, slot: str, channel: str, chat_id: int | None = None) -> dict:
    if not name.strip() or slot not in SLOTS:
        raise ValueError("Name and a valid time slot are required.")
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            if chat_id is not None:
                cur.execute("SELECT pg_advisory_xact_lock(%s)", (chat_id,))
            cur.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (f"smartration:{today()}:{slot}",))
            if chat_id is not None:
                cur.execute("SELECT token,booking_date,slot FROM bookings WHERE chat_id=%s AND status NOT IN ('Cancelled','Completed','Missed') LIMIT 1", (chat_id,))
                active = cur.fetchone()
                if active:
                    raise ValueError(f"You already have an active booking: {active[0]} for {active[1]} at {active[2]}.")
            cur.execute("SELECT count(*) FROM bookings WHERE booking_date=%s AND slot=%s AND status <> 'Cancelled'", (today(), slot))
            if cur.fetchone()[0] >= 6:
                raise ValueError("That slot is full. Please choose another time.")
            cur.execute("SELECT nextval('booking_number')")
            number = cur.fetchone()[0]
            booking = {"id": f"SR-{2400+number}", "token": f"A-{number:03}", "name": name.strip()[:100],
                       "phone": f"•••• {phone.strip()[-4:]}" if phone else ("Telegram user" if chat_id else "Not provided"),
                       "slot": slot, "status": "Booked", "channel": channel,
                       "date": today(), "chatId": chat_id}
            cur.execute("INSERT INTO bookings (id,token,name,phone,slot,status,channel,booking_date,chat_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                        (booking["id"], booking["token"], booking["name"], booking["phone"], slot, "Booked", channel, today(), chat_id))
    return booking


def update_booking(booking_id: str, status: str) -> dict | None:
    allowed = {"Booked", "Arrived", "Serving", "Completed", "Missed", "Cancelled"}
    if status not in allowed:
        raise ValueError("Invalid booking status")
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("UPDATE bookings SET status=%s WHERE id=%s RETURNING id,token,name,phone,slot,status,channel,booking_date,chat_id", (status, booking_id))
            row = cur.fetchone()
            return booking_dict(row) if row else None


def chat_bookings(chat_id: int) -> list[dict]:
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("SELECT id,token,name,phone,slot,status,channel,booking_date,chat_id FROM bookings WHERE chat_id=%s AND booking_date=%s AND status NOT IN ('Cancelled','Completed','Missed') ORDER BY slot", (chat_id, today()))
            return [booking_dict(row) for row in cur.fetchall()]


def cancel_chat_booking(chat_id: int, booking_token: str) -> dict | None:
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            cur.execute("UPDATE bookings SET status='Cancelled' WHERE chat_id=%s AND token=%s AND booking_date=%s AND status NOT IN ('Cancelled','Completed','Missed') RETURNING id,token,name,phone,slot,status,channel,booking_date,chat_id", (chat_id, booking_token.upper(), today()))
            row = cur.fetchone()
            return booking_dict(row) if row else None


def update_stock(payload: dict) -> list:
    with connect() as conn:
        ensure_schema(conn)
        with conn.cursor() as cur:
            for name, fields in payload.items():
                if name not in {"Rice", "Wheat", "Sugar"} or not isinstance(fields, dict):
                    continue
                cur.execute("UPDATE stock_items SET quantity=COALESCE(%s,quantity), status=COALESCE(%s,status), updated_at=now() WHERE name=%s",
                            (fields.get("quantity"), fields.get("status"), name))
            cur.execute("SELECT name,quantity,status FROM stock_items ORDER BY name")
            return [{"name": r[0], "quantity": r[1], "status": r[2]} for r in cur.fetchall()]


def token_value() -> str:
    return os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()


def telegram_call(method: str, payload: dict) -> dict:
    token = token_value()
    if not token:
        raise RuntimeError("TELEGRAM_BOT_TOKEN is not configured.")
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/{method}",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return json.loads(response.read())
    except urllib.error.HTTPError as error:
        # Never include the request URL in an error; it contains the bot token.
        raise RuntimeError(f"Telegram API {method} returned HTTP {error.code}.") from None
    except urllib.error.URLError:
        raise RuntimeError(f"Could not reach Telegram while calling {method}.") from None


def send_telegram(chat_id: int, text: str, keyboard: list | None = None) -> None:
    payload = {"chat_id": chat_id, "text": text}
    if keyboard is not None:
        payload["reply_markup"] = {"keyboard": keyboard, "resize_keyboard": True}
    telegram_call("sendMessage", payload)


def session_cookie(username: str, expires: int) -> str:
    secret = os.environ.get("SESSION_SECRET", "")
    value = f"{username}.{expires}"
    signature = hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()
    return f"{value}.{signature}"


def valid_session(cookie: str) -> bool:
    secret = os.environ.get("SESSION_SECRET", "")
    if not secret:
        return False
    try:
        username, expires_text, signature = cookie.rsplit(".", 2)
        expires = int(expires_text)
        expected = session_cookie(username, expires)
        return expires > int(datetime.now().timestamp()) and hmac.compare_digest(cookie, expected)
    except (ValueError, TypeError):
        return False


def authorized(headers) -> bool:
    cookie_header = headers.get("Cookie", "")
    cookies = dict(item.strip().split("=", 1) for item in cookie_header.split(";") if "=" in item)
    return valid_session(cookies.get("smartration_session", ""))
