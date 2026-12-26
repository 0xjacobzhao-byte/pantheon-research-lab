"""The public Skills must work after they are copied out of this repository."""

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = sorted(p.parent for p in (ROOT / "skills").glob("*/SKILL.md"))
CHECKER = ROOT / "skills" / "financial-claim-verification"
SOURCE = "Revenue growth was 12.3%."


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.name)
def test_skill_is_self_contained(skill):
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    _, front, body = text.split("---\n", 2)
    fields = dict(re.findall(r"^(\w+): (.+)$", front, re.MULTILINE))
    assert fields["name"] == skill.name
    assert 0 < len(fields["description"]) <= 1024
    assert "Apache-2.0" in fields["license"]
    assert body.count("\n") <= 350
    # Installers copy single folders, so each one carries the licence text.
    assert (skill / "LICENSE.txt").read_bytes() == (ROOT / "LICENSE").read_bytes()
    for page in skill.rglob("*.md"):
        for link in re.findall(r"\]\(([^)#]+)", page.read_text(encoding="utf-8")):
            if not link.startswith("https://"):
                target = (page.parent / link).resolve()
                assert target.is_file() and skill in target.parents, (page, link)


def test_plugin_lists_every_skill():
    """Codex needs explicit folders. A bare "./" installs but exposes no Skill."""
    manifest = json.loads((ROOT / "skills/.claude-plugin/plugin.json").read_text())
    assert {f"./{skill.name}" for skill in SKILLS} <= set(manifest["skills"])
    catalog = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    (entry,) = catalog["plugins"]
    assert entry["name"] == manifest["name"] and entry["source"] == "./skills"


@pytest.mark.parametrize("name", ["claims.py", "citations.py"])
def test_bundled_checks_match_the_package(name):
    bundled = CHECKER / "scripts" / "lab_checks" / name
    assert bundled.read_bytes() == (ROOT / "backend/pantheon_lab" / name).read_bytes()


@pytest.fixture
def check(tmp_path):
    installed = tmp_path / "installed"
    shutil.copytree(CHECKER, installed)

    def run(research, *options):
        (tmp_path / "source.txt").write_text(SOURCE, encoding="utf-8")
        (tmp_path / "note.txt").write_text(research, encoding="utf-8")
        # Isolated mode hides this repository and any installed package.
        return subprocess.run(
            [sys.executable, "-I", str(installed / "scripts/check_claims.py")]
            + ["--evidence", "source.txt", "--research", "note.txt", *options],
            check=False,
            cwd=tmp_path,
            capture_output=True,
            encoding="utf-8",
        )

    return run


def test_installed_script_reports_coverage(check):
    result = check(SOURCE + " 营收增长30%。", "--quote", SOURCE)
    assert result.returncode == 0, result.stderr
    assert "match: revenue growth 12.3%" in result.stdout
    assert "NOT_CHECKED: 营收增长30%" in result.stdout
    assert "Review: required" in result.stdout
    report = json.loads(check("Revenue growth was 21.3%.", "--json").stdout)
    assert report["findings"][0]["status"] == "discrepancy"
    assert report["citation"]["status"] == "missing"


def test_installed_script_errors(check, tmp_path):
    assert check(SOURCE, "--research", "absent.txt").returncode == 2
    assert check(SOURCE, "--unknown").returncode == 2
