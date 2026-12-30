"""What must be pseudonymized, what must not be damaged, and how fast. All data is invented."""

import re
import time

import pytest

from conftest import add_text_source
from reb.application import analysis
from reb.application.ingest import ingest_file, record_observation
from reb.domain.guardrails import Pseudonymizer, detect_person_names
from reb.domain.ledger import Ledger


def scrub(text: str) -> str:
    return Pseudonymizer(salt="s").scrub(text, detect_person_names(text))


@pytest.mark.parametrize("text, secret", [
    ("بدر العتيبي,0501234567,", "0501234567"),
    ("1001,0501234567,5", "0501234567"),
    ("tel 0912345678", "0912345678"),
    ("00249912345678", "912345678"),
    ("00249 91 234 5678", "91 234 5678"),
    ("00966501234567", "501234567"),
    ("+20 10 1234 5678", "1234 5678"),
    ("01012345678", "01012345678"),
    ("0212 555 12 34", "555 12 34"),
    ("(0532) 123 45 67", "123 45 67"),
    ("0(532) 123 45 67", "123 45 67"),
    ("0532.123.45.67", "123.45.67"),
    ("16.10.2026 0532 111 22 33", "111 22 33"),
    ("wa.me/905321234567", "5321234567"),
    ("جوال0501234567", "0501234567"),
    ("٠٥٠١٢٣٤٥٦٧", "٠٥٠١٢٣٤٥٦٧"),
    ("+٩٦٦ ٥٠ ١٢٣ ٤٥٦٧", "١٢٣ ٤٥٦٧"),
    ("0532\u00a0123\u00a045\u00a067", "123"),
    ("هوية 1023456789", "1023456789"),
    ("784-1990-1234567-1", "1234567"),
    ("784199012345671", "784199012345671"),
    ("29001011234567", "29001011234567"),
    ("119-2345-6789", "2345"),
    ("12345678901", "12345678901"),
    ("tr330006100519786457841326", "0006100519786457841326"),
    ("TR33-0006-1005-1978-6457-8413-26", "1978-6457"),
    ("SA03 8000 0000 6080 1016 7519", "6080 1016"),
])
def test_identifiers_are_replaced(text, secret):
    out = scrub(text)
    assert secret not in out and re.search(r"\[(PHONE|IBAN|NATIONAL_ID)-[0-9a-f]{6}\]", out), out
    assert scrub(out) == out  # and a second pass changes nothing


@pytest.mark.parametrize("text", [
    "16.10.2026 09:15", "2026-10-16T09:15:22Z", "2026-10-16 09:15:22", "20261016091522", "05.10.2026 14:30 1200",
    "12.500.000", "+12.500.000", "1500000", "1500000000 TL", "$1500000000", "12345678901.50", "1 500 000 000",
    "INV-1023456789", "INV-2026-0501234567", "GIB2026000000012", "PO20260000000012", "#0501234567", "order 100234",
    "00000000-0000-4000-8000-000000000001", "05321234-5678-4abc-8def-012345678901", "8690504012345",
    "0900-1800", "0900 1730 10", "10.0.0.12", "1001,05.10.2026,1500,12", "3.0501234567",
])
def test_dates_amounts_and_codes_are_not_damaged(text):
    assert scrub(text) == text


def test_one_number_has_one_token_however_it_is_written():
    p = Pseudonymizer(salt="s")
    assert len({p.scrub(t) for t in ("0532 123 45 67", "+90 532 123 45 67", "905321234567", "٠٥٣٢١٢٣٤٥٦٧")}) == 1


def test_phone_does_not_swallow_the_quantity_after_it():
    assert scrub("0532 123 45 67 30 adet").endswith("] 30 adet")
    assert scrub("0501234567 3").endswith("] 3")


@pytest.mark.parametrize("text", [
    "كريم الشوكولاتة لذيذ", "كريم الترطيب", "عمر المصنع 20 سنة", "زيادة عمر البطارية", "علي المبيعات أن ترتفع",
    "حسن الأداء", "بحسن التعامل", "السيد المدير العام", "السيد المدير العام وافق", "Bay Area Logistics",
    "Sayın Yetkili", "Müdür Bey geldi", "Nur Tekstil Sanayi",
])
def test_words_that_only_look_like_names_are_kept(text):
    assert scrub(text) == text


@pytest.mark.parametrize("text, secret, kept", [
    ("AHMET YILMAZ geldi", "AHMET YILMAZ", "geldi"),
    ("SAYIN MEHMET ALİ ÖZ", "MEHMET", "SAYIN"),
    ("للسيد أحمد", "أحمد", "للسيد"),
    ("السيد أحمد وافق", "أحمد", "وافق"),
    ("Ahmet Müdür geldi", "Ahmet", "Müdür geldi"),
    ("Contact Selim Bey", "Selim", "Contact"),
    ("بدر العتيبي", "العتيبي", ""),
    ("Ahmet Yılmaz'ın faturası", "Yılmaz", "'ın faturası"),
])
def test_names_are_replaced_and_the_words_around_them_kept(text, secret, kept):
    out = scrub(text)
    assert secret not in out and kept in out and "[PERSON-" in out


def test_a_known_short_name_does_not_cut_longer_words():
    p = Pseudonymizer(salt="s")
    p.learn(["ريم", "سام"])
    out = p.scrub("كريم وسام وريم ولريم")
    assert out.startswith("كريم وسام و[PERSON-") and "ريم" not in out[4:]


def test_a_known_name_joined_to_a_phone_or_address_is_replaced():
    p = Pseudonymizer(salt="s")
    p.learn(["أحمد", "Ahmet"])
    out = p.scrub("أحمد0501234567 Ahmet@acme.example")
    assert "أحمد" not in out and "Ahmet" not in out and "acme" not in out


@pytest.mark.parametrize("unit", ["a", "a.", "a@", "x@a.", "A-", "Ab ", "1", "0 ", "05 ", "+1", "1-", "TR12 ", "ABCD ",
                                  " ", "\n", "Ali ", "علي ", "محمد ", "Dr ", "السيد ", "0501234567 "])
def test_scrubbing_time_grows_linearly(unit):
    text = unit * (400_000 // len(unit))
    start = time.perf_counter()
    scrub(text)
    assert time.perf_counter() - start < 6  # about half a second; quadratic patterns took minutes


# ------------------------------------------------------------ in the ledger


def _file(tmp_path, name, text, encoding="utf-8"):
    path = tmp_path / name
    path.write_text(text, encoding=encoding)
    return path


def _everything(ledger) -> str:
    texts = [p.read_text(encoding="utf-8") for p in (ledger.root / "text").glob("*.txt")]
    data = ledger.data.model_dump(mode="json")
    for source in data["sources"].values():
        source.pop("path")
    return "\n".join([*texts, str(data)])


def test_ingesting_again_with_names_cleans_what_is_stored(ledger, tmp_path):
    memo = _file(tmp_path, "memo.txt", "Zübeyde Kına signs every order. Zübeyde Kına is away in May.")
    src = ingest_file(ledger, memo, custody="subject_held", origin_party="Zübeyde Kına", notes="from Zübeyde Kına",
                      title="Memo by Zübeyde Kına")["source"]
    ev = ledger.add_evidence(source_id=src["id"], fact="Zübeyde Kına signs orders.", authority="governing_document",
                             quote="Zübeyde Kına signs every order", entity="Zübeyde Kına")
    claim = ledger.record_claim(statement="Zübeyde Kına signs all orders.", layer="people", evidence_ids=[ev.id])
    ledger.record_unknown(question="Who signs when Zübeyde Kına is away?", layer="people",
                          recommended_probes=["Ask Zübeyde Kına."])
    ledger.record_claim(statement="Only one person signs.", layer="people")
    res = ingest_file(ledger, memo, custody="subject_held", origin_party="owner", names=["Zübeyde Kına"])
    assert res["created"] is False and res["names_added"] == 1
    assert "Zübeyde" not in _everything(ledger)
    assert claim.id in ledger.data.claims and ledger.evidence(ev.id).quote.startswith("[PERSON-")
    # and quoting still works, from the original or from the stored text
    for quote in ("Zübeyde Kına signs every order", ledger.source_text(src["id"])[:30]):
        ledger.add_evidence(source_id=src["id"], fact="One person signs.", authority="governing_document", quote=quote)


def test_names_in_titles_notes_and_file_names_are_hidden(ledger, tmp_path):
    chat = _file(tmp_path, "WhatsApp Chat with Zübeyde Kına.txt",
                 "16.10.2026 09:15 - Ahmet Yılmaz: merhaba\n16.10.2026 09:16 - Ahmet Yılmaz: orada mısın\n")
    a = ingest_file(ledger, chat, custody="subject_held", origin_party="owner", legal_basis="consent 1")["source"]
    memo = _file(tmp_path, "report_Mehmet_Demir.txt", "Nothing here.")
    b = ingest_file(ledger, memo, custody="subject_held", origin_party="owner", notes="sent by Selim Kaya")["source"]
    assert "Zübeyde" not in a["title"] and "Mehmet" not in b["title"] and "Selim" not in b["notes"]
    assert all(n not in _everything(ledger) for n in ("Zübeyde", "Yılmaz", "Mehmet", "Selim"))


def test_a_sender_saved_as_a_role_is_not_a_person(ledger, tmp_path):
    chat = _file(tmp_path, "c.txt", "16.10.2026 09:15 - الورشة: جاهز\n16.10.2026 09:16 - Office: tamam\n"
                 "16.10.2026 09:17 - Gürkan Boya: tamam\n")
    src = ingest_file(ledger, chat, custody="subject_held", origin_party="o", legal_basis="c")["source"]
    text = ledger.source_text(src["id"])
    assert "الورشة" in text and "Office" in text and "Gürkan" not in text


def test_crawled_pages_and_observations_go_through_name_detection(ledger, monkeypatch):
    from reb.application.blueprint import ingest_website
    from reb.providers import web

    page = web.Page("https://acme.example/", "Team: Ahmet Yılmaz", "Our manager is Mehmet Demir.", None, [], [])
    monkeypatch.setattr(web, "crawl", lambda *a, **k: web.Crawl(start="https://acme.example/", pages=[page]))
    monkeypatch.setattr(web, "mail_provider", lambda d: None)
    ingest_website(ledger, "https://acme.example")
    record_observation(ledger, title="Walk with Selim Kaya", note="Kerem Aydın runs the saw.", observer_role="analyst",
                       legal_basis="notice", facts=[{"fact": "Kerem Aydın runs the saw."}])
    stored = _everything(ledger)
    assert not [n for n in ("Ahmet", "Mehmet", "Selim", "Kerem") if n in stored]


def test_quotes_survive_names_learned_from_a_later_source(ledger):
    first = add_text_source(ledger, "Ahmet approves. Later Ahmet Yilmaz signs. Kerimcan Oz pays.")
    short = ledger.source_text(first.id)
    ledger.pseudonymizer.learn(["Ahmet"])  # a shorter name…
    second = add_text_source(ledger, "Then Ahmet Yilmaz signs and Kerimcan Oz pays.")
    ledger.pseudonymizer.learn(["Ahmet Yilmaz", "Ahmet Yilmaz Demir", "Kerimcan Oz", "Kerimcan"])  # …then longer ones
    for source, quotes in ((first, ("Ahmet Yilmaz signs", "Kerimcan Oz pays", short[:40])),
                           (second, ("Ahmet Yilmaz signs and Kerimcan Oz pays",))):
        for quote in quotes:
            ev = ledger.add_evidence(source_id=source.id, fact="x", authority="governing_document", quote=quote)
            assert "Yilmaz" not in ev.quote and "Kerimcan" not in ev.quote


def test_pseudonym_digits_do_not_lower_the_grade(ledger):
    from reb.domain.grading import _numbers, fact_beyond_quote

    assert _numbers("[PERSON-123456] paid 100") == {"100"}
    assert fact_beyond_quote("[PERSON-1234ab] paid 100 for wood", "[PERSON-9876cd] paid 100 for wood") is None


def test_invoice_with_a_long_amount_is_ingested(ledger, tmp_path):
    from conftest import EXAMPLE

    xml = (EXAMPLE / "invoices" / "invoice-001.xml").read_text(encoding="utf-8")
    xml = xml.replace("21600.00", "12345678901.50").replace("2222222222", "1234567890")
    res = ingest_file(ledger, _file(tmp_path, "inv.xml", xml), custody="subject_held", origin_party="acct")
    normalized = res["evidence"][0]["normalized"]
    assert normalized["payable"] == 12345678901.5
    assert normalized["customer"]["tax_id"] == "1234567890"  # a VKN is a company's number, not a person's


def test_spreadsheet_columns_say_what_a_number_is(ledger, tmp_path):
    table = _file(tmp_path, "orders.csv", "order_id,phone,full_name,amount,step,ts\n"
                  "1023456789,501234567,Zübeyde Kına,1500000000,cut,2026-10-01 08:00\n"
                  "1023456789,501234567,Zübeyde Kına,1500000000,paint,2026-10-02 08:00\n")
    src = ingest_file(ledger, table, custody="subject_held", origin_party="erp", kind="event_log")["source"]
    text = ledger.source_text(src["id"])
    assert "1023456789" in text and "1500000000" in text
    assert "501234567" not in text and "Zübeyde" not in text
    pm = analysis.analyze_event_log(ledger, src["id"], case_column="order_id", activity_column="step", time_column="ts")
    assert pm["cases"] == 1 and "1023456789" in pm["case_examples"]
    by_phone = analysis.analyze_event_log(ledger, src["id"], case_column="full_name", activity_column="step",
                                          time_column="ts")
    assert by_phone["cases"] == 1 and "Zübeyde" not in str(by_phone) + _everything(ledger)


def test_kept_numbers_are_remembered_between_commands(ledger, tmp_path):
    table = _file(tmp_path, "orders.csv", "order_id,amount\n1023456789,5\n")
    ingest_file(ledger, table, custody="subject_held", origin_party="erp")
    ledger.save()
    assert Ledger.load(ledger.workspace).scrub("order 1023456789") == "order 1023456789"


def test_workspace_files_are_readable_by_the_owner_only(tmp_path, monkeypatch):
    keys = tmp_path / "keys"
    monkeypatch.setenv("REB_PSEUDONYM_DIR", str(keys))
    led = Ledger.init(tmp_path / "w", name="t", subject="Acme", mode="self", authorization="o")
    add_text_source(led, "Ahmet Yılmaz signs.")
    led.save()

    def modes():
        paths = [led.root, led.root / "text", keys]
        files = [p for d in paths for p in d.iterdir() if p.is_file()]
        assert len(files) >= 4
        return {oct(p.stat().st_mode & 0o777) for p in paths}, {oct(p.stat().st_mode & 0o777) for p in files}

    assert modes() == ({"0o700"}, {"0o600"})
    for p in [led.root, led.root / "text", keys]:  # a workspace made by an earlier version
        for f in p.iterdir():
            f.chmod(0o755 if f.is_dir() else 0o644)
        p.chmod(0o755)
    with Ledger.open(tmp_path / "w"):
        pass
    assert modes() == ({"0o700"}, {"0o600"})


def test_a_shared_folder_given_for_pseudonyms_is_not_closed(tmp_path, monkeypatch):
    shared = tmp_path / "documents"
    shared.mkdir(mode=0o755)
    shared.chmod(0o755)
    (shared / "letter.txt").write_text("x")
    monkeypatch.setenv("REB_PSEUDONYM_DIR", str(shared))
    led = Ledger.init(tmp_path / "w", name="t", subject="Acme", mode="self", authorization="o")
    add_text_source(led, "Ahmet Yılmaz signs.")
    led.save()
    Ledger.load(tmp_path / "w")
    assert shared.stat().st_mode & 0o777 == 0o755
    assert next(shared.glob("eng_*.json")).stat().st_mode & 0o777 == 0o600


def test_customer_column_hides_people_and_keeps_companies():
    from reb.providers.spreadsheet import column_names

    rows = [
        {"customer_name": "Acme Trading Ltd", "amount": "100"},
        {"customer_name": "شركة النور للتجارة", "amount": "250"},
        {"customer_name": "Yılmaz Makina A.Ş.", "amount": "300"},
        {"customer_name": "Tariq Hassan", "amount": "75"},
        {"customer_name": "سالم العتيبي", "amount": "90"},
        {"customer_name": "Zeynep Demir", "amount": "120"},
    ]
    hidden = column_names(rows)
    assert "Tariq Hassan" in hidden
    assert "سالم العتيبي" in hidden
    assert "Zeynep Demir" in hidden
    assert "Acme Trading Ltd" not in hidden
    assert "شركة النور للتجارة" not in hidden
    assert "Yılmaz Makina A.Ş." not in hidden
