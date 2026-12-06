#!/usr/bin/env python3
"""Fixture tests for the daily XRPL source check. No network."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from xrpl_daily_check import (  # noqa: E402
    CHANGED_COMMENT,
    CLOSE_COMMENT,
    SAME_COMMENT,
    ParseError,
    comment_is_exact_approval,
    evaluate,
    parse_pin,
    parse_votes,
    PAGE_LABEL,
    issue_url_for,
    page_log_payload,
    page_plan,
    plan_issue_ops,
)


ROOT = Path(__file__).resolve().parents[1]
VARIABLES = ROOT / "ledger-workloads/validator-prod/variables.tf"
CFG = ROOT / "ledger-workloads/validator-prod/config/rippled.cfg.tftpl"

XRPSCAN = {
    "domain": "xrpscan.com",
    "master": "nHDB2PAPYqF86j9j3c6w1F1ZqwvQfiWcFShZ9Pokg9q4ohNDSkAz",
}
VET = {
    "domain": "xrp.vet",
    "master": "nHBWa56Vr7csoFcCnEPzCCKVvnDQw3L28mATgHYQMGtbEfUjuYyB",
}

BATCH = "AA" * 32
DYNAMIC = "BB" * 32
CONFIDENTIAL = "CC" * 32
NEW_THING = "DD" * 32
UNKNOWN = "EE" * 32

AMENDMENTS = [
    {"name": "BatchV1_1", "amendment_id": BATCH, "enabled": True},
    {"name": "DynamicMPT", "amendment_id": DYNAMIC, "enabled": False},
    {"name": "ConfidentialTransfer", "amendment_id": CONFIDENTIAL, "enabled": False},
    {"name": "NewThing", "amendment_id": NEW_THING, "enabled": False},
]

PIN = {
    "version": "3.5.0",
    "digest": "sha256:" + ("ab" * 32),
}

WHEN = "2026-12-05T16:00:00Z"

DEPLOY_SENTENCE = "Nothing in this check deploys."
READY_SENTENCE = (
    "A READY vote change still needs a pull request, a plan, a human gate, "
    "a merge, an apply.yml dispatch, a data-disk snapshot, and a VM reset."
)
APPROVE_SENTENCE = "Commenting approved does not run apply."


def release(tag, prerelease=False):
    return {
        "tag_name": tag,
        "prerelease": prerelease,
        "published_at": "2026-12-04T22:22:15Z",
        "html_url": "https://github.com/XRPLF/rippled/releases/tag/" + tag,
    }


def validator(role, hashes, version="3.5.0", votes=True):
    who = XRPSCAN if role == "xrpscan" else VET
    row = {
        "domain": who["domain"],
        "master_key": who["master"],
        "server_version": {"version": version, "implementation": "rippled"},
    }
    if votes is None:
        row["votes"] = None
    else:
        row["votes"] = {"amendments": list(hashes)}
    return row


def run_eval(votes, registry, tag="3.5.0", prerelease=False, amendments=None):
    return evaluate(
        PIN,
        votes,
        release(tag, prerelease),
        registry,
        AMENDMENTS if amendments is None else amendments,
        checked_at=WHEN,
    )


class TestClearAndDrift(unittest.TestCase):
    def test_enabled_yes_and_reference_disagreement_stay_clear(self):
        # Batch is already enabled, so Vet omitting it is not drift.
        # xrpscan has no open yes. We already match Vet on DynamicMPT.
        report = run_eval(
            {"BatchV1_1": False, "DynamicMPT": False},
            [
                validator("xrpscan", []),
                validator("vet", [DYNAMIC]),
            ],
        )
        self.assertEqual(report["gate"], "CLEAR")
        self.assertFalse(report["needs_attention"])
        self.assertFalse(report["references_agree"])
        self.assertEqual(report["drift"], [])
        self.assertEqual(report["our_open_yes"], ["DynamicMPT"])
        self.assertEqual(report["title"], "XRPL daily: clear")
        self.assertIn("Nothing to deploy.", report["note"])
        self.assertNotIn(DEPLOY_SENTENCE, report["note"])
        self.assertNotIn("Gate: Claude", report["note"])
        self.assertNotIn("\u2014", report["note"])

    def test_our_open_yes_that_vet_omits_is_ready_to_veto(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", []),
                validator("vet", []),
            ],
        )
        self.assertEqual(report["gate"], "READY")
        self.assertTrue(report["needs_attention"])
        self.assertEqual(len(report["drift"]), 1)
        row = report["drift"][0]
        self.assertEqual(row["name"], "DynamicMPT")
        self.assertEqual(row["action"], "set_vetoed_true")
        self.assertIn('"vetoed": true', row["line"])
        self.assertIn(row["line"], report["note"])
        self.assertEqual(report["title"], "XRPL daily: 1 vote line(s) differ from xrp.vet")
        self.assert_attention_note(report)

    def test_vet_yes_we_veto_flips_to_false(self):
        report = run_eval(
            {"DynamicMPT": True},
            [
                validator("xrpscan", [DYNAMIC]),
                validator("vet", [DYNAMIC]),
            ],
        )
        self.assertEqual(report["gate"], "READY")
        self.assertEqual(report["drift"][0]["action"], "set_vetoed_false")
        self.assertIn('"feature": "DynamicMPT", "vetoed": false', report["drift"][0]["line"])

    def test_vet_yes_missing_from_cfg_adds_a_line(self):
        report = run_eval(
            {},
            [
                validator("xrpscan", []),
                validator("vet", [NEW_THING]),
            ],
        )
        self.assertEqual(report["gate"], "READY")
        row = report["drift"][0]
        self.assertEqual(row["action"], "add_vetoed_false")
        self.assertEqual(row["name"], "NewThing")
        self.assertIn('"feature": "NewThing", "vetoed": false', row["line"])

    def test_explicit_no_vet_does_not_vote_is_not_drift(self):
        report = run_eval(
            {"ConfidentialTransfer": True},
            [
                validator("xrpscan", []),
                validator("vet", []),
            ],
        )
        self.assertEqual(report["gate"], "CLEAR")
        self.assertEqual(report["drift"], [])

    def test_missing_line_for_an_open_amendment_vet_is_not_yes_on_is_not_drift(self):
        report = run_eval(
            {},
            [
                validator("xrpscan", []),
                validator("vet", []),
            ],
        )
        self.assertEqual(report["gate"], "CLEAR")
        self.assertEqual(report["drift"], [])

    def assert_attention_note(self, report):
        note = report["note"]
        self.assertIn(DEPLOY_SENTENCE, note)
        self.assertIn(READY_SENTENCE, note)
        self.assertIn(APPROVE_SENTENCE, note)
        self.assertIn("comment exactly: approved", note)
        self.assertIn("rippled-cfg metadata only", note)
        self.assertNotIn("Gate: Claude", note)
        self.assertNotIn("\u2014", note)


class TestHold(unittest.TestCase):
    def test_new_stable_tag_holds_even_when_votes_match(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", [DYNAMIC]),
                validator("vet", [DYNAMIC]),
            ],
            tag="3.6.0",
        )
        self.assertEqual(report["gate"], "HOLD")
        self.assertTrue(report["release"]["new_stable"])
        self.assertFalse(report["release"]["in_sync"])
        self.assertEqual(report["drift"], [])
        self.assertEqual(
            report["title"],
            "XRPL daily: xrpld 3.6.0 published, pin is 3.5.0",
        )
        self.assertIn("does not pin it", report["note"])
        self.assert_attention(report)

    def test_unknown_vet_hash_holds(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", []),
                validator("vet", [UNKNOWN]),
            ],
        )
        self.assertEqual(report["gate"], "HOLD")
        self.assertIn(UNKNOWN, report["unknown_hashes"])
        self.assertEqual(report["title"], "XRPL daily: hold, source check incomplete")
        self.assertIn("No cfg edit is proposed", report["note"])

    def test_vote_drift_plus_new_stable_holds_and_keeps_the_diff(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", []),
                validator("vet", []),
            ],
            tag="3.6.0",
        )
        self.assertEqual(report["gate"], "HOLD")
        self.assertEqual(report["drift"][0]["action"], "set_vetoed_true")
        self.assertTrue(report["release"]["new_stable"])
        self.assertEqual(
            report["title"],
            "XRPL daily: xrpld 3.6.0 published, pin is 3.5.0",
        )

    def test_prerelease_with_clear_votes_is_not_a_new_pin(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", [DYNAMIC]),
                validator("vet", [DYNAMIC]),
            ],
            tag="3.6.0",
            prerelease=True,
        )
        self.assertFalse(report["release"]["new_stable"])
        self.assertEqual(report["gate"], "CLEAR")
        self.assertFalse(report["needs_attention"])
        self.assertIn("prerelease", report["note"])

    def test_missing_vet_row_holds(self):
        report = run_eval(
            {"DynamicMPT": False},
            [validator("xrpscan", [DYNAMIC])],
        )
        self.assertEqual(report["gate"], "HOLD")
        self.assertIn("vet", report["missing_references"])

    def test_null_vet_votes_do_not_propose_turning_ours_off(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", [DYNAMIC]),
                validator("vet", [], votes=None),
            ],
        )
        self.assertEqual(report["gate"], "HOLD")
        self.assertEqual(report["drift"], [])
        self.assertIn("bad_vote_shape", report["hold_reasons"])
        self.assertIn("No cfg edit is proposed", report["note"])

    def test_votes_none_on_another_validator_does_not_crash(self):
        stranger = {
            "domain": "example.com",
            "master_key": "nH" + "A" * 50,
            "server_version": {"version": "3.5.0"},
            "votes": None,
        }
        report = run_eval(
            {"DynamicMPT": False},
            [
                stranger,
                validator("xrpscan", [DYNAMIC]),
                validator("vet", [DYNAMIC]),
            ],
        )
        self.assertEqual(report["gate"], "CLEAR")

    def test_validator_version_ahead_of_the_tag_is_not_a_release(self):
        report = run_eval(
            {"DynamicMPT": False},
            [
                validator("xrpscan", [DYNAMIC], version="3.5.1"),
                validator("vet", [DYNAMIC], version="3.5.0"),
            ],
        )
        self.assertEqual(report["gate"], "CLEAR")
        self.assertFalse(report["needs_attention"])
        self.assertIn("not a GitHub release", report["note"])
        self.assertIn("3.5.1", report["note"])

    def test_fingerprint_tracks_drift_and_tag_only(self):
        a = run_eval(
            {"DynamicMPT": False},
            [validator("xrpscan", []), validator("vet", [])],
        )
        b = run_eval(
            {"DynamicMPT": False},
            [validator("xrpscan", []), validator("vet", [])],
        )
        c = run_eval(
            {"DynamicMPT": True},
            [validator("xrpscan", [DYNAMIC]), validator("vet", [DYNAMIC])],
        )
        self.assertEqual(a["fingerprint"], b["fingerprint"])
        self.assertNotEqual(a["fingerprint"], c["fingerprint"])
        self.assertTrue(a["note"].startswith("<!-- fingerprint: %s -->" % a["fingerprint"]))

    def assert_attention(self, report):
        self.assertIn(DEPLOY_SENTENCE, report["note"])
        self.assertIn(APPROVE_SENTENCE, report["note"])


class TestParse(unittest.TestCase):
    def test_pin_ignores_rollback_and_later_digests(self):
        text = """
variable "sidecar_image_digest" {
  default = "sha256:cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
}
variable "image_digest" {
  # PIN: xrpld 9.9.9 — example
  # Rollback: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa (1.0.0).
  default = "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
}
variable "public_status_image_digest" {
  default = "sha256:dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
}
"""
        pin = parse_pin(text)
        self.assertEqual(pin["version"], "9.9.9")
        self.assertEqual(
            pin["digest"],
            "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        )

    def test_votes_stay_inside_rpc_startup(self):
        text = """
[features]
${"{"}  "command": "feature", "feature": "Evil", "vetoed": false ${"}"}
[rpc_startup]
${"{"}  "command": "log_level", "severity": "info" ${"}"}
${"{"}  "command": "feature", "feature": "DynamicMPT", "vetoed": false ${"}"}
[ssl_verify]
${"{"}  "command": "feature", "feature": "AlsoEvil", "vetoed": false ${"}"}
"""
        self.assertEqual(parse_votes(text), {"DynamicMPT": False})

    def test_real_files_match_their_own_blocks(self):
        variables = VARIABLES.read_text()
        cfg = CFG.read_text()
        pin = parse_pin(variables)
        self.assertRegex(pin["version"], r"^[0-9]+\.[0-9]+\.[0-9]+$")
        self.assertRegex(pin["digest"], r"^sha256:[0-9a-f]{64}$")
        image_block = variables.split('variable "image_digest"', 1)[1].split('\nvariable "', 1)[0]
        sidecar_block = variables.split('variable "sidecar_image_digest"', 1)[1].split('\nvariable "', 1)[0]
        public_block = variables.split('variable "public_status_image_digest"', 1)[1]
        self.assertIn('default = "%s"' % pin["digest"], image_block)
        self.assertNotIn(pin["digest"], sidecar_block)
        self.assertNotIn(pin["digest"], public_block)
        section = cfg.split("[rpc_startup]", 1)[1].split("\n[", 1)[0]
        import re

        expected = {
            name: flag == "true"
            for name, flag in re.findall(
                r'"feature": "([A-Za-z0-9_]+)", "vetoed": (true|false)',
                section,
            )
        }
        self.assertEqual(parse_votes(cfg), expected)
        self.assertGreater(len(expected), 0)

    def test_missing_pin_comment_raises(self):
        with self.assertRaises(ParseError):
            parse_pin('variable "image_digest" {\n  default = "sha256:%s"\n}\n' % ("ab" * 32))


class TestApprovalAndIssues(unittest.TestCase):
    def test_only_the_exact_word_approves(self):
        self.assertTrue(comment_is_exact_approval("approved"))
        self.assertTrue(comment_is_exact_approval("  Approved.  "))
        self.assertTrue(comment_is_exact_approval("approved."))
        self.assertFalse(comment_is_exact_approval("approved, apply"))
        self.assertFalse(comment_is_exact_approval("approved\nplease"))
        self.assertFalse(comment_is_exact_approval("approved!"))
        self.assertFalse(comment_is_exact_approval("approved.."))
        self.assertFalse(comment_is_exact_approval("approved ."))
        self.assertFalse(comment_is_exact_approval(""))

    def test_issue_plan_creates_updates_or_closes(self):
        attention = {"needs_attention": True, "fingerprint": "a" * 64}
        clear = {"needs_attention": False, "fingerprint": "b" * 64}
        self.assertEqual(plan_issue_ops(attention, []), [{"op": "create"}])
        self.assertEqual(plan_issue_ops(clear, []), [])

        same = [{"number": 7, "body": "<!-- fingerprint: %s -->\n" % ("a" * 64), "labels": []}]
        ops = plan_issue_ops(attention, same)
        self.assertEqual(ops, [{"op": "comment", "number": 7, "comment": SAME_COMMENT}])

        changed = [{
            "number": 7,
            "body": "<!-- fingerprint: %s -->\n" % ("c" * 64),
            "labels": [{"name": "pete-approved"}, {"name": "xrpl-daily"}],
        }]
        ops = plan_issue_ops(attention, changed)
        self.assertEqual(ops[0], {"op": "edit", "number": 7, "drop_approval": True})
        self.assertEqual(ops[1]["comment"], CHANGED_COMMENT)

        no_label = [{"number": 7, "body": "no fingerprint", "labels": [{"name": "xrpl-daily"}]}]
        ops = plan_issue_ops(attention, no_label)
        self.assertFalse(ops[0]["drop_approval"])

        open_issue = [{"number": 4, "body": "<!-- fingerprint: %s -->\n" % ("b" * 64), "labels": []}]
        ops = plan_issue_ops(clear, open_issue)
        self.assertEqual(ops[0]["comment"], CLOSE_COMMENT)
        self.assertEqual(ops[1], {"op": "close", "number": 4})

    def test_page_only_on_a_new_or_changed_finding(self):
        attention = {"needs_attention": True, "fingerprint": "a" * 64}
        clear = {"needs_attention": False, "fingerprint": "b" * 64}
        same = [{"number": 7, "body": "<!-- fingerprint: %s -->\n" % ("a" * 64), "labels": []}]
        pending = [{
            "number": 7,
            "body": "<!-- fingerprint: %s -->\n" % ("a" * 64),
            "labels": [{"name": PAGE_LABEL}],
        }]
        changed = [{
            "number": 7,
            "body": "<!-- fingerprint: %s -->\n" % ("c" * 64),
            "labels": [{"name": "pete-approved"}],
        }]
        self.assertEqual(page_plan(plan_issue_ops(attention, []), []), {"page": True, "number": None})
        self.assertEqual(
            page_plan(plan_issue_ops(attention, same), same),
            {"page": False, "number": None},
        )
        self.assertEqual(
            page_plan(plan_issue_ops(attention, pending), pending),
            {"page": True, "number": 7},
        )
        self.assertEqual(
            page_plan(plan_issue_ops(attention, changed), changed),
            {"page": True, "number": 7},
        )
        open_issue = [{"number": 4, "body": "x", "labels": [{"name": PAGE_LABEL}]}]
        self.assertEqual(
            page_plan(plan_issue_ops(clear, open_issue), open_issue),
            {"page": False, "number": None},
        )
        duplicate = [
            {"number": 7, "body": "<!-- fingerprint: %s -->\n" % ("a" * 64), "labels": []},
            {"number": 8, "body": "dup", "labels": [{"name": PAGE_LABEL}]},
        ]
        self.assertEqual(
            page_plan(plan_issue_ops(attention, duplicate), duplicate),
            {"page": False, "number": None},
        )

    def test_page_log_is_one_fixed_event(self):
        url = issue_url_for(12)
        fingerprint = "ab" * 32
        self.assertEqual(url, "https://github.com/csyn-portfolio/csyn-consensus-prod/issues/12")
        body = page_log_payload(
            "csyn-ldg-validator-prod",
            "XRPL daily: hold, source check incomplete",
            url,
            fingerprint,
        )
        entry = body["entries"][0]
        self.assertEqual(entry["logName"], "projects/csyn-ldg-validator-prod/logs/xrpl-daily-check")
        self.assertEqual(entry["jsonPayload"]["event"], "needs_attention")
        self.assertEqual(entry["jsonPayload"]["issue_url"], url)
        self.assertEqual(entry["jsonPayload"]["fingerprint"], fingerprint)
        self.assertIn("Nothing in this check deploys.", entry["jsonPayload"]["message"])
        self.assertNotIn("apply.yml", json.dumps(body))
        weird = page_log_payload(
            "csyn-ldg-validator-prod",
            "XRPL daily: xrpld 3.6.0 <script> published, pin is 3.5.0",
            url,
            fingerprint,
        )
        self.assertNotIn("<", weird["entries"][0]["jsonPayload"]["title"])
        with self.assertRaises(ValueError):
            page_log_payload("other-project", "XRPL daily: hold, source check incomplete", url, fingerprint)
        with self.assertRaises(ValueError):
            page_log_payload("csyn-ldg-validator-prod", "not a daily title", url, fingerprint)
        with self.assertRaises(ValueError):
            page_log_payload("csyn-ldg-validator-prod", "XRPL daily: hold, source check incomplete", url, "abc")
        with self.assertRaises(ValueError):
            issue_url_for(0)

    def test_cli_exit_codes(self):
        variables = 'variable "image_digest" {\n  # PIN: xrpld 3.5.0\n  default = "sha256:%s"\n}\n' % ("ab" * 32)
        cfg = '[rpc_startup]\n${"{"}  "command": "feature", "feature": "DynamicMPT", "vetoed": false ${"}"}\n'
        registry = [
            validator("xrpscan", [DYNAMIC]),
            validator("vet", [DYNAMIC]),
        ]
        script = ROOT / "tools/xrpl_daily_check.py"
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "variables.tf").write_text(variables)
            (tmp / "rippled.cfg.tftpl").write_text(cfg)
            (tmp / "release.json").write_text(json.dumps(release("3.5.0")))
            (tmp / "registry.json").write_text(json.dumps(registry))
            (tmp / "amendments.json").write_text(json.dumps(AMENDMENTS))
            out = tmp / "out"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--variables",
                    str(tmp / "variables.tf"),
                    "--cfg",
                    str(tmp / "rippled.cfg.tftpl"),
                    "--release-file",
                    str(tmp / "release.json"),
                    "--registry-file",
                    str(tmp / "registry.json"),
                    "--amendments-file",
                    str(tmp / "amendments.json"),
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("Nothing to deploy.", proc.stdout)
            self.assertTrue((out / "note.md").read_text().startswith("<!-- fingerprint:"))

            (tmp / "release.json").write_text(json.dumps(release("3.6.0")))
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--variables",
                    str(tmp / "variables.tf"),
                    "--cfg",
                    str(tmp / "rippled.cfg.tftpl"),
                    "--release-file",
                    str(tmp / "release.json"),
                    "--registry-file",
                    str(tmp / "registry.json"),
                    "--amendments-file",
                    str(tmp / "amendments.json"),
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1, proc.stderr)

            (tmp / "rippled.cfg.tftpl").write_text("[debug_logfile]\n/dev/stdout\n")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(script),
                    "--variables",
                    str(tmp / "variables.tf"),
                    "--cfg",
                    str(tmp / "rippled.cfg.tftpl"),
                    "--out",
                    str(out),
                ],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 2, proc.stderr)


if __name__ == "__main__":
    unittest.main()
