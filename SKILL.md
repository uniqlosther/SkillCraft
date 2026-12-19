---
name: folia-migrator
description: Make Bukkit, Paper, and Spigot Minecraft plugins Folia-supported. Use when asked to "make this plugin Folia-supported", "port to Folia", or "fix Folia compatibility" - scans the source for legacy schedulers, synchronous teleports, shared static state, missing platform fallback, hot events, and security gaps; rewrites the code using Paper/Folia APIs with Spigot fallback; verifies with tests and a manual Folia checklist; optionally prepares a managed GitHub fork with GitFile.
---

# folia-migrator

Use this skill for any of these requests:

- "make this plugin Folia-supported"
- "port to Folia"
- "fix Folia compatibility"

Work in this order. Do not skip a step.

1. Acquire
2. Inventory
3. Scan
4. Plan
5. Convert
6. Harden
7. Verify
8. Profile guidance
9. Report
10. Optional Fork

## 1. Acquire

Confirm the plugin source directory exists and contains at least one `.java` file and a `plugin.yml` or `paper-plugin.yml`. Read the project's build file to learn Java level, Paper/Spigot API version, and dependencies.

If a remote archive or repository is given, fetch or clone it into the working directory first. Never commit build output, `.env`, credentials, or downloaded jars.

## 2. Inventory

List:

- Source files and packages.
- Descriptor files, commands, permissions, and dependencies.
- Scheduler calls: `Bukkit.getScheduler`, `getServer().getScheduler`, `BukkitRunnable`, `runTaskLater`, `runTaskTimer`, `runTaskAsynchronously`, `scheduleSyncDelayedTask`, `scheduleSyncRepeatingTask`.
- Direct Folia API calls: `getGlobalRegionScheduler`, `getRegionScheduler`, `getAsyncScheduler`, `getEntityScheduler`.
- `teleport(` calls.
- Mutable static fields and collections.
- Hot event handlers: `PlayerMoveEvent`, `BlockPhysicsEvent`.
- NMS, CraftBukkit, or packet access: `net.minecraft`, `org.bukkit.craftbukkit`, `PacketPlayOut`, `ServerPlayer`, `sendPacket`.
- Command handlers, permission checks, and untrusted player input sinks.
- Hardcoded secrets, SQL or shell concatenation, URL construction from input, and op/privilege grants.

## 3. Scan

Run the static analyzer:

```bash
python scripts/analyze.py <plugin-dir>
python scripts/analyze.py <plugin-dir> --format json
```

The analyzer is stdlib-only Python. It reports `FOLIA001`-`FOLIA010` and `SEC001`-`SEC007` with file, line, snippet, and remediation. Exit code 1 means findings; exit code 0 means no findings. Findings are heuristics, not runtime proof.

## 4. Plan

For every finding, decide the smallest correct change:

- `FOLIA001`: add `folia-supported: true` to `plugin.yml` or `paper-plugin.yml` only after the code fixes are complete.
- `FOLIA002`: route every schedule through one `SchedulerFacade`. Folia schedulers when detected; legacy Bukkit scheduler only in the non-Folia fallback.
- `FOLIA003`: replace synchronous `teleport()` with `teleportAsync()`. Continue in `thenAccept` or `whenComplete`. Never call `.get()` or `.join()` on the main thread.
- `FOLIA004`: use delay and period of at least 1 tick. Use `run(...)` or `execute(...)` for immediate work, not 0-delay scheduled work.
- `FOLIA005`: replace mutable static collections or fields with concurrent structures, atomics, or state confined to one entity or region task.
- `FOLIA006`: add runtime Folia detection in the fallback:
  ```java
  private static boolean isFolia() {
      try {
          Class.forName("io.papermc.paper.threadedregions.RegionizedServer");
          return true;
      } catch (ClassNotFoundException | LinkageError e) {
          return false;
      }
  }
  ```
- `FOLIA007`: keep all scheduler lookups and calls in one class named `SchedulerFacade`. Callers use plain facade methods.
- `FOLIA008`: replace NMS/packet access with a Paper API where possible; isolate unavoidable calls behind one adapter and run them on the owning region thread after review.
- `FOLIA009`: capture a Spark profile before changing `PlayerMoveEvent` or `BlockPhysicsEvent` logic and record `// spark-measured: <date and finding>`.
- `FOLIA010`: check `entity.isValid()` and/or use the entity scheduler retired callback, dropping work for removed entities.
- `SEC001`: enforce `sender.hasPermission(...)` before command work and declare the permission in the descriptor.
- `SEC002`: allowlist or strictly validate input before command, file, or numeric sinks; fail closed.
- `SEC003`: remove and rotate hardcoded secrets; load configuration from a non-committed source.
- `SEC004`: use `PreparedStatement` for SQL, or argument lists for `ProcessBuilder`; never string-concatenate untrusted input.
- `SEC005`: take URLs from configuration or an allowlist; reject private, loopback, link-local, and metadata addresses; set timeouts and size limits.
- `SEC006`: remove op/privilege escalation from command paths; gate on explicit permission nodes.
- `SEC007`: declare a permission node on every command block in `plugin.yml`/`paper-plugin.yml`.

## 5. Convert

Apply the plan. Follow these constraints:

- One build supports Paper, Folia, and Spigot. Detect Folia at runtime; do not hard-depend on Folia classes at startup.
- Single `SchedulerFacade`. It may contain the legacy scheduler fallback, guarded by `isFolia()`.
- Use `getGlobalRegionScheduler()` for config reloads and global timers, `getRegionScheduler()` for location/block/chunk work, `getEntityScheduler()` for entity or player work, and `getAsyncScheduler()` for work independent of ticks.
- Never call Bukkit API from async threads. Never block on a `teleportAsync` future.
- Never hold a `World`, `Block`, `Entity`, or `Player` reference across async boundaries; re-resolve by UUID or Location on the owning thread.
- Keep Folia API references inside `if (isFolia())` branches or an isolated class loaded only after detection.
- Do not add Folia classes to a Spigot-only compile path.

API details and before/after examples are in `references/folia-api-cheatsheet.md` and `references/migration-patterns.md`.

## 6. Harden

Audit every command, event listener, and scheduled task for permission gaps and untrusted input. Read `references/security-checklist.md` and check every item. Review the full diff for injection, secrets, SSRF, auth bypass, weakened permission checks, and leftover placeholders.

## 7. Verify

- Run the static analyzer again. It must report zero findings on the converted plugin.
- Compile the converted source against Paper API (`io.papermc.paper:paper-api:26.3.build.277-stable` or the project's own build). No stubs or warnings that hide errors.
- Run the plugin's tests. Static scans and MockBukkit/unit tests do not prove Folia runtime safety.
- Run the live Folia manual checklist from `README.md` on a real Folia server.
- For real forks, run `python scripts/rewrite_links.py . --upstream OWNER/REPO --target YOUR/REPO` to preview link replacements; `--apply` writes them.

## 8. Profile guidance

Before changing hot paths (`PlayerMoveEvent`, `BlockPhysicsEvent`, or anything invoked per tick per entity), capture a Spark profile on a Folia server. Record the profile date and finding as `// spark-measured: ...` next to the handler. See the hot-events section of `references/folia-api-cheatsheet.md`.

## 9. Report

Report each finding with rule, severity, file and line, the offending expression or missing check, and the fix applied or the reason it is accepted as a manual follow-up. State explicitly which checks were static and which were live.

## 10. Optional Fork

Only when asked, prepare a managed GitHub fork using GitFile.

1. Run `gh auth status`. It must report a logged-in account.
2. Confirm with the owner before creating a fork or pushing.
3. Use `scripts/fork.py`:

```bash
python scripts/fork.py --repo-dir . --upstream OWNER/REPO --yes
python scripts/fork.py --repo-dir . --upstream OWNER/REPO --fork-name my-fork --yes
```

The script requires a clean git checkout and explicit `--yes`. It creates or verifies the fork with `gh repo fork`, configures `origin` (fork) and `upstream` (source), writes `gitfile.json`, `upstream.ref`, `patches/`, `.gitignore` (`.gitfile/`), the reusable `update-upstream.yml` caller workflow, and `CREDITS.md` naming upstream authors and license. It previews link rewrites with `rewrite_links.py`, applies them, commits, and pushes with `git push -u origin <branch>`; it never force-pushes and never rewrites upstream history.

If `gitfile` is not on PATH, `fork.py` falls back to `git ls-remote https://github.com/<upstream>.git HEAD` to populate `upstream.ref`. On an unauthenticated host it prints one line and exits 2:

```
gh is not authenticated. Run `gh auth login`, then retry.
```

GitFile's config uses `upstream`, `refFile: upstream.ref`, `sources`, and `patches/`. The workflow is pinned by commit SHA: `ProjectUnified/GitFile/.github/workflows/update-upstream.yml@c41c7726ceada3dba2f9165aba6efe1211d7cd63`. PRs opened with the default `GITHUB_TOKEN` do not trigger other workflows; set `UPDATE_TOKEN` (fine-grained PAT with `contents: write`, `pull-requests: write`) for normal PR checks.

## Optional bytecode lane (pasta)

Source conversion is the default and is strictly better when sources exist. For a plugin that ships without sources, or when explicitly requested, `scripts/pasta.py` wraps the external MIT-licensed [pasta](https://github.com/Summer110622/pasta) CLI. This repository does not vendor pasta; invoke it externally and keep its attribution.

```bash
python scripts/pasta.py --jar path/to/Plugin.jar --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar
```

The runner validates that both JARs exist, runs the external CLI with `java`, and reports the produced artifact. `--download` fetches the pinned CLI asset (default tag `v2.0.0`, branch `develop`; override with `--pasta-ref`). Bytecode patching cannot check `SEC001`-`SEC007` and does not prove thread safety: the patched JAR still needs the live Folia manual checklist in `README.md`. See `references/pasta-integration.md`.

For a fork, add `--pasta` to record the pasta lane in `gitfile.json` with `pasta-cli.jar` ignored; `--pasta-ref` implies `--pasta` and sets the tracked ref (`develop` by default).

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
