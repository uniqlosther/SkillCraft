#!/usr/bin/env python3
"""Static Folia migration analyzer for Bukkit/Paper/Spigot plugin folders.

Standard library only. Findings are heuristics that point at source locations;
they do not prove runtime safety on Folia. See references/security-checklist.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

FOLIA_MARKER = 'Class.forName("io.papermc.paper.threadedregions.RegionizedServer")'
FOLIA_MARKER_RE = re.compile(
    r'Class\.forName\s*\(\s*"io\.papermc\.paper\.threadedregions\.RegionizedServer"\s*\)'
)
SCHEDULER_CALL_RE = re.compile(
    r"(?:getGlobalRegionScheduler|getRegionScheduler|getAsyncScheduler|getEntityScheduler"
    r"|Bukkit\.getScheduler|\.getScheduler\s*\(\s*\)\s*\.\s*(?:runTask|runTaskLater|runTaskTimer|runTaskAsynchronously|scheduleSync)"
    r"|new\s+BukkitRunnable|\.runTask(?:Later|Timer|Asynchronously)?\s*\()"
)
LEGACY_SCHEDULER_RE = re.compile(
    r"(?:Bukkit\.getScheduler\s*\(|(?:getServer\(\)|\bserver)\s*\.\s*getScheduler\s*\("
    r"|new\s+BukkitRunnable\b|\.runTask(?:Later|Timer|Asynchronously)?\s*\()"
)
FOLIA_SCHEDULER_RE = re.compile(
    r"(?:getGlobalRegionScheduler|getRegionScheduler|getAsyncScheduler|getEntityScheduler)\s*\("
)
TELEPORT_RE = re.compile(r"\.teleport\s*\(")
ZERO_DELAY_RE = re.compile(
    r"(?:runTaskLater|runTaskTimer|runDelayed|runAtFixedRate|scheduleSyncDelayedTask"
    r"|scheduleSyncRepeatingTask)\s*\([^;{}]{0,500}?,\s*0L?\s*(?:,\s*0L?\s*)?\)"
)
STATIC_COLLECTION_RE = re.compile(
    r"\bstatic\b[^;=\n]*\b(?:HashMap|HashSet|ArrayList|LinkedList|WeakHashMap|TreeMap|TreeSet"
    r"|Map|List|Set|Collection|Deque|Queue)\s*(?:<[^;=\n]*>)?\s+[A-Za-z_$][\w$]*\s*(?:=|;)"
)
STATIC_MUTABLE_RE = re.compile(
    r"\bstatic\s+(?!final\b)(?:volatile\s+)?(?:[A-Za-z_$][\w$<>\[\].?,\s]*)\s+[A-Za-z_$][\w$]*\s*(?:=|;)"
)
NMS_RE = re.compile(
    r"(?:net\.minecraft|org\.bukkit\.craftbukkit|\bPacketPlayOut|\bServerPlayer\b"
    r"|\bsendPacket\s*\(|\bMinecraftServer\b|\bCraftPlayer\b)"
)
HOT_EVENT_RE = re.compile(r"\b(?:PlayerMoveEvent|BlockPhysicsEvent)\b")
ENTITY_SCHEDULER_RE = re.compile(r"\bEntityScheduler\b|\.getScheduler\s*\(\s*\)\s*\.\s*(?:run|runDelayed|runAtFixedRate|execute)\s*\(")
SECRET_RE = re.compile(
    r"(?:password|passwd|secret|api[_-]?key|token)\s*[:=]\s*\"[^\"]{6,}\""
    r"|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY-----",
    re.IGNORECASE,
)
SQL_CONCAT_RE = re.compile(
    r"(?:\.execute(?:Query|Update)?\s*\([^;]*\+|createStatement\s*\(\s*\)\s*\.\s*execute[^;]*\+"
    r"|Runtime\.getRuntime\s*\(\s*\)\s*\.\s*exec\s*\([^;]*\+)",
)
SSRF_RE = re.compile(
    r"(?:new\s+URL\s*\(|URI\.create\s*\(|HttpRequest\.newBuilder\s*\([^;]*)\s*[^;]*"
    r"(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"
)
UNSAFE_SINK_RE = re.compile(
    r"(?:Runtime\.getRuntime\s*\(\s*\)\s*\.\s*exec\s*\(|new\s+ProcessBuilder\s*\(|new\s+File\s*\("
    r"|Integer\.parseInt\s*\(\s*(?:args\[|event\.getMessage|input)|Bukkit\.dispatchCommand\s*\()"
    r"[^;\n]*(?:args\[|getMessage\s*\(|getInput\s*\(|readLine\s*\()"
)
VALIDATION_RE = re.compile(
    r"(?:Pattern\.(?:matches|compile)|\.matches\s*\(|isValid(?:Input|Name|Arg)\w*\s*\(|ALLOWED|allowlist|sanitize|validate|try\s*\{)"
)
AUTH_BYPASS_RE = re.compile(r"\.setOp\s*\(\s*true\s*\)|\bop\s*\(\s*[^)]*args\[")
COMMAND_HANDLERS = ("CommandExecutor", "TabExecutor", "onCommand(")

RULES: dict[str, dict[str, str]] = {
    "FOLIA001": {"title": "Missing folia-supported flag", "severity": "high", "family": "folia", "remediation": "Add `folia-supported: true` to plugin.yml (or paper-plugin.yml) only after the other Folia findings are fixed."},
    "FOLIA002": {"title": "Legacy Bukkit scheduler used outside fallback", "severity": "high", "family": "folia", "remediation": "Route scheduling through SchedulerFacade: Folia schedulers when detected, legacy scheduler only in the Paper/Spigot fallback branch."},
    "FOLIA003": {"title": "Synchronous teleport", "severity": "high", "family": "folia", "remediation": "Use teleportAsync() and handle completion without blocking the owning thread."},
    "FOLIA004": {"title": "Zero scheduler delay/period", "severity": "medium", "family": "folia", "remediation": "Use at least 1 tick for delayed/repeating scheduler work; 0 throws or is clamped depending on the API."},
    "FOLIA005": {"title": "Shared mutable static state", "severity": "high", "family": "folia", "remediation": "Move state behind ConcurrentHashMap/atomic structures or confine it to the owning region/entity task."},
    "FOLIA006": {"title": "Folia APIs without runtime platform detection", "severity": "high", "family": "folia", "remediation": "Detect Folia at runtime with Class.forName(\"io.papermc.paper.threadedregions.RegionizedServer\") or the official ServerBuildInfo check, and keep a Spigot/Paper fallback."},
    "FOLIA007": {"title": "Scheduler access outside single SchedulerFacade", "severity": "medium", "family": "folia", "remediation": "Keep every scheduler lookup and call inside one SchedulerFacade class; callers use ordinary methods."},
    "FOLIA008": {"title": "NMS or packet-level access", "severity": "high", "family": "folia", "remediation": "Replace NMS/craftbukkit access with a Paper API or run it on the owning region thread after review; flag for manual porting."},
    "FOLIA009": {"title": "Hot event handler lacks Spark measurement marker", "severity": "medium", "family": "folia", "remediation": "Capture a Spark profile before changing PlayerMoveEvent/BlockPhysicsEvent logic; record evidence with a `spark-measured:` comment."},
    "FOLIA010": {"title": "Entity scheduler without validity/retired-callback handling", "severity": "high", "family": "folia", "remediation": "Use the retired callback/isValid() checks for entity-owned work and drop tasks for removed entities."},
    "SEC001": {"title": "Command handler without permission check", "severity": "critical", "family": "security", "remediation": "Check sender.hasPermission(...) before command work and declare the permission in the plugin descriptor."},
    "SEC002": {"title": "Unvalidated player input reaches a dangerous sink", "severity": "critical", "family": "security", "remediation": "Allowlist or strictly validate input before exec/file/command/number parsing; fail closed."},
    "SEC003": {"title": "Hardcoded secret or credential", "severity": "critical", "family": "security", "remediation": "Remove the value, rotate it, and load configuration from a non-committed source."},
    "SEC004": {"title": "Possible injection through string concatenation", "severity": "high", "family": "security", "remediation": "Use prepared statements/argument lists instead of concatenating input into SQL or shell commands."},
    "SEC005": {"title": "Possible SSRF through user-controlled URL", "severity": "high", "family": "security", "remediation": "Allowlist destinations, reject private/link-local addresses, and apply timeouts and response limits."},
    "SEC006": {"title": "Possible auth/privilege bypass", "severity": "critical", "family": "security", "remediation": "Remove op/privilege escalation from command input and gate privileged operations on explicit permissions."},
    "SEC007": {"title": "Command declared without permission in plugin descriptor", "severity": "high", "family": "security", "remediation": "Add a permission node to every command block in plugin.yml/paper-plugin.yml and enforce it in code."},
}


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    title: str
    file: str
    line: int
    message: str
    snippet: str
    remediation: str


def _rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


def _line_of(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _snippet(text: str, line: int, limit: int = 160) -> str:
    lines = text.splitlines()
    if 1 <= line <= len(lines):
        value = lines[line - 1].strip()
        return value if len(value) <= limit else value[: limit - 3] + "..."
    return ""


def _finding(rule: str, path: Path, root: Path, line: int, message: str, text: str) -> Finding:
    meta = RULES[rule]
    return Finding(
        rule=rule,
        severity=meta["severity"],
        title=meta["title"],
        file=_rel(path, root),
        line=max(1, line),
        message=message,
        snippet=_snippet(text, line),
        remediation=meta["remediation"],
    )


def _line_findings(rule: str, pattern: re.Pattern[str], path: Path, root: Path, text: str, message: str) -> list[Finding]:
    out: list[Finding] = []
    seen_lines: set[int] = set()
    for match in pattern.finditer(text):
        line = _line_of(text, match.start())
        if line in seen_lines:
            continue
        seen_lines.add(line)
        out.append(_finding(rule, path, root, line, message, text))
    return out


def _descriptor_files(root: Path) -> list[Path]:
    return [p for p in (root / "plugin.yml", root / "paper-plugin.yml") if p.is_file()]


def _commands_without_permission(text: str) -> Iterable[tuple[int, str]]:
    lines = text.splitlines()
    in_commands = False
    command_indent: int | None = None
    current_name: str | None = None
    current_line = 0
    has_permission = False

    def flush() -> Iterable[tuple[int, str]]:
        nonlocal current_name, has_permission
        if current_name is not None and not has_permission:
            yield current_line, current_name
        current_name = None
        has_permission = False

    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if not in_commands:
            if re.match(r"^\s*commands\s*:\s*(?:#.*)?$", raw):
                in_commands = True
                command_indent = None
            continue
        if indent == 0:
            yield from flush()
            in_commands = False
            continue
        if command_indent is None:
            command_indent = indent
            if indent == 0:
                continue
        if indent == command_indent:
            yield from flush()
            key = stripped.split(":", 1)[0].strip()
            current_name = key or None
            current_line = idx
            has_permission = False
        elif current_name is not None and indent > command_indent:
            if re.match(r"^permission\s*:", stripped):
                has_permission = True
    yield from flush()


def _is_facade(path: Path) -> bool:
    return path.stem == "SchedulerFacade" or bool(re.search(r"\bclass\s+SchedulerFacade\b", path.read_text(encoding="utf-8-sig", errors="replace")))


def scan_descriptors(root: Path) -> list[Finding]:
    findings: list[Finding] = []
    descriptors = _descriptor_files(root)
    if not descriptors:
        findings.append(Finding(
            rule="FOLIA001", severity=RULES["FOLIA001"]["severity"], title=RULES["FOLIA001"]["title"],
            file="plugin.yml", line=1, message="No plugin.yml or paper-plugin.yml found; cannot confirm folia-supported: true.",
            snippet="", remediation=RULES["FOLIA001"]["remediation"],
        ))
        return findings
    for descriptor in descriptors:
        text = descriptor.read_text(encoding="utf-8-sig", errors="replace")
        if not re.search(r"^\s*folia-supported\s*:\s*true\s*(?:#.*)?$", text, re.MULTILINE | re.IGNORECASE):
            match = re.search(r"^\s*folia-supported\s*:", text, re.MULTILINE | re.IGNORECASE)
            line = _line_of(text, match.start()) if match else 1
            findings.append(_finding("FOLIA001", descriptor, root, line, "Descriptor does not declare folia-supported: true.", text))
        if re.search(r"^\s*commands\s*:", text, re.MULTILINE):
            for line_no, command in _commands_without_permission(text):
                findings.append(_finding("SEC007", descriptor, root, line_no, f"Command `{command}` has no permission node in its descriptor block.", text))
    return findings


def scan_plugin(root: Path) -> list[Finding]:
    if not root.is_dir():
        raise FileNotFoundError(f"Plugin directory not found: {root}")
    java_files = sorted(p for p in root.rglob("*.java") if p.is_file())
    texts = {p: p.read_text(encoding="utf-8-sig", errors="replace") for p in java_files}
    all_java = "\n".join(texts.values())
    findings: list[Finding] = scan_descriptors(root)
    seen_keys: set[tuple[str, str, int]] = {(f.rule, f.file, f.line) for f in findings}

    has_folia_detection = bool(FOLIA_MARKER_RE.search(all_java))
    has_entity_validity = bool(re.search(r"\.isValid\s*\(\s*\)|\bisValid\s*\(", all_java))

    # Entity scheduler check is plugin-wide: one isValid() guard anywhere is not proof
    # every entity task is guarded, so mark the first entity-scheduler site for review.
    entity_site: tuple[Path, int] | None = None
    if not has_entity_validity:
        for path, text in texts.items():
            match = ENTITY_SCHEDULER_RE.search(text)
            if match:
                entity_site = (path, _line_of(text, match.start()))
                break

    for path, text in texts.items():
        facade = _is_facade(path)
        direct_folia = FOLIA_SCHEDULER_RE.search(text)
        direct_legacy = LEGACY_SCHEDULER_RE.search(text)
        file_findings: list[Finding] = []

        # Legacy calls pass only inside SchedulerFacade when runtime Folia detection exists.
        if direct_legacy and not (facade and has_folia_detection):
            file_findings += _line_findings("FOLIA002", LEGACY_SCHEDULER_RE, path, root, text, "Legacy Bukkit scheduler call outside SchedulerFacade; unsafe or main-thread-bound on Folia.")
        file_findings += _line_findings("FOLIA003", TELEPORT_RE, path, root, text, "Synchronous teleport(); use teleportAsync() and handle the future without blocking.")
        zero_match = ZERO_DELAY_RE.search(text)
        if zero_match:
            file_findings.append(_finding("FOLIA004", path, root, _line_of(text, zero_match.start()), "Scheduler call uses a 0 tick delay or period; use at least 1 tick.", text))
        static_match = STATIC_COLLECTION_RE.search(text) or STATIC_MUTABLE_RE.search(text)
        if static_match:
            file_findings.append(_finding("FOLIA005", path, root, _line_of(text, static_match.start()), "Mutable static field may be shared across region threads; confine or use concurrent structures.", text))
        if direct_folia and not has_folia_detection:
            file_findings.append(_finding("FOLIA006", path, root, _line_of(text, direct_folia.start()), "Direct Folia scheduler use without Class.forName RegionizedServer detection and Spigot fallback.", text))
        scheduler_match = direct_folia or direct_legacy
        if scheduler_match and not facade:
            file_findings.append(_finding("FOLIA007", path, root, _line_of(text, scheduler_match.start()), "Scheduler lookup outside SchedulerFacade.", text))
        file_findings += _line_findings("FOLIA008", NMS_RE, path, root, text, "NMS/craftbukkit or packet access needs manual review; region ownership and mapping changes can break it.")
        hot_match = HOT_EVENT_RE.search(text)
        if hot_match and "spark-measured" not in text.lower():
            file_findings.append(_finding("FOLIA009", path, root, _line_of(text, hot_match.start()), "Hot event handler found without a `spark-measured:` evidence marker; profile with Spark before changing it.", text))
        if entity_site is not None and entity_site[0] == path:
            file_findings.append(_finding("FOLIA010", path, root, entity_site[1], "Entity scheduler used but no isValid() validity guard found in the plugin.", text))

        # Security rules
        if any(token in text for token in COMMAND_HANDLERS) and "hasPermission" not in text:
            handler_match = re.search(r"\bonCommand\s*\(", text) or re.search(r"\b(?:TabExecutor|CommandExecutor)\b", text)
            assert handler_match is not None
            file_findings.append(_finding("SEC001", path, root, _line_of(text, handler_match.start()), "Command handler has no sender.hasPermission(...) check.", text))
        sink_match = UNSAFE_SINK_RE.search(text)
        if sink_match and not VALIDATION_RE.search(text):
            file_findings.append(_finding("SEC002", path, root, _line_of(text, sink_match.start()), "Unvalidated input reaches a command/file/parse sink.", text))
        file_findings += _line_findings("SEC003", SECRET_RE, path, root, text, "Hardcoded credential-like literal detected.")
        file_findings += _line_findings("SEC004", SQL_CONCAT_RE, path, root, text, "String concatenation reaches SQL/shell execution; use prepared statements or argument lists.")
        file_findings += _line_findings("SEC005", SSRF_RE, path, root, text, "User-controlled value reaches URL/URI construction; allowlist and block private address ranges.")
        file_findings += _line_findings("SEC006", AUTH_BYPASS_RE, path, root, text, "Privilege escalation or op grant from command path; gate on explicit permission.")

        for item in file_findings:
            key = (item.rule, item.file, item.line)
            if key not in seen_keys:
                seen_keys.add(key)
                findings.append(item)

    findings.sort(key=lambda f: (f.file, f.line, f.rule))
    return findings


def summarize(findings: list[Finding], root: Path) -> dict[str, object]:
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding.rule] = counts.get(finding.rule, 0) + 1
    return {
        "target": str(root),
        "finding_count": len(findings),
        "rule_counts": dict(sorted(counts.items())),
        "findings": [asdict(f) for f in findings],
    }


def to_markdown(report: dict[str, object]) -> str:
    findings = report["findings"]
    assert isinstance(findings, list)
    lines = [f"# Folia migration scan: `{report['target']}`", ""]
    if not findings:
        lines += ["No static findings matched the analyzer rules.", "", "Static scanning is not runtime proof. Run the live Folia checklist in README.md."]
        return "\n".join(lines) + "\n"
    lines += [f"Findings: **{len(findings)}**", "", "| Rule | Severity | File:line | Finding |", "|---|---|---|---|"]
    for item in findings:
        assert isinstance(item, dict)
        lines.append(f"| {item['rule']} | {item['severity']} | `{item['file']}:{item['line']}` | {item['title']}: {item['message']} |")
    lines += ["", "## Remediation", ""]
    seen: set[str] = set()
    for item in findings:
        assert isinstance(item, dict)
        if item["rule"] in seen:
            continue
        seen.add(item["rule"])
        lines.append(f"- **{item['rule']}** ({item['title']}): {item['remediation']}")
    lines += ["", "Static findings are heuristics, not proof of Folia safety. Verify with the manual checklist."]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan a Minecraft plugin for Folia migration and security findings.")
    parser.add_argument("plugin_dir", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="markdown")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args(argv)
    try:
        findings = scan_plugin(args.plugin_dir.resolve())
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    report = summarize(findings, args.plugin_dir)
    rendered = json.dumps(report, indent=2) + "\n" if args.format == "json" else to_markdown(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(rendered)
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
