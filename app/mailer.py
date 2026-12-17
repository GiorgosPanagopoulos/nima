import copy
import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage
from email.utils import formatdate, getaddresses, make_msgid

from .compliance import email_compliance, make_unsub_token, no_link_footer
from .config import Settings
from .models import Briefing
from .render import render_html

KIND = {"fact": "Γεγονός", "estimate": "Εκτίμηση", "commentary": "Σχολιασμός"}

Sender = Callable[[EmailMessage], None]

# Header marking transactional mail (login links): sent as is, without the briefing footer
TRANSACTIONAL = "X-Nima-Transactional"


class EmailNotConfigured(RuntimeError):
    pass


def briefing_url(b: Briefing, cfg: Settings) -> str | None:
    return f"{cfg.public_url.rstrip('/')}/briefings/{b.id}" if cfg.public_url else None


def render_text(b: Briefing, app_url: str | None = None) -> str:
    """Plain-text alternative: titles, summaries, labelled developments, numbered source links."""
    out = [b.title, f"{b.stats.events_count} γεγονότα · {b.stats.sources_count} πηγές", ""]
    if app_url:
        out += [f"Άνοιγμα στο Nima: {app_url}", ""]
    for sec in b.sections:
        out += [sec.topic_name.upper(), "=" * len(sec.topic_name), ""]
        for ev in sec.events:
            s = ev.synthesis
            num = {r.article_id: n for n, r in enumerate(ev.sources, start=1)}
            out += [f"■ {s.title}", s.summary]
            for d in s.key_developments:
                refs = "".join(f"[{num[i]}]" for i in d.article_ids if i in num)
                out.append(f"  - {KIND[d.kind]}: {d.text} {refs}".rstrip())
            out += [f"  [{num[r.article_id]}] {r.source_name}: {r.url}" for r in ev.sources]
            out.append("")
    return "\n".join(out)


def build_message(b: Briefing, to: list[str], cfg: Settings) -> EmailMessage:
    if not to:
        raise ValueError("no recipients")
    url = briefing_url(b, cfg)
    msg = EmailMessage()
    msg["Subject"] = f"Nima · {b.title}"
    msg["From"] = cfg.smtp_from or cfg.smtp_user
    msg["To"] = ", ".join(to)
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="nima.local")
    msg.set_content(render_text(b, url))
    msg.add_alternative(render_html(b, cfg.timezone, for_email=True, app_url=url), subtype="html")
    return msg


def per_recipient(msg: EmailMessage, cfg: Settings) -> list[EmailMessage]:
    """One copy per recipient (recipients don't see each other), each with a privacy footer and,
    when public_url is set, a one-click unsubscribe link (GDPR Art. 21, RFC 8058)."""
    if msg.get(TRANSACTIONAL):
        m = copy.deepcopy(msg)
        del m[TRANSACTIONAL]
        return [m]
    to = [a for _, a in getaddresses([msg.get("To", "")]) if a]
    base = cfg.public_url.rstrip("/")
    out = []
    for addr in to:
        m = copy.deepcopy(msg)
        m.replace_header("To", addr)
        del m["Message-ID"]
        m["Message-ID"] = make_msgid(domain="nima.local")
        if base:
            headers, text, html = email_compliance(base, make_unsub_token(addr, cfg.unsub_secret), f"{base}/ai")
        else:
            headers, text, html = no_link_footer()
        for k, v in headers.items():
            m[k] = v
        for part in m.walk():
            ct = part.get_content_type()
            if part.is_multipart() or ct not in ("text/plain", "text/html"):
                continue
            body = part.get_content()
            if ct == "text/plain":
                body = f"{body.rstrip()}\n\n--\n{text}\n"
            else:
                body = body.replace("</body>", html + "</body>") if "</body>" in body else body + html
            part.set_content(body, subtype=ct.split("/")[1])
        out.append(m)
    return out


def smtp_sender(cfg: Settings) -> Sender:
    if not cfg.email_configured:
        raise EmailNotConfigured("SMTP is not configured (set SMTP_HOST and SMTP_FROM)")

    def send(msg: EmailMessage) -> None:
        ctx = ssl.create_default_context()
        if cfg.smtp_security == "ssl":
            server = smtplib.SMTP_SSL(cfg.smtp_host, cfg.smtp_port, context=ctx, timeout=30)
        else:
            server = smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=30)
        with server:
            if cfg.smtp_security == "starttls":
                server.starttls(context=ctx)
            if cfg.smtp_user:
                server.login(cfg.smtp_user, cfg.smtp_password)
            for m in per_recipient(msg, cfg):
                server.send_message(m)

    return send
