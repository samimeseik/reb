"""Reading files: chats, encodings, workbooks, Word documents and size limits."""

import zipfile

import pytest

from reb.application import analysis, report
from reb.application.ingest import ingest_file
from reb.domain.errors import RebError
from reb.providers import detect_kind, limits

TWO = "16.10.2026 09:15 - Zübeyde: hazır mı\n16.10.2026 09:20 - Ali Usta: evet\n"


def write(tmp_path, name, text, encoding="utf-8"):
    path = tmp_path / name
    path.write_bytes(text.encode(encoding))
    return path


@pytest.mark.parametrize("name, text", [
    ("notes.txt", TWO),
    ("notes.txt", "Uzun bir metin.\n" * 2000 + TWO),  # messages far beyond the first lines
    ("notes.txt", "[16/10/2026, 09:15:22] Ali: tek mesaj\n"),
    ("notes.txt", "[10/16/26, 9:15:22 AM] Ali: one message\n"),
    ("notes.txt", "16.10.2026 09:00 - Messages are end-to-end encrypted.\n16.10.2026 09:15 - Ali: tek mesaj\n"),
    ("WhatsApp Chat with Ali.txt", "16.10.2026 09:15 - Ali: tek mesaj\n"),
])
def test_short_and_late_chats_are_chats(ledger, tmp_path, name, text):
    path = write(tmp_path, name, text)
    assert detect_kind(path).value == "chat_export"
    with pytest.raises(RebError) as err:
        ingest_file(ledger, path, custody="subject_held", origin_party="owner")
    assert err.value.code == "consent_required"
    src = ingest_file(ledger, path, custody="subject_held", origin_party="owner", legal_basis="consent")["source"]
    assert "Zübeyde" not in ledger.source_text(src["id"])


@pytest.mark.parametrize("text", [
    "Toplantı notları\n16.10.2026 09:15 - Gündem: yeni makine\nKararlar aşağıda.\n",
    "Memo\n\nThe customer wrote:\n[16/10/2026, 09:15:22] Ali: hello\nWe answered by phone.\n",
    "2026-10-16 09:15:22 - INFO: started\n2026-10-16 09:15:23 - ERROR: disk full\n" * 5,
    "[INFO] main: started\n[WARN] main: slow\n[INFO] main: done\n",
    "[00:12] Interviewer: how long?\n[00:15] Usta: ten days\n[00:19] Interviewer: why?\n",
    "Ratio 3:4 - note: fine\nPrice: 10\nDate: 16.10.2026 09:15\n",
])
def test_ordinary_documents_are_not_chats(tmp_path, text):
    assert detect_kind(write(tmp_path, "notes.txt", text)).value == "document"


# ------------------------------------------------------------ encodings

TURKISH = "müşteri,ürün,şehir\nÖrnek İnşaat,dolap kapağı,Eskişehir\nGüneş Otel,çalışma masası,Muğla\n"
ARABIC = "العميل,المنتج,المدينة\nفندق النخيل,خزانة مطبخ,الرياض\nمطعم الواحة,طاولة طعام,الخرطوم\n"


@pytest.mark.parametrize("text, encoding", [(TURKISH, "cp1254"), (ARABIC, "cp1256")])
def test_windows_csv_is_read_and_the_guess_is_reported(ledger, tmp_path, text, encoding):
    res = ingest_file(ledger, write(tmp_path, "c.csv", text, encoding), custody="subject_held", origin_party="erp")
    assert text.splitlines()[1] in ledger.source_text(res["source"]["id"])
    assert res["source"]["encoding"] == encoding
    assert any(encoding in x for x in res["limitations"]) and any(encoding in x for x in res["evidence"][0]["limitations"])


def test_unclear_encoding_is_asked_for_not_guessed(ledger, tmp_path):
    from reb.cli import main

    path = write(tmp_path, "c.csv", "kod,ad\n1,şı\n2,üç\n", "cp1254")
    with pytest.raises(RebError) as err:
        ingest_file(ledger, path, custody="subject_held", origin_party="erp")
    assert err.value.code == "encoding_ambiguous" and "--encoding" in str(err.value)
    assert ledger.data.sources == {}
    ledger.save()
    assert main(["-w", str(ledger.workspace), "ingest", str(path), "--custody", "subject_held", "--origin", "erp",
                 "--encoding", "cp1254"]) == 0
    with pytest.raises(RebError) as err:
        ingest_file(ledger, write(tmp_path, "d.csv", TURKISH, "cp1254"), custody="subject_held", origin_party="erp",
                    encoding="utf-8")
    assert err.value.code == "wrong_encoding"


def test_utf16_and_bom_files_are_read(ledger, tmp_path):
    for name, encoding in (("a.csv", "utf-16"), ("b.csv", "utf-8-sig")):
        src = ingest_file(ledger, write(tmp_path, name, ARABIC + name, encoding), custody="subject_held",
                          origin_party="erp")["source"]
        assert ledger.source_text(src["id"]).startswith("العميل,")


def test_event_log_uses_the_encoding_chosen_at_ingest(ledger, tmp_path):
    path = write(tmp_path, "log.csv", "sipariş,adım,zaman\n1,kesim,2026-01-01 08:00\n1,boya,2026-01-02 08:00\n", "cp1254")
    src = ingest_file(ledger, path, custody="subject_held", origin_party="erp", kind="event_log")["source"]
    pm = analysis.analyze_event_log(ledger, src["id"], case_column="sipariş", activity_column="adım", time_column="zaman")
    assert pm["cases"] == 1


# ------------------------------------------------------------ workbooks


def workbook(path, sheets, hidden=()):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        for row in rows:
            ws.append(row)
        ws.sheet_state = "hidden" if title in hidden else "visible"
    wb.save(path)
    return path


def test_every_sheet_is_read_and_named(ledger, tmp_path):
    path = workbook(tmp_path / "b.xlsx", {
        "Summary": [["month", "total"], ["Jan", 5]],
        "Log": [["case", "step", "ts"], [1, "cut", "2026-01-01 08:00"], [1, "paint", "2026-01-02 08:00"]],
        "Old prices": [["item", "price"], ["door", 70]],
    }, hidden={"Old prices"})
    res = ingest_file(ledger, path, custody="subject_held", origin_party="erp", kind="event_log")
    text = ledger.source_text(res["source"]["id"])
    assert all(s in text for s in ("[sheet: Summary]", "[sheet: Log]", "[sheet: Old prices]", "paint", "door"))
    assert "'Old prices' (hidden)" in res["limitations"][0] and "'Log'" in res["limitations"][0]
    args = dict(case_column="case", activity_column="step", time_column="ts")
    with pytest.raises(RebError, match="Log"):
        analysis.analyze_event_log(ledger, res["source"]["id"], **args)
    assert analysis.analyze_event_log(ledger, res["source"]["id"], sheet="Log", **args)["cases"] == 1


def test_archives_that_expand_too_much_are_refused(ledger, tmp_path):
    for name, member in (("bomb.docx", "word/document.xml"), ("bomb.xlsx", "xl/worksheets/sheet1.xml")):
        with zipfile.ZipFile(tmp_path / name, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(member, b"0" * (limits.MAX_EXPANDED_BYTES + 1))
        assert (tmp_path / name).stat().st_size < 1_000_000
        with pytest.raises(RebError) as err:
            ingest_file(ledger, tmp_path / name, custody="subject_held", origin_party="x")
        assert err.value.code == "file_too_large"


def test_a_sheet_of_empty_cells_is_refused_quickly(ledger, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    wb.active["A1"] = "a"
    wb.active["XFD1048576"] = "far corner: 17 billion cells"
    wb.save(tmp_path / "sparse.xlsx")
    with pytest.raises(RebError) as err:
        ingest_file(ledger, tmp_path / "sparse.xlsx", custody="subject_held", origin_party="x")
    assert err.value.code == "file_too_large"


def docx(path, body):
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("word/document.xml", f'<?xml version="1.0"?><w:document {ns}><w:body>{body}</w:body></w:document>')
    return path


def test_word_text_is_unescaped_and_bad_files_are_reported(ledger, tmp_path):
    path = docx(tmp_path / "a.docx", '<w:p><w:pPr><w:tabs><w:tab w:val="left"/></w:tabs></w:pPr><w:r><w:t>Oak &amp; pine</w:t>'
                "<w:tab/><w:t>10</w:t></w:r></w:p><w:p><w:r><w:t>End</w:t></w:r></w:p>")
    src = ingest_file(ledger, path, custody="subject_held", origin_party="x")["source"]
    assert ledger.source_text(src["id"]) == "Oak & pine\t10\nEnd"
    for name, content in (("b.docx", b"not a zip"), ("c.docx", docx(tmp_path / "t.docx", "<w:p>").read_bytes())):
        (tmp_path / name).write_bytes(content)
        with pytest.raises(RebError) as err:
            ingest_file(ledger, tmp_path / name, custody="subject_held", origin_party="x")
        assert err.value.code == "unreadable_file"


# ------------------------------------------------------------ report


def test_report_lists_sources_and_speaks_arabic_about_obligations(ledger, tmp_path):
    src = ingest_file(ledger, write(tmp_path, "prices.txt", "x"), custody="subject_held", origin_party="x")["source"]
    arabic, english = report.render_report(ledger, language="ar"), report.render_report(ledger, language="en")
    for text in (arabic, english):
        assert src["id"] in text and "prices.txt" in text and "{'" not in text
    assert "no evidence recorded" not in arabic and "لا دليل مسجّلاً لهذا البند" in arabic
    assert "**مجهول** · مجهول: " in arabic and "**unknown** · unknown: " in english


def test_every_obligation_reason_has_an_arabic_text():
    import inspect
    import re

    from reb.application import coverage

    source = inspect.getsource(coverage.evaluate_obligation)
    literals = re.findall(r'(?:reasons\.append\(|ObligationStatus\.\w+, \[)\s*((?:f?"[^"]*"\s*)+)', source)
    assert len(literals) >= 12
    for literal in literals:
        text = re.sub(r"\{[^}]*\}", "B", "".join(re.findall(r'"([^"]*)"', literal)))
        assert re.search(r"[\u0600-\u06FF]", report._reason(text, "ar")), text


def test_arabic_report_translates_engine_facts_and_limits():
    from reb.application.report import _ENGINE_FACTS_AR, _ENGINE_LIMITS_AR, _translate_engine_text

    inv = "5 sales invoices, 3 counterparties, total 1464000.0 TRY; largest counterparty share 0.82; HHI 6883."
    proc = "Process discovered from 8 cases / 24 events: median cycle time 576.0h (p90 744.0h); most common path a -> b (8 cases); 0 cases with rework."
    lim = "Only activities recorded in this export appear; off-system work is invisible."
    analyst = "Custom note written by analyst."

    ar_inv = _translate_engine_text(inv, "ar", _ENGINE_FACTS_AR)
    ar_proc = _translate_engine_text(proc, "ar", _ENGINE_FACTS_AR)
    ar_lim = _translate_engine_text(lim, "ar", _ENGINE_LIMITS_AR)
    assert "1464000.0" in ar_inv and "6883" in ar_inv and "sales invoices" not in ar_inv
    assert "576.0" in ar_proc and "744.0" in ar_proc and "Process discovered" not in ar_proc
    assert "Only activities" not in ar_lim
    assert _translate_engine_text(inv, "en", _ENGINE_FACTS_AR) == inv
    assert _translate_engine_text(analyst, "ar", _ENGINE_FACTS_AR) == analyst
