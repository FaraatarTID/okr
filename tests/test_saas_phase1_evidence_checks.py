"""Phase 1 evidence gate checker contract tests.

These tests were preserved from the retired SaaS integration-fix wave because
``scripts/check_saas_phase1_evidence.py`` remains the mandatory production
promotion gate. The surrounding control-plane, provisioning, backup, release,
and operator-credential tests were removed with those retired modules.
"""

from __future__ import annotations

import hashlib
import hmac
import json
from pathlib import Path

import pytest

from scripts.check_saas_phase1_evidence import check

ATTESTATION_SECRET = "phase1-test-secret"


def _section(evidence: dict[str, object], name: str) -> dict[str, object]:
    value = evidence[name]
    assert isinstance(value, dict)
    return value


def sign_attestation(attestation: dict[str, object]) -> str:
    payload = {key: value for key, value in attestation.items() if key != "signature"}
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return (
        "hmac-sha256:"
        + hmac.new(ATTESTATION_SECRET.encode(), encoded, hashlib.sha256).hexdigest()
    )


def test_phase_evidence_checker_fails_incomplete_and_passes_complete(
    tmp_path: Path,
) -> None:
    incomplete = tmp_path / "incomplete.md"
    incomplete.write_text("Provider backup: UNASSIGNED", encoding="utf-8")
    assert check(incomplete)
    complete = tmp_path / "complete.md"
    complete.write_text(
        """```json
{
  "schema_version": 1,
  "decision": {"status": "APPROVED", "owner": "owner-a"},
  "provisioning": {"environment_id": "env-a", "customer_id": "customer-a", "provisioning_identity": "provisioning-a", "idempotent": true},
  "release": {
    "artifacts": [
      {"version": "release-0", "digest": "sha256:0000000000000000000000000000000000000000000000000000000000000000"},
      {"version": "release-1", "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111"}
    ],
    "release_identity": "release-rehearsal-a",
    "rollback_result": "passed",
    "measured_rollback_seconds": 45
  },
  "backup": {"provider": "aws-rds", "backup_id": "aws-backup-2026-09-01-001", "backup_target": "dedicated-db-a", "verified": true},
  "restore": {"result": "passed", "target": "isolated-db-1", "restore_id": "aws-restore-2026-09-01-001"},
  "rpo_rto": {"measured_rpo_seconds": 60, "measured_rto_seconds": 120},
  "owners": {"decision": "owner-a", "operations": "operator-a"},
  "real_data_approval": true,
  "attestation": {
    "provider": "aws-rds",
    "backup_id": "aws-backup-2026-09-01-001",
    "environment_id": "env-a",
    "customer_id": "customer-a",
    "backup_target": "dedicated-db-a",
    "release_identity": "release-rehearsal-a",
    "provisioning_identity": "provisioning-a",
    "restore_id": "aws-restore-2026-09-01-001",
    "artifact_digests": [
      "sha256:0000000000000000000000000000000000000000000000000000000000000000",
      "sha256:1111111111111111111111111111111111111111111111111111111111111111"
    ],
    "measured_rollback_seconds": 45,
    "measured_rpo_seconds": 60,
    "measured_rto_seconds": 120,
    "decision_owner": "owner-a",
    "operations_owner": "operator-a",
    "signature": "" 
  }
}
```
""",
        encoding="utf-8",
    )
    payload = json.loads(
        complete.read_text(encoding="utf-8")
        .split("```json\n", 1)[1]
        .split("\n```", 1)[0]
    )
    payload["attestation"]["signature"] = sign_attestation(payload["attestation"])
    complete.write_text(
        "```json\n" + json.dumps(payload, indent=2) + "\n```", encoding="utf-8"
    )
    assert check(complete, secret=ATTESTATION_SECRET) == []


@pytest.mark.parametrize(
    ("section", "field", "value"),
    [
        ("provisioning", "environment_id", "env-transplanted"),
        ("provisioning", "customer_id", "customer-transplanted"),
        ("backup", "backup_target", "dedicated-db-transplanted"),
        ("release", "release_identity", "release-transplanted"),
        ("provisioning", "provisioning_identity", "provisioning-transplanted"),
        ("release", "measured_rollback_seconds", 46),
        ("rpo_rto", "measured_rpo_seconds", 61),
        ("rpo_rto", "measured_rto_seconds", 121),
    ],
)
def test_phase_evidence_checker_rejects_transplanted_bound_values(
    tmp_path: Path, section: str, field: str, value: object
) -> None:
    evidence = tmp_path / "transplanted.md"
    payload = {
        "schema_version": 1,
        "decision": {"status": "APPROVED", "owner": "owner-a"},
        "provisioning": {
            "environment_id": "env-a",
            "customer_id": "customer-a",
            "provisioning_identity": "provisioning-a",
            "idempotent": True,
        },
        "release": {
            "artifacts": [
                {"version": "release-0", "digest": "sha256:" + "0" * 64},
                {"version": "release-1", "digest": "sha256:" + "1" * 64},
            ],
            "release_identity": "release-rehearsal-a",
            "rollback_result": "passed",
            "measured_rollback_seconds": 45,
        },
        "backup": {
            "provider": "aws-rds",
            "backup_id": "aws-backup-1",
            "backup_target": "dedicated-db-a",
            "verified": True,
        },
        "restore": {
            "result": "passed",
            "target": "isolated-db-1",
            "restore_id": "aws-restore-1",
        },
        "rpo_rto": {"measured_rpo_seconds": 60, "measured_rto_seconds": 120},
        "owners": {"decision": "owner-a", "operations": "operator-a"},
        "real_data_approval": True,
        "attestation": {
            "provider": "aws-rds",
            "backup_id": "aws-backup-1",
            "restore_id": "aws-restore-1",
            "environment_id": "env-a",
            "customer_id": "customer-a",
            "backup_target": "dedicated-db-a",
            "release_identity": "release-rehearsal-a",
            "provisioning_identity": "provisioning-a",
            "artifact_digests": ["sha256:" + "0" * 64, "sha256:" + "1" * 64],
            "measured_rollback_seconds": 45,
            "measured_rpo_seconds": 60,
            "measured_rto_seconds": 120,
            "decision_owner": "owner-a",
            "operations_owner": "operator-a",
            "signature": "",
        },
    }
    _section(payload, section)[field] = value
    attestation = _section(payload, "attestation")
    attestation["signature"] = sign_attestation(attestation)
    evidence.write_text("```json\n" + json.dumps(payload) + "\n```", encoding="utf-8")
    assert check(evidence, secret=ATTESTATION_SECRET)


def test_phase_evidence_checker_rejects_forged_attestation_signature(
    tmp_path: Path,
) -> None:
    evidence = tmp_path / "forged.md"
    evidence.write_text(
        """```json
{"schema_version": 1, "decision": {"status": "APPROVED", "owner": "owner-a"},
"provisioning": {"environment_id": "env-a", "idempotent": true},
"release": {"artifacts": [{"version": "release-0", "digest": "sha256:%s"}, {"version": "release-1", "digest": "sha256:%s"}], "rollback_result": "passed", "measured_rollback_seconds": 45},
"backup": {"provider": "aws-rds", "backup_id": "aws-backup-1", "verified": true},
"restore": {"result": "passed", "target": "isolated-db-1", "restore_id": "aws-restore-1"},
"rpo_rto": {"measured_rpo_seconds": 60, "measured_rto_seconds": 120},
"owners": {"decision": "owner-a", "operations": "operator-a"}, "real_data_approval": true,
"attestation": {"provider": "aws-rds", "backup_id": "aws-backup-1", "restore_id": "aws-restore-1", "artifact_digests": ["sha256:%s", "sha256:%s"], "measured_rollback_seconds": 45, "measured_rpo_seconds": 60, "measured_rto_seconds": 120, "decision_owner": "owner-a", "operations_owner": "operator-a", "signature": "forged"}}
```"""
        % ("0" * 64, "1" * 64, "0" * 64, "1" * 64),
        encoding="utf-8",
    )
    assert any(
        "signature" in error for error in check(evidence, secret=ATTESTATION_SECRET)
    )


def test_phase_evidence_checker_rejects_headings_without_structured_values(
    tmp_path: Path,
) -> None:
    evidence = tmp_path / "headings-only.md"
    evidence.write_text(
        "Provider backup: passed\nRestore: passed\nRPO/RTO: measured\n"
        "Application rollback: passed\nOperational ownership: named\nReal-data approval: approved\n",
        encoding="utf-8",
    )
    errors = check(evidence)
    assert any("structured" in error for error in errors)


def test_phase_evidence_checker_rejects_synthetic_attestation_values(
    tmp_path: Path,
) -> None:
    evidence = tmp_path / "synthetic.md"
    evidence.write_text(
        """```json
{
  "schema_version": 1,
  "decision": {"status": "APPROVED", "owner": "owner-a"},
  "provisioning": {"environment_id": "env-a", "idempotent": true},
  "release": {"artifacts": [
    {"version": "release-0", "digest": "sha256:0000000000000000000000000000000000000000000000000000000000000000"},
    {"version": "release-1", "digest": "sha256:1111111111111111111111111111111111111111111111111111111111111111"}
  ], "rollback_result": "passed"},
  "backup": {"provider": "local-isolated", "backup_id": "provider-backup-1", "verified": true},
  "restore": {"result": "passed", "target": "isolated-db-1"},
  "rpo_rto": {"measured_rpo_seconds": 10, "measured_rto_seconds": 20},
  "owners": {"decision": "owner-a", "operations": "operator-a"},
  "real_data_approval": true,
  "attestation": {
    "provider": "local-isolated",
    "backup_id": "provider-backup-1",
    "restore_id": "test-restore-1",
    "artifact_digests": ["sha256:0000000000000000000000000000000000000000000000000000000000000000"],
    "measured_rollback_seconds": 1,
    "measured_rpo_seconds": 10,
    "measured_rto_seconds": 20,
    "decision_owner": "owner-a",
    "operations_owner": "operator-a",
        "signature": "synthetic-test-signature"
  }
}
```""",
        encoding="utf-8",
    )
    errors = check(evidence)
    assert any("production provider" in error for error in errors)
    assert any("provider-issued" in error for error in errors)
    assert any("signature" in error for error in errors)
