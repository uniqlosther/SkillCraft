# SkillCraft

SkillCraft is an agent skill for auditing, hardening, optimizing, and porting Minecraft Paper/Folia/Spigot plugins. Folia migration is one mode; the skill also covers security, performance, GUI, colour/text, architecture, stability, testing, managed forks, and bytecode patching.

It scans a plugin's source, plans the conversion, rewrites legacy schedulers and synchronous teleports, hardens command and event permission gaps, verifies the result, and optionally prepares a managed GitHub fork that tracks upstream with [GitFile](https://github.com/ProjectUnified/GitFile).

The output is one build that supports Paper, Folia, and Spigot. Folia is detected at runtime, so the same jar keeps working on Spigot.

## Modes

| Mode | Trigger | What ships |
|---|---|---|
| `port` | "port to Folia", "make it Folia-supported" | Full 13-phase port: conversion, SchedulerFacade, fallback branch, descriptor flag last, tests, manual Folia checklist |
| `audit` | "audit", "review", "make it better" | Read-only scan report grouped by family with fixes; default entry point |
| `build` | "build a plugin", "add a feature" | New feature or plugin in the target stack, with tests |
| `gui` | "build a GUI", "make a menu" | InventoryHolder-based menus, pagination, click guards, MiniMessage titles |
| `color` | "convert ChatColor", "use MiniMessage" | Components/MiniMessage rewrite, boundary deserializer, no legacy codes |
| `harden` | "harden", "secure this plugin" | Security pass over SEC001-SEC030 plus stability fixes |
| `optimize` | "optimize", "make it faster" | Spark-measured hot-path fixes; `spark-measured:` note records before/after |
| `fork` | "fork this plugin", "sync our fork" | Fork workflow via GitFile `update-upstream.yml`, attribution preserved |
| `bytecode` | "decompile", "read this closed-source plugin" | `pasta` external-JAR lane (source-less plugins only), output in `work/` |

Default "make this plugin better": run `audit`, report findings, then proceed with `port`/`build`/`harden`/`optimize` as the findings dictate. Never silently rewrite.

## Requirements

- Python 3.10 or newer. The analyzer, link rewriter, and fork script use only the standard library.
- `git` for the fork workflow.
- GitHub CLI (`gh`) authenticated with `gh auth login` for the fork workflow.
- A JDK and the plugin's own build tool to compile the converted plugin.
- A real Folia server for the manual runtime checklist. Static analysis and unit tests do not prove Folia runtime safety.

## Install

`scripts/install_skill.py` copies `skills/skillcraft/SKILL.md` plus this repository's `scripts/` and `references/` into the computed skill directory. It prints every destination and never writes outside it.

```bash
# Claude Code, project scope.
python scripts/install_skill.py --target claude-code --scope project

# OpenCode, global scope.
python scripts/install_skill.py --target opencode --scope global

# Both hosts, print destinations only.
python scripts/install_skill.py --target all --scope project --dry-run
```

### Claude Code

| Scope | Destination |
| --- | --- |
| project | `<repo>/.claude/skills/skillcraft` |
| global | `~/.claude/skills/skillcraft` |

Claude Code loads a skill from `SKILL.md` inside a skill directory. The documented locations are `~/.claude/skills/<name>/SKILL.md` for personal skills and `.claude/skills/<name>/SKILL.md` for project skills. Source: https://code.claude.com/docs/en/skills.

`.claude-plugin/plugin.json` also declares this repository as a Claude Code plugin whose skill lives at `skills/skillcraft/SKILL.md`.

### OpenCode

| Scope | Destination |
| --- | --- |
| project | `<repo>/.opencode/skills/skillcraft` |
| global | `~/.config/opencode/skills/skillcraft` |

OpenCode discovers skills in `.opencode/skills/<skill-id>/SKILL.md` and in the global config directory. Source: https://opencode.ai/docs/skills. `examples/opencode.jsonc` is a sample config; JSONC allows comments and trailing commas.

### Repository skill

The root `SKILL.md` is self-contained. Copy it into an agent that reads a single project instruction file, or point the agent at this repository and ask it to follow `SKILL.md`.

### Skill validation

`scripts/validate_skill.py` checks the frontmatter and body rules used by both skill copies. Without `--root-skill` it requires `name` to match the parent directory; with `--root-skill` it validates a standalone `SKILL.md` such as the repo root copy.

```bash
python scripts/validate_skill.py skills/skillcraft
python scripts/validate_skill.py . --root-skill
```

It checks the closing frontmatter delimiter, the `name` pattern and 4-64 character length, the 1-1024 character `description` containing `Use when` or `Use for`, a body of at most 500 lines, and non-empty `scripts/`/`references/` directories when present. Exit code is 0 for valid and 1 for invalid. See `references/skill-authoring.md`.

## Compatibility

| Platform | Status | Evidence |
| --- | --- | --- |
| Paper | compiled in fixtures; runtime not tested in CI | mvn fixture build |
| Folia | static only; runtime UNVERIFIED | manual checklist in SKILL.md |
| Spigot | fallback code path only; runtime UNVERIFIED | none |

## Migration from folia-migrator

The skill was previously named `folia-migrator`. Its old repository URL, `github.com/uniqlovedb4/folia-migrator`, is dead because the account is suspended; there is no live link to preserve. The current repository is https://github.com/uniqlosther/SkillCraft. To move an installed copy to the current skill, re-install:

```bash
python scripts/install_skill.py --target all --scope project
```

## Quick start

```bash
# Scan a plugin. Markdown report on stdout; exit 1 when findings exist.
python scripts/analyze.py path/to/plugin

# Machine-readable report.
python scripts/analyze.py path/to/plugin --format json --output report.json

# Preview fork link rewrites without writing.
python scripts/rewrite_links.py . --upstream OWNER/REPO --target YOUR/REPO

# Apply the rewrites.
python scripts/rewrite_links.py . --upstream OWNER/REPO --target YOUR/REPO --apply

# Create or verify a fork and prepare GitFile files. Requires clean tree and --yes.
python scripts/fork.py --repo-dir . --upstream OWNER/REPO --yes

# Optional bytecode lane for a plugin that ships without sources.
python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar
```

Analyzer exit codes: `0` no findings, `1` findings, `2` missing directory or invalid arguments.

## Three worked prompts

### 1. Port an existing plugin

```text
Make this plugin Folia-supported. Scan it, convert the schedulers and teleports,
harden commands and listeners, and show me the report. Do not add folia-supported
until the code fixes are done.
```

The skill inventories the source, runs `scripts/analyze.py`, replaces legacy scheduling with a `SchedulerFacade`, converts synchronous teleports to `teleportAsync()`, checks entity validity, hardens permission and input paths, and reruns the analyzer until it reports zero findings. It then states which checks were static and which still need a live Folia server.

### 2. Fix one compatibility failure

```text
Port to Folia. The plugin throws "Not the owning thread" when a player uses /home.
Fix the teleport and any scheduler calls on that path.
```

The skill traces the command path, finds the synchronous teleport and any scheduler use, rewrites them with the owning entity scheduler and `teleportAsync()`, then checks the surrounding code for shared state and permission gaps on the same path.

### 3. Prepare a managed fork

```text
Fix Folia compatibility, then prepare a managed GitHub fork with GitFile. Keep the
upstream remote, rewrite the README links to my fork, and show me the diff before
pushing.
```

The skill runs the conversion, then `scripts/fork.py` after `gh auth status` and an explicit `--yes`. It creates or verifies the fork, sets `origin` to the fork and `upstream` to the source, writes `gitfile.json`, `upstream.ref`, `patches/`, the `update-upstream.yml` caller, and `CREDITS.md`, previews link rewrites, and pushes without force.

## How it works

The workflow has thirteen steps and does not skip one:

1. **Acquire** - confirm the source directory, build file, and descriptor.
2. **Baseline** - save the analyzer JSON baseline before changing anything.
3. **Inventory** - list schedulers, teleports, static state, hot events, NMS access, commands, permissions, and input sinks.
4. **Scan** - read the analyzer output by family and cross-check manual findings.
5. **Plan** - order work: security, Folia blockers, structure, performance/stability, GUI/color, descriptor flag last.
6. **Convert and fix** - apply the scheduler, teleport, state, and fallback changes.
7. **Harden** - audit commands, listeners, and scheduled tasks for permission gaps and untrusted input.
8. **Optimize** - require a Spark measurement before changing hot paths.
9. **Structure** - split god classes, wire `onEnable`, inject dependencies, balance listener registration.
10. **GUI and color** - migrate to InventoryHolder menus and MiniMessage/Components.
11. **Verify** - rerun the analyzer, compile against Paper API, run the project's tests, and record what remains manual.
12. **Report** - list rule, file, line, fix, static-versus-live status, and what was left unchanged.
13. **Optional: fork or bytecode** - run the guarded fork workflow or external pasta lane only when asked.

### Analyzer

`scripts/analyze.py` is a stdlib-only static scanner. It reads Java sources and `plugin.yml`/`paper-plugin.yml` descriptors and emits findings with file, line, snippet, and remediation. Findings are heuristics: they point at code that needs review, and they do not prove runtime safety.

```bash
python scripts/analyze.py <plugin-dir>                  # markdown report
python scripts/analyze.py <plugin-dir> --json           # JSON report on stdout
python scripts/analyze.py <plugin-dir> --markdown       # explicit markdown
python scripts/analyze.py <plugin-dir> --summary        # counts per rule
python scripts/analyze.py <plugin-dir> --category folia # limit to a rule family, case-insensitive (repeatable)
python scripts/analyze.py <plugin-dir> --severity high  # only report this severity and above
python scripts/analyze.py <plugin-dir> --fix            # print suggested regex rewrite diff (review before applying)
python scripts/analyze.py <plugin-dir> --fix --apply --unsafe-regex # write suggested regex rewrites (requires --unsafe-regex)
python scripts/analyze.py <plugin-dir> --output report.json --format json
```

### Converter

The conversion rules live in `SKILL.md`, `references/migration-patterns.md`, and `references/folia-api-cheatsheet.md`. The core constraints:

- One build for Paper, Folia, and Spigot.
- Detect Folia with `Class.forName("io.papermc.paper.threadedregions.RegionizedServer")`; keep Folia classes out of the Spigot-only path.
- One `SchedulerFacade` owns every scheduler lookup and call.
- Minimum scheduler delay and period is 1 tick.
- `teleportAsync()` everywhere; never `.get()` or `.join()` on the main thread.
- Never hold `World`, `Block`, `Entity`, or `Player` across async boundaries; re-resolve by UUID or location on the owning thread.

### Fork

`scripts/fork.py` requires a clean git checkout, an authenticated `gh`, and `--yes`. It validates `OWNER/REPO` and the fork name, reuses an existing fork only when its parent matches upstream, configures `origin` and `upstream`, writes the GitFile files, installs the reusable workflow, adds `CREDITS.md`, previews and applies link rewrites, commits, and pushes with `git push -u origin <branch>`. It never force-pushes and never rewrites upstream history.

If `gitfile` is on `PATH`, the script runs `gitfile update-ref`. Otherwise it falls back to `git ls-remote https://github.com/<upstream>.git HEAD` and writes `upstream.ref`. On an unauthenticated host it prints one line and exits 2:

```text
gh is not authenticated. Run `gh auth login`, then retry.
```

PRs opened by the default `GITHUB_TOKEN` do not trigger other workflows. Set `UPDATE_TOKEN` as a fine-grained PAT with `contents: write` and `pull-requests: write` for normal PR checks.

The generated workflow pins `ProjectUnified/GitFile/.github/workflows/update-upstream.yml` by commit SHA: `c41c7726ceada3dba2f9165aba6efe1211d7cd63`. The CI workflow pins `actions/checkout`, `actions/setup-python`, and `actions/setup-java` by commit SHA as well.

`--pasta` enables the optional pasta bytecode lane in `gitfile.json`: it sets `pasta.upstream` to `https://github.com/Summer110622/pasta.git`, adds `pasta.ref` with the tracked ref (`develop` by default), adds `pasta-cli.jar` to `.gitignore`, and writes the pasta attribution into `CREDITS.md`. `--pasta-ref REF` implies `--pasta`; `--pasta` with no ref uses `develop`, and leaving both flags off keeps the lane disabled.

### Pasta bytecode lane (optional)

Source conversion stays the default and is strictly better when plugin sources exist. For a plugin that ships without sources, or when explicitly requested, `scripts/pasta.py` wraps the external MIT-licensed [pasta](https://github.com/Summer110622/pasta) CLI without vendoring its code:

```bash
# Run an already downloaded pasta CLI JAR against a plugin JAR.
python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar

# Or let the runner download the CLI asset first. --sha256 is required.
python scripts/pasta.py --jar path/to/Plugin.jar --download https://github.com/Summer110622/pasta/releases/download/v2.0.0/Folia-Phantom-CLI-2.0.0.jar --sha256 <hash>
```

The runner validates both JAR paths, invokes `java` with the external CLI, and reports the patched artifact (default output directory `patched-plugins/`; override with `--output`). `PASTA_CLI_JAR` can supply the CLI JAR path. Downloads are HTTPS-only, restricted to `github.com` and `*.githubusercontent.com`, capped at 100 MB, verified against the required `--sha256`, and only reported when new or content-changed. Pasta's README describes v2.0.0, ASM 9.7, and the CLI asset `Folia-Phantom-CLI-2.0.0.jar`.

UNVERIFIED: `scripts/pasta.py` was not run against a real external pasta CLI JAR; tests use a fake `java` runner and temporary JARs.

Bytecode patching cannot check `SEC001`-`SEC007` and does not prove thread safety. Pasta's own README warns: "Bytecode transformation cannot guarantee that every Bukkit plugin is Folia-safe. Test patched plugins on a staging server before production use." Run the live Folia manual checklist below on the patched JAR. See `references/pasta-integration.md`.

## Rules

| Family | Rules | Prefix |
| --- | --- | --- |
| Folia | 14 | `FOLIA001`-`FOLIA014` |
| Architecture | 16 | `ARCH001`-`ARCH016` |
| Performance | 20 | `PERF001`-`PERF020` |
| GUI | 19 | `GUI001`-`GUI019` |
| Color | 14 | `COLOR001`-`COLOR014` |
| Security | 30 | `SEC001`-`SEC030` |
| Stability | 18 | `STAB001`-`STAB018` |
| **Total** | **131** | |

The full tables with severity, detection, fix and [A]/[M] flags are in SKILL.md. They are generated from the analyzer's RULES registry by scripts/sync_rulebook.py; CI checks the sync.

## Tests

Run from a clean checkout:

```bash
python -m pytest -q
```

Observed output on Python 3.15.2 with pytest 9.2.0:

```text
115 passed, 18 skipped, 61 subtests passed
```

18 tests are skipped for known detector gaps; fixture-level tests still run and pass. The suite is offline: no network, no GitHub account, no Folia server.

Timing varies. A `PytestDeprecationWarning` about `asyncio_default_fixture_loop_scope` can appear from an installed `pytest-asyncio` plugin. It comes from the environment, not this project, and does not affect the result.

Java fixtures can be compiled against Paper API:

```bash
javac -encoding UTF-8 --release 21 -Xlint:all -cp paper-api.jar \
  fixtures/clean-plugin/src/main/java/dev/example/clean/CleanExamplePlugin.java
```

## Sources

Sources with status `fetched` were retrieved and quoted below; the failed source keeps its failure line.

| URL | Status | Used for |
| --- | --- | --- |
| https://docs.papermc.io/paper/dev/scheduler/ | fetched | Entity scheduler delay/period minimum and Folia requirement |
| https://docs.papermc.io/paper/dev/folia-support/ | fetched | `folia-supported: true` requirement and warning |
| https://docs.papermc.io/paper/dev/entity-teleport/ | fetched | `teleportAsync` behavior and main-thread rule |
| https://docs.papermc.io/folia/reference/overview/ | fetched | Independent, parallel region ticking |
| https://docs.papermc.io/folia/reference/region-logic/ | fetched | Region ownership invariants |
| https://docs.papermc.io/folia/faq/ | fetched | Folia behavior and plugin support |
| https://github.com/ProjectUnified/MineLib | fetched | Runtime platform detection pattern |
| https://github.com/ProjectUnified/GitFile | fetched | `gitfile.json`, `refFile`, `patches`, commands, workflow |
| https://github.com/CraftCanvasMC/Canvas | fetched | Regionized server context and GPL-3.0 license |
| https://github.com/sickn33/agentic-awesome-skills/blob/main/skills/minecraft-bukkit-pro/SKILL.md | fetched | Skill structure reference |
| https://github.com/anthropics/claude-plugins-official/tree/main/plugins/security-guidance | fetched | Security review structure |
| https://code.claude.com/docs/en/security-guidance | fetched | Security guidance reference |
| https://github.com/anthropics/claude-plugins-official/tree/main/plugins/code-review | fetched | Review structure |
| https://code.claude.com/docs/en/code-review | fetched | Code review reference |
| https://github.com/anthropics/claude-plugins-official/tree/main/plugins/feature-dev | fetched | Workflow structure |
| https://github.com/obra/superpowers | fetched | Skill conventions |
| https://github.com/upstash/context7 | fetched | Documentation lookup reference |
| https://code.claude.com/docs/en/skills | fetched | Claude Code skill locations |
| https://opencode.ai/docs/skills | fetched | OpenCode skill locations |
| https://github.com/Summer110622/pasta | fetched | pasta bytecode lane, v2.0.0, ASM 9.7, CLI asset, staging-server warning, default branch |
| https://github.com/Summer110622/pasta/blob/develop/LICENSE | fetched | pasta MIT license and copyright holder |
| https://code.claude.com/docs/en/plugins-reference | fetched | `.claude-plugin/plugin.json` manifest fields |
| https://opencode.ai/docs/config/ | fetched | OpenCode JSONC config schema and locations |
| https://api.github.com/repos/actions/checkout/git/ref/tags/v4 | fetched via `gh api` | `actions/checkout` v4 commit pin |
| https://api.github.com/repos/actions/setup-python/git/ref/tags/v5 | fetched via `gh api` | `actions/setup-python` v5 commit pin |
| https://api.github.com/repos/actions/setup-java/git/ref/tags/v4 | fetched via `gh api` | `actions/setup-java` v4 commit pin |
| https://mcpmarket.com/tools/skills/minecraft-bukkit-pro | **failed, HTTP 429** | Not used. No content copied. |

Verified quotes:

- Scheduler docs: "Unlike the `BukkitScheduler`, the entity scheduler requires the delay and period to be at least 1 tick." and "The entity scheduler is one of the schedulers that are required on Folia."
- Folia support docs: "Marking a plugin as supported on Folia is *not nearly enough* to support Folia." The same page states the plugin cannot run on Folia without `folia-supported: true` in `paper-plugin.yml` or `plugin.yml`.
- Entity teleport docs: "You should **NEVER** call `.get()`/`.join()` on the `teleportAsync` `Future` on the main thread,"
- Folia overview: "Folia splits the chunks within all loaded worlds into independently ticking regions so that the regions are ticked independently and in parallel."
- MineLib `Platform.java`: `FOLIA("io.papermc.paper.threadedregions.RegionizedServer")` with `Class.forName(className)`.
- GitFile README: `gitfile.json` lives at the project root; `upstream`, `ref`/`refFile` (`upstream.ref`), `patches` (default `patches`), and `upstreamDir` (default `.gitfile/upstream`) are the relevant fields; commands include `gitfile update-ref`, `sync`, `update`, `revert`, `apply`, `status`, and `export`.
- pasta README: "Bytecode transformation cannot guarantee that every Bukkit plugin is Folia-safe. Test patched plugins on a staging server before production use." The README also describes v2.0.0, ASM 9.7, the CLI asset `Folia-Phantom-CLI-2.0.0.jar`, and the `develop` default branch.
- pasta LICENSE: "MIT License" and "Copyright (c) 2026 MARVserver".
- Claude Code plugin reference: a plugin manifest is the `plugin.json` file in a plugin's `.claude-plugin/` directory and carries plugin metadata.
- OpenCode config reference: supports JSON and JSONC with the `$schema` value `https://opencode.ai/config.json`; global config loads `skills/`.

### Unverified

- UNVERIFIED: the exact GitHub Actions behavior of the pinned `ProjectUnified/GitFile/.github/workflows/update-upstream.yml@c41c7726ceada3dba2f9165aba6efe1211d7cd63` was not executed. The caller shape comes from the fetched GitFile README.
- UNVERIFIED: no real fork, push, or pull request was run against GitHub. The fork tests use fake runners.
- UNVERIFIED: no plugin was executed on a live Folia server. Runtime safety needs the checklist below.
- UNVERIFIED: the mcpmarket `minecraft-bukkit-pro` page was not read because the fetch returned HTTP 429.
- UNVERIFIED: Canvas runtime behavior beyond its fetched README and GPL-3.0 badge was not tested.

## Limitations

- Static rules are regex-based heuristics. They can miss indirect calls, reflection, generated code, and Kotlin sources.
- The analyzer reads Java and YAML only.
- `SEC003` matches credential-like literals and can flag test data. Review each hit.
- `SEC001` checks command-handler classes for permission checks. Permission logic moved into a service needs manual review.
- `FOLIA009` accepts a `spark-measured` marker; it does not verify that a profile exists.
- `FOLIA010` checks for a plugin-wide entity-validity check and reports the first entity-scheduler site when none exists.
- Compilation and unit tests do not emulate Folia's region threading. MockBukkit does not emulate Folia.
- The fork workflow needs a clean tree and an authenticated `gh`. It never force-pushes.

## Live Folia manual checklist

Run these on a real Folia server with a test world. Record the server build, plugin build, and date.

- [ ] Plugin enables with no `UnsupportedOperationException`, `IllegalStateException`, or "not the owning thread" errors.
- [ ] Every command runs from console and from a player.
- [ ] Every command denies a player without its permission node.
- [ ] Teleports complete, including cross-world teleports, and no main-thread `.get()`/`.join()` appears in the thread dump.
- [ ] Scheduled tasks run at the intended delay and period; no zero-delay scheduling remains.
- [ ] Entity and player tasks stop cleanly after logout, death, or removal.
- [ ] Two players in different regions trigger the same feature at once without shared-state corruption.
- [ ] Config reload runs on the global region scheduler and does not race with region tasks.
- [ ] Chunk load and unload during the feature does not throw.
- [ ] A Spark profile is captured for `PlayerMoveEvent` and `BlockPhysicsEvent` before and after any hot-path change.
- [ ] Server shutdown completes without dangling tasks or thread errors.
- [ ] The same jar starts on Paper and Spigot, with the legacy fallback path active.

## License

MIT. See [LICENSE](LICENSE).

## Credits

- PaperMC documentation and the Folia project for the scheduler, teleport, and region behavior references. PaperMC docs are BSD-2-Clause; documentation prose is CC-BY-SA-4.0; Folia is GPL-3.0.
- [ProjectUnified/MineLib](https://github.com/ProjectUnified/MineLib) (MIT, Copyright (c) 2024 Project Unified) for the runtime platform detection pattern.
- [ProjectUnified/GitFile](https://github.com/ProjectUnified/GitFile) (MIT, Copyright (c) 2025 HSGamer) for per-file patch management and the upstream update workflow.
- [CraftCanvasMC/Canvas](https://github.com/CraftCanvasMC/Canvas) (GPL-3.0) for regionized server context.
- [sickn33/agentic-awesome-skills](https://github.com/sickn33/agentic-awesome-skills) for skill structure reference.
- [anthropics/claude-plugins-official](https://github.com/anthropics/claude-plugins-official) `security-guidance`, `code-review`, and `feature-dev` for review and workflow structure.
- [obra/superpowers](https://github.com/obra/superpowers) for skill conventions.
- [upstash/context7](https://github.com/upstash/context7) for documentation lookup reference.
- [Summer110622/pasta](https://github.com/Summer110622/pasta) (MIT, Copyright (c) 2026 MARVserver) for the optional external bytecode patching lane. pasta code is not vendored.

No third-party skill text was copied. The mcpmarket page returned HTTP 429 and was not used.
