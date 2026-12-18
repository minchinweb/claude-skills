Changelog
=========

- :support:`-` this repo's ruff checks F3's longer list too (``F``, ``DJ``,
  ``N818`` and bugbear rules)
- :feature:`-` update the bundled style guide to 04a5de6: ruff (F3) also
  checks ``F``, ``DJ``, ``N818`` and a list of bugbear rules that catch real
  bugs; ``audit`` expects that list.
- :feature:`-` ``audit`` expects ``.github/workflows/format-check.yaml`` (A1)
  and flags a leftover ``check.yml`` or ``isort.yml``; this repo's own
  ``check.yml`` is replaced by it. Bundled style guide is now b62b5b2.
- :support:`-` this repo now follows the style guide's formatting: black and
  isort, with ruff checking only ``CPY001``, ``I002`` and ``PTH``; files gained
  copyright notices and ``from __future__ import annotations``. The bundled
  style guide is now c737bcc (A5: the ``format-check.yaml`` workflow;
  black and isort marked for Python 3.11+; isort skips git-ignored files).
- :feature:`-` update the bundled style guide to a1aa520: black formats and
  isort sorts again, and ruff only checks ``CPY001``, ``I002`` and ``PTH``.
  ``audit`` checks ``[tool.black]`` and ``[tool.isort]`` (F2, F4-F6), flags
  ``[tool.ruff.format]``, ``extend-select`` and extra ruff rules, and reads
  H2's ``known_first_party`` from ``[tool.isort]``.
- :feature:`-` ``readable-layout-plain`` 0.6.3: the end-of-turn rule shows
  when its turn ended, not the time it was last drawn; a rule whose turn end is
  not known shows no clock. A resumed session's rules get their times from the
  transcript (``hooks/stamps.py`` reads the ``turn_duration`` entries).
- :feature:`-` ``readable-layout-plain`` 0.6.2: the You and Claude boxes show
  the time at the right of their top rule: when the prompt was sent, when the
  answer ended. Times for a resumed session come from its transcript file, read
  by ``hooks/stamps.py`` (needs Python); the cache clock, ``/cache-age`` and
  ``/keepalive`` start from the transcript's last turn too. Each cache refresh
  prints a ``Keeping the prompt cache warm at`` status line.
- :feature:`-` ``readable-layout-plain`` 0.6.1: finds earlier turns' final
  answers by reading the session's transcript instead of keeping its own store,
  so resumed sessions and transcripts from before 0.6.0 get the answer box too.
  Callouts are now indented on both sides.
- :feature:`-` ``readable-layout-plain`` 0.6.0: only each turn's final answer
  gets the Claude box; text between tool calls is an indented note in the
  normal text color (no longer dimmed); ``> [!NOTE]``-style alert blocks draw
  as colored callouts; the new ``calloutHint`` option tells Claude about both.
  Ideas borrowed from prismantis.
- :feature:`-` ``statusline`` script: the model name is colour coded (Haiku
  cyan, Sonnet yellow, Opus magenta, Fable bright blue, anything else white).
- :feature:`-` ``statusline`` script: the week figure shows the days until the
  weekly limit resets, e.g. ``week: 18% (6d)``.
- :feature:`-` ``dependabot`` plugin: ``alerts`` skill reads a repo's open
  Dependabot alerts, raises the minimums, and ships the fix as a git-flow hotfix
  branch from the latest release tag, then asks before merging it in.
- :support:`-` update the bundled style guide to e5c6d32 (C8: every test suite
  includes an always-pass smoke test); the ``audit`` skill now lists C8 among
  the rules to check by eye.
- :feature:`-` ``audit`` checks H11 for the ``marketplace_repository`` link
  (Home Assistant 2026.11 and later), replacing ``hacs_repository``; the
  bundled style guide is now 7a0fbfb.
- :feature:`-` ``statusline`` script: shows a green ``rc`` at the far right
  while the session is under Remote Control.
- :feature:`-` ``audit`` checks rule H11 (Home Assistant projects need an
  "Install to my Home Assistant" ``hacs_repository`` link in ``README.md``).
- :support:`-` update the bundled style guide to 5c539f2: H11, the copyright
  and ``__future__`` rules, and ``SIM108`` ignored.
- :feature:`-` ``audit`` understands ``kind = "homeassistant"`` (STYLE.md
  section 9, H rules): Home Assistant custom integrations skip the packaging
  rules and are checked for the ``custom_components/<domain>/`` layout,
  ``manifest.json`` version, ``hacs.json``, test setup and HACS/hassfest CI.
- :bug:`-` ``audit`` accepts ``minchin.tasks`` (imported in ``tasks.py`` and
  as a dependency, which brings taplo and validate-pyproject) for D5, F8 and
  F9, matching the current templates.
- :feature:`-` ``git`` plugin: ``commit`` skill writes a 🤖-prefixed message
  and commits the staged changes, or with nothing staged, only what Claude
  changed this session.
- :feature:`-` ``statusline`` plugin: ``install`` skill installs the
  status line (directory shortened to fit the terminal) and warns before
  replacing a different one. A ``SessionStart`` hook refreshes an unmodified
  installed copy when the plugin updates.

- :feature:`-` ``audit`` accepts tasks imported from
  ``minchin.releaser.dev_tasks`` as satisfying the task rules (D5, F8).
- :feature:`-` ``audit`` accepts the changelog at ``CHANGELOG.rst`` or
  ``docs/changelog.rst`` (one copy only), and checks that ``invoke.yaml``
  points at it (rule L5).
- :feature:`-` ``python-style`` plugin: ``audit`` and ``survey`` skills, with
  the style guide bundled as a git submodule.
- :support:`-` follow the style guide's "tooling" kind: ruff, ``uv.lock``,
  ``tasks.py``, CI, and tests for ``audit.py`` and ``survey.py``.
- :feature:`-` ``audit`` flags release tags that aren't in ``vX.Y.Z`` form
  (rule L6).
- :release:`1.0.0 <2026-10-21>`
