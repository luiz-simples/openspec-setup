#!/usr/bin/env python3
"""Governance gate for the intent-driven-repo schema. Stdlib only, deterministic.

Run BEFORE /openspec-apply-change and BEFORE /openspec-archive-change:

    python3 openspec/scripts/validate_governance.py [change ...] [options]

Checks
  1. Scope     proposal.md `## Scope` block: exactly one target_repo, known
               domain, blast_radius: single-repo, contract_refs that exist.
  2. Ontology  no forbidden_synonyms in change artifacts or in contracts.
  3. Contracts every messaging change references an async contract; edits to an
               existing contract must be backward compatible or version-bumped
               (expand-and-contract) so N-1 Mobile/PWA/Workers keep working.
  4. Tasks     every task carries a [agent-name] tag that exists, groups 1-5.
  5. Trace     active main specs resolve to a bounded context.

Options
  --root PATH        repo root containing openspec/ (default: this script's grandparent)
  --all              check every open change (default when no change is named)
  --include-main     also scan openspec/specs/** and bind each spec to a domain
  --baseline REF     git ref used as the contract baseline (default: HEAD)
  --use-snapshot     compare against openspec/.governance/contracts.json, not git
  --snapshot         save current contract shape after a clean run
  --json             machine-readable output
  --strict           warnings fail the gate
  --quiet            verdict line only

Exit 0 = pass, 1 = fail.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

BLOCKING = ("BLOCKER", "HIGH")
METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
SCOPE_RE = re.compile(r"^##\s*Scope\s*\n(.*?)(?=^##\s|\Z)", re.M | re.S)
FENCE_RE = re.compile(r"```(?:ya?ml)?\n(.*?)```", re.S)
TASK_LINE = re.compile(r"^[-*]\s+\[([ xX~\-]?)\]\s*(.*)$")
AGENT_TAG = re.compile(r"^(?:\d+(?:\.\d+)*[.)]?\s+)?\[([a-z][a-z0-9]+(?:-[a-z0-9]+)*)\]")
ASYNC_HINT = re.compile(r"\b(sqs|sns|asyncapi|eventbridge|event_type|topic|dlq|fanout|saga)\b", re.I)
REST_HINT = re.compile(r"\b(openapi|(?:POST|GET|PUT|PATCH|DELETE)\s+/)", re.I)
SINGLE_REPO_BAD = re.compile(r"[,+/]|\band\b|\bplus\b", re.I)


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def words(value) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


class Report:
    def __init__(self) -> None:
        self.findings: list = []
        self._seen: set = set()

    def add(self, severity: str, code: str, where: str, message: str) -> None:
        key = (severity, code, where, message)
        if key in self._seen:
            return
        self._seen.add(key)
        self.findings.append({"severity": severity, "code": code, "where": where, "message": message})

    def block(self, code, where, msg): self.add("BLOCKER", code, where, msg)
    def high(self, code, where, msg): self.add("HIGH", code, where, msg)
    def warn(self, code, where, msg): self.add("WARN", code, where, msg)

    def count(self, sev: str) -> int:
        return sum(1 for f in self.findings if f["severity"] == sev)

    @property
    def failed(self) -> bool:
        return any(f["severity"] in BLOCKING for f in self.findings)


# --------------------------------------------------------------------------
# ontology (indent-scoped reader for the two sections we enforce)
# --------------------------------------------------------------------------
def load_ontology(path: Path) -> dict:
    data = {"contexts": {}, "synonyms": {}}
    section = term = None
    for raw in read(path).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if indent == 0:
            if line.endswith(":"):
                section, term = line[:-1], None
            continue
        if section not in ("bounded_contexts", "canonical_terms"):
            continue
        if indent == 2 and line.endswith(":"):
            term = line[:-1]
            if section == "bounded_contexts":
                data["contexts"][term] = {}
            continue
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m or term is None:
            continue
        key, value = m.group(1), m.group(2).strip().strip("\"'")
        if section == "bounded_contexts" and key in ("owner_repo", "category"):
            data["contexts"][term][key] = value
        elif section == "canonical_terms" and key == "forbidden_synonyms":
            data["synonyms"][term] = [
                x.strip().strip("\"'") for x in value.strip("[]").split(",") if x.strip()
            ]
    return data


# --------------------------------------------------------------------------
# proposal scope block
# --------------------------------------------------------------------------
def parse_scope(proposal_text: str) -> dict:
    m = SCOPE_RE.search(proposal_text)
    if not m:
        return {}
    block = m.group(1)
    fenced = FENCE_RE.search(block)
    body = fenced.group(1) if fenced else block
    out: dict = {}
    current = None
    for line in body.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        item = re.match(r"^-\s+(.*)$", stripped)
        if item and current is not None and isinstance(out.get(current), list):
            out[current].append(item.group(1).strip().strip("\"'"))
            continue
        kv = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", stripped)
        if not kv:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        current = key
        if value.startswith("[") and value.endswith("]"):
            out[key] = [x.strip().strip("\"'") for x in value[1:-1].split(",") if x.strip()]
        elif value:
            out[key] = value.split(" #", 1)[0].strip().strip("\"'")
        else:
            out[key] = []
    return out


def known_agents(root: Path) -> set:
    names = set()
    for base in (Path.home() / ".qwen" / "agents", root / ".qwen" / "agents"):
        if base.is_dir():
            names |= {p.stem for p in base.glob("*.md")}
    return names


def iter_markdown(directory: Path) -> list:
    return sorted(p for p in directory.rglob("*.md")) if directory.is_dir() else []


def check_change(root: Path, change: Path, onto: dict, agents: set, rp: Report) -> None:
    rel = f"openspec/changes/{change.name}"
    proposal = change / "proposal.md"
    if not proposal.is_file():
        rp.block("SCOPE_MISSING", rel, "no proposal.md - single-repo scope cannot be proven")
        return
    ptext = read(proposal)
    scope = parse_scope(ptext)
    if not scope:
        rp.block("SCOPE_MISSING", rel + "/proposal.md", "no `## Scope` block with a yaml field set")
        return

    owners = {v.get("owner_repo") for v in onto["contexts"].values()} - {None}
    contexts = sorted(onto["contexts"])

    repos = words(scope.get("target_repo"))
    repo = repos[0] if len(repos) == 1 else None
    if not repos:
        rp.block("TARGET_REPO_EMPTY", rel, "target_repo is required")
    elif len(repos) > 1:
        rp.block("TARGET_REPO_MULTI", rel, f"target_repo lists {len(repos)} repos: {repos} - split one change per repo")
    elif SINGLE_REPO_BAD.search(repo):
        rp.block("TARGET_REPO_MULTI", rel, f"target_repo '{repo}' is not a single repository id")
    elif repo.startswith("<"):
        rp.block("TARGET_REPO_EMPTY", rel, f"target_repo is still the template placeholder '{repo}'")
    elif owners and repo not in owners:
        rp.high("TARGET_REPO_UNKNOWN", rel,
                f"target_repo '{repo}' owns no bounded context in ONTOLOGY.yaml (owners: {', '.join(sorted(owners))})")

    domain = (words(scope.get("domain")) or [""])[0]
    if not domain or domain.startswith("<"):
        rp.block("DOMAIN_EMPTY", rel, "domain is required")
    elif contexts and domain not in onto["contexts"]:
        rp.block("DOMAIN_UNKNOWN", rel, f"domain '{domain}' is not a bounded_context (known: {', '.join(contexts)})")
    elif repo:
        owner = onto["contexts"].get(domain, {}).get("owner_repo")
        if owner and owner != repo:
            rp.block("DOMAIN_REPO_MISMATCH", rel,
                     f"domain '{domain}' is owned by '{owner}', not by target_repo '{repo}'")

    blast = (words(scope.get("blast_radius")) or [""])[0]
    if blast != "single-repo":
        rp.block("BLAST_RADIUS", rel, f"blast_radius must be exactly 'single-repo', got '{blast or 'missing'}'")

    refs = [r for r in words(scope.get("contract_refs")) if r and not r.startswith("<")]
    for ref in refs:
        if not ((root / "openspec" / ref).exists() or (root / ref).exists()):
            rp.block("CONTRACT_REF_MISSING", rel, f"contract_refs entry not found: {ref}")
    blob = ptext + "".join(read(p) for p in iter_markdown(change))
    if ASYNC_HINT.search(blob) and not any("asyncapi" in r for r in refs):
        rp.high("CONTRACT_ASYNC_MISSING", rel,
                "change mentions messaging/events but contract_refs has no contracts/asyncapi/ file")
    if REST_HINT.search(blob) and not any("openapi" in r for r in refs):
        rp.warn("CONTRACT_REST_MISSING", rel,
                "change mentions REST surfaces but contract_refs has no contracts/openapi/ file")

    tasks = change / "tasks.md"
    if tasks.is_file():
        text = read(tasks)
        groups = {int(m.group(1)) for m in re.finditer(r"^##\s+(\d+)[.\s]", text, re.M)}
        for want in (1, 2, 3, 4, 5):
            if want not in groups:
                rp.high("TASK_GROUP_MISSING", f"{rel}/tasks.md", f"group {want} is mandatory in intent-driven-repo")
        untagged = 0
        for lineno, line in enumerate(text.splitlines(), 1):
            m = TASK_LINE.match(line.strip())
            if not m:
                continue
            body = m.group(2).strip()
            if not body:
                continue
            tag = AGENT_TAG.match(body) or AGENT_TAG.search(body)
            if not tag:
                untagged += 1
                rp.high("TASK_UNTAGGED", f"{rel}/tasks.md:{lineno}", f"missing [agent-name] tag: {body[:70]}")
                continue
            agent = tag.group(1)
            if agents and agent not in agents:
                if agent.endswith("-specialist"):
                    rp.warn("AGENT_NOT_CREATED", f"{rel}/tasks.md:{lineno}",
                            f"ospec-agent create {agent}")
                else:
                    rp.high("AGENT_UNKNOWN", f"{rel}/tasks.md:{lineno}",
                            f"agent '{agent}' is not installed (ospec-agent list)")
            if "verify:" not in body:
                rp.warn("TASK_NO_VERIFY", f"{rel}/tasks.md:{lineno}", "task states no verification")
        if untagged:
            rp.high("TASK_UNTAGGED_TOTAL", f"{rel}/tasks.md", f"{untagged} task(s) without an agent tag")

    for spec in iter_markdown(change / "specs"):
        stext = read(spec)
        where = f"{rel}/specs/{spec.parent.name}"
        scenarios = [s.lower() for s in re.findall(r"^####\s+Scenario:\s*(.+)$", stext, re.M)]
        if scenarios:
            joined = " | ".join(scenarios)
            if "idempot" not in joined and "duplicate" not in joined and "replay" not in joined:
                rp.high("SCENARIO_IDEMPOTENCY_MISSING", where,
                        "no idempotency / duplicate-delivery scenario")
            if not any(k in joined for k in ("fail", "compen", "dlq", "reject", "timeout")) and "n/a" not in stext.lower():
                rp.warn("SCENARIO_COMPENSATION_MISSING", where,
                        "no partial-failure / compensation scenario and no explicit N/A")
            if "limit" not in joined and "invalid" not in joined and "unauthorized" not in joined and "n/a" not in stext.lower():
                rp.warn("SCENARIO_LIMITS_MISSING", where, "no contract-limit / invalid-input scenario")
        for req in re.finditer(r"^###\s+Requirement:\s*(.+)$", stext, re.M):
            head = stext[req.end(): req.end() + 600]
            if not re.search(r"\b(SHALL|MUST)\b", head):
                rp.warn("REQUIREMENT_NOT_NORMATIVE", where, f"'{req.group(1)[:50]}' has no SHALL/MUST nearby")

    scan_files = [proposal, *iter_markdown(change / "specs")]
    if tasks.is_file():
        scan_files.append(tasks)
    scan_synonyms(onto, scan_files, rel, rp)


STRUCTURAL = re.compile(r"^\s*(#{1,6}\s|-?\s*\*\*(GIVEN|WHEN|THEN|AND)|[-*]\s+\[)|^\s*(get|post|put|patch|delete)\s+/", re.I)
CAMEL = re.compile(r"[a-z][A-Z]|[A-Z]{2,}[a-z]")


def classify_hit(line: str, start: int, word: str) -> str:
    """'name' when the hit sits in an identifier, 'prose' when it is just English."""
    end = start + len(word)
    while end < len(line) and re.match(r"[A-Za-z0-9_.\-/{}$%+]", line[end]):
        end += 1
    while end - 1 > start and line[end - 1] in ".,;:!?":
        end -= 1
    begin = start
    while begin > 0 and re.match(r"[A-Za-z0-9_.\-{}$%+]", line[begin - 1]):
        begin -= 1
    token = line[begin:end]
    if "_" in token or "." in token or "{" in token:
        return "name"
    if "/" in token or (begin and line[begin - 1] == "/"):
        return "name"
    if CAMEL.search(token):
        return "name"
    if begin and line[begin - 1] in "`\"'" or token.startswith(("`", "\"", "'")):
        return "name"
    return "prose"


def scan_synonyms(onto: dict, files: list, label: str, rp: Report) -> None:
    """Flag drift where it becomes a name: identifiers, headers, scenarios, contract keys.

    Prose-only mentions are warnings - teams describe the old habit while removing
    it, and a gate that fails on every noun gets switched off.
    """
    for term, synonyms in onto["synonyms"].items():
        for word in synonyms:
            if len(word) < 3:
                continue
            pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(word)}", re.I)
            for path in files:
                is_contract = path.suffix in (".yaml", ".yml", ".json")
                prose_line = None
                for lineno, line in enumerate(read(path).splitlines(), 1):
                    stripped = line.strip()
                    if not stripped or stripped.startswith("<!--"):
                        continue
                    if "forbidden" in stripped.lower() or stripped.lower().startswith("definition:"):
                        continue
                    kinds = {classify_hit(line, m.start(), word) for m in pattern.finditer(line)}
                    if not kinds:
                        continue
                    if "name" in kinds or is_contract or STRUCTURAL.match(stripped):
                        rp.high("FORBIDDEN_SYNONYM", f"{label}/{path.name}:{lineno}",
                                f"'{word}' is used as a name; canonical term is '{term}'")
                        prose_line = None
                        break
                    if prose_line is None:
                        prose_line = lineno
                if prose_line is not None:
                    rp.warn("FORBIDDEN_SYNONYM_PROSE", f"{label}/{path.name}:{prose_line}",
                            f"'{word}' appears in prose; prefer the canonical term '{term}'")


# --------------------------------------------------------------------------
# contracts
# --------------------------------------------------------------------------
def contract_shape(text: str) -> dict:
    shape = {"operations": set(), "required": set(), "version": "", "title": ""}
    v = re.search(r"^\s*version:\s*(.+)$", text, re.M)
    if v:
        shape["version"] = v.group(1).strip().strip("\"'")
    t = re.search(r"^\s*title:\s*(.+)$", text, re.M)
    if t:
        shape["title"] = t.group(1).strip().strip("\"'")
    for m in re.finditer(r"^  (/[^\s:]+):\s*(?:#.*)?$", text, re.M):
        path = m.group(1)
        tail = text[m.end(): m.end() + 6000]
        nxt = re.search(r"^  \S", tail, re.M)
        block = tail[: nxt.start()] if nxt else tail
        for meth in re.finditer(rf"^    ({'|'.join(METHODS)}):\s*(?:#.*)?$", block, re.M, ):
            shape["operations"].add(f"{meth.group(1).upper()} {path}")
    for m in re.finditer(r"^(\s*)required:\s*(.*)$", text, re.M):
        indent, tail = len(m.group(1)), m.group(2).strip()
        names = []
        if tail.startswith("["):
            names = [x.strip().strip("\"'") for x in tail.strip("[]").split(",") if x.strip()]
        else:
            for follow in text[m.end():].splitlines():
                if not follow.strip() or follow.lstrip().startswith("#"):
                    continue
                if len(follow) - len(follow.lstrip()) <= indent:
                    break
                s = follow.strip()
                if not s.startswith("- "):
                    break
                names.append(s[2:].strip().strip("\"'"))
        shape["required"].update(names)
    return shape


def version_token(name: str) -> str:
    m = re.search(r"v(\d+)", name, re.I)
    return m.group(1) if m else ""


def major(version: str) -> str:
    m = re.match(r"(\d+)", version or "")
    return m.group(1) if m else ""


def next_version_sibling(root: Path, path: Path) -> Path | None:
    token = version_token(path.name)
    if not token:
        return None
    target = path.name.replace("v" + token, "v" + str(int(token) + 1))
    sibling = path.parent / target
    return sibling if sibling.is_file() else None


def git_show(root: Path, ref: str, relpath: str) -> str:
    try:
        out = subprocess.run(["git", "-C", str(root), "show", f"{ref}:{relpath}"],
                             capture_output=True, text=True, timeout=20)
        return out.stdout if out.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def snapshot_file(root: Path) -> Path:
    return root / "openspec" / ".governance" / "contracts.json"


def load_snapshot(root: Path) -> dict:
    path = snapshot_file(root)
    if not path.is_file():
        return {}
    try:
        raw = json.loads(read(path))
    except json.JSONDecodeError:
        return {}
    return {
        k: {"operations": set(v.get("operations", [])), "required": set(v.get("required", [])),
            "version": v.get("version", ""), "title": v.get("title", "")}
        for k, v in raw.items()
    }


def save_snapshot(root: Path, current: dict) -> None:
    path = snapshot_file(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {k: {kk: (sorted(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()}
               for k, v in current.items()}
    path.write_text(json.dumps(payload, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def check_contracts(root: Path, baseline: str, use_snapshot: bool, rp: Report) -> dict:
    base = root / "openspec" / "contracts"
    current = {}
    if not base.is_dir():
        return current
    prior = load_snapshot(root) if use_snapshot else None
    for path in sorted(p for p in base.rglob("*") if p.is_file() and p.suffix in (".yaml", ".yml", ".json")):
        relp = path.relative_to(root).as_posix()
        shape = contract_shape(read(path))
        current[relp] = shape
        if use_snapshot:
            old = (prior or {}).get(relp)
        else:
            shown = git_show(root, baseline, relp)
            old = contract_shape(shown) if shown.strip() else None
        if old is None:
            continue
        lost_ops = old["operations"] - shape["operations"]
        lost_req = old["required"] - shape["required"]
        new_req = shape["required"] - old["required"]
        if not (lost_ops or lost_req or new_req):
            continue
        detail = "; ".join(filter(None, [
            "removed: " + ", ".join(sorted(lost_ops)) if lost_ops else "",
            "required fields dropped: " + ", ".join(sorted(lost_req)) if lost_req else "",
            "new required fields: " + ", ".join(sorted(new_req)) if new_req else "",
        ]))
        bumped = major(old["version"]) != major(shape["version"])
        sibling = next_version_sibling(root, path)
        if bumped or sibling:
            rp.warn("CONTRACT_BREAKING_VERSIONED", relp,
                    f"{detail} - carried as a new version "
                    f"({old['version'] or '?'} -> {shape['version'] or '?'}"
                    + (f", {sibling.name} present" if sibling else "") + "); keep the N-1 file until consumers migrate")
            if not bumped and major(old["version"]) and sibling:
                rp.warn("CONTRACT_VERSION_NOT_BUMPED", relp,
                        f"new version file exists but info.version still {shape['version'] or 'unset'}")
        else:
            rp.block("CONTRACT_BREAKING", relp,
                     f"{detail} - breaks clients on N-1. Either stay backward compatible "
                     f"(add alongside, retire later) or publish {path.name.replace('v' + (version_token(path.name) or '1'), 'v' + str(int(version_token(path.name) or 1) + 1))} "
                     f"with a bumped info.version (expand-and-contract)")
    return current


def check_main_specs(root: Path, onto: dict, rp: Report) -> None:
    specs = root / "openspec" / "specs"
    contexts = set(onto["contexts"])
    for path in sorted(iter_markdown(specs)):
        parts = path.parent.relative_to(specs).parts
        relp = path.relative_to(root).as_posix()
        if not contexts:
            rp.warn("SPEC_DOMAIN_UNMAPPED", relp, "ONTOLOGY.yaml has no bounded_contexts to bind this spec to")
        elif len(parts) < 2:
            rp.warn("SPEC_DOMAIN_UNMAPPED", relp,
                    f"flat path: specs/<domain>/<capability>/spec.md is required (got {len(parts)} level(s))")
        elif parts[0] not in contexts:
            rp.high("SPEC_DOMAIN_UNKNOWN", relp, f"'{parts[0]}' is not a bounded_context")
        elif not onto["contexts"][parts[0]].get("owner_repo"):
            rp.warn("SPEC_OWNER_MISSING", relp, f"bounded_context '{parts[0]}' has no owner_repo")


def main() -> int:
    ap = argparse.ArgumentParser(description="OpenSpec governance gate")
    ap.add_argument("changes", nargs="*")
    ap.add_argument("--root", default=os.environ.get("OPENSPEC_ROOT") or str(Path(__file__).resolve().parents[2]))
    ap.add_argument("--include-main", action="store_true")
    ap.add_argument("--baseline", default="HEAD")
    ap.add_argument("--use-snapshot", action="store_true")
    ap.add_argument("--snapshot", action="store_true")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    root = Path(args.root).resolve()
    openspec = root / "openspec"
    if not openspec.is_dir():
        print(f"[BLOCKER] root: no openspec/ under {root}", file=sys.stderr)
        return 1

    onto = load_ontology(openspec / "ontology" / "ONTOLOGY.yaml")
    agents = known_agents(root)
    rp = Report()

    changes_dir = openspec / "changes"
    targets = []
    for name in args.changes:
        d = changes_dir / name
        if d.is_dir():
            targets.append(d)
        else:
            rp.block("CHANGE_NOT_FOUND", name, "no such change directory under openspec/changes")
    if not args.changes and changes_dir.is_dir():
        targets = [d for d in sorted(changes_dir.iterdir()) if d.is_dir() and d.name != "archive"]
    if not args.changes and not targets and not args.include_main:
        rp.warn("NO_CHANGES", str(openspec.relative_to(root)), "no open changes to check")

    for change in targets:
        check_change(root, change, onto, agents, rp)

    contract_files = [p for p in sorted((openspec / "contracts").rglob("*"))
                      if p.is_file() and p.suffix in (".yaml", ".yml", ".json")] if (openspec / "contracts").is_dir() else []
    if onto["synonyms"] and contract_files:
        scan_synonyms(onto, contract_files, "openspec/contracts", rp)

    current = check_contracts(root, args.baseline, args.use_snapshot, rp)
    if args.include_main:
        check_main_specs(root, onto, rp)

    saved = False
    if args.snapshot and current and not rp.failed:
        save_snapshot(root, current)
        saved = True

    blockers, high, warn = rp.count("BLOCKER"), rp.count("HIGH"), rp.count("WARN")
    ok = not rp.failed and not (args.strict and warn)
    if args.json:
        print(json.dumps({"passed": ok, "changes": [c.name for c in targets],
                          "summary": {"BLOCKER": blockers, "HIGH": high, "WARN": warn},
                          "contracts": len(current), "findings": rp.findings}, ensure_ascii=False))
    else:
        for f in rp.findings:
            print(f"[{f['severity']}] {f['code']} {f['where']}: {f['message']}")
        if not args.quiet:
            scope = f"{len(targets)} change(s), {len(current)} contract(s)"
            scope += ", main specs" if args.include_main else ""
            verdict = "GOVERNANCE: FAIL" if not ok else ("GOVERNANCE: PASS (warnings)" if warn else "GOVERNANCE: PASS")
            print(f"{verdict} — {blockers} blocker, {high} high, {warn} warn · checked {scope}")
            if saved:
                print(f"snapshot recorded: {snapshot_file(root).relative_to(root)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
