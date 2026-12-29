"""Checks for every profile in src/reb/profiles/ and for the template in docs/.
If you contributed a profile and this failed, the message says which file and question to fix.
The rules are explained in docs/PROFILE_GUIDE.md (Arabic: docs/PROFILE_GUIDE.ar.md)."""

import re
from pathlib import Path

import pytest
import yaml

from reb.domain.errors import RebError
from reb.domain.models import Grade, Layer, Mode
from reb.profiles import Profile, ProfileItem, load_profile, profile_problems

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs" / "profile-template.yaml"
FOLDER = ROOT / "src" / "reb" / "profiles"
SHIPPED = sorted(FOLDER.glob("*.yaml"))


def problems(path: Path) -> list[str]:
    """Everything wrong with a profile file, in plain words."""
    return profile_problems(path, check_id_matches_filename=path != TEMPLATE)


def misnamed(folder: Path) -> list[str]:
    """Files REB would silently ignore: only names ending in .yaml are read."""
    return sorted(p.name for p in folder.iterdir()
                  if p.suffix != ".yaml" and p.name not in ("__init__.py", "__pycache__", ".DS_Store"))


def test_profile_files_end_in_yaml(tmp_path):
    assert not misnamed(FOLDER), f"rename to <id>.yaml: {misnamed(FOLDER)}"
    for name in ("good.yaml", "a.yml", "b.yaml.txt", "c"):
        (tmp_path / name).write_text("id: x")
    assert misnamed(tmp_path) == ["a.yml", "b.yaml.txt", "c"]


@pytest.mark.parametrize("old, new, expected", [
    ("layer: finance", "layer: money", ["question 1 (fin.bank-match)", "'layer' is 'money'", "'finance'"]),
    ("hints: [interview with", "hints: [interview: with", ["question 2 (fin.unmatched)", "'hints'", "double quotes"]),
    ("question: Which bank", "question: Bank: which", ["line 19", "double quotes"]),
    ("name: Bank", "nme: Bank", ["'name' is missing"]),
    ("allowed_modes: [self, engaged]", "allowed_modes: [private]", ["'allowed_modes' is 'private'", "'public'"]),
    ("obligation: true", "obligation: maybe", ["'obligation' is 'maybe'; it must be true or false"]),
])
def test_loader_explains_mistakes_in_plain_words(tmp_path, old, new, expected):
    text = TEMPLATE.read_text(encoding="utf-8")
    assert old in text
    broken = tmp_path / "my-profile.yaml"
    broken.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(RebError) as err:
        load_profile(str(broken))
    assert err.value.code == "invalid_profile"
    assert [e for e in ["my-profile.yaml", *expected] if e not in str(err.value)] == [], str(err.value)


@pytest.mark.parametrize("path", [*SHIPPED, TEMPLATE], ids=lambda p: p.stem)
def test_profile_is_valid(path):
    found = problems(path)
    assert not found, f"{path.name}:\n- " + "\n- ".join(found)
    load_profile(str(path))  # and the real loader accepts it


@pytest.mark.parametrize("old, new, message", [
    ("layer: finance", "layer: money", "layer is 'money'"),
    ("required_grade: B", "required_grades: B", "unknown field 'required_grades'"),
    ("required_grade: B", "required_grade: F", "required_grade is 'F'"),
    ("؟", ".", "question_ar"),
    ("allowed_modes: [self, engaged]", "allowed_modes: [private]", "allowed_modes is 'private'"),
    ("happy_path", "normal_day", "cases is 'normal_day'"),
    ("id: fin.unmatched", "id: fin.bank-match", "used twice"),
])
def test_mistakes_are_reported(tmp_path, old, new, message):
    text = TEMPLATE.read_text(encoding="utf-8")
    assert old in text
    broken = tmp_path / "my-profile.yaml"
    broken.write_text(text.replace(old, new), encoding="utf-8")
    assert any(message in p for p in problems(broken)), problems(broken)
