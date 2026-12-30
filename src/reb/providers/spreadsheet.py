"""CSV / TSV (stdlib) and XLSX (optional `openpyxl`) exports."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..domain.errors import RebError
from ..domain.privacy import is_ambiguous_number
from ..timeparse import infer_dayfirst, parse_timestamp
from . import Extraction, FactDraft, limits, textfile

Rows = list[dict[str, Any]]


@dataclass
class Sheet:
    name: str | None  # None for CSV/TSV
    rows: Rows
    active: bool = True
    hidden: bool = False


@dataclass
class Table:
    sheets: list[Sheet]
    encoding: str | None = None
    limitations: list[str] = field(default_factory=list)

    def sheet(self, name: str | None = None) -> Sheet:
        if name is None:
            return next((s for s in self.sheets if s.active), self.sheets[0])
        for sheet in self.sheets:
            if sheet.name == name:
                return sheet
        names = [s.name for s in self.sheets if s.name]
        raise RebError("unknown_sheet", f"No sheet '{name}'. Sheets in this file: {names or 'none (not a workbook)'}.")


def read_table(path: Path, encoding: str | None = None) -> Table:
    if path.suffix.lower() == ".xlsx":
        return _read_workbook(path)
    file = textfile.read(path, encoding)
    try:
        dialect = csv.Sniffer().sniff(file.text[:4096], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel_tab if path.suffix.lower() == ".tsv" else csv.excel
    reader = csv.DictReader(io.StringIO(file.text), dialect=dialect)
    try:
        rows = [{(k or "").strip(): v for k, v in row.items()} for row in reader]
    except csv.Error as exc:
        raise RebError("unreadable_table", f"{path.name} is not a readable table: {exc}.") from None
    return Table([Sheet(None, rows)], encoding=file.encoding, limitations=file.limitations)


def _read_workbook(path: Path) -> Table:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise ImportError("Reading .xlsx needs the 'excel' extra: pip install reb-agents[excel]") from exc
    limits.check_archive(path, "Excel workbook")
    wb = load_workbook(path, read_only=True, data_only=True)
    active = wb.active
    cells, sheets = 0, []
    for ws in wb.worksheets:
        rows: list[tuple] = []
        for row in ws.iter_rows(values_only=True):
            # Empty cells count: a sheet with one value in its last cell unpacks to billions.
            cells += max(1, len(row))
            if cells > limits.MAX_CELLS:
                raise RebError("file_too_large", f"{path.name} has more than {limits.MAX_CELLS:,} cells "
                               f"(reached in sheet '{ws.title}'). Export the part you need as CSV.")
            if any(c is not None for c in row):
                rows.append(row)
        header = [str(h).strip() if h is not None else f"col{i}" for i, h in enumerate(rows[0])] if rows else []
        sheets.append(Sheet(ws.title, [dict(zip(header, r)) for r in rows[1:]],
                            active=active is not None and ws.title == active.title, hidden=ws.sheet_state != "visible"))
    skipped = [c.title for c in wb.chartsheets]
    wb.close()
    if not sheets:
        raise RebError("unreadable_table", f"{path.name} has no sheet with cells.")
    limitations = [f"Chart sheets were not read: {', '.join(skipped)}."] if skipped else []
    return Table(sheets, limitations=limitations)


# ---------------------------------------------------------------- what a column holds

_PRIVATE_COLUMNS = [
    ("PHONE", re.compile(r"phone|mobile|gsm|telefon|\btel\b|\bcep\b|whatsapp|هاتف|جوال|موبايل|تلفون|واتساب", re.I)),
    ("NATIONAL_ID", re.compile(r"national.?id|\btckn\b|\btc\b|kimlik|passport|pasaport|iqama|هوية|إقامة|اقامة|جواز|"
                               r"رقم.?وطني|الرقم.?القومي", re.I)),
    ("PERSON", re.compile(r"employee.?name|full.?name|first.?name|last.?name|surname|contact.?(?:person|name)|"
                          r"ad.?soyad|\bsoyad|personel.?ad|çalışan.?ad|اسم.?(?:الموظف|العامل|السائق|المندوب)|الاسم.?الكامل",
                          re.I)),
    ("CUSTOMER", re.compile(r"customer.?name|client.?name|buyer.?name|müşteri.?ad|musteri.?ad|"
                            r"اسم.?(?:العميل|الزبون|المشتري)", re.I)),
]
_COMPANY_MARKER = re.compile(
    r"\b(?:ltd|llc|inc|corp|co|plc|gmbh|sarl|sas|bv|ag|sa|oy|ab|kk|lp|llp|group|holdings?|trading|"
    r"company|industries|industrial|services|solutions|systems|technologies|tech|logistics|store|shop|"
    r"market|factory|works|enterprises?|studio|agency|clinic|hospital|school|university|bank)\b|"
    r"a\.?ş\.?|ltd\.?\s*şti\.?|şti\.?|tic\.?|san\.?|شركة|مؤسسة|مجموعة|مصنع|متجر|مكتب|عيادة|مدرسة|بنك|ذ\.م\.م|ش\.م\.م",
    re.I,
)


def _is_likely_company(value: str) -> bool:
    """Return True when a customer-column cell clearly looks like an organization name."""
    cleaned = value.strip()
    if not cleaned:
        return True
    if _COMPANY_MARKER.search(cleaned):
        return True
    # Digits, ampersands, or slashes inside a customer label usually indicate a business/branch name.
    return bool(re.search(r"[&/\d]", cleaned))
_BUSINESS_COLUMN = re.compile(
    r"order|invoice|amount|total|price|cost|balance|qty|quantity|barcode|sku|ticket|shipment|tracking|batch|timestamp|"
    r"\bvkn|vergi|tax|sipari|fatura|tutar|toplam|fiyat|bakiye|miktar|adet|"
    r"مبلغ|جمالي|سعر|كمية|رصيد|تكلفة|فاتورة|طلب|شحنة|ضريبي", re.I)


def _readable(column: str) -> str:
    return re.sub(r"[_\-.]+", " ", column)


def _column_kind(name: str) -> str | None:
    return next((kind for kind, pattern in _PRIVATE_COLUMNS if pattern.search(_readable(name))), None)


def business_numbers(rows: Rows) -> set[str]:
    """Bare numbers that look like an id or a phone but stand in an order, invoice or
    amount column, and in no other kind of column."""
    keep: set[str] = set()
    elsewhere: set[str] = set()
    business = {c: _column_kind(c) is None and bool(_BUSINESS_COLUMN.search(_readable(c)))
                for c in (rows[0] if rows else {})}
    for row in rows:
        for column, value in row.items():
            if value is not None and is_ambiguous_number(str(value)):
                (keep if business.get(column) else elsewhere).add(str(value).strip())
    return keep - elsewhere


def column_names(rows: Rows) -> list[str]:
    """Values of columns that hold people's names (and non-company values in customer columns)."""
    headers = list(rows[0]) if rows else []
    person_cols = [c for c in headers if _column_kind(c) == "PERSON"]
    customer_cols = [c for c in headers if _column_kind(c) == "CUSTOMER"]
    names = [str(r[c]) for r in rows for c in person_cols if r.get(c)]
    for r in rows:
        for c in customer_cols:
            val = r.get(c)
            if val is not None and not _is_likely_company(str(val)):
                names.append(str(val))
    return list(dict.fromkeys(names))


def _rows_as_text(rows: Rows, token: Callable[[str, str], str] | None = None) -> str:
    """The rows as CSV. `token` replaces phones and ids that only their column gives away,
    such as a mobile number that lost its leading zero in Excel."""
    if not rows:
        return ""
    kinds = {c: _column_kind(c) for c in rows[0]} if token else {}
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()), extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        cells = {}
        for column, value in row.items():
            text = "" if value is None else value
            if kinds.get(column) in ("PHONE", "NATIONAL_ID") and len(re.findall(r"\d", str(text))) >= 7:
                text = token(kinds[column], str(text))
            cells[column] = text
        writer.writerow(cells)
    return out.getvalue()


def table_text(table: Table, token: Callable[[str, str], str] | None = None) -> str:
    if len(table.sheets) == 1:
        return _rows_as_text(table.sheets[0].rows, token)
    return "\n".join(f"[sheet: {s.name}]\n{_rows_as_text(s.rows, token)}" for s in table.sheets)


# ---------------------------------------------------------------- facts


def _sheet_facts(sheet: Sheet, several: bool) -> list[FactDraft]:
    rows = sheet.rows
    columns = list(rows[0].keys()) if rows else []
    where = f"sheet {sheet.name}" if several else None
    label = f"Sheet '{sheet.name}'{' (hidden)' if sheet.hidden else ''}: table" if several else "Table"
    facts = [
        FactDraft(
            fact=f"{label} with {len(rows)} rows and {len(columns)} columns: {', '.join(columns[:20])}.",
            operation="inventory_table",
            location=where,
            normalized={"rows": len(rows), "columns": columns, **({"sheet": sheet.name} if several else {})},
        )
    ]
    for col in columns:
        dayfirst, ambiguous = infer_dayfirst(r.get(col) for r in rows)
        values = [parse_timestamp(r.get(col), dayfirst) for r in rows[:500]]
        parsed = [v for v in values if v is not None]
        if rows and len(parsed) >= max(1, int(0.8 * min(len(rows), 500))):
            all_parsed = [p for p in (parse_timestamp(r.get(col), dayfirst) for r in rows) if p]
            start, end = min(all_parsed), max(all_parsed)
            limitations = ["Coverage is what the export contains, not what the business recorded."]
            if ambiguous:
                limitations.append("Day/month order could not be determined; day-first was assumed.")
            facts.append(
                FactDraft(
                    fact=f"Column '{col}' holds dates from {start.date()} to {end.date()}.",
                    operation="date_coverage",
                    location=f"{where}, column {col}" if where else f"column {col}",
                    normalized={"column": col, "start": start.isoformat(), "end": end.isoformat(), "dayfirst": dayfirst},
                    limitations=limitations,
                )
            )
    return facts


def extract(path: Path, encoding: str | None = None) -> Extraction:
    table = read_table(path, encoding)
    several = len(table.sheets) > 1
    facts = [fact for sheet in table.sheets for fact in _sheet_facts(sheet, several)]
    limitations = list(table.limitations)
    if several:
        names = ", ".join(f"'{s.name}'{' (hidden)' if s.hidden else ''}" for s in table.sheets)
        limitations.append(f"The workbook has {len(table.sheets)} sheets, all read: {names}. "
                           f"Event-log analysis uses '{table.sheet().name}' unless you name another sheet.")
    if limitations:
        facts[0].limitations += limitations
    return Extraction(
        provider="spreadsheet",
        text=table_text(table),
        facts=facts,
        rows=table.sheet().rows,
        names=[n for s in table.sheets for n in column_names(s.rows)],
        business_numbers={n for s in table.sheets for n in business_numbers(s.rows)},
        tokenized_text=lambda token: table_text(table, token),
        encoding=table.encoding,
        limitations=limitations,
    )
