# Copyright (c) 2026 W. Minchin (MinchinWeb)
"""Mechanical checks of a Python project against python-style-guide/STYLE.md.

Usage: python audit.py PROJECT_DIR [--json]

Reports findings tagged with STYLE.md rule numbers. It only reads files; it
never changes anything. Judgement calls (library vs app, what to do about a
finding) are left to the caller.

Levels: "fix" = clear deviation, "check" = might be fine, look first,
"info" = informational.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib

CANON_FILES = {  # lower-case name -> canonical name
    "readme.rst": "README.rst",
    "readme.md": "README.md",
    "changelog.rst": "CHANGELOG.rst",
    "license.txt": "LICENSE.txt",
    "license": "LICENSE.txt",
    "license.rst": "LICENSE.txt",
    "license.md": "LICENSE.txt",
    "tasks.py": "tasks.py",
    "invoke.yaml": "invoke.yaml",
    ".editorconfig": ".editorconfig",
    ".gitignore": ".gitignore",
    ".gitattributes": ".gitattributes",
}
REQUIRED_FILES = [
    "pyproject.toml",
    "tasks.py",
    "invoke.yaml",
    ".editorconfig",
    ".gitignore",
    ".gitattributes",
]
DEPRECATED_RUFF_TOP = {
    "select",
    "ignore",
    "fixable",
    "unfixable",
    "extend-select",
    "per-file-ignores",
    "isort",
    "flake8-copyright",
}
# F3: ruff checks exactly these; black formats and isort sorts
WANTED_RULES = {
    "CPY001",
    "I002",
    "PTH",
    "F",
    "DJ",
    "N818",
    # bugbear: only the near-certain bugs, by code
    "B002",
    "B003",
    "B006",
    "B008",
    "B012",
    "B014",
    "B015",
    "B016",
    "B017",
    "B018",
    "B019",
    "B020",
    "B021",
    "B023",
    "B025",
    "B029",
    "B030",
    "B031",
    "B032",
    "B033",
    "B035",
    "B039",
    "B904",
}
SKIP_DIRS = {
    ".venv",
    "env",
    "build",
    "dist",
    "node_modules",
    "_vendor",
    "migrations",
    "__pycache__",
    ".git",
}


def check_homeassistant(root, pp, project, tool, wf, add) -> None:
    """STYLE.md section 9 (H1-H11): a HACS custom integration."""
    domains = [
        p
        for p in (root / "custom_components").glob("*")
        if p.is_dir() and not p.name.startswith((".", "__"))
    ]
    if len(domains) != 1:
        add("H2", f"want one custom_components/<domain>/, found {len(domains)}")
    for domain in domains:
        rel = f"custom_components/{domain.name}"
        for need in ("manifest.json", "__init__.py", "translations/en.json"):
            if not (domain / need).exists():
                add("H2", f"{rel}/{need} missing")
        manifest_path = domain / "manifest.json"
        if manifest_path.exists():
            try:
                manifest = json.loads(manifest_path.read_text(encoding="utf8"))
            except json.JSONDecodeError as e:
                add("H2", f"{rel}/manifest.json does not parse: {e}")
            else:
                if "version" not in manifest:
                    add("H3", f"{rel}/manifest.json has no 'version'")
        if (domain / "const.py").exists():
            add("H2", f"{rel}/const.py should be constants.py", "check")
        if not (domain / "strings.json").exists():
            add("H8", f"{rel}/strings.json missing", "check")
    if not (root / "hacs.json").exists():
        add("H2", "hacs.json missing")
    first_party = tool.get("isort", {}).get("known_first_party")
    if "custom_components" not in (first_party or []):
        add("H2", "[tool.isort] known_first_party lacks 'custom_components'")
    if project.get("version") != "0":
        add("H3", "pyproject version should be '0'; manifest.json has the version")
    if (root / "invoke.yaml").exists():
        add("H3", "invoke.yaml present; minchin.releaser can't bump manifest.json")
    dev = " ".join(
        d
        for grp in pp.get("dependency-groups", {}).values()
        for d in grp
        if isinstance(d, str)
    )
    if "pytest-homeassistant-custom-component" not in dev:
        add("H5", "pytest-homeassistant-custom-component not in a dependency group")
    if re.search(r"(?<![-\w])homeassistant\s*[<>=!~ ]", dev + " "):
        add("H5", "direct 'homeassistant' dependency; the pytest plugin pins it")
    conftest = root / "tests" / "conftest.py"
    if not conftest.exists() or "enable_custom_integrations" not in (
        conftest.read_text(encoding="utf8", errors="ignore")
    ):
        add("H6", "tests/conftest.py doesn't use enable_custom_integrations", "check")
    if tool.get("uv", {}).get("package") is not False:
        add("H1", "[tool.uv] package should be false")
    validate = " ".join(
        p.read_text(encoding="utf8", errors="ignore") for p in wf.glob("*.y*ml")
    )
    for action in ("hacs/action", "hassfest"):
        if action not in validate:
            add("H9", f"no workflow runs {action}")
    if (root / "README.rst").exists() and not (root / "README.md").exists():
        add("H10", "README.rst should be README.md (HACS renders the README)")
    readme = root / "README.md"
    if readme.exists():
        text = readme.read_text(encoding="utf8", errors="ignore")
        if "my.home-assistant.io/redirect/marketplace_repository" not in text:
            add("H11", "README.md has no 'Install to my Home Assistant' link")
        elif "category=integration" not in text:
            add("H11", "marketplace_repository link lacks category=integration")


def main() -> int:
    root = Path(sys.argv[1]).resolve()
    findings: list[dict] = []

    def add(rule: str, msg: str, level: str = "fix") -> None:
        findings.append({"rule": rule, "level": level, "msg": msg})

    names = {p.name for p in root.iterdir()}
    pp_path = root / "pyproject.toml"
    pp: dict = {}
    pp_text = ""
    if pp_path.exists():
        pp_text = pp_path.read_text(encoding="utf8")
        try:
            pp = tomllib.loads(pp_text)
        except tomllib.TOMLDecodeError as e:
            add("P1", f"pyproject.toml does not parse: {e}")
    project, tool = pp.get("project", {}), pp.get("tool", {})
    # STYLE.md sections 8 and 9: tooling repos (scripts, plugins) and Home
    # Assistant integrations aren't packages
    kind = tool.get("python-style", {}).get("kind", "library")
    homeassistant = kind == "homeassistant"
    packaged = kind not in ("tooling", "homeassistant")

    # --- F: black, isort, ruff ------------------------------------------
    if "flake8" in tool:
        add("F1", "[tool.flake8] present; remove it (ruff checks the F3 rules)")
    all_deps = [d for d in project.get("dependencies", []) if isinstance(d, str)]
    for grp in list(pp.get("dependency-groups", {}).values()) + list(
        project.get("optional-dependencies", {}).values()
    ):
        all_deps += [d for d in grp if isinstance(d, str)]
    for d in all_deps:
        if re.match(r"flake8\b", d, re.IGNORECASE):
            add("F1", f"dependency {d!r}; flake8 is not used")

    black = tool.get("black")
    if black is None:
        add("F5", "no [tool.black] configuration")
    else:
        if black.get("line-length") != 88:
            add("F2", f"black line-length is {black.get('line-length')!r}, want 88")
        if not black.get("force-exclude"):
            add("F6", "black force-exclude not set", "check")

    iso = tool.get("isort")
    if iso is None:
        add("F4", "no [tool.isort] configuration")
    else:
        if iso.get("profile") != "black":
            add("F4", f"isort profile is {iso.get('profile')!r}, want 'black'")
        if iso.get("line_length") != 88:
            add("F2", f"isort line_length is {iso.get('line_length')!r}, want 88")
        if iso.get("force_sort_within_sections") is not True:
            add("F4", "isort force_sort_within_sections is not true")
        sections = [s.upper() for s in iso.get("sections", [])]
        for s in ("django", "pelican"):
            if s.upper() not in sections or f"known_{s}" not in iso:
                add("F4", f"isort section {s!r} missing from sections/known_{s}")
        if iso.get("filter_files") is not True:
            add("F6", "isort filter_files is not true", "check")

    ruff = tool.get("ruff")
    if ruff is None:
        add("F3", "no [tool.ruff] configuration")
    else:
        for k in sorted(DEPRECATED_RUFF_TOP & ruff.keys()):
            add(
                "F3", f"[tool.ruff] top-level {k!r} is deprecated; use [tool.ruff.lint]"
            )
        if "format" in ruff:
            add("F1", "[tool.ruff.format] present; black formats, not ruff")
        lint = ruff.get("lint", {})
        if lint.get("extend-select"):
            add("F3", "lint.extend-select used; use select (ruff's defaults off)")
        sel = set(lint.get("extend-select", [])) | set(lint.get("select", []))
        missing = WANTED_RULES - sel
        if missing:
            add("F3", f"rules not selected: {' '.join(sorted(missing))}")
        extra = sel - WANTED_RULES
        if extra:
            add("F3", f"rules beyond F3's list: {' '.join(sorted(extra))}", "check")
        if ruff.get("force-exclude") is not True:
            add("F6", "ruff force-exclude is not true")
    joined = " ".join(all_deps)
    # minchin.tasks depends on taplo and validate-pyproject
    shared_tasks_dep = re.search(r"minchin[.-]tasks", joined, re.IGNORECASE)
    for need in (
        "black",
        "isort",
        "ruff",
        "taplo",
        "validate-pyproject",
        "invoke",
        "pytest",
    ):
        if need in ("taplo", "validate-pyproject") and shared_tasks_dep:
            continue
        if need not in joined:
            add(
                "F9" if need in ("taplo", "validate-pyproject") else "D2",
                f"{need!r} not in any dependency group",
            )

    # --- D: dependencies -------------------------------------------------
    dyn = set(project.get("dynamic", []))
    for k in ("dependencies", "optional-dependencies"):
        if k in dyn:
            add("D2", f"{k!r} is dynamic; make it static in pyproject.toml")
    if (root / ".requirements").exists():
        add("D2", ".requirements/ folder exists (pip-tools layering)")
    for f in sorted(names):
        if re.match(r"requirements.*\.(txt|in)$", f):
            add("D2", f"{f} at repo root; fold into pyproject.toml / uv.lock")
    if not (root / "uv.lock").exists():
        add("D3", "uv.lock missing")
    if "dependency-groups" not in pp:
        add("D2", "no [dependency-groups]")

    # --- P: pyproject ----------------------------------------------------
    for f in ("setup.py", "setup.cfg", "MANIFEST.in"):
        if f in names:
            add("P1", f"{f} present")
    if not project.get("requires-python"):
        add("P3", "requires-python not set")
    reqs = " ".join(pp.get("build-system", {}).get("requires", []))
    if packaged:
        m = re.search(r"setuptools\s*>=\s*(\d+)", reqs)
        if not m or int(m.group(1)) < 77:
            add("P2", f"build-system requires {reqs!r}; want setuptools >= 77")
        if "wheel" in reqs:
            add("P2", "'wheel' in build-system.requires is not needed")
        if isinstance(project.get("license"), dict):
            add("P2", "license is a table; use an SPDX string")
        if any(c.startswith("License ::") for c in project.get("classifiers", [])):
            add("P2", "'License ::' classifier present; the SPDX license replaces it")
        if "license-files" not in project:
            add("P2", "license-files missing")
        extra_dyn = dyn - {"version", "readme"}
        if extra_dyn:
            add("P4", f"dynamic has extra fields: {sorted(extra_dyn)}")
        sdyn = tool.get("setuptools", {}).get("dynamic", {})
        if "version" in dyn and "attr" not in sdyn.get("version", {}):
            add("P4", "version is dynamic but not read via 'attr'")
        if "version" not in dyn and "version" in project:
            add(
                "P4",
                f"static version {project['version']!r}; want dynamic via __version__",
                "check",
            )
        if "Development Status" not in re.sub(r"(?m)^\s*[^#\s].*$", "", pp_text):
            add("P5", "commented classifier menu (Development Status) missing")
        urls = {k.lower() for k in project.get("urls", {})}
        for need in ("bug tracker", "repository", "changelog"):
            if need not in urls:
                add("P6", f"[project.urls] lacks {need!r}", "check")

    # --- L: layout -------------------------------------------------------
    if packaged and (root / "minchin").exists():
        if (root / "minchin" / "__init__.py").exists():
            add("L1", "minchin/__init__.py exists; the namespace must not have one")
        if not list((root / "minchin").glob("**/tests")):
            add("L3", "no minchin/<name>/tests/ directory", "check")
        tp = tool.get("pytest", {}).get("ini_options", {}).get("testpaths")
        if tp != ["minchin"]:
            add("L3", f"pytest testpaths is {tp!r}, want ['minchin']")
    for d in ("test", "tests"):
        if packaged and (root / d).is_dir():
            add("L3", f"top-level {d}/ exists; move into the package as tests/")
    if (root / "env").exists():
        add("L4", "env/ folder exists; use .venv/ only")
    gitignore = root / ".gitignore"
    gi = (
        gitignore.read_text(encoding="utf8", errors="ignore")
        if gitignore.exists()
        else ""
    )
    for need in (".venv", "dist", "build"):
        if need not in gi:
            add("L4", f".gitignore does not mention {need!r}", "check")
    present = {n.lower(): n for n in names}
    for low, canon in CANON_FILES.items():
        if low in present and present[low] != canon:
            add("L4", f"{present[low]} should be {canon}")
    if not any(n.lower().startswith("readme") for n in names):
        add("L4", "no README")
    root_cl = [n for n in names if n.lower().startswith("changelog")]
    docs_cl = [
        p.name
        for p in (root / "docs").glob("*")
        if p.name.lower().startswith("changelog") and p.suffix == ".rst"
    ]
    if not root_cl and not docs_cl:
        add("L5", "no changelog (CHANGELOG.rst, or docs/changelog.rst)")
    if root_cl and docs_cl:
        add("L5", f"changelog in both {root_cl[0]} and docs/{docs_cl[0]}; keep one")
    for n in docs_cl:
        if n != "changelog.rst":
            add("L5", f"docs/{n} should be docs/changelog.rst")
    inv = root / "invoke.yaml"
    m = (
        re.search(r"changelog:\s*(\S+)", inv.read_text("utf8"))
        if inv.exists()
        else None
    )
    if m and not (root / m.group(1)).exists():
        add("L5", f"invoke.yaml changelog: {m.group(1)} does not exist")
    if not any(n.lower().startswith(("license", "licence")) for n in names):
        add("L4", "no LICENSE.txt")
    for n in REQUIRED_FILES:
        if n == "invoke.yaml" and not packaged:
            continue
        if n.lower() not in present:
            add("L4", f"{n} missing")

    # --- A: CI -----------------------------------------------------------
    wf = root / ".github" / "workflows"
    for f, rule in (("format-check.yaml", "A1"), ("test.yml", "A2")):
        if not (wf / f).exists():
            add(rule, f".github/workflows/{f} missing")
    for old in ("check.yml", "isort.yml"):
        if (wf / old).exists():
            add("A1", f".github/workflows/{old} present; format-check.yaml replaces it")
    if (root / ".pre-commit-config.yaml").exists():
        add("A3", ".pre-commit-config.yaml present; pre-commit is not used")
    dependabot = ("dependabot.yaml", "dependabot.yml")
    if not any((root / ".github" / n).exists() for n in dependabot):
        add("A4", "no .github/dependabot.yaml", "check")

    # --- L6: release tags ------------------------------------------------
    tags = subprocess.run(
        ["git", "-C", str(root), "tag"], capture_output=True, text=True, check=False
    ).stdout.split()
    bad_tags = [t for t in tags if not re.fullmatch(r"v\d+(\.\d+)*", t)]
    if bad_tags:
        shown = ", ".join(bad_tags[:5]) + (" ..." if len(bad_tags) > 5 else "")
        add("L6", f"{len(bad_tags)} tag(s) not in vX.Y.Z form: {shown}", "check")

    # --- tasks.py --------------------------------------------------------
    tp = root / "tasks.py"
    if tp.exists():
        t = tp.read_text(encoding="utf8", errors="ignore")
        # tasks pulled in with `from x import *` can't be seen from here
        # the shared tasks (minchin.tasks, or the older
        # minchin.releaser.dev_tasks) satisfy D5 and F8 as-is
        shared = re.search(r"from minchin\.(tasks|releaser\.dev_tasks) import", t)
        lvl = "check" if re.search(r"import \*", t) else "fix"
        for task in () if shared else ("update", "upgrade", "lint", "test", "check"):
            if not re.search(rf"def {task}\(", t):
                rule = "D5" if task in ("update", "upgrade") else "F8"
                add(rule, f"tasks.py has no {task!r} task", lvl)
        if not shared and not re.search(r"name=\"format\"|def format\(", t):
            add("F8", "tasks.py has no 'format' task", lvl)

    # --- H: Home Assistant integrations ---------------------------------
    if homeassistant:
        check_homeassistant(root, pp, project, tool, wf, add)

    # --- C: code (informational) ----------------------------------------
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        # prune before descending: .venv and friends can hold 100k files
        dirnames[:] = [
            d for d in dirnames if d not in SKIP_DIRS and not d.endswith(".egg-info")
        ]
        skip_names = {"setup.py", "tasks.py", "__init__.py"}
        files += [
            Path(dirpath) / f
            for f in filenames
            if f.endswith(".py") and f not in skip_names
        ]
    future = "from __future__ import annotations"
    no_future = [
        p for p in files if future not in p.read_text(encoding="utf8", errors="ignore")
    ]
    if files and no_future:
        add(
            "C1",
            f"{len(no_future)} of {len(files)} modules lack "
            "'from __future__ import annotations' (ruff --fix adds it)",
            "info",
        )

    if "--json" in sys.argv:
        print(json.dumps(findings, indent=2))
    else:
        print(f"# {root.name} ({kind}): {len(findings)} findings")
        for f in sorted(findings, key=lambda f: (f["rule"], f["msg"])):
            print(f"[{f['rule']}] ({f['level']}) {f['msg']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
