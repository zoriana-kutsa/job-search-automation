import email
import html
import imaplib
import os
import re
from datetime import date, timedelta
from email.header import decode_header, make_header

from dotenv import load_dotenv

load_dotenv()

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

SENDERS = ["linkedin.com", "pracuj.pl", "justjoin.it"]


def decode(value):
    try:
        return str(make_header(decode_header(value or "")))
    except Exception:
        return str(value or "")


def html_to_text(raw):
    raw = re.sub(r"(?is)<(script|style).*?</\1>", " ", raw)
    raw = re.sub(r'(?is)<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', r" \2 [\1] ", raw)
    raw = re.sub(r"<[^>]+>", " ", raw)
    raw = html.unescape(raw)
    return re.sub(r"\s+", " ", raw)


def get_text(msg):
    plain, html_parts = [], []
    for part in msg.walk():
        ctype = part.get_content_type()
        if ctype not in ("text/plain", "text/html"):
            continue
        payload = part.get_payload(decode=True)
        if not payload:
            continue
        text = payload.decode(part.get_content_charset() or "utf-8", "ignore")
        if ctype == "text/html":
            html_parts.append(html_to_text(text))
        else:
            plain.append(text)
    plain_text = "\n".join(plain)
    html_text = "\n".join(html_parts)
    if html_text.count("http") > plain_text.count("http"):
        return html_text
    return plain_text or html_text


def fetch_email_texts(days=4, limit=40):
    d = date.today() - timedelta(days=days)
    since = f"{d.day:02d}-{MONTHS[d.month - 1]}-{d.year}"
    mail = imaplib.IMAP4_SSL("imap.gmail.com")
    mail.login(os.getenv("GMAIL_ADDRESS"), os.getenv("GMAIL_APP_PASSWORD"))
    mail.select("INBOX", readonly=True)
    ids = set()
    for sender in SENDERS:
        _, data = mail.search(None, f'(SINCE "{since}" FROM "{sender}")')
        ids.update(data[0].split())
    ids = sorted(ids, key=int)
    print(f"Emails from job sites: {len(ids)}, reading last {min(len(ids), limit)}")
    texts = []
    for num in ids[-limit:]:
        _, msg_data = mail.fetch(num, "(BODY.PEEK[])")
        msg = email.message_from_bytes(msg_data[0][1])
        text = get_text(msg)
        found = re.search(r"@([\w.-]+)", decode(msg.get("From")))
        domain = found.group(1) if found else "unknown"
        print(f"Email from {domain} | links: {text.count('http')}")
        texts.append(text)
    mail.logout()
    return texts