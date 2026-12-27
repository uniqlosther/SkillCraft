# Security checklist

Use this checklist during the Harden and Verify phases. Every command handler, event listener, and scheduled task is checked for permission gaps and untrusted input. Findings are reported with file, line, rule, and a concrete fix.

## Analyzer security rules

<!-- RULEBOOK:SEC:START -->
| ID | Sev | Title | Fix | Flag |
|---|---|---|---|---|
| SEC001 | critical | Permission check on every command root and subcommand | Declare and check sender.hasPermission(...) before any command work. | [A] |
| SEC002 | medium | Console and non-player handling is explicit | Use sender instanceof Player before casting; handle console explicitly. | [A] |
| SEC003 | high | Least-privilege default permissions | Use default: false or op only where appropriate; never default: op for player commands. | [A] |
| SEC004 | critical | No setOp(true) from command paths | Remove op escalation from commands and use a dedicated permission node. | [A] |
| SEC005 | high | No dispatchCommand with unvalidated user input | Allowlist the command and arguments before dispatchCommand. | [A] |
| SEC006 | critical | No Runtime.exec or ProcessBuilder with user input | Remove OS command execution from player input; use fixed argument lists and allowlisted operations only. | [A] |
| SEC007 | high | No Class.forName, setAccessible, Unsafe or MethodHandles without review | Isolate and document reflection; never use it on player-controlled names. | [A] |
| SEC008 | critical | No ObjectInputStream, unsafe YAML, ScriptEngine or URLClassLoader | Use a typed, validated parser; enable SafeConstructor when loading YAML. | [A] |
| SEC009 | critical | SQL uses PreparedStatement placeholders only | Replace concatenated SQL with PreparedStatement placeholders and bound parameters. | [A] |
| SEC010 | high | DB resources closed with try-with-resources | Open Connection, Statement, and ResultSet in try-with-resources. | [A] |
| SEC011 | high | Numeric validation: isFinite, bounds, overflow, cents or BigDecimal | Reject non-finite, out-of-range, or overflowing numbers and use BigDecimal or integer cents for money. | [A] |
| SEC012 | medium | UUID parsing validated | Wrap UUID.fromString in try/catch for IllegalArgumentException. | [A] |
| SEC013 | critical | Path traversal: canonicalize and stay under root | Resolve against a fixed root, call normalize/toRealPath, and require startsWith(root). | [A] |
| SEC014 | critical | Zip slip and zip bomb protections | Validate every entry name stays under the destination and cap entry count and total size. | [A] |
| SEC015 | high | SSRF: HTTPS allowlist, timeout, no redirects, private IP block | Allowlist HTTPS hosts, block private/link-local addresses, disable redirects, and set timeouts. | [A] |
| SEC016 | high | MiniMessage injection: use Placeholder.unparsed and strip click/hover/insertion | Use Placeholder.unparsed for player text and strip click/hover/insertion tags. | [A] |
| SEC017 | medium | PDC tamper check: identifier plus signature, not lore | Store an identifier and an HMAC signature in the PDC and verify both before trusting an item. | [A] |
| SEC018 | high | Item dupe race: entity-thread inventory, debounce, atomic re-check | Mutate inventories on the owning thread, debounce clicks, and re-check the item atomically before remove/add. | [A] |
| SEC019 | high | Book, sign, tab-complete and packet DoS caps and rate limits | Cap page length, entry count, packet rate, and tab-complete results; add a per-player rate limit. | [A] |
| SEC020 | medium | Rate-limit commands and webhooks | Add a token bucket or cooldown per sender for expensive commands and webhooks. | [A] |
| SEC021 | critical | No hardcoded secrets; no secrets in logs | Remove the value, rotate it, and load configuration from a non-committed source. | [A] |
| SEC022 | medium | Webhook URL validation and rate limit | Validate the webhook host over HTTPS and rate-limit outbound calls. | [A] |
| SEC023 | medium | Update checker is opt-in; no surprise outbound calls | Make update checks opt-in and document every outbound request. | [A] |
| SEC024 | high | No logging of passwords, tokens or session data | Redact credentials and session data before logging. | [A] |
| SEC025 | medium | Config injection: validate keys, no arbitrary class instantiation | Map allowed config names to classes explicitly; never instantiate a class named by config. | [A] |
| SEC026 | medium | Placeholder injection: do not parse third-party placeholders into trusted components | Insert third-party placeholder output with Placeholder.unparsed or sanitize it first. | [A] |
| SEC027 | medium | Command suggestion injection: validate tab-complete input | Validate and allowlist tab-complete input before using it. | [A] |
| SEC028 | high | World and block protections: no unauthorized block or entity mutation | Check region ownership and permission before mutating blocks or entities. | [M] |
| SEC029 | high | PlayerCommandPreprocessEvent handlers must not trust the raw string | Parse the raw command safely and allowlist what you dispatch or execute. | [A] |
| SEC030 | medium | Permission wildcard * must not be assumed | Check explicit permission nodes instead of hasPermission("*"). | [A] |
<!-- RULEBOOK:SEC:END -->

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

## Files, archives, and deserialization

- [ ] File names from player input are resolved against a fixed base directory, normalized, and rejected if they escape it (`SEC010`).
- [ ] Archive extraction validates every entry name stays under the destination before writing (`SEC011`).
- [ ] Untrusted bytes never go through `ObjectInputStream` or default-constructor YAML; use schema-checked JSON or `SafeConstructor` (`SEC012`, `SEC021`).
- [ ] Schematics/clipboards are loaded from a fixed allowlisted directory with a validated file type (`SEC030`).
- [ ] Player names are never used as map keys for identity; use `UUID` (`SEC024`).
- [ ] Log messages strip newlines/control characters from player-supplied text (`SEC016`).

## Crypto and secrets

- [ ] Tokens, nonces, and salts come from `SecureRandom` or `UUID.randomUUID`, never `java.util.Random` or `Math.random` (`SEC013`, `SEC029`).
- [ ] Passwords are stored as salted bcrypt/scrypt/Argon2 hashes; MD5/SHA-1 and plaintext are rejected (`SEC027`, `SEC028`).
- [ ] TLS clients use the platform trust store; no trust-all managers or permissive hostname verifiers (`SEC026`).
- [ ] No hardcoded admin names/UUIDs or credentials (`SEC003`, `SEC014`).

## Reflection, scripting, and process execution

- [ ] No `Class.forName` on player input; allowed classes come from an explicit map (`SEC018`).
- [ ] No `ScriptEngine` evaluation of input; use a typed parser or fixed command table (`SEC019`).
- [ ] No `ProcessBuilder`/`Runtime.exec` built from player input; fixed argument lists and allowlisted operations only (`SEC020`).
- [ ] SQL `LIKE` patterns escape `%`, `_`, and the escape character in user input (`SEC017`).
- [ ] Tab completers filter suggestions through the sender's permissions (`SEC022`).
- [ ] Permission checks are positive (`hasPermission("node")`), never negation-only (`SEC023`).
- [ ] Commands that declared a permission in the descriptor also check it in code (`SEC008`), and expensive commands are rate-limited/debounced (`SEC015`).
- [ ] Forwarding headers (`X-Forwarded-For`) are trusted only behind a known proxy; otherwise use the socket address (`SEC025`).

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
