from html import escape
from zoneinfo import ZoneInfo

from .compliance import IMAGE_CREDIT, ai_meta_html, ai_notice
from .models import Briefing, BriefingEvent

KIND_LABEL = {"fact": "Γεγονός", "estimate": "Εκτίμηση", "commentary": "Σχολιασμός"}
IMP_LABEL = {"high": "Υψηλή", "medium": "Μέτρια", "low": "Χαμηλή"}

CSS = """
body{font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;max-width:860px;margin:2rem auto;padding:0 1rem;color:#1b2333;line-height:1.55}
h1{color:#0f2a4a;margin-bottom:.2rem} .meta{color:#5b6475;font-size:.9rem}
h2{border-bottom:2px solid #c9a227;padding-bottom:.3rem;color:#0f2a4a;margin-top:2.2rem}
.ev{border:1px solid #dde2ea;border-radius:10px;padding:1rem 1.2rem;margin:1rem 0}
.ev h3{margin:.2rem 0 .5rem}
.tag{display:inline-block;font-size:.75rem;padding:.1rem .5rem;border-radius:99px;margin-right:.3rem;background:#eef1f6}
.imp-high{background:#fbe3e3;color:#8a1c1c}.imp-medium{background:#fff3d6;color:#7a5a00}
.k-fact{background:#e3f1e6;color:#1d5b2a}.k-estimate{background:#fff3d6;color:#7a5a00}.k-commentary{background:#ece6f7;color:#4b2e83}
ul{padding-left:1.1rem} .sub{font-weight:600;margin:.8rem 0 .2rem}
.src a{color:#0f4c9c} .src li{margin:.15rem 0}
.ev figure{margin:.6rem 0}.ev figure img{width:100%;max-height:340px;object-fit:cover;border-radius:8px;background:#eef1f6}
.ev figcaption{font-size:.75rem;color:#5b6475}
.share{background:#f7f8fa;border-radius:8px;padding:.6rem .8rem;margin-top:.8rem}
.share textarea{width:100%;min-height:5rem;font:inherit;font-size:.85rem;margin:.3rem 0}
.share a,.share button{font-size:.8rem;margin-right:.4rem}
@media print{.share{display:none}body{margin:0 auto}a{color:inherit}}
.ai{border-left:4px solid #c9a227;background:#fbf6e6;padding:.6rem .9rem;border-radius:6px;font-size:.88rem;margin:1rem 0}
"""

JS = """
function copyAndOpen(id,url){const t=document.getElementById(id);navigator.clipboard.writeText(t.value).finally(()=>window.open(url,'_blank','noopener'))}
"""

PRINT_JS = "addEventListener('load',()=>setTimeout(print,300));"


def _ts(dt, tz) -> str:
    return dt.astimezone(ZoneInfo(tz)).strftime("%d/%m/%Y %H:%M")


def _share(ev: BriefingEvent, key: str) -> str:
    if not ev.share:
        return ""
    out = ['<details class="share"><summary>Κοινοποίηση</summary>']
    for p, label in (("linkedin", "LinkedIn"), ("facebook", "Facebook"), ("x", "X")):
        tid = f"{key}-{p}"
        text = getattr(ev.share.posts, p)
        url = ev.share.intents[p]
        out.append(
            f'<div><strong>{label}</strong><textarea id="{tid}">{escape(text)}</textarea>'
            f"<button onclick=\"copyAndOpen('{tid}','{escape(url)}')\">Αντιγραφή και άνοιγμα {label}</button></div>"
        )
    out.append(f'<div class="meta">Link στο post: {escape(ev.share.url)}</div></details>')
    return "".join(out)


def render_html(
    b: Briefing, tz: str = "Europe/Athens", *, for_email: bool = False, app_url: str | None = None, auto_print: bool = False,
) -> str:
    """for_email: no script and no share boxes (mail clients strip JS); app_url adds an "open in Nima" link.
    auto_print: open the print dialog on load (the browser's Save as PDF)."""
    parts = [
        f"<!DOCTYPE html><html lang='el'><head><meta charset='utf-8'><title>{escape(b.title)}</title>"
        f"{ai_meta_html(b.llm_model, b.title, b.created_at.isoformat(), json_ld=not for_email)}"
        f"<style>{CSS}</style>" + ("" if for_email else f"<script>{JS}{PRINT_JS if auto_print else ''}</script>") + "</head><body>",
        f"<h1>{escape(b.title)}</h1>",
        f"<div class='meta'>Περίοδος {_ts(b.period_from, tz)} - {_ts(b.period_to, tz)} · "
        f"{b.stats.articles_count} άρθρα · {b.stats.events_count} γεγονότα · {b.stats.sources_count} πηγές · "
        f"AI: {escape(b.llm_model)}</div>",
        f"<p class='ai' role='note'><strong>Περιεχόμενο τεχνητής νοημοσύνης.</strong> {escape(ai_notice(b.llm_model))}</p>",
    ]
    for si, sec in enumerate(b.sections):
        parts.append(f"<h2>{escape(sec.topic_name)}</h2>")
        for ei, ev in enumerate(sec.events):
            s = ev.synthesis
            names = {r.article_id: r for r in ev.sources}
            num = {r.article_id: n for n, r in enumerate(ev.sources, start=1)}

            def cites(ids):
                return " ".join(
                    f"<a href='{escape(names[i].url)}' target='_blank' rel='noopener'>[{num[i]}]</a>"
                    for i in ids
                    if i in names
                )

            devs = "".join(
                f"<li><span class='tag k-{d.kind}'>{KIND_LABEL[d.kind]}</span>{escape(d.text)} {cites(d.article_ids)}</li>"
                for d in s.key_developments
            )
            lists = ""
            if s.common_points:
                lists += "<div class='sub'>Κοινά σημεία</div><ul>" + "".join(f"<li>{escape(x)}</li>" for x in s.common_points) + "</ul>"
            if s.differences_between_sources:
                lists += "<div class='sub'>Διαφορές μεταξύ πηγών</div><ul>" + "".join(
                    f"<li>{escape(x)}</li>" for x in s.differences_between_sources
                ) + "</ul>"
            srcs = "".join(
                f"<li>[{num[r.article_id]}] {escape(r.source_name)} · {_ts(r.published_at, tz)} · "
                f"<a href='{escape(r.url)}' target='_blank' rel='noopener'>{escape(r.title)}</a></li>"
                for r in ev.sources
            )
            img = ""
            if ev.image:
                img = (
                    f"<figure><a href='{escape(ev.image.url)}' target='_blank' rel='noopener'>"
                    f"<img src='{escape(ev.image.image_url)}' alt='' loading='lazy' referrerpolicy='no-referrer'></a>"
                    f"<figcaption>{escape(IMAGE_CREDIT.format(source=ev.image.source_name))} · "
                    f"<a href='{escape(ev.image.url)}' target='_blank' rel='noopener'>πρωτότυπο άρθρο</a></figcaption></figure>"
                )
            parts.append(
                f"<div class='ev'><span class='tag imp-{s.importance}'>Σημασία: {IMP_LABEL[s.importance]}</span>"
                f"<span class='tag'>Ανεξάρτητες πηγές: {ev.independent_sources}</span>"
                f"<h3>{escape(s.title)}</h3>{img}<p>{escape(s.summary)}</p>"
                f"<div class='sub'>Εξελίξεις</div><ul>{devs}</ul>{lists}"
                f"<div class='sub'>Ανάλυση</div><p>{escape(s.analysis)}</p>"
                f"<div class='sub'>Εκτίμηση (ΤΝ)</div><p><em>{escape(s.assessment)}</em></p>"
                f"<div class='sub'>Πηγές</div><ul class='src'>{srcs}</ul>"
                f"{'' if for_email else _share(ev, f'e{si}-{ei}')}</div>"
            )
    if b.errors:
        parts.append("<h2>Σφάλματα</h2><ul>" + "".join(f"<li>{escape(e)}</li>" for e in b.errors) + "</ul>")
    if app_url:
        parts.insert(3, f"<p class='meta'><a href='{escape(app_url)}'>Άνοιγμα στο Nima</a></p>")
    if for_email:
        parts.append("<p class='meta'>Λαμβάνεις αυτό το email επειδή ενεργοποίησες τα briefings με email στο Nima.</p>")
    parts.append("</body></html>")
    return "".join(parts)


def _md(text: str) -> str:
    # keep model text from turning into Markdown structure
    return text.replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("*", "\\*").replace("_", "\\_")


def render_markdown(b: Briefing, tz: str = "Europe/Athens") -> str:
    """Markdown export; links come from the stored sources, never from model text."""
    out = [
        f"# {_md(b.title)}",
        "",
        f"Περίοδος {_ts(b.period_from, tz)} - {_ts(b.period_to, tz)} · {b.stats.articles_count} άρθρα · "
        f"{b.stats.events_count} γεγονότα · {b.stats.sources_count} πηγές · AI: {b.llm_model}",
        "",
        f"> **Περιεχόμενο τεχνητής νοημοσύνης.** {ai_notice(b.llm_model)}",
    ]
    for sec in b.sections:
        out += ["", f"## {_md(sec.topic_name)}"]
        for ev in sec.events:
            s = ev.synthesis
            num = {r.article_id: n for n, r in enumerate(ev.sources, start=1)}

            def cites(ids):
                return " ".join(f"[[{num[i]}]](<{ev.sources[num[i] - 1].url}>)" for i in ids if i in num)

            out += ["", f"### {_md(s.title)}", "",
                    f"Σημασία: {IMP_LABEL[s.importance]} · Ανεξάρτητες πηγές: {ev.independent_sources}", "", _md(s.summary)]
            if s.key_developments:
                out += ["", "**Εξελίξεις**", ""]
                out += [f"- *{KIND_LABEL[d.kind]}:* {_md(d.text)} {cites(d.article_ids)}".rstrip() for d in s.key_developments]
            if s.common_points:
                out += ["", "**Κοινά σημεία**", ""] + [f"- {_md(x)}" for x in s.common_points]
            if s.differences_between_sources:
                out += ["", "**Διαφορές μεταξύ πηγών**", ""] + [f"- {_md(x)}" for x in s.differences_between_sources]
            if s.analysis:
                out += ["", "**Ανάλυση**", "", _md(s.analysis)]
            if s.assessment:
                out += ["", "**Εκτίμηση (ΤΝ)**", "", f"*{_md(s.assessment)}*"]
            out += ["", "**Πηγές**", ""]
            out += [f"{n}. {_md(r.source_name)} · {_ts(r.published_at, tz)} · [{_md(r.title)}](<{r.url}>)"
                    for n, r in enumerate(ev.sources, start=1)]
    return "\n".join(out) + "\n"
