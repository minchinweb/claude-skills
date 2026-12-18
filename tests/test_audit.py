# Copyright (c) 2026 W. Minchin (MinchinWeb)
"""Tests for the python-style audit and survey scripts."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

import pytest

SKILLS = Path(__file__).resolve().parents[1] / "plugins" / "python-style" / "skills"
AUDIT = SKILLS / "audit" / "scripts" / "audit.py"
SURVEY = SKILLS / "survey" / "scripts" / "survey.py"


def audit(project: Path) -> list[dict]:
    r = subprocess.run(
        [sys.executable, str(AUDIT), str(project), "--json"],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(r.stdout)


def rules(findings: list[dict], level: str = "fix") -> set[str]:
    return {f["rule"] for f in findings if f["level"] == level}


def messages(findings: list[dict], rule: str) -> list[str]:
    return [f["msg"] for f in findings if f["rule"] == rule]


@pytest.fixture
def old_library(tmp_path: Path) -> Path:
    """A project in the pre-guide style: setuptools, black, isort, pip-tools."""
    (tmp_path / "pyproject.toml").write_text(
        '[build-system]\nrequires = ["setuptools >= 40.6.0", "wheel"]\n'
        '[project]\nname = "minchin.old"\ndynamic = ["version", "dependencies"]\n'
        "[tool.black]\nline-length = 120\n[tool.isort]\nprofile = 'black'\n",
        encoding="utf8",
    )
    (tmp_path / "setup.py").write_text("", encoding="utf8")
    (tmp_path / ".requirements").mkdir()
    (tmp_path / "test").mkdir()
    (tmp_path / "env").mkdir()
    (tmp_path / "License.txt").write_text("MIT", encoding="utf8")
    (tmp_path / "tasks.py").write_text("", encoding="utf8")
    (tmp_path / "minchin" / "old").mkdir(parents=True)
    (tmp_path / "minchin" / "__init__.py").write_text("", encoding="utf8")
    return tmp_path


@pytest.fixture
def tooling_repo(tmp_path: Path) -> Path:
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\nversion = "0"\nrequires-python = ">=3.11"\n'
        '[tool.python-style]\nkind = "tooling"\n',
        encoding="utf8",
    )
    return tmp_path


def test_old_library_hits_the_expected_rules(old_library: Path) -> None:
    found = rules(audit(old_library))
    # F2 line length 120, F3 no ruff config, D2 pip-tools layering, D3 no
    # lockfile, P1 setup.py, P2 old setuptools, P3 requires-python, L1
    # namespace __init__, L3 top-level tests, L4 env/ and filename casing
    assert {"F2", "F3", "D2", "D3", "P1", "P2", "P3", "L1", "L3", "L4"} <= found


def test_wrong_filename_case_is_reported(old_library: Path) -> None:
    assert "License.txt should be LICENSE.txt" in messages(audit(old_library), "L4")


def test_dynamic_dependencies_are_reported(old_library: Path) -> None:
    assert any("dynamic" in m for m in messages(audit(old_library), "D2"))


def test_ruff_era_config_is_reported(tmp_path: Path) -> None:
    """A project on the old all-ruff setup: ruff formats and sorts."""
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\n'
        "[tool.ruff]\nline-length = 88\nforce-exclude = true\n"
        "[tool.ruff.format]\nline-ending = 'auto'\n"
        "[tool.ruff.lint]\nextend-select = ['I', 'PTH', 'UP']\n",
        encoding="utf8",
    )
    findings = audit(tmp_path)
    fixes = " | ".join(f"{f['rule']}: {f['msg']}" for f in findings)
    assert "F1: [tool.ruff.format] present" in fixes
    assert "F3: lint.extend-select used" in fixes
    not_selected = messages(findings, "F3")
    assert any(
        m.startswith("rules not selected:") and "CPY001 DJ F I002 N818" in m
        for m in not_selected
    )
    assert "F4: no [tool.isort]" in fixes
    assert "F5: no [tool.black]" in fixes
    checks = messages([f for f in findings if f["level"] == "check"], "F3")
    assert checks == ["rules beyond F3's list: I UP"]


def test_template_config_passes_the_f_rules(tmp_path: Path) -> None:
    template = SKILLS.parent / "python-style-guide" / "templates" / "pyproject.toml"
    (tmp_path / "pyproject.toml").write_text(
        template.read_text(encoding="utf8"), encoding="utf8"
    )
    findings = audit(tmp_path)
    assert not [f for f in findings if f["rule"].startswith("F")]


def test_tooling_kind_skips_packaging_rules(tooling_repo: Path) -> None:
    found = rules(audit(tooling_repo))
    assert found.isdisjoint({"P1", "P2", "P4", "P5", "P6", "L1", "L3"})
    # but formatting, dependency and CI rules still apply
    assert {"F3", "D3", "A1"} <= found


def test_tooling_kind_needs_a_changelog_but_not_invoke_yaml(
    tooling_repo: Path,
) -> None:
    findings = audit(tooling_repo)
    assert any("changelog" in m for m in messages(findings, "L5"))
    assert not any("invoke.yaml" in m for m in messages(findings, "L4"))


def test_library_without_marker_needs_requires_python(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf8")
    assert "P3" in rules(audit(tmp_path))


def test_changelog_may_live_in_docs(tooling_repo: Path) -> None:
    (tooling_repo / "docs").mkdir()
    (tooling_repo / "docs" / "changelog.rst").write_text("x", encoding="utf8")
    assert messages(audit(tooling_repo), "L5") == []


def test_changelog_in_both_places_and_stale_invoke_path(tooling_repo: Path) -> None:
    (tooling_repo / "docs").mkdir()
    (tooling_repo / "docs" / "Changelog.rst").write_text("x", encoding="utf8")
    (tooling_repo / "CHANGELOG.rst").write_text("x", encoding="utf8")
    (tooling_repo / "invoke.yaml").write_text(
        "releaser:\n  changelog: nope.rst\n", encoding="utf8"
    )
    found = " | ".join(messages(audit(tooling_repo), "L5"))
    assert "keep one" in found
    assert "should be docs/changelog.rst" in found
    assert "nope.rst does not exist" in found


def test_shared_dev_tasks_satisfy_the_task_rules(tooling_repo: Path) -> None:
    (tooling_repo / "tasks.py").write_text(
        "from minchin.releaser.dev_tasks import *  # noqa: F403\n", encoding="utf8"
    )
    found = audit(tooling_repo)
    assert rules(found).isdisjoint({"D5", "F8"})
    assert rules(found, "check").isdisjoint({"D5", "F8"})


def test_minchin_tasks_satisfy_the_task_and_toml_rules(tooling_repo: Path) -> None:
    (tooling_repo / "pyproject.toml").write_text(
        '[project]\nname = "x"\nversion = "0"\nrequires-python = ">=3.11"\n'
        '[dependency-groups]\ndev = ["invoke >= 2.2", "minchin.tasks >= 1.2"]\n'
        '[tool.python-style]\nkind = "tooling"\n',
        encoding="utf8",
    )
    (tooling_repo / "tasks.py").write_text(
        "from minchin.tasks import check, format_code, lint, test, update, upgrade\n",
        encoding="utf8",
    )
    found = audit(tooling_repo)
    assert rules(found).isdisjoint({"D5", "F8", "F9"})


HA_PYPROJECT = """\
[project]
name = "ha-example"
version = "0"
requires-python = ">=3.14.2"
dependencies = []

[dependency-groups]
dev = [
  "invoke >= 2.2",
  "minchin.tasks >= 1.2",
  "pytest-homeassistant-custom-component >= 0.13",
  "ruff >= 0.14",
]

[tool.python-style]
kind = "homeassistant"

[tool.uv]
package = false

[tool.isort]
known_first_party = ["custom_components"]
"""


@pytest.fixture
def ha_repo(tmp_path: Path) -> Path:
    """A Home Assistant custom integration laid out as STYLE.md section 9 says."""
    (tmp_path / "pyproject.toml").write_text(HA_PYPROJECT, encoding="utf8")
    domain = tmp_path / "custom_components" / "example"
    (domain / "translations").mkdir(parents=True)
    (domain / "__init__.py").write_text("", encoding="utf8")
    (domain / "manifest.json").write_text(
        '{"domain": "example", "version": "1.0.0"}', encoding="utf8"
    )
    (domain / "strings.json").write_text("{}", encoding="utf8")
    (domain / "translations" / "en.json").write_text("{}", encoding="utf8")
    (tmp_path / "hacs.json").write_text('{"name": "Example"}', encoding="utf8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "conftest.py").write_text(
        "def auto(enable_custom_integrations): ...\n", encoding="utf8"
    )
    workflows = tmp_path / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "validate.yml").write_text(
        "uses: hacs/action@main\nuses: home-assistant/actions/hassfest@master\n",
        encoding="utf8",
    )
    (tmp_path / "README.md").write_text(
        "[![x](https://my.home-assistant.io/badges/marketplace_repository.svg)]"
        "(https://my.home-assistant.io/redirect/marketplace_repository/"
        "?owner=o&repository=r&category=integration)\n",
        encoding="utf8",
    )
    return tmp_path


def test_homeassistant_kind_passes_section_9(ha_repo: Path) -> None:
    findings = audit(ha_repo)
    assert not [f for f in findings if f["rule"].startswith("H")]
    # not a package: top-level tests/ and no packaging rules
    assert rules(findings).isdisjoint({"L3", "P2", "P4", "P5"})
    assert not [m for m in messages(findings, "L4") if "invoke.yaml" in m]
    assert rules(findings).isdisjoint({"F9"})  # via minchin.tasks


def test_homeassistant_kind_reports_deviations(ha_repo: Path) -> None:
    domain = ha_repo / "custom_components" / "example"
    (domain / "manifest.json").write_text('{"domain": "example"}', encoding="utf8")
    (domain / "translations" / "en.json").unlink()
    (ha_repo / "hacs.json").unlink()
    (ha_repo / "invoke.yaml").write_text("releaser: {}\n", encoding="utf8")
    (ha_repo / ".github" / "workflows" / "validate.yml").unlink()
    (ha_repo / "README.md").write_text("x", encoding="utf8")
    (ha_repo / "pyproject.toml").write_text(
        HA_PYPROJECT.replace('version = "0"', 'version = "1.0.0"').replace(
            '"ruff >= 0.14",', '"ruff >= 0.14",\n  "homeassistant >= 2025.1",'
        ),
        encoding="utf8",
    )
    found = " | ".join(
        f"{f['rule']}: {f['msg']}" for f in audit(ha_repo) if f["rule"][0] == "H"
    )
    assert "H2: custom_components/example/translations/en.json missing" in found
    assert "H2: hacs.json missing" in found
    assert "H3: custom_components/example/manifest.json has no 'version'" in found
    assert "H3: pyproject version should be '0'" in found
    assert "H3: invoke.yaml present" in found
    assert "H5: direct 'homeassistant' dependency" in found
    assert "H9: no workflow runs hacs/action" in found
    assert "H9: no workflow runs hassfest" in found
    assert "H11: README.md has no" in found


def test_old_workflows_are_replaced_by_format_check(tooling_repo: Path) -> None:
    workflows = tooling_repo / ".github" / "workflows"
    workflows.mkdir(parents=True)
    for name in ("check.yml", "isort.yml"):
        (workflows / name).write_text("", encoding="utf8")
    found = messages(audit(tooling_repo), "A1")
    assert ".github/workflows/format-check.yaml missing" in found
    assert any(m.startswith(".github/workflows/check.yml present") for m in found)
    assert any(m.startswith(".github/workflows/isort.yml present") for m in found)
    (workflows / "format-check.yaml").write_text("", encoding="utf8")
    (workflows / "check.yml").unlink()
    (workflows / "isort.yml").unlink()
    assert messages(audit(tooling_repo), "A1") == []


def test_non_v_tags_are_flagged(tooling_repo: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tooling_repo)], check=True)
    git = ["git", "-C", str(tooling_repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "commit", "-q", "--allow-empty", "-m", "x"], check=True)
    for tag in ("1.0.0", "v2.0.0"):
        subprocess.run([*git, "tag", tag], check=True)
    flagged = messages(audit(tooling_repo), "L6")
    assert len(flagged) == 1
    assert "1.0.0" in flagged[0]
    assert "v2.0.0" not in flagged[0]


def test_survey_writes_a_report_and_skips_forks(tmp_path: Path) -> None:
    root = tmp_path / "root"
    for name, remote in (
        ("mine", "https://github.com/minchinweb/mine.git"),
        ("upstream", "https://github.com/someoneelse/upstream.git"),
    ):
        repo = root / name
        repo.mkdir(parents=True)
        (repo / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf8")
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        subprocess.run(
            ["git", "-C", str(repo), "remote", "add", "origin", remote], check=True
        )
    out = tmp_path / "out" / "DEVIATIONS.md"
    subprocess.run(
        [sys.executable, str(SURVEY), str(root), str(out)],
        capture_output=True,
        text=True,
        check=True,
    )
    text = out.read_text(encoding="utf8")
    assert "**mine**" in text
    assert "**upstream**" not in text
    assert "## Skipped" in text
    assert "upstream" in text.split("## Skipped")[1]
