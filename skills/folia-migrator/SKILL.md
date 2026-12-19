---
name: folia-migrator
description: Make Bukkit, Paper, and Spigot Minecraft plugins Folia-supported. Use when asked to "make this plugin Folia-supported", "port to Folia", or "fix Folia compatibility" - scan the source, rewrite scheduling, teleports, state, fallback, hot events, and security gaps, verify changes, and optionally prepare a managed GitHub fork with GitFile.
---

# folia-migrator

This is the installable copy of the skill. The repository root `SKILL.md` is the full self-contained skill text. This file repeats the triggers and workflow so the skill still works when installed alone.

## Trigger phrases

- "make this plugin Folia-supported"
- "port to Folia"
- "fix Folia compatibility"

## Workflow

Run these phases in order:

1. **Acquire** - confirm plugin source, descriptor, and build file.
2. **Inventory** - list schedulers, teleports, static state, hot events, NMS access, commands, permissions, and untrusted input sinks.
3. **Scan** - run `python scripts/analyze.py <plugin-dir>` (or `--format json`). Exit 1 means findings, 0 means clean.
4. **Plan** - map each `FOLIA001`-`FOLIA010` and `SEC001`-`SEC007` finding to a fix.
5. **Convert** - use one `SchedulerFacade`, runtime detection via `Class.forName("io.papermc.paper.threadedregions.RegionizedServer")` with try/catch fallback, `teleportAsync()`, delay/period >= 1, concurrent state, entity validity, and no blocking on futures. Keep one build for Paper, Folia, and Spigot.
6. **Harden** - audit command permissions, player input, secrets, SQL/shell concatenation, SSRF, and auth bypass. Read every diff hunk.
7. **Verify** - rescan for zero findings, compile against Paper API, run project tests, and complete the live Folia checklist in `README.md`. Static checks and tests do not prove Folia runtime safety.
8. **Profile guidance** - capture a Spark profile before changing `PlayerMoveEvent`/`BlockPhysicsEvent` handlers and record `// spark-measured: ...`.
9. **Report** - rule, severity, file:line, expression, fix or manual follow-up.
10. **Optional Fork** - only with explicit confirmation, authenticated `gh`, and a clean checkout:
    ```bash
    python scripts/fork.py --repo-dir . --upstream OWNER/REPO --yes
    python scripts/fork.py --repo-dir . --upstream OWNER/REPO --pasta --yes
    ```
    Creates the fork, configures `origin`/`upstream`, writes `gitfile.json`, `upstream.ref`, `patches/`, `.gitignore` (`.gitfile/`), the reusable `update-upstream.yml` caller workflow, and `CREDITS.md`; previews and applies link rewrites; commits and pushes without force. Uses `gitfile update-ref` if available, otherwise falls back to `git ls-remote https://github.com/<upstream>.git HEAD`. `--pasta` enables the pasta bytecode lane in `gitfile.json`, adds `pasta.ref` and `pasta-cli.jar` to `.gitignore`, and writes `pasta` attribution into `CREDITS.md`; `--pasta-ref REF` implies `--pasta`.

Optional bytecode lane: when a plugin ships without sources, or the user explicitly asks for pasta, run `python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar` (or `--download`). This wraps the external MIT-licensed pasta tool and does not vendor it. Bytecode patching cannot check `SEC001`-`SEC007` and does not prove thread safety; the patched JAR still needs the live Folia manual checklist. Source conversion remains the default when sources exist. See `references/pasta-integration.md`.

## Reference files

When the full repository is present, read:

- `references/folia-api-cheatsheet.md`
- `references/migration-patterns.md`
- `references/security-checklist.md`
- `references/pasta-integration.md`
- `references/skill-authoring.md`
- `scripts/analyze.py`, `scripts/rewrite_links.py`, `scripts/fork.py`, `scripts/pasta.py`, `scripts/validate_skill.py`, `scripts/install_skill.py`

## Sources

- PaperMC scheduler docs: https://docs.papermc.io/paper/dev/scheduler/
- PaperMC Folia support docs: https://docs.papermc.io/paper/dev/folia-support/
- PaperMC entity teleport docs: https://docs.papermc.io/paper/dev/entity-teleport/
- Folia overview: https://docs.papermc.io/folia/reference/overview/
- Folia region logic: https://docs.papermc.io/folia/reference/region-logic/
- PaperMC Folia FAQ: https://docs.papermc.io/folia/faq/
- ProjectUnified/MineLib: https://github.com/ProjectUnified/MineLib
- ProjectUnified/GitFile: https://github.com/ProjectUnified/GitFile
- CraftCanvasMC/Canvas: https://github.com/CraftCanvasMC/Canvas
- sickn33/agentic-awesome-skills minecraft-bukkit-pro: https://github.com/sickn33/agentic-awesome-skills/blob/main/skills/minecraft-bukkit-pro/SKILL.md
- Anthropic security-guidance: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/security-guidance and https://code.claude.com/docs/en/security-guidance
- Anthropic code-review: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/code-review and https://code.claude.com/docs/en/code-review
- Anthropic feature-dev: https://github.com/anthropics/claude-plugins-official/tree/main/plugins/feature-dev
- superpowers: https://github.com/obra/superpowers
- context7: https://github.com/upstash/context7
- pasta (MIT, Copyright (c) 2026 MARVserver): https://github.com/Summer110622/pasta and https://github.com/Summer110622/pasta/blob/develop/LICENSE
- Claude Code plugin reference: https://code.claude.com/docs/en/plugins-reference
- OpenCode config reference: https://opencode.ai/docs/config/
