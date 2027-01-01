#!/usr/bin/env python3
"""Rebuild the OpenSpec governance indexes from the files that exist.

Stdlib only. Scans  openspec/specs/**, openspec/contracts/**, adr/**  and
regenerates  openspec/SPEC_INDEX.md, openspec/CONTRACTS_REGISTRY.md and
openspec/ADR_INDEX.md. Deterministic output: unchanged files are not rewritten,
so `git diff` stays empty when there is no real drift.

    python3 openspec/scripts/rebuild_spec_index.py [--root PATH] [--check] [--json]

    --check   exit 1 when an index is stale (CI / spec-compliance-auditor gate)
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

HEADING = re.compile(r"^(#{1,4})\s+(.*)$")
FM_BLOCK = re.compile(r"\A---\n(.*?)\n---\n", re.S)
KV = re.compile(r"^([A-Za-z0-9_-]+):\s*(.*)$")
INLINE_LIST = re.compile(r"^\[(.*)\]$")
SPEC_FILES = ("spec.md",)
CONTRACT_EXT = (".yaml", ".yml", ".json")


def read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def frontmatter(text: str) -> dict:
    """Flat `key: value` frontmatter, plus inline lists. Not a YAML parser."""
    meta: dict = {}
    m = FM_BLOCK.match(text)
    if not m:
        return meta
    for line in m.group(1).splitlines():
        kv = KV.match(line.strip())
        if not kv:
            continue
        key, raw = kv.group(1), kv.group(2).strip().strip('"').strip("'")
        lst = INLINE_LIST.match(raw)
        meta[key] = (
            [x.strip().strip('"').strip("'") for x in lst.group(1).split(",") if x.strip()]
            if lst
            else raw
        )
    return meta


def first_heading(text: str, level: int = 1) -> str:
    hashes = "#" * level
    for line in text.splitlines():
        m = HEADING.match(line.strip())
        if m and len(m.group(1)) == level:
            return m.group(2).strip()
    return ""


def section_body(text: str, title: str) -> str:
    """Body of a `## title` section, until the next heading of any level."""
    lines = text.splitlines()
    out, grab = [], False
    for line in lines:
        m = HEADING.match(line.strip())
        if m:
            body = m.group(2).strip().lower()
            if grab:
                break
            grab = body == title.lower() or body.startswith(title.lower())
            continue
        if grab and line.strip():
            out.append(line.strip())
    return " ".join(out).strip()


def one_line(text: str, limit: int = 110) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    if not text:
        return "(no purpose yet)"
    cut = re.split(r"(?<=[.;])\s", text)[0] if len(text) > limit else text
    return (cut[: limit - 1] + "…") if len(cut) > limit else cut


# --------------------------------------------------------------------------
# minimal targeted reader for ONTOLOGY.yaml (indent-scoped keys only)
# --------------------------------------------------------------------------
def ontology_maps(path: Path) -> tuple[dict, dict]:
    """Return ({context: owner_repo}, {term: [forbidden synonyms]})."""
    owners, synonyms = {}, {}
    if not path.is_file():
        return owners, synonyms
    section = None
    current = None
    for raw in read(path).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip())
        line = raw.strip()
        if indent == 0 and line.endswith(":"):
            section = line[:-1]
            current = None
            continue
        if section not in ("bounded_contexts", "canonical_terms"):
            continue
        if indent == 2 and line.endswith(":"):
            current = line[:-1]
            continue
        kv = KV.match(line)
        if not kv or current is None:
            continue
        key, value = kv.group(1), kv.group(2).strip()
        if section == "bounded_contexts" and key == "owner_repo":
            owners[current] = value.strip("\"'")
        elif section == "canonical_terms" and key == "forbidden_synonyms":
            lst = INLINE_LIST.match(value)
            if lst:
                synonyms[current] = [
                    x.strip().strip("\"'") for x in lst.group(1).split(",") if x.strip()
                ]
    return owners, synonyms


def rel(path: Path, root: Path) -> str:
    return path.relative_to(root).as_posix()


# --------------------------------------------------------------------------
# specs
# --------------------------------------------------------------------------
def collect_specs(openspec: Path, owners: dict) -> dict:
    """{domain: [row, ...]} where row describes one capability spec."""
    base = openspec / "specs"
    tree: dict = {}
    if not base.is_dir():
        return tree
    for path in sorted(base.rglob("*.md")):
        if path.name not in SPEC_FILES:
            continue
        text = read(path)
        meta = frontmatter(text)
        capability = path.parent.relative_to(base).as_posix()
        if capability == ".":
            capability = path.stem
        parts = capability.split("/")
        domain = meta.get("domain") or (parts[0] if len(parts) > 1 else "_shared")
        repo = meta.get("owner_repo") or meta.get("target_repo") or owners.get(domain, "?")
        requirements = len(re.findall(r"^###\s+Requirement:", text, re.M))
        scenarios = len(re.findall(r"^####\s+Scenario:", text, re.M))
        tags = meta.get("tags") or []
        if isinstance(tags, str):
            tags = [t.strip() for t in tags.split(",") if t.strip()]
        tree.setdefault(domain, []).append(
            {
                "capability": parts[-1],
                "path": rel(path, openspec.parent),
                "title": first_heading(text) or capability,
                "summary": one_line(section_body(text, "Purpose") or first_heading(text, 2)),
                "repo": repo,
                "requirements": requirements,
                "scenarios": scenarios,
                "tags": tags,
            }
        )
    return tree


def render_spec_index(tree: dict, root: Path) -> str:
    specs = sum(len(v) for v in tree.values())
    rows = sum(r["requirements"] for v in tree.values() for r in v)
    scn = sum(r["scenarios"] for v in tree.values() for r in v)
    out = [
        "# SPEC INDEX",
        "",
        "<!-- Generated by openspec/scripts/rebuild_spec_index.py. Do not edit by hand. -->",
        "",
        f"{specs} capabilities · {rows} requirements · {scn} scenarios · {len(tree)} domains",
        "",
        "Load only the rows this change needs: `domain -> path -> read that one file`.",
        "`openspec/changes/archive/**` is never indexed and must not be read in normal sessions.",
        "",
    ]
    if not tree:
        out += ["_No capabilities yet. First archive a change, then re-run the script._", ""]
    for domain in sorted(tree):
        out.append(f"## {domain}")
        out.append("")
        out.append("| Capability | Spec path | Owner repo | Summary | Req | Scn | Tags |")
        out.append("|---|---|---|---|--:|--:|---|")
        for r in sorted(tree[domain], key=lambda x: x["capability"]):
            tags = " ".join(f"`{t}`" for t in r["tags"])
            out.append(
                f"| {r['capability']} | `{r['path']}` | `{r['repo']}` | {r['summary']} "
                f"| {r['requirements']} | {r['scenarios']} | {tags} |"
            )
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------
# contracts
# --------------------------------------------------------------------------
def scalar(text: str, key: str) -> str:
    m = re.search(rf"^\s*{re.escape(key)}:\s*(.+?)\s*$", text, re.M)
    return m.group(1).strip().strip("\"'") if m else ""


def list_field(text: str, key: str) -> list:
    """Read `key: [a, b]` or a block list under `key:`."""
    lines = text.splitlines()
    for idx, line in enumerate(lines):
        m = re.match(rf"^(\s*){re.escape(key)}:\s*(.*)$", line)
        if not m:
            continue
        indent, tail = len(m.group(1)), m.group(2).strip()
        inline = INLINE_LIST.match(tail)
        if inline:
            return [x.strip().strip("\"'") for x in inline.group(1).split(",") if x.strip()]
        if tail:
            return [tail.strip("\"'")]
        items = []
        for follow in lines[idx + 1 :]:
            s = follow.strip()
            if not s or s.startswith("#"):
                continue
            if follow[: len(follow) - len(follow.lstrip())] <= " " * indent:
                break
            if s.startswith("- "):
                items.append(s[2:].strip().strip("\"'"))
            else:
                break
        return items
    return []


def block_keys(text: str, block: str) -> list:
    """Keys declared at one indent level inside a top-level block (paths/channels)."""
    m = re.search(rf"^{block}:\s*$", text, re.M)
    if not m:
        return []
    keys = []
    for line in text[m.end() :].splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith(" "):
            break
        if re.match(r"^  [^\s#][^:]*:\s*(#.*)?$", line):
            keys.append(line.strip().rstrip(":").strip().strip("\"'"))
    return keys


def contract_row(path: Path, root: Path, kind: str) -> dict:
    text = read(path)
    if path.suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = {}
        info = data.get("info", {}) if isinstance(data, dict) else {}
        title = str(info.get("title", path.stem))
        version = str(info.get("version", ""))
        if kind == "openapi":
            paths = data.get("paths", {}) if isinstance(data, dict) else {}
            units = sum(len(v) for v in paths.values() if isinstance(v, dict))
            refs = sorted(paths)
        else:
            channels = data.get("channels", {}) if isinstance(data, dict) else {}
            units = len(channels)
            refs = sorted(channels)
    else:
        title = scalar(text, "title") or path.stem
        version = scalar(text, "version")
        keys = block_keys(text, "paths" if kind == "openapi" else "channels")
        units = len(keys)
        refs = keys
    producer = scalar(text, "x-producer") or scalar(text, "owner_repo") or "?"
    consumers = list_field(text, "x-consumers") or list_field(text, "consumers")
    return {
        "name": path.name,
        "kind": kind,
        "path": rel(path, root),
        "title": title,
        "version": version or "?",
        "producer": producer,
        "consumers": consumers,
        "units": units,
        "refs": refs[:6],
    }


def collect_contracts(openspec: Path, root: Path) -> list:
    rows = []
    for kind in ("openapi", "asyncapi"):
        base = openspec / "contracts" / kind
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            if path.is_file() and path.suffix in CONTRACT_EXT:
                rows.append(contract_row(path, root, kind))
    return rows


def render_contracts(rows: list) -> str:
    out = [
        "# CONTRACTS REGISTRY",
        "",
        "<!-- Generated by openspec/scripts/rebuild_spec_index.py. Do not edit by hand. -->",
        "",
        f"{len(rows)} contract documents. Sync = `contracts/openapi/`, async/SAGA = `contracts/asyncapi/`.",
        "Rules: change a contract only through a Store change; breaking edits require a version bump",
        "(v1 -> v2) and an expand-and-contract window so Mobile/PWA/Workers on N-1 keep working.",
        "",
    ]
    for kind in ("openapi", "asyncapi"):
        subset = [r for r in rows if r["kind"] == kind]
        out.append(f"## {'Synchronous (REST / OpenAPI 3.1)' if kind == 'openapi' else 'Asynchronous (SAGA / AsyncAPI, SQS-SNS)'}")
        out.append("")
        if not subset:
            out += ["_None yet._", ""]
            continue
        out.append("| Contract | File | Version | Producer | Consumers | Ops/Channels | Surfaces |")
        out.append("|---|---|---|---|---|--:|---|")
        for r in sorted(subset, key=lambda x: x["name"]):
            consumers = ", ".join(f"`{c}`" for c in r["consumers"]) or "`?`"
            surfaces = ", ".join(f"`{s}`" for s in r["refs"]) or "—"
            out.append(
                f"| {r['title']} | `{r['path']}` | {r['version']} | `{r['producer']}` "
                f"| {consumers} | {r['units']} | {surfaces} |"
            )
        out.append("")
    return "\n".join(out)


# --------------------------------------------------------------------------
# ADRs
# --------------------------------------------------------------------------
STATUS = re.compile(r"^\s*[-*]?\s*\**Status\**\s*:\s*(.+)$", re.M | re.I)
SUPERSEDES = re.compile(r"^\s*[-*]?\s*\**Supersedes\**\s*:\s*(.+)$", re.M | re.I)
SUPERSEDED_BY = re.compile(r"^\s*[-*]?\s*\**Superseded by\**\s*:\s*(.+)$", re.M | re.I)


def collect_adrs(root: Path) -> list:
    base = root / "adr"
    rows = []
    if not base.is_dir():
        return rows
    for path in sorted(base.glob("*.md")):
        if path.name.lower() in ("readme.md", "template.md", "madr.md"):
            continue
        text = read(path)
        status = (STATUS.search(text).group(1).strip() if STATUS.search(text) else "?").lower()
        sup = (SUPERSEDES.search(text).group(1).strip() if SUPERSEDES.search(text) else "")
        by = (SUPERSEDED_BY.search(text).group(1).strip() if SUPERSEDED_BY.search(text) else "")
        rows.append(
            {
                "id": path.stem,
                "path": rel(path, root),
                "title": first_heading(text) or path.stem,
                "status": status,
                "supersedes": sup,
                "superseded_by": by,
                "summary": one_line(section_body(text, "Decision") or section_body(text, "Context")),
            }
        )
    superseded = {r["id"] for r in rows if r["superseded_by"]}
    for r in rows:
        # An ADR also dies when a later record points at it with Supersedes.
        for other in rows:
            if other is not r and r["id"] and r["id"] in other["supersedes"]:
                superseded.add(r["id"])
    for r in rows:
        r["active"] = r["status"].startswith("accept") and r["id"] not in superseded
        r["superseded"] = r["id"] in superseded
    return rows


def render_adr(rows: list) -> str:
    active = [r for r in rows if r["active"]]
    out = [
        "# ADR INDEX",
        "",
        "<!-- Generated by openspec/scripts/rebuild_spec_index.py. Do not edit by hand. -->",
        "",
        f"{len(active)} in-force decisions of {len(rows)} records. Read this before proposing;",
        "open only the ADR file a decision actually constrains.",
        "",
        "| ADR | Decision in one line | Status | Supersedes |",
        "|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda x: x["id"]):
        flag = "in force" if r["active"] else ("superseded" if r["superseded"] else r["status"])
        out.append(
            f"| [`{r['id']}`](../{r['path']}) | {r['summary']} | {flag} | {r['supersedes'] or '—'} |"
        )
    if not rows:
        out.append("| — | no ADRs recorded | — | — |")
    out.append("")
    return "\n".join(out)


def write_if_changed(path: Path, content: str, check: bool) -> bool:
    stale = (not path.is_file()) or read(path) != content + "\n"
    if stale and not check:
        path.write_text(content + "\n", encoding="utf-8")
    return stale


def main() -> int:
    ap = argparse.ArgumentParser(description="Rebuild SPEC_INDEX / CONTRACTS_REGISTRY / ADR_INDEX")
    default_root = os.environ.get("OPENSPEC_ROOT") or str(Path(__file__).resolve().parents[2])
    ap.add_argument("--root", default=default_root, help="repository root containing openspec/")
    ap.add_argument("--check", action="store_true", help="report drift, write nothing")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    started = time.perf_counter()
    root = Path(args.root).resolve()
    openspec = root / "openspec"
    if not openspec.is_dir():
        print(f"error: no openspec/ under {root}", file=sys.stderr)
        return 2

    owners, _ = ontology_maps(openspec / "ontology" / "ONTOLOGY.yaml")
    specs = collect_specs(openspec, owners)
    contracts = collect_contracts(openspec, root)
    adrs = collect_adrs(root)

    targets = {
        openspec / "SPEC_INDEX.md": render_spec_index(specs, root),
        openspec / "CONTRACTS_REGISTRY.md": render_contracts(contracts),
        openspec / "ADR_INDEX.md": render_adr(adrs),
    }
    stale = [rel(p, root) for p, c in targets.items() if write_if_changed(p, c, args.check)]
    elapsed = time.perf_counter() - started

    stats = {
        "domains": len(specs),
        "capabilities": sum(len(v) for v in specs.values()),
        "contracts": len(contracts),
        "adrs": len(adrs),
        "adr_active": sum(1 for r in adrs if r["active"]),
        "stale": stale,
        "seconds": round(elapsed, 3),
    }
    if args.json:
        print(json.dumps(stats, ensure_ascii=False))
    elif not args.quiet:
        if stale:
            verb = "STALE" if args.check else "updated"
            print(f"{verb}: {', '.join(stale)}")
        else:
            print("indexes up to date")
        print(
            f"{stats['capabilities']} capabilities / {stats['domains']} domains, "
            f"{stats['contracts']} contracts, {stats['adr_active']}/{stats['adrs']} ADRs in force "
            f"in {stats['seconds']}s"
        )
    return 1 if (args.check and stale) else 0


if __name__ == "__main__":
    sys.exit(main())
