"""A stand-in practice mail server for Mailroom. It keeps emails in a list and never really mails anything.

Run it:  uv run python practice_server.py
Stop it: Ctrl+C
"""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = 4000
EMAILS: list[dict[str, str]] = []
NEEDED = ["from", "to", "subject"]
KEYS: dict[str, tuple[object, str]] = {}
KEY_CHANGED = (
    "This idempotency key has been used with this HTTP method and endpoint within the last 24 hours, "
    "but the request body was modified and doesn't match the original request."
)


def last_event_for(to: str) -> str:
    if to.startswith("bounced@"):
        return "bounced"
    if to.startswith("complained@"):
        return "complained"
    return "delivered"


def find_email(email_id: str) -> dict[str, str] | None:
    for email in EMAILS:
        if email["id"] == email_id:
            return email
    return None


class PracticeServer(BaseHTTPRequestHandler):
    def answer(self, code: int, body: object) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def has_key(self) -> bool:
        return self.headers.get("Authorization", "").startswith("Bearer re_")

    def do_POST(self) -> None:
        if self.path != "/emails":
            self.answer(404, {"message": "Not found: " + self.path})
            return
        if not self.has_key():
            self.answer(401, {"message": "Missing API key"})
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            sent = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            self.answer(400, {"message": "The body is not JSON"})
            return
        if not isinstance(sent, dict):
            self.answer(422, {"message": "The body must be a JSON object"})
            return
        missing = [field for field in NEEDED if field not in sent]
        if missing != []:
            self.answer(422, {"message": "Missing: " + ", ".join(missing)})
            return
        key = self.headers.get("Idempotency-Key")
        if key is not None and (len(key) < 1 or len(key) > 256):
            self.answer(400, {"name": "invalid_idempotency_key", "message": "Idempotency keys must have between 1 and 256 characters."})
            return
        if key is not None and key in KEYS:
            first_body, first_id = KEYS[key]
            if first_body != sent:
                self.answer(409, {"name": "invalid_idempotent_request", "message": KEY_CHANGED})
                return
            self.answer(200, {"id": first_id})
            return
        email_id = "email-" + str(len(EMAILS) + 1)
        if key is not None:
            KEYS[key] = (sent, email_id)
        to = str(sent["to"])
        EMAILS.append(
            {
                "id": email_id,
                "from": str(sent["from"]),
                "to": to,
                "subject": str(sent["subject"]),
                "text": str(sent.get("text", "")),
                "last_event": last_event_for(to),
            }
        )
        self.answer(200, {"id": email_id})

    def do_GET(self) -> None:
        if self.path == "/emails":
            self.answer(200, {"object": "list", "data": EMAILS})
            return
        if self.path.startswith("/emails/"):
            email = find_email(self.path[len("/emails/"):])
            if email is None:
                self.answer(404, {"message": "No email with that id"})
                return
            self.answer(200, email)
            return
        self.answer(404, {"message": "Not found: " + self.path})


def main() -> None:
    server = HTTPServer(("127.0.0.1", PORT), PracticeServer)
    print("Practice server on http://localhost:" + str(PORT) + " (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopped")


if __name__ == "__main__":
    main()
