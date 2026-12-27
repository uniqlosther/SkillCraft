# Changelog

## v4.3 — truth-and-safety pass

- Reference rulebooks (`architecture-patterns.md`, `performance-playbook.md`,
  `gui-patterns.md`, `color-and-text.md`, `security-checklist.md`,
  `stability-checklist.md`) now carry generated rule-index blocks kept in sync
  with the analyzer's `RULES` registry; `sync_rulebook.py --check` validates
  them too.
- Auto-fix is gated: `--fix` prints a suggested regex diff plus a warning;
  `--fix --apply` refuses to write unless `--unsafe-regex` is also passed.
  JSON output uses `suggested_fix` (`safe_fix` kept as a compatibility alias).
- `README.md` and `.claude-plugin/plugin.json` rewritten to match the real
  131-rule, 9-mode skill and current test counts.
- `references/migration-patterns.md` shows a single-JAR facade with no
  Folia-only imports and Spigot fallbacks; `references/folia-api-cheatsheet.md`
  adds the work/context decision table.
- Added `references/source-notes.md` and `references/testing-playbook.md`.
- `scripts/pasta.py --download URL` now requires `--sha256`, HTTPS, a
  github.com / *.githubusercontent.com host, and a 100 MB cap, verifies the
  hash before execution, and reports only new or content-changed JARs.
- `--category` is case-insensitive; source discovery skips build/VCS dirs
  (`.git`, `target`, `build`, `out`, `.gradle`, `.idea`).
- `scripts/fork.py` warns when the upstream license cannot be determined and
  omits the "same upstream license" sentence in that case.
- Added `CHANGELOG.md` and `CREDITS.md`.

## v4 — 131 static rules

- 131 static rules across seven families: FOLIA (14), ARCH (16), PERF (20),
  GUI (19), COLOR (14), SEC (30), STAB (18).
- Nine modes: port, audit, build, gui, color, harden, optimize, fork, bytecode.
- Rule tables in `SKILL.md` generated from the analyzer `RULES` registry.

## v2 — initial release

- Initial Folia migration skill, analyzer, and repository scaffolding.
