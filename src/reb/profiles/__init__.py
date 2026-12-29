"""Profiles are configuration on top of the generic engine: a checklist of
questions, the evidence grade each needs, the modes it may run in, and which
items become reconstruction obligations."""

from __future__ import annotations

import re
from importlib import resources
from pathlib import Path

import yaml
from pydantic import BaseModel, Field, ValidationError

from ..domain.errors import RebError
from ..domain.models import Grade, Layer, Mode

_CASES = {"happy_path", "exception_rework", "peak_load", "staff_absence", "supplier_failure"}
_ARABIC = re.compile(r"[\u0600-\u06FF]")


class ProfileItem(BaseModel):
    id: str
    layer: Layer
    question: str
    question_ar: str | None = None
    required_grade: Grade = Grade.C
    obligation: bool = False
    cases: list[str] = Field(default_factory=list)
    hints: list[str] = Field(default_factory=list)  # where the evidence usually is


class Profile(BaseModel):
    id: str
    name: str
    name_ar: str | None = None
    description: str
    allowed_modes: list[Mode]
    items: list[ProfileItem]

    def item(self, item_id: str) -> ProfileItem | None:
        return next((i for i in self.items if i.id == item_id), None)


def _builtin_dir() -> Path:
    return Path(str(resources.files(__package__)))


def list_profiles() -> list[Profile]:
    return [load_profile(p.stem) for p in sorted(_builtin_dir().glob("*.yaml"))]


def load_profile(name_or_path: str) -> Profile:
    path = Path(name_or_path)
    if not path.suffix:
        path = _builtin_dir() / f"{name_or_path}.yaml"
    if not path.exists():
        names = ", ".join(p.stem for p in _builtin_dir().glob("*.yaml"))
        raise RebError("unknown_profile", f"No profile '{name_or_path}'. Built-in profiles: {names}.")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise RebError("invalid_profile", f"{path.name} is not saved as UTF-8 text.") from None
    except yaml.YAMLError as exc:
        raise RebError("invalid_profile", f"{path.name}: {_explain_yaml(exc)}") from None
    if not isinstance(data, dict):
        raise RebError("invalid_profile", f"{path.name} must start with 'id:', 'name:' and the other profile fields.")
    try:
        return Profile.model_validate(data)
    except ValidationError as exc:
        raise RebError("invalid_profile", f"{path.name}: " + " ".join(_explain(e, data) for e in exc.errors())) from None


def _explain_yaml(exc: yaml.YAMLError) -> str:
    mark = getattr(exc, "problem_mark", None)
    where = f"line {mark.line + 1} cannot be read. " if mark else "it cannot be read. "
    return where + ("Check the spaces at the start of the line, and put double quotes around any text that contains "
                    "a colon followed by a space.")


def _explain(error: dict, data: dict) -> str:
    """One validation error in plain words, naming the question and the field."""
    loc = list(error["loc"])
    where = ""
    if loc[:1] == ["items"] and len(loc) > 1:
        item = data["items"][loc[1]]
        name = item.get("id") if isinstance(item, dict) else None
        where = f"question {loc[1] + 1}{f' ({name})' if name else ''}: "
        loc = loc[2:]
    field = next((str(part) for part in loc if isinstance(part, str)), "")
    if error["type"] == "missing":
        return f"{where}'{field}' is missing."
    if not field:
        return f"{where}expected fields such as 'id:' and 'question:'; check the indentation."
    if error["type"] == "enum":
        return f"{where}'{field}' is {error['input']!r}; allowed: {error['ctx']['expected']}."
    hint = ""
    if isinstance(error["input"], dict):
        hint = " Put double quotes around text that contains a colon followed by a space."
    wanted = {"string_type": "text", "list_type": "a list", "bool_parsing": "true or false",
              "bool_type": "true or false"}.get(error["type"], error["msg"])
    return f"{where}'{field}' is {error['input']!r}; it must be {wanted}.{hint}"


def profile_problems(path: Path, *, check_id_matches_filename: bool = True) -> list[str]:
    """Everything wrong with a profile YAML file, in plain words."""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [f"cannot read {path}: {exc.strerror or exc}"]
    except UnicodeDecodeError:
        return ["the file is not saved as UTF-8 text"]
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError as exc:
        return [f"the file is not valid YAML: {exc}"]
    if not isinstance(data, dict):
        return ["the file must start with 'id:', 'name:' and the other fields of the template"]
    out: list[str] = []

    def check(ok: object, message: str) -> None:
        if not ok:
            out.append(message)

    def one_of(value: object, allowed: set[str], where: str) -> None:
        check(
            isinstance(value, str) and value in allowed,
            f"{where} is {value!r}; allowed: {', '.join(sorted(allowed))}",
        )

    for key in set(data) - set(Profile.model_fields):
        out.append(f"unknown field '{key}' (misspelled?)")
    if check_id_matches_filename:
        check(data.get("id") == path.stem, f"id must equal the file name: '{path.stem}'")
    check(
        re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", str(data.get("id"))),
        "id: small English letters, digits and hyphens only",
    )
    for key in ("name", "description"):
        check(str(data.get(key) or "").strip(), f"'{key}' is missing")
    check(_ARABIC.search(str(data.get("name_ar") or "")), "'name_ar' is missing or not in Arabic")
    modes = data.get("allowed_modes") or []
    check(modes, "'allowed_modes' is missing")
    for mode in modes:
        one_of(mode, {m.value for m in Mode}, "allowed_modes")
    items = data.get("items") or []
    check(items, "there are no questions under 'items'")
    seen: set[str] = set()
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            out.append(f"question {number}: not a list of fields; check the indentation")
            continue
        where = f"question {number} ({item.get('id')})"
        for key in set(item) - set(ProfileItem.model_fields):
            out.append(f"{where}: unknown field '{key}' (misspelled?)")
        check(
            re.fullmatch(r"[a-z0-9]+\.[a-z0-9]+([-_][a-z0-9]+)*", str(item.get("id"))),
            f"{where}: id must look like 'fin.bank-match'",
        )
        check(item.get("id") not in seen, f"{where}: this id is used twice")
        seen.add(item.get("id"))
        one_of(item.get("layer"), {x.value for x in Layer}, f"{where}: layer")
        one_of(item.get("required_grade"), {g.value for g in Grade}, f"{where}: required_grade")
        check(
            str(item.get("question") or "").strip().endswith("?"),
            f"{where}: 'question' must be an English question ending in ?",
        )
        arabic = str(item.get("question_ar") or "").strip()
        check(
            _ARABIC.search(arabic) and arabic.endswith("؟"),
            f"{where}: 'question_ar' must be an Arabic question ending in ؟",
        )
        cases = item.get("cases") or []
        for case in cases:
            one_of(case, _CASES, f"{where}: cases")
        check(
            bool(cases) == bool(item.get("obligation")),
            f"{where}: 'obligation: true' and 'cases' go together",
        )
        hints = item.get("hints") or []
        check(
            isinstance(hints, list) and all(isinstance(h, str) and h.strip() for h in hints),
            f"{where}: every hint must be plain text (put quotes around it if it contains ': ')",
        )
    return out
