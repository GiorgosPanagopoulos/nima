import smtplib
import ssl
from collections.abc import Callable
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from .config import Settings
from .models import Briefing
from .render import render_html

KIND = {"fact": "Γεγονός", "estimate": "Εκτίμηση", "commentary": "Σχολιασμός"}

Sender = Callable[[EmailMessage], None]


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
            server.send_message(msg)

    return send
