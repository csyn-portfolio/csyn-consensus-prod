#!/usr/bin/env python3
"""Daily XRPL source check for the prod validator.

Reads the xrpld pin and the [rpc_startup] votes in this repo. Compares them
to the GitHub release and to two reference validators on XRPScan. Writes
report.json and note.md. Does not apply, merge, or reset.

Open votes follow xrp.vet. Already-enabled amendments are ignored, because
the registry yes-list drops them. A validator version string ahead of the
GitHub tag is not a release.

Exit 0 when the gate is CLEAR. Exit 1 when a person should read the note.
Exit 2 when this repo's pin or vote file cannot be parsed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


USER_AGENT = "csyn-radar"
TIMEOUT_S = 30

RELEASE_URL = "https://api.github.com/repos/XRPLF/rippled/releases/latest"
REGISTRY_URL = "https://api.xrpscan.com/api/v1/validatorregistry"
AMENDMENTS_URL = "https://api.xrpscan.com/api/v1/amendments"

REFERENCES = {
    "xrpscan": {
        "domain": "xrpscan.com",
        "master": "nHDB2PAPYqF86j9j3c6w1F1ZqwvQfiWcFShZ9Pokg9q4ohNDSkAz",
    },
    "vet": {
        "domain": "xrp.vet",
        "master": "nHBWa56Vr7csoFcCnEPzCCKVvnDQw3L28mATgHYQMGtbEfUjuYyB",
    },
}

SAME_COMMENT = "still open, same finding"
CHANGED_COMMENT = (
    "The source check changed. The previous approval does not cover this diff."
)
CLOSE_COMMENT = "Source check is clear. Closing."
DUP_COMMENT = "Closing this duplicate daily check. One open xrpl-daily issue is enough."
PAGE_LABEL = "page-pending"
PAGE_PROJECT = "csyn-ldg-validator-prod"
PAGE_LOG = "xrpl-daily-check"
_ISSUE_URL = re.compile(
    r"^https://github.com/csyn-portfolio/csyn-consensus-prod/issues/[1-9][0-9]*$"
)

DEPLOY_SENTENCE = "Nothing in this check deploys."
READY_SENTENCE = (
    "A READY vote change still needs a pull request, a plan, a human gate, "
    "a merge, an apply.yml dispatch, a data-disk snapshot, and a VM reset."
)
APPROVE_SENTENCE = "Commenting approved does not run apply."

_FEATURE_RE = re.compile(
    r'"feature": "([A-Za-z][A-Za-z0-9_]*)", "vetoed": (true|false)'
)
_SECTION_RE = re.compile(r"(?m)^\[([A-Za-z0-9_]+)\]\s*$")
_HASH_RE = re.compile(r"^[0-9A-F]{64}$")
_VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


class ParseError(Exception):
    """This repo's pin or cfg could not be read."""


class SourceError(Exception):
    """A remote source could not be fetched or decoded."""


def comment_is_exact_approval(body: str) -> bool:
    """True when trim, lowercase, and one trailing period leave the word approved.

    "Approved." matches. "approved, apply" and "approved ." do not.
    """
    if not isinstance(body, str):
        return False
    text = body.strip().lower()
    if text.endswith("."):
        text = text[:-1]
    return text == "approved"


def _variable_block(text: str, name: str) -> str:
    marker = 'variable "%s"' % name
    start = text.find(marker)
    if start < 0:
        raise ParseError("%s not found" % marker)
    rest = text[start + len(marker):]
    nxt = re.search(r'\nvariable "', rest)
    return rest[: nxt.start()] if nxt else rest


def parse_pin(text: str) -> dict:
    """Return {version, digest} from variable \"image_digest\" only."""
    block = _variable_block(text, "image_digest")
    pin = re.search(r"# PIN: xrpld ([0-9]+\.[0-9]+\.[0-9]+)\b", block)
    digest = re.search(r'default\s*=\s*"(sha256:[0-9a-f]{64})"', block)
    if not pin:
        raise ParseError("image_digest block has no xrpld PIN comment")
    if not digest:
        raise ParseError("image_digest block has no sha256 default")
    return {"version": pin.group(1), "digest": digest.group(1)}


def parse_votes(text: str) -> dict:
    """Map feature name to vetoed bool, inside [rpc_startup] only.

    True means vetoed (a published no). False means a published yes.
    """
    match = _SECTION_RE.search(text)
    start = None
    while match:
        if match.group(1) == "rpc_startup":
            start = match.end()
            break
        match = _SECTION_RE.search(text, match.end())
    if start is None:
        raise ParseError("[rpc_startup] section not found")
    nxt = _SECTION_RE.search(text, start)
    section = text[start: nxt.start()] if nxt else text[start:]
    votes = {}
    for name, flag in _FEATURE_RE.findall(section):
        if name in votes:
            raise ParseError("duplicate feature vote %s" % name)
        votes[name] = flag == "true"
    return votes


def feature_line(name: str, vetoed: bool) -> str:
    flag = "true" if vetoed else "false"
    return (
        '${"{"}  "command": "feature", "feature": "%s", "vetoed": %s ${"}"}'
        % (name, flag)
    )


def _version_tuple(value: str):
    match = _VERSION_RE.fullmatch(value or "")
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def _is_ahead(server: str, tag: str) -> bool:
    left = _version_tuple(server)
    right = _version_tuple(tag)
    if left is None or right is None:
        return False
    return left > right


def _server_version(row: dict) -> str:
    raw = row.get("server_version")
    if isinstance(raw, dict):
        version = raw.get("version") or raw.get("version_full") or ""
        return version if isinstance(version, str) else ""
    if isinstance(raw, str):
        return raw
    return ""


def _hashes(row: dict):
    """Return a list of uppercase hashes, or None when the shape is unusable.

    An amendments list, including an empty one, is the published yes-list.
    votes null, or a missing amendments list, is not a published no.
    """
    votes = row.get("votes")
    if not isinstance(votes, dict) or "amendments" not in votes:
        return None
    amendments = votes.get("amendments")
    if not isinstance(amendments, list):
        return None
    out = []
    for item in amendments:
        if not isinstance(item, str):
            return None
        token = item.strip().upper()
        if not _HASH_RE.fullmatch(token):
            return None
        out.append(token)
    return out


def _index_amendments(items):
    if not isinstance(items, list):
        raise SourceError("amendments response is not a list")
    by_id = {}
    by_name = {}
    for item in items:
        if not isinstance(item, dict):
            raise SourceError("amendment row is not an object")
        name = item.get("name")
        amendment_id = item.get("amendment_id")
        if not isinstance(name, str) or not name:
            raise SourceError("amendment missing name")
        if not isinstance(amendment_id, str) or not amendment_id.strip():
            raise SourceError("amendment missing amendment_id")
        row = {
            "name": name,
            "id": amendment_id.strip().upper(),
            "enabled": bool(item.get("enabled")),
        }
        by_id[row["id"]] = row
        by_name[name] = row
    return by_id, by_name


def _find_reference(registry: list, role: str):
    want = REFERENCES[role]
    hits = []
    for row in registry:
        if not isinstance(row, dict):
            continue
        if row.get("domain") == want["domain"] and row.get("master_key") == want["master"]:
            hits.append(row)
    if len(hits) != 1:
        return None
    return hits[0]


def _open_names(hashes: list, by_id: dict):
    names = []
    unknown = []
    for token in hashes:
        row = by_id.get(token)
        if row is None:
            unknown.append(token)
            continue
        if row["enabled"]:
            continue
        names.append(row["name"])
    return names, unknown


def _drift(open_lines: dict, vet_yes: set) -> list:
    rows = []
    for name in sorted(vet_yes):
        if name not in open_lines:
            rows.append({
                "name": name,
                "action": "add_vetoed_false",
                "line": feature_line(name, False),
                "summary": (
                    "%s is not in our cfg and xrp.vet is voting yes. Add vetoed false."
                    % name
                ),
            })
        elif open_lines[name] is True:
            rows.append({
                "name": name,
                "action": "set_vetoed_false",
                "line": feature_line(name, False),
                "summary": (
                    "%s is vetoed true in our cfg and xrp.vet is voting yes. "
                    "Set vetoed false."
                ) % name,
            })
    for name in sorted(open_lines):
        if open_lines[name] is False and name not in vet_yes:
            rows.append({
                "name": name,
                "action": "set_vetoed_true",
                "line": feature_line(name, True),
                "summary": (
                    "%s is yes in our cfg and xrp.vet is not voting yes. Set vetoed true."
                    % name
                ),
            })
    return rows


def _fingerprint(canonical: dict) -> str:
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _title(gate: str, new_stable: bool, tag: str, pin_version: str, drift: list) -> str:
    if new_stable:
        text = "XRPL daily: xrpld %s published, pin is %s" % (tag, pin_version)
    elif gate == "HOLD":
        text = "XRPL daily: hold, source check incomplete"
    elif drift:
        text = "XRPL daily: %d vote line(s) differ from xrp.vet" % len(drift)
    else:
        text = "XRPL daily: clear"
    return " ".join(text.split())


def _note(report: dict) -> str:
    pin = report["pin"]
    release = report["release"]
    lines = ["<!-- fingerprint: %s -->" % report["fingerprint"], ""]
    lines.append("Source check at %s." % report["checked_at"])
    if pin.get("version"):
        lines.append("Pinned xrpld %s (%s)." % (pin["version"], pin.get("digest") or "digest unread"))
    else:
        lines.append("Pinned xrpld could not be read.")
    if release.get("tag"):
        kind = "prerelease" if release.get("prerelease") else "stable"
        lines.append(
            "GitHub latest is %s %s, published %s."
            % (kind, release["tag"], release.get("published_at") or "unknown")
        )
        if release.get("html_url"):
            lines.append(release["html_url"])
    else:
        lines.append("GitHub latest release was not read.")
    if release.get("prerelease"):
        lines.append("The latest GitHub object is a prerelease and is not a pin target.")
    if release.get("new_stable"):
        lines.append(
            "A new stable xrpld tag is published. This note does not pin it. "
            "An image build, a digest pin, a practice soak, and a separate prod apply "
            "are still required."
        )

    vet = report["references"]["vet"]
    scan = report["references"]["xrpscan"]
    if vet["found"]:
        lines.append("xrp.vet open yes: %s." % (", ".join(vet["open_yes"]) or "(none)"))
    else:
        lines.append("xrp.vet was not found in the validator registry.")
    if scan["found"]:
        lines.append("xrpscan.com open yes: %s." % (", ".join(scan["open_yes"]) or "(none)"))
    else:
        lines.append("xrpscan.com was not found in the validator registry.")
    if vet["found"] and scan["found"] and not report["references_agree"]:
        lines.append("Those two lists differ. This node follows xrp.vet.")
    for item in report["version_notes"]:
        lines.append(
            "%s reports server version %s. A version string on a validator is not a GitHub release."
            % (item["who"], item["version"])
        )

    if report["drift"]:
        lines.append(
            "Proposed cfg edit in ledger-workloads/validator-prod/config/rippled.cfg.tftpl, "
            "inside [rpc_startup]:"
        )
        for row in report["drift"]:
            lines.append("- %s" % row["summary"])
            lines.append("  %s" % row["line"])
        lines.append(
            "Deleting a yes line does not clear a stored yes. Turning a stored yes off takes vetoed true."
        )
    incomplete = (
        report["unknown_hashes"]
        or report["unknown_cfg_names"]
        or report["missing_references"]
        or "bad_vote_shape" in report["hold_reasons"]
    )
    if incomplete:
        lines.append(
            "No cfg edit is proposed until the hash is named, the vote list is present, "
            "and both reference validators are present."
        )
    if report.get("error"):
        lines.append(report["error"])

    lines.append("")
    if report["needs_attention"]:
        lines.append(DEPLOY_SENTENCE)
        lines.append(READY_SENTENCE)
        lines.append(
            "Apply changes rippled-cfg metadata only. The node loads that file on a reset "
            "after a data-disk snapshot."
        )
        lines.append(APPROVE_SENTENCE)
        lines.append("From the phone, as pete-csyn, comment exactly: approved")
    else:
        lines.append("Nothing to deploy.")
    return "\n".join(lines) + "\n"


def _empty_ref() -> dict:
    return {"found": False, "open_yes": [], "version": ""}


def _hold_shell(pin, checked_at, error, reason) -> dict:
    canonical = {
        "drift": [],
        "hold_reasons": [reason],
        "missing_references": [],
        "pin": (pin or {}).get("version") or "",
        "release": {"new_stable": False, "prerelease": False, "tag": ""},
        "unknown_cfg_names": [],
        "unknown_hashes": [],
        "error": error,
    }
    report = {
        "gate": "HOLD",
        "needs_attention": True,
        "pin": pin or {"version": "", "digest": ""},
        "release": {
            "tag": "",
            "prerelease": False,
            "published_at": "",
            "html_url": "",
            "new_stable": False,
            "in_sync": False,
        },
        "references": {"xrpscan": _empty_ref(), "vet": _empty_ref()},
        "references_agree": False,
        "our_open_yes": [],
        "drift": [],
        "unknown_hashes": [],
        "unknown_cfg_names": [],
        "missing_references": [],
        "version_notes": [],
        "hold_reasons": [reason],
        "error": error,
        "checked_at": checked_at,
        "fingerprint": _fingerprint(canonical),
    }
    report["title"] = _title("HOLD", False, "", report["pin"].get("version") or "", [])
    report["note"] = _note(report)
    return report


def evaluate(pin, votes, release, registry, amendments, checked_at=None, source_error=None) -> dict:
    checked_at = checked_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if source_error:
        return _hold_shell(pin, checked_at, str(source_error), "source_fetch")
    try:
        if not isinstance(release, dict) or not isinstance(release.get("tag_name"), str):
            raise SourceError("release has no tag_name")
        if not isinstance(registry, list):
            raise SourceError("validator registry is not a list")
        by_id, by_name = _index_amendments(amendments)
    except SourceError as exc:
        return _hold_shell(pin, checked_at, str(exc), "source_parse")

    tag = release["tag_name"]
    prerelease = bool(release.get("prerelease"))
    new_stable = (not prerelease) and tag != pin["version"]
    rel = {
        "tag": tag,
        "prerelease": prerelease,
        "published_at": release.get("published_at") or "",
        "html_url": release.get("html_url") or "",
        "new_stable": new_stable,
        "in_sync": not new_stable,
    }

    unknown_cfg = sorted(name for name in votes if name not in by_name)
    open_lines = {}
    for name, vetoed in votes.items():
        row = by_name.get(name)
        if row is None or row["enabled"]:
            continue
        open_lines[name] = vetoed
    our_open_yes = sorted(name for name, vetoed in open_lines.items() if vetoed is False)

    refs = {}
    unknown_hashes = []
    missing = []
    bad_shape = []
    version_notes = []
    for role in ("xrpscan", "vet"):
        row = _find_reference(registry, role)
        if row is None:
            missing.append(role)
            refs[role] = _empty_ref()
            continue
        hashes = _hashes(row)
        if hashes is None:
            bad_shape.append(role)
            refs[role] = {
                "found": True,
                "open_yes": [],
                "version": _server_version(row),
            }
            continue
        names, unknown = _open_names(hashes, by_id)
        unknown_hashes.extend(unknown)
        version = _server_version(row)
        refs[role] = {"found": True, "open_yes": sorted(set(names)), "version": version}
        if version and _is_ahead(version, tag):
            who = REFERENCES[role]["domain"]
            version_notes.append({"who": who, "version": version})

    unknown_hashes = sorted(set(unknown_hashes))
    can_diff = not missing and not unknown_hashes and not unknown_cfg and not bad_shape
    if can_diff:
        drift = _drift(open_lines, set(refs["vet"]["open_yes"]))
    else:
        drift = []

    agree = (
        not missing
        and not bad_shape
        and set(refs["xrpscan"]["open_yes"]) == set(refs["vet"]["open_yes"])
    )

    hold = []
    if new_stable:
        hold.append("new_stable")
    if missing:
        hold.append("missing_reference")
    if unknown_hashes:
        hold.append("unknown_hash")
    if unknown_cfg:
        hold.append("unknown_cfg_name")
    if bad_shape:
        hold.append("bad_vote_shape")

    if hold:
        gate = "HOLD"
    elif drift:
        gate = "READY"
    else:
        gate = "CLEAR"

    canonical = {
        "drift": [{"action": row["action"], "name": row["name"]} for row in drift],
        "hold_reasons": hold,
        "missing_references": missing,
        "pin": pin["version"],
        "release": {"new_stable": new_stable, "prerelease": prerelease, "tag": tag},
        "unknown_cfg_names": unknown_cfg,
        "unknown_hashes": unknown_hashes,
    }
    report = {
        "gate": gate,
        "needs_attention": gate != "CLEAR",
        "pin": {"version": pin["version"], "digest": pin["digest"]},
        "release": rel,
        "references": refs,
        "references_agree": agree,
        "our_open_yes": our_open_yes,
        "drift": drift,
        "unknown_hashes": unknown_hashes,
        "unknown_cfg_names": unknown_cfg,
        "missing_references": missing,
        "version_notes": version_notes,
        "hold_reasons": hold,
        "error": "",
        "checked_at": checked_at,
        "fingerprint": _fingerprint(canonical),
    }
    report["title"] = _title(gate, new_stable, tag, pin["version"], drift)
    report["note"] = _note(report)
    return report


def _label_names(issue: dict) -> list:
    names = []
    for label in issue.get("labels") or []:
        if isinstance(label, dict) and isinstance(label.get("name"), str):
            names.append(label["name"])
        elif isinstance(label, str):
            names.append(label)
    return names


def _fingerprint_in(body: str):
    match = re.search(r"<!-- fingerprint: ([0-9a-f]{64}) -->", body or "")
    return match.group(1) if match else None


def plan_issue_ops(report: dict, issues: list) -> list:
    """Decide gh actions for the one open xrpl-daily issue. Does not call gh."""
    usable = sorted(
        (
            issue for issue in issues
            if isinstance(issue, dict) and isinstance(issue.get("number"), int)
        ),
        key=lambda issue: issue["number"],
    )
    if not report.get("needs_attention"):
        ops = []
        for issue in usable:
            ops.append({"op": "comment", "number": issue["number"], "comment": CLOSE_COMMENT})
            ops.append({"op": "close", "number": issue["number"]})
        return ops
    if not usable:
        return [{"op": "create"}]
    primary, *rest = usable
    ops = []
    if _fingerprint_in(primary.get("body") or "") == report.get("fingerprint"):
        ops.append({"op": "comment", "number": primary["number"], "comment": SAME_COMMENT})
    else:
        ops.append({
            "op": "edit",
            "number": primary["number"],
            "drop_approval": "pete-approved" in _label_names(primary),
        })
        ops.append({"op": "comment", "number": primary["number"], "comment": CHANGED_COMMENT})
    for issue in rest:
        ops.append({"op": "comment", "number": issue["number"], "comment": DUP_COMMENT})
        ops.append({"op": "close", "number": issue["number"]})
    return ops


def page_plan(ops: list, issues: list) -> dict:
    """Whether this run should email. A new issue, a fingerprint change, or a
    page-pending label left when the previous email write did not finish.
    Closing an issue does not email. A duplicate that is about to close does
    not email either.
    """
    closing = {
        op.get("number")
        for op in ops
        if isinstance(op, dict) and op.get("op") == "close"
    }
    for op in ops:
        if not isinstance(op, dict):
            continue
        if op.get("op") == "create":
            return {"page": True, "number": None}
        number = op.get("number")
        if op.get("op") == "edit" and isinstance(number, int) and not isinstance(number, bool):
            return {"page": True, "number": number}
    pending = []
    for issue in issues:
        if not isinstance(issue, dict) or not isinstance(issue.get("number"), int):
            continue
        if isinstance(issue.get("number"), bool) or issue["number"] in closing:
            continue
        if PAGE_LABEL in _label_names(issue):
            pending.append(issue["number"])
    if pending:
        return {"page": True, "number": min(pending)}
    return {"page": False, "number": None}


def issue_url_for(number: int) -> str:
    if isinstance(number, bool) or not isinstance(number, int) or number < 1:
        raise ValueError("issue number")
    return "https://github.com/csyn-portfolio/csyn-consensus-prod/issues/%d" % number


def page_subject(title: str) -> str:
    collapsed = " ".join(str(title).split())
    if not collapsed.startswith("XRPL daily:") or len(collapsed) > 240:
        raise ValueError("title")
    return re.sub(r"[^A-Za-z0-9 .,:()_/+-]", "?", collapsed)


def page_log_payload(project_id: str, title: str, issue_url: str, fingerprint: str) -> dict:
    """One Logging API body. The alert matches event=needs_attention only.

    The fingerprint is its own extracted label. Monitoring treats each
    combination of extracted labels as a separate notification, so a new
    finding emails even when the title text stays the same.
    """
    if project_id != PAGE_PROJECT:
        raise ValueError("project")
    if not isinstance(issue_url, str) or _ISSUE_URL.match(issue_url) is None:
        raise ValueError("issue url")
    if not isinstance(fingerprint, str) or re.fullmatch(r"[0-9a-f]{64}", fingerprint) is None:
        raise ValueError("fingerprint")
    subject = page_subject(title)
    return {
        "entries": [{
            "logName": "projects/%s/logs/%s" % (PAGE_PROJECT, PAGE_LOG),
            "resource": {"type": "global", "labels": {"project_id": PAGE_PROJECT}},
            "severity": "NOTICE",
            "jsonPayload": {
                "event": "needs_attention",
                "title": subject,
                "issue_url": issue_url,
                "fingerprint": fingerprint,
                "message": "%s Nothing in this check deploys. Comment exactly: approved" % subject,
            },
        }]
    }


def fetch_json(url: str):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_S) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raise SourceError("HTTP %s for %s" % (exc.code, url)) from exc
    except urllib.error.URLError as exc:
        raise SourceError("fetch failed for %s" % url) from exc
    try:
        return json.loads(raw.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise SourceError("invalid JSON from %s" % url) from exc


def _read_json(path: str):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise SourceError("could not read %s" % path) from exc


def write_output(out_dir: str, report: dict) -> None:
    dest = Path(out_dir)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "note.md").write_text(report["note"])
    (dest / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Daily XRPL source check. Does not deploy.")
    parser.add_argument("--variables", required=True)
    parser.add_argument("--cfg", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--release-file")
    parser.add_argument("--registry-file")
    parser.add_argument("--amendments-file")
    args = parser.parse_args(argv)

    try:
        pin = parse_pin(Path(args.variables).read_text())
        votes = parse_votes(Path(args.cfg).read_text())
    except (OSError, ParseError) as exc:
        report = _hold_shell(None, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), str(exc), "parse")
        write_output(args.out, report)
        print("HOLD %s" % report["title"])
        sys.stdout.write(report["note"])
        return 2

    try:
        release = _read_json(args.release_file) if args.release_file else fetch_json(RELEASE_URL)
        registry = _read_json(args.registry_file) if args.registry_file else fetch_json(REGISTRY_URL)
        amendments = _read_json(args.amendments_file) if args.amendments_file else fetch_json(AMENDMENTS_URL)
        report = evaluate(pin, votes, release, registry, amendments)
    except SourceError as exc:
        report = evaluate(pin, votes, None, None, None, source_error=exc)

    write_output(args.out, report)
    print("%s %s" % (report["gate"], report["title"]))
    sys.stdout.write(report["note"])
    return 0 if report["gate"] == "CLEAR" else 1


if __name__ == "__main__":
    sys.exit(main())
