# Security checklist

Use this checklist during the Harden and Verify phases. Every command handler, event listener, and scheduled task is checked for permission gaps and untrusted input. Findings are reported with file, line, rule, and a concrete fix.

## Analyzer security rules

| Rule | Meaning | Fix |
| --- | --- | --- |
| `SEC001` | Command handler or `TabExecutor` body has no `sender.hasPermission(...)` check. | Check permission before any work and return a message on denial. |
| `SEC002` | Player input reaches a command, file, or numeric sink without validation. | Validate length, pattern, range, and existence; fail closed. |
| `SEC003` | Hardcoded secret or credential-like literal. | Remove it, rotate it, load configuration from a non-committed source. |
| `SEC004` | String concatenation reaches SQL or shell execution. | Use `PreparedStatement` or an argument list. |
| `SEC005` | User-controlled value reaches URL/URI construction. | Allowlist scheme/host, block private address ranges, add timeouts and response size limits. |
| `SEC006` | Auth bypass via op grant or privilege escalation from command input. | Remove the escalation path; gate on an explicit permission node. |
| `SEC007` | Command block in `plugin.yml`/`paper-plugin.yml` declares no `permission:`. | Add a permission node and a matching `permissions:` entry. |

## Commands

- [ ] Descriptor declares `permission:` for every command (`SEC007`).
- [ ] Executor checks `sender.hasPermission("<node>")` before parsing arguments or mutating state (`SEC001`).
- [ ] Console sender is handled explicitly where console use is intended; do not cast `sender` to `Player` without `instanceof`.
- [ ] Tab completer filters suggestions through the player's permissions and never leaks offline player names to unauthorized senders.
- [ ] Operator-only commands are not registered with `default: true` in the descriptor.

## Input validation

- [ ] Player names resolved through `Bukkit.getPlayerExact`, never concatenated into a query, path, or command.
- [ ] File names from input resolved against a fixed base directory and normalized; reject `..`, absolute paths, and symlink escapes.
- [ ] Integers parsed with bounds; reject values outside the documented range.
- [ ] Material, enchantment, and sound names resolved through the registry allowlist rather than reflection or `valueOf` with unchecked input.
- [ ] Message/format strings from player input are not passed to `String.format` or `MessageFormat` without escaping braces and `%`.
- [ ] Numeric input used as tick delays is clamped or rejected below 1 and above a documented ceiling.

## Data and network

- [ ] SQL uses `PreparedStatement` with parameters for every player-controlled value.
- [ ] Shell execution is avoided; if used, arguments are passed as a list and never built by string concatenation.
- [ ] Outbound URLs come from configuration, not player input (`SEC005`). If player input must reach a URL, match the host against an allowlist and reject loopback, site-local, link-local, multicast, and metadata addresses; use `URI` parsing rather than suffix checks.
- [ ] HTTP clients set connect and read timeouts and bound response size.
- [ ] Webhooks and API tokens live in config/environment files excluded by `.gitignore`; none appear in `plugin.yml` or source.
- [ ] YAML/config parsing does not enable arbitrary object construction from uploaded content.

## Authentication and privilege

- [ ] No `setOp(true)` or permission grant derived from command arguments (`SEC006`).
- [ ] Admin commands require an explicit permission node checked in code and descriptor.
- [ ] Player-to-player actions verify both parties are online and the sender can act on the target (rank/ownership checks for claimed homes, regions, or parties).
- [ ] Scheduled callbacks re-check permission at execution time if the action can outlive a rank change; at minimum re-check the entity is still valid.
- [ ] Plugin messages do not leak coordinates, inventories, or IP addresses to senders without the relevant permission.

## Event and scheduler security

- [ ] Every event listener that mutates state checks whether the acting player is allowed to cause that mutation; cancelled events are not acted on.
- [ ] Scheduled tasks capture only identifiers (`UUID`, `Location.clone()`), not stale objects, and re-validate before acting.
- [ ] Async callbacks never touch the Bukkit API; they return to the region or entity scheduler first.
- [ ] No reflection access to `net.minecraft.*` or `org.bukkit.craftbukkit.*` (`FOLIA008`) unless reviewed and isolated.

## Diff audit

Before finishing Harden, read every changed hunk and check:

- No credentials, tokens, private keys, or internal hostnames added.
- No new `Runtime.exec`, `ProcessBuilder`, SQL concatenation, or unallowlisted URL fetch.
- No weakened permission checks, no `default: true` on privileged nodes, no `@SuppressWarnings` hiding an unchecked cast.
- No direct Folia API usage outside `SchedulerFacade` and its `isFolia()` branch.
- No `TODO`, placeholder, or commented-out original left in a migrated file.
- `plugin.yml`/`paper-plugin.yml` permissions match the strings checked in code.

## Reporting format

For each finding record:

- Rule and severity (`critical`, `high`, `medium`).
- File and line.
- The exact offending expression or missing check.
- The fix applied, or the reason it is accepted as a manual follow-up.

The analyzer's security findings are heuristics aimed at common plugin patterns. They do not replace reading the diff. A clean analyzer run is necessary, not sufficient.
