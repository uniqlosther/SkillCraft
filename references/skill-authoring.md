# Skill authoring and validation

This reference explains the `SKILL.md` format used by this repository's two
skill copies and how `scripts/validate_skill.py` checks them.

## Two skill locations

| File | Purpose |
|---|---|
| `SKILL.md` (repo root) | Full self-contained skill text. Name need not match the repository folder name. |
| `skills/folia-migrator/SKILL.md` | Installable copy. Its parent directory name must equal the frontmatter `name`. |

Both carry the same `name: folia-migrator` and trigger phrases so a host that
loads either copy sees the same skill.

## Frontmatter rules

`SKILL.md` must start on line 1 with `---` and close the block with a later
`---` line. Between them, each non-empty line is `key: value` (a first `:`
splits key from value).

- `name`: required. Must match `^[a-z0-9]+(-[a-z0-9]+)*$` (lowercase letters,
  digits, single hyphens; no leading, trailing, or doubled hyphen), 4–64
  characters. For `skills/<name>/SKILL.md` it must equal the parent directory
  name; for the repo root `SKILL.md` pass `--root-skill` to skip that check.
- `description`: required. 1–1024 characters and must contain `Use when` or
  `Use for` so hosts can route on it.
- Body: everything after the closing `---`. At most 500 lines.
- `scripts/` and `references/`: if a skill directory contains either folder, it
  must contain at least one file.

## Validate

```bash
python scripts/validate_skill.py skills/folia-migrator
python scripts/validate_skill.py . --root-skill
```

Exit `0` prints `OK <path>`. Exit `1` prints one `FAIL <path>: <reason>` line
per problem to stderr.

## Install

```bash
python scripts/install_skill.py --target claude-code --scope project
python scripts/install_skill.py --target opencode --scope project
python scripts/install_skill.py --target all --scope global --dry-run
```

| Target | Project destination | Global destination |
|---|---|---|
| `claude-code` | `<repo>/.claude/skills/folia-migrator` | `~/.claude/skills/folia-migrator` |
| `opencode` | `<repo>/.opencode/skills/folia-migrator` | `~/.config/opencode/skills/folia-migrator` |

- `--target all` installs both. With `--scope project`, if `<repo>/.agents/`
  already exists it also installs to `<repo>/.agents/skills/folia-migrator`.
- `--repo-root` selects the source repository (default `.`).
- `--dry-run` prints destinations without writing.
- Each install copies `skills/folia-migrator/SKILL.md` as `SKILL.md` and copies
  the repository's `scripts/` and `references/` trees beside it.
- The installer only writes under the computed destination; it does not delete
  existing files.

## Host packaging files

- `.claude-plugin/plugin.json` declares this repo as a Claude Code plugin whose
  skill lives at `skills/folia-migrator/SKILL.md`.
- `examples/opencode.jsonc` is a sample OpenCode config showing the `skills/`
  directory is loaded from the repository or install path. JSONC allows
  comments and trailing commas.
