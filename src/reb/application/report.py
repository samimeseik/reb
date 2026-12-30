"""Markdown evidence report (Arabic or English).

Rules carried from the ledger:
- every finding shows its grade, status and evidence ids;
- uncited claims appear only in a separate, clearly labelled conjecture section;
- unknowns and contradictions are listed, not smoothed over;
- non-transferable factors are listed so a rebuilt copy is not over-trusted.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from ..domain.grading import GRADE_ORDER, best
from ..domain.ledger import Ledger
from ..domain.models import ClaimStatus, Layer, Replicability, UnknownStatus
from .coverage import inspect_coverage, obligation_ledger

L = {
    "en": {
        "title": "Evidence file",
        "subject": "Organization",
        "mode": "Mode",
        "authorization": "Authorization basis",
        "profile": "Profile",
        "generated": "Generated",
        "disclaimer": (
            "This file states what the recorded evidence shows, with a grade for each finding. "
            "It is not an audit, a valuation, legal advice or a warranty. Anything not covered "
            "below is unknown, not absent."
        ),
        "how": "How to read grades",
        "grades": {
            "A": "record checked with its issuer, captured live, or independent third party",
            "B": "governing document, public record, or third party",
            "C": "record handed over by the organization itself",
            "D": "single testimony or public signal",
            "E": "analyst inference",
        },
        "status": {
            "triangulated": "triangulated (2+ independent sources)",
            "single_source": "single source (or sources under one control)",
            "contradicted": "contradicted",
            "disputed_weak": "disputed by weak evidence (still to resolve)",
            "conjecture": "conjecture (no evidence)",
        },
        "coverage": "Coverage by layer",
        "layer": "Layer",
        "claims": "Claims",
        "best": "Best grade",
        "unknowns": "Open unknowns",
        "no_evidence": "no evidence",
        "checklist": "Profile checklist",
        "item": "Item",
        "required": "Required",
        "state": "State",
        "states": {
            "met": "answered at the required grade (not a judgement)",
            "below_required": "below required grade",
            "contradicted": "contradicted",
            "disputed": "disputed by weak evidence",
            "not_covered": "not covered",
        },
        "findings": "Findings",
        "contradictions": "Contradictions (stated vs enacted)",
        "open_unknowns": "Open unknowns",
        "probe": "next probe",
        "resolved": "Resolved unknowns",
        "retractions": "Retracted evidence",
        "retracted": "retracted",
        "affected": "claims affected",
        "reopened": "unknowns reopened",
        "needs": "needs",
        "conjecture": "Conjecture — not supported by recorded evidence",
        "industry_prior": "relies on industry norms, not this organization",
        "transfer": "Replicability",
        "replicability": {
            "codifiable": "codifiable (can be written down and taught)",
            "needs_capability": "needs a capability to be built",
            "needs_asset": "needs an asset (licence, location, capital, equipment)",
            "non_transferable": "non-transferable (relationships, timing, founder, history)",
        },
        "obligations": "Reconstruction obligations",
        "obligation_status": {"ready": "ready", "open": "open", "failed": "failed", "unknown": "unknown"},
        "sources": "Sources ingested",
        "facts": "{n} fact(s) recorded",
        "annex": "Evidence annex",
        "source": "Source",
        "custody": "custody",
        "location": "location",
        "limits": "limitations",
        "none": "None recorded.",
    },
    "ar": {
        "title": "ملف الأدلة",
        "subject": "المنشأة",
        "mode": "وضع التحليل",
        "authorization": "أساس التفويض",
        "profile": "ملف التشغيل",
        "generated": "تاريخ الإصدار",
        "disclaimer": (
            "يعرض هذا الملف ما تُظهره الأدلة المسجّلة، مع درجة لكل نتيجة. "
            "وهو ليس تدقيقاً ولا تقييماً ولا استشارة قانونية ولا ضماناً. "
            "كل ما لم يُغطَّ أدناه مجهول، وليس غير موجود."
        ),
        "how": "كيف تُقرأ الدرجات",
        "grades": {
            "A": "سجل جرى التحقق منه لدى الجهة المُصدِرة، أو التُقط مباشرة، أو من طرف ثالث مستقل",
            "B": "وثيقة حاكمة أو سجل عام أو طرف ثالث",
            "C": "سجل سلّمته المنشأة نفسها",
            "D": "شهادة شخص واحد أو مؤشر عام",
            "E": "استنتاج المحلل",
        },
        "status": {
            "triangulated": "مثلَّث (مصدران مستقلان أو أكثر)",
            "single_source": "مصدر واحد (أو مصادر تحت جهة واحدة)",
            "contradicted": "متعارض",
            "disputed_weak": "معترَض عليه بدليل ضعيف (يحتاج حسماً)",
            "conjecture": "تخمين (بلا دليل)",
        },
        "coverage": "التغطية حسب الطبقة",
        "layer": "الطبقة",
        "claims": "الادعاءات",
        "best": "أفضل درجة",
        "unknowns": "مجهولات مفتوحة",
        "no_evidence": "لا أدلة",
        "checklist": "قائمة ملف التشغيل",
        "item": "البند",
        "required": "المطلوب",
        "state": "الحالة",
        "states": {
            "met": "مُجاب بالدرجة المطلوبة (ليس حكماً)",
            "below_required": "أقل من الدرجة المطلوبة",
            "contradicted": "متعارض",
            "disputed": "معترَض عليه بدليل ضعيف",
            "not_covered": "غير مغطّى",
        },
        "findings": "النتائج",
        "contradictions": "التعارضات (المُعلَن مقابل الفعلي)",
        "open_unknowns": "المجهولات المفتوحة",
        "probe": "الخطوة التالية",
        "resolved": "مجهولات حُسمت",
        "retractions": "أدلة سُحبت",
        "retracted": "مسحوب",
        "affected": "ادعاءات تأثرت",
        "reopened": "مجهولات أُعيد فتحها",
        "needs": "يحتاج",
        "conjecture": "تخمين: غير مدعوم بأدلة مسجّلة",
        "industry_prior": "يعتمد على أعراف القطاع لا على هذه المنشأة",
        "transfer": "قابلية النسخ",
        "replicability": {
            "codifiable": "قابل للتدوين (يمكن كتابته وتعليمه)",
            "needs_capability": "يحتاج بناء قدرة",
            "needs_asset": "يحتاج أصلاً (رخصة، موقع، رأس مال، معدات)",
            "non_transferable": "غير قابل للنقل (علاقات، توقيت، المؤسس، تاريخ)",
        },
        "obligations": "التزامات إعادة البناء",
        "obligation_status": {"ready": "جاهز", "open": "مفتوح", "failed": "فشل", "unknown": "مجهول"},
        "sources": "المصادر المُدخلة",
        "facts": "الوقائع المسجّلة: {n}",
        "annex": "ملحق الأدلة",
        "source": "المصدر",
        "custody": "الحيازة",
        "location": "الموضع",
        "limits": "القيود",
        "none": "لا شيء مسجّل.",
    },
}

LAYER_AR = {
    "strategy": "الاستراتيجية",
    "revenue": "الإيراد والتسعير",
    "customer": "رحلة العميل",
    "operations": "العمليات",
    "equipment": "المكائن وخطوط الإنتاج",
    "systems": "الأنظمة والبيانات",
    "people": "الناس والتوظيف",
    "supply": "التوريد",
    "finance": "المالية والتكاليف",
    "regulation": "التراخيص والوضع القانوني",
    "culture": "الثقافة والمعرفة الضمنية",
}


# The engine explains obligations in English; the Arabic report says the same in Arabic.
_REASONS_AR = [
    (r"no evidence recorded for this item", "لا دليل مسجّلاً لهذا البند"),
    (r"verifier '(.+)' failed", r"فشل التحقق من نوع \1"),
    (r"missing owner \(accountable role\)", "ينقصه مالك (دور مسؤول)"),
    (r"missing case evidence: (.+)", r"تنقصه أدلة الحالات: \1"),
    (r"case evidence below grade (\w): (.+)", r"أدلة حالات أقل من الدرجة \1: \2"),
    (r"the same evidence is cited for different cases: (.+)", r"الدليل نفسه مستشهد به لحالات مختلفة: \1"),
    (r"missing passing verifier", "ينقصه تحقق ناجح"),
    (r"verifier result not recorded: .+", "نتيجة التحقق غير مسجّلة: سجّلها بالأمر reb verify"),
    (r"verifier '(.+)' is too weak for evidence of authority '(.+)'", r"التحقق من نوع \1 أضعف من أدلة بسلطة \2"),
    (r"verifier cites no evidence independent of the case evidence \(circular\)",
     "التحقق لا يستند إلى دليل مستقل عن أدلة الحالات (دائري)"),
    (r"contradicted claims on this item", "في هذا البند ادعاءات متعارضة"),
    (r"claims on this item are disputed by weak evidence; resolve the dispute",
     "في هذا البند ادعاءات معترَض عليها بدليل ضعيف، ويلزم حسمها"),
    (r"open unknowns on this item, or blocking/contradicted on its layer: (.+)",
     r"مجهولات مفتوحة في هذا البند، أو حاجبة أو متعارضة في طبقته: \1"),
]


# Questions and next steps that REB itself writes into the ledger.
_QUESTIONS_AR = [
    (r"Why does the stated (.+) \((\S+) ?(.*?) ?\) differ from the enacted .+ \((\S+) ?.*?\)\?",
     r"لماذا يختلف المُعلَن عن الفعلي في \1؟ المُعلَن: \2 \3، والفعلي: \4 \3"),
    (r"Extend the record period and re-measure\.", "وسّع فترة السجلات وأعد القياس."),
    (r"Is source (\w+) copied from source (\w+)\? Most of the text of one appears in the other\.",
     r"هل المصدر \1 منقول عن المصدر \2؟ معظم نص أحدهما موجود في الآخر."),
    (r"If it is a copy, re-ingest (\w+) with upstream_ids=\[(\w+)\]\.",
     r"إن كان منقولاً فأعد إدخال \1 مع upstream_ids=[\2]."),
]
_UNITS_AR = {" days": " يوم", " %": "%"}
_CASES_AR = {"happy_path": "يوم عادي", "exception_rework": "خطأ وإعادة عمل", "peak_load": "وقت الذروة",
             "staff_absence": "غياب الشخص الأساسي", "supplier_failure": "مورد لم يسلّم"}




_ENGINE_FACTS_AR = [
    (
        r"Process discovered from (\d+) cases / (\d+) events: median cycle time ([\d.]+)h \(p90 ([\d.]+)h\); "
        r"most common path (.+) \((\d+) cases\); (\d+) cases with rework\.",
        r"اكتُشفت العملية من \1 حالة / \2 حدثاً: وسيط زمن الدورة \3 ساعة (المئوي 90: \4 ساعة)؛ "
        r"المسار الأكثر شيوعاً \5 (\6 حالة)؛ \7 حالة فيها إعادة عمل.",
    ),
    (
        r"(\d+) sales invoices, (\d+) counterparties, total ([\d.]+) (\w+); "
        r"largest counterparty share ([\d.]+); HHI (\d+)\.",
        r"\1 فاتورة مبيعات، و\2 طرف مقابل، بإجمالي \3 \4؛ حصة أكبر طرف مقابل \5؛ مؤشر التركّز HHI \6.",
    ),
    (
        r"Table with (\d+) rows and (\d+) columns: (.+)\.",
        r"جدول من \1 صفاً و\2 عموداً: \3.",
    ),
    (
        r"Sheet '(.+?)': table with (\d+) rows and (\d+) columns: (.+)\.",
        r"الورقة '\1': جدول من \2 صفاً و\3 عموداً: \4.",
    ),
    (
        r"(\d+) messages from (\d+) participants\.",
        r"\1 رسالة من \2 مشاركاً.",
    ),
]

_ENGINE_LIMITS_AR = [
    (
        r"Only activities recorded in this export appear; off-system work is invisible\.",
        "لا تظهر إلا الأنشطة المسجّلة في هذا التصدير؛ أما العمل خارج النظام فغير مرئي.",
    ),
    (
        r"Covers only the invoices ingested; missing months or off-book sales are not represented\.",
        "يغطي الفواتير المُدخَلة فقط؛ ولا تظهر الأشهر المفقودة أو المبيعات خارج الدفاتر.",
    ),
    (
        r"Counterparties are identified by tax id\. Check related parties separately\.",
        "يُعرَّف الأطراف المقابلون بالرقم الضريبي؛ تحقّق من الأطراف ذات العلاقة بشكل منفصل.",
    ),
    (
        r"Chart sheets were not read: (.+)\.",
        r"لم تُقرأ أوراق المخططات: \1.",
    ),
]


def _translate_engine_text(text: str, lang: str, patterns: list[tuple[str, str]]) -> str:
    if lang == "ar":
        for pattern, arabic in patterns:
            if re.fullmatch(pattern, text):
                return re.sub(pattern, arabic, text)
    return text


def _reason(text: str, lang: str) -> str:
    if lang == "ar":
        for pattern, arabic in _REASONS_AR:
            if re.fullmatch(pattern, text):
                text = re.sub(pattern, arabic, text)
                return re.sub("|".join(_CASES_AR), lambda m: _CASES_AR[m.group()], text)
    return text


def _question(text: str, lang: str) -> str:
    if lang == "ar":
        for pattern, arabic in _QUESTIONS_AR:
            if re.fullmatch(pattern, text):
                text = re.sub(pattern, arabic, text)
                for unit, name in _UNITS_AR.items():
                    text = text.replace(unit, name)
                return text
    return text


def _layer(name: str, lang: str) -> str:
    return LAYER_AR.get(name, name) if lang == "ar" else name


def render_report(ledger: Ledger, *, language: str | None = None, profile: str | None = None) -> str:
    lang = language or ledger.engagement.language
    lang = lang if lang in L else "en"
    t = L[lang]
    eng = ledger.engagement
    ledger.reevaluate()
    cov = inspect_coverage(ledger, profile)
    claims = list(ledger.data.claims.values())
    out: list[str] = []
    w = out.append

    w(f"# {t['title']}: {eng.subject}\n")
    w(f"- **{t['subject']}:** {eng.subject}")
    w(f"- **{t['mode']}:** {eng.mode.value}")
    if eng.authorization:
        w(f"- **{t['authorization']}:** {eng.authorization}")
    if cov.get("profile"):
        w(f"- **{t['profile']}:** {cov['profile']}")
    w(f"- **{t['generated']}:** {datetime.now(timezone.utc).date().isoformat()}\n")
    w(f"> {t['disclaimer']}\n")

    w(f"## {t['how']}\n")
    for g in GRADE_ORDER:
        w(f"- **{g.value}**: {t['grades'][g.value]}")
    w("")

    w(f"## {t['coverage']}\n")
    w(f"| {t['layer']} | {t['claims']} | {t['best']} | {t['unknowns']} |")
    w("|---|---|---|---|")
    for row in cov["layers"]:
        best = row["best_grade"] or f"— ({t['no_evidence']})"
        w(f"| {_layer(row['layer'], lang)} | {row['claims']} | {best} | {row['open_unknowns']} |")
    w("")

    if cov.get("items"):
        w(f"## {t['checklist']}\n")
        w(f"| {t['item']} | {t['required']} | {t['best']} | {t['state']} |")
        w("|---|---|---|---|")
        for it in cov["items"]:
            q = it["question_ar"] if lang == "ar" and it["question_ar"] else it["question"]
            w(f"| {q} | {it['required_grade']} | {it['best_grade'] or '—'} | {t['states'][it['state']]} |")
        w("")

    w(f"## {t['findings']}\n")
    supported = [c for c in claims if c.status in (ClaimStatus.TRIANGULATED, ClaimStatus.SINGLE_SOURCE)]
    if not supported:
        w(t["none"] + "\n")
    for layer in Layer:
        group = sorted(
            (c for c in supported if c.layer == layer),
            key=lambda c: GRADE_ORDER.index(c.grade) if c.grade else 9,
        )
        if not group:
            continue
        w(f"### {_layer(layer.value, lang)}\n")
        for c in group:
            refs = ", ".join(f"`{e}`" for e in c.evidence_ids)
            extra = f" · _{t['industry_prior']}_" if c.industry_prior else ""
            w(f"- **[{c.grade.value if c.grade else '?'}]** {c.statement} — {t['status'][c.status.value]} · {refs}{extra}")
        w("")

    w(f"## {t['contradictions']}\n")
    contra = [c for c in claims if c.status in (ClaimStatus.CONTRADICTED, ClaimStatus.DISPUTED_WEAK)]
    contra_unk = [u for u in ledger.data.unknowns.values() if u.status == UnknownStatus.CONTRADICTED]
    if not contra and not contra_unk:
        w(t["none"] + "\n")
    live = ledger.live_evidence

    def _side(ids: list[str]) -> str:
        grades = [live[e].grade for e in ids if e in live]
        top = f"[{best(grades).value}] " if grades else ""
        return top + ", ".join(f"`{e}`" for e in ids)

    for c in contra:
        w(f"- {c.statement} — {_side(c.evidence_ids)} ⟂ {_side(c.contradicting_evidence_ids)}"
          f" · {t['status'][c.status.value]}")
    for u in contra_unk:
        probe = f" · {t['probe']}: {_question(u.recommended_probes[0], lang)}" if u.recommended_probes else ""
        w(f"- {_question(u.question, lang)} (`{u.id}`){probe}")
    w("")

    w(f"## {t['open_unknowns']}\n")
    open_unk = [
        u
        for u in ledger.data.unknowns.values()
        if u.status in (UnknownStatus.OPEN, UnknownStatus.INVESTIGATING, UnknownStatus.BLOCKED)
    ]
    if not open_unk:
        w(t["none"] + "\n")
    for u in open_unk:
        needs = f" · {t['needs']}: {u.required_authority.value}" if u.required_authority else ""
        probe = f" · {t['probe']}: {_question(u.recommended_probes[0], lang)}" if u.recommended_probes else ""
        w(f"- {_question(u.question, lang)} (`{u.id}`, {u.status.value}){needs}{probe}")
    w("")

    resolved = [u for u in ledger.data.unknowns.values() if u.status == UnknownStatus.RESOLVED and u.resolution]
    if resolved:
        w(f"## {t['resolved']}\n")
        for u in resolved:
            refs = ", ".join(f"`{e}`" for e in u.resolution.evidence_ids)
            note = f" · {u.resolution.note}" if u.resolution.note else ""
            w(f"- {u.question} → **{u.resolution.kind}** {refs}{note}")
        w("")

    retracted = sorted((e for e in ledger.data.evidence.values() if e.retracted), key=lambda e: e.retracted.at)
    if retracted:
        w(f"## {t['retractions']}\n")
        for ev in retracted:
            r = ev.retracted
            extra = []
            if r.affected_claims:
                extra.append(f"{t['affected']}: " + ", ".join(f"`{c}`" for c in r.affected_claims))
            if r.reopened_unknowns:
                extra.append(f"{t['reopened']}: " + ", ".join(f"`{u}`" for u in r.reopened_unknowns))
            tail = f" · {' · '.join(extra)}" if extra else ""
            w(f"- `{ev.id}` ~~{ev.fact}~~ — {r.reason} ({r.at[:10]}){tail}")
        w("")

    conj = [c for c in claims if c.status == ClaimStatus.CONJECTURE]
    if conj:
        w(f"## {t['conjecture']}\n")
        for c in conj:
            w(f"- ⚠ {c.statement}")
        w("")

    repl = [c for c in claims if c.replicability != Replicability.UNASSESSED]
    if repl:
        w(f"## {t['transfer']}\n")
        for kind in (Replicability.NON_TRANSFERABLE, Replicability.NEEDS_ASSET, Replicability.NEEDS_CAPABILITY, Replicability.CODIFIABLE):
            group = [c for c in repl if c.replicability == kind]
            if group:
                w(f"**{t['replicability'][kind.value]}**\n")
                for c in group:
                    w(f"- {c.statement}")
                w("")

    if cov.get("profile"):
        try:
            obl = obligation_ledger(ledger, profile)
        except Exception:
            obl = None
        if obl and obl["obligations"]:
            w(f"## {t['obligations']}\n")
            status = t["obligation_status"]
            separator = "، " if lang == "ar" else ", "
            w(f"**{status[obl['overall']]}** · {separator.join(f'{status[k]}: {n}' for k, n in obl['summary'].items())}\n")
            for o in obl["obligations"]:
                reasons = ("؛ " if lang == "ar" else "; ").join(_reason(r, lang) for r in o["reasons"])
                w(f"- `{o['item']}` — **{status[o['status']]}**{(' — ' + reasons) if reasons else ''}")
            w("")

    w(f"## {t['sources']}\n")
    if not ledger.data.sources:
        w(t["none"])
    for src in ledger.data.sources.values():
        count = sum(1 for e in live.values() if e.source_id == src.id)
        w(f"- `{src.id}` {src.title} — {src.kind.value} · {t['custody']}: {src.custody.value} · {t['facts'].format(n=count)}")
    w("")

    w(f"## {t['annex']}\n")
    cited = {e for c in claims for e in (*c.evidence_ids, *c.contradicting_evidence_ids)}
    cited |= {e for u in ledger.data.unknowns.values() for e in (*u.supporting_evidence_ids, *u.contradicting_evidence_ids)}
    for eid in sorted(cited):
        ev = ledger.data.evidence.get(eid)
        if not ev:
            continue
        src = ledger.data.sources.get(ev.source_id)
        loc = f" · {t['location']}: {ev.location}" if ev.location else ""
        lim_items = [_translate_engine_text(x, lang, _ENGINE_LIMITS_AR) for x in ev.limitations]
        lim_sep = "؛ " if lang == "ar" else "; "
        lim = f" · {t['limits']}: {lim_sep.join(lim_items)}" if ev.limitations else ""
        src_txt = f"{src.title} ({t['custody']}: {src.custody.value})" if src else ev.source_id
        mark = f" **({t['retracted']})**" if ev.retracted else ""
        quoted = f" · «{ev.quote}»" if ev.quote else ""
        fact_text = _translate_engine_text(ev.fact, lang, _ENGINE_FACTS_AR)
        w(f"- `{ev.id}` **[{ev.grade.value}]**{mark} {fact_text}{quoted} — {t['source']}: {src_txt}, {ev.authority.value}{loc}{lim}")
    w("")
    body = "\n".join(out)
    # GitHub and most Markdown viewers honour dir="rtl" on a wrapping block.
    return f'<div dir="rtl">\n\n{body}\n\n</div>\n' if lang == "ar" else body
