# pasta integration (optional bytecode lane)

`scripts/pasta.py` wraps [pasta](https://github.com/Summer110622/pasta), an
external MIT-licensed tool that patches compiled Bukkit plugin JARs for Folia
by rewriting bytecode. This repository does **not** vendor pasta; it invokes an
externally supplied CLI JAR and reports what was produced.

## Attribution

- Project: `Summer110622/pasta` — <https://github.com/Summer110622/pasta>
- License: MIT, Copyright (c) 2026 MARVserver (from the upstream `LICENSE`)
- Default tracked ref: `develop` (the upstream default branch)
- Release referenced by this repo's default asset name: v2.0.0, ASM 9.7,
  CLI asset `Folia-Phantom-CLI-2.0.0.jar`
- pasta is maintained independently of folia-migrator; report pasta bugs
  upstream.

## When to use this lane

Source conversion (`scripts/analyze.py` + `scripts/rewrite_links.py`) is the
default and is strictly better when plugin sources exist: the rewritten code is
readable, reviewable, and keeps the Spigot fallback.

Use the pasta lane only when:

- the plugin ships without source code (compiled JAR only), or
- the user explicitly asks for bytecode patching.

Never pick the bytecode lane silently while sources are present.

## What pasta does not give you

- **It is not proof of thread safety.** pasta rewrites known scheduler and
  teleport patterns to Folia APIs. Any plugin can still be unsafe on Folia for
  reasons bytecode patching cannot see (shared mutable state, unsafe world
  access from region threads, plugin-owned threads, chunk assumptions).
- **The `SEC001`–`SEC007` checks do not run on bytecode.** `scripts/analyze.py`
  is a source analyzer. A patched JAR has not been checked for permission gaps,
  unvalidated input, hardcoded secrets, SQL injection, SSRF, or op escalation.
- **Staging server required.** pasta's own README states: "Bytecode
  transformation cannot guarantee that every Bukkit plugin is Folia-safe. Test
  patched plugins on a staging server before production use." `scripts/pasta.py`
  repeats this warning in every JSON report (`runtime_safety_warning`).

## CLI

```bash
python scripts/pasta.py \
  --jar path/to/Plugin.jar \
  --pasta-jar path/to/Folia-Phantom-CLI-2.0.0.jar \
  --output patched-plugins
```

| Flag | Meaning |
|---|---|
| `--jar PATH` | Compiled plugin JAR to patch. Required. |
| `--pasta-jar PATH` | pasta CLI JAR. Falls back to `PASTA_CLI_JAR`. |
| `--download URL` | Fetch the pasta CLI JAR from this URL before patching. The only network access the script performs. Without `--pasta-jar` or `PASTA_CLI_JAR`, the download goes to `$XDG_CACHE_HOME/folia-migrator/Folia-Phantom-CLI-2.0.0.jar` (default `~/.cache/...`) so JARs never land in the repo. |
| `--output DIR` | Output directory. Default `patched-plugins`. |
| `--java EXE` | Java executable. Default `java`. |

pasta is invoked as:

```text
<java> -jar <pasta-jar> --output <output-dir> <plugin-jar>
```

The script prints a JSON report to stdout:

- `input`, `output_dir`, `pasta_jar`
- `patched_files` — every `.jar` in the output directory after the run
- `runtime_safety_warning` — the pasta staging-server warning, always present
- `status` — `patched`, `failed`, or `partial` with an `error` string

Exit codes: `0` patched output produced; `1` pasta exited non-zero or produced
no JAR; `2` missing or invalid input/CLI path.

pasta's own stdout and stderr are forwarded to stderr so the JSON on stdout
stays machine-readable.

## Fork lane hook

`scripts/fork.py` can wire the pasta lane into a forked repository's GitFile
config:

```bash
python scripts/fork.py --repo-dir . --upstream ProjectUnified/MineLib --pasta
python scripts/fork.py --repo-dir . --upstream ProjectUnified/MineLib --pasta-ref v2.0.0
```

- `--pasta` enables the lane with upstream `Summer110622/pasta` and ref
  `develop`.
- `--pasta-ref REF` implies the lane and tracks a specific branch or tag.
  Refs are validated against traversal, leading dashes, and empty segments.
- Without either flag, the fork has no pasta lane and the default source lane
  is unchanged.
- Enabling the lane writes `pasta.ref`, adds `pasta-cli.jar` to `.gitignore`,
  and appends the pasta attribution block to `CREDITS.md`.

## Handling notes

- Download the CLI from the upstream release assets page and pin a release tag;
  verify the JAR source before running it.
- Keep `Folia-Phantom-CLI-*.jar` and the patched output out of version control
  (`*.jar` and `patched-plugins/` are gitignored).
- The patched JAR still needs a manual Folia test (`references/migration-patterns.md`
  checklist): run it on a staging Folia server and exercise every scheduled
  task, teleport, and event path before production.
