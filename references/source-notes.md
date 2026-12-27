# Source notes

Verification record for the external sources cited by `skillcraft`. Each URL was fetched during the v4.3 truth pass unless marked otherwise. Quotes are copied from the fetched files. Nothing on this page is runtime-tested; runtime status is tracked in `README.md` and `references/testing-playbook.md`.

## Fetched sources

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

## Failed fetches

| URL | Status | Used for |
| --- | --- | --- |
| https://mcpmarket.com/tools/skills/minecraft-bukkit-pro | **failed, HTTP 429** | Not used. No content copied. |

## Verified quotes

- PaperMC scheduler docs: "Unlike the `BukkitScheduler`, the entity scheduler requires the delay and period to be at least 1 tick." and "The entity scheduler is one of the schedulers that are required on Folia."
- PaperMC Folia support docs: "Marking a plugin as supported on Folia is *not nearly enough* to support Folia." The same page states the plugin cannot run on Folia without `folia-supported: true` in `paper-plugin.yml` or `plugin.yml`.
- PaperMC entity teleport docs: "You should **NEVER** call `.get()`/`.join()` on the `teleportAsync` `Future` on the main thread,"
- PaperMC Folia overview: "Folia splits the chunks within all loaded worlds into independently ticking regions so that the regions are ticked independently and in parallel."
- MineLib `Platform.java`: `FOLIA("io.papermc.paper.threadedregions.RegionizedServer")` with `Class.forName(className)`.
- GitFile README: `gitfile.json` lives at the project root; `upstream`, `ref`/`refFile` (`upstream.ref`), `patches` (default `patches`), and `upstreamDir` (default `.gitfile/upstream`) are the relevant fields; commands include `gitfile update-ref`, `sync`, `update`, `revert`, `apply`, `status`, and `export`.
- pasta README: "Bytecode transformation cannot guarantee that every Bukkit plugin is Folia-safe. Test patched plugins on a staging server before production use." The README also describes v2.0.0, ASM 9.7, the CLI asset `Folia-Phantom-CLI-2.0.0.jar`, and the `develop` default branch.
- pasta LICENSE: "MIT License" and "Copyright (c) 2026 MARVserver".
- Claude Code plugin reference: a plugin manifest is the `plugin.json` file in a plugin's `.claude-plugin/` directory and carries plugin metadata.
- OpenCode config reference: supports JSON and JSONC with the `$schema` value `https://opencode.ai/config.json`; global config loads `skills/`.

## UNVERIFIED items

- UNVERIFIED: the exact GitHub Actions behavior of the pinned `ProjectUnified/GitFile/.github/workflows/update-upstream.yml@c41c7726ceada3dba2f9165aba6efe1211d7cd63` was not executed. The caller shape comes from the fetched GitFile README.
- UNVERIFIED: no real fork, push, or pull request was run against GitHub. The fork tests use fake runners.
- UNVERIFIED: no plugin was executed on a live Folia server. Runtime safety needs the checklist in `references/testing-playbook.md`.
- UNVERIFIED: the mcpmarket `minecraft-bukkit-pro` page was not read because the fetch returned HTTP 429.
- UNVERIFIED: Canvas runtime behavior beyond its fetched README and GPL-3.0 badge was not tested.
- UNVERIFIED: no plugin was executed on live Paper or Spigot servers; only fixture compilation against Paper API was run.

Any item marked `UNVERIFIED:` in this repository has not been fetched or executed and must not be quoted as fact.
