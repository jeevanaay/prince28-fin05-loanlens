"""Shared authorization and revision checks for production migration workflows."""

import os
import re
from collections.abc import Collection, Sequence
from typing import Literal

MigrationMode = Literal["standard", "recovery"]

REPOSITORY = "jeevanaay/prince28-fin05-loanlens"
INITIAL_MISSING_REVISION = "1b6a7ac4af1c"
KNOWN_BASELINE = "6878995c625f"
RECOVERY_HEAD = "33ec77a979cc"
RECOVERY_REVISIONS = frozenset({INITIAL_MISSING_REVISION, KNOWN_BASELINE, RECOVERY_HEAD})
BASELINE_CONFIRMATION = "ADOPT_VERIFIED_SCHEMA_AS_687_BASELINE"
SNAPSHOT_VERIFICATION_CONFIRMATION = "I_VERIFIED_THE_NEON_SNAPSHOT"


def require_migration_context(mode: MigrationMode) -> str:
    if os.getenv("GITHUB_ACTIONS") != "true":
        raise RuntimeError("Production migration preflight is restricted to GitHub Actions.")
    if os.getenv("GITHUB_REPOSITORY") != REPOSITORY:
        raise RuntimeError(
            "Production migration preflight is restricted to the LoanLens repository."
        )
    if os.getenv("GITHUB_REF") != "refs/heads/main":
        raise RuntimeError("Production migration preflight is restricted to the main branch.")
    if os.getenv("APP_ENV") != "production":
        raise RuntimeError("Production migration preflight requires APP_ENV=production.")

    event = os.getenv("GITHUB_EVENT_NAME")
    if event not in {"workflow_run", "workflow_dispatch"}:
        raise RuntimeError("Unsupported GitHub Actions event for production migrations.")
    if mode == "recovery" and event != "workflow_dispatch":
        raise RuntimeError("Baseline recovery is restricted to workflow_dispatch.")

    expected_branch_id = os.getenv("EXPECTED_NEON_BRANCH_ID", "")
    if not re.fullmatch(r"br-[a-z0-9-]+", expected_branch_id):
        raise RuntimeError("The configured production Neon branch ID is missing or invalid.")

    if event == "workflow_dispatch":
        confirmed_branch_id = os.getenv("CONFIRMED_NEON_BRANCH_ID", "")
        if confirmed_branch_id != expected_branch_id:
            raise RuntimeError(
                "The confirmed Neon branch ID does not match the configured production target."
            )
        require_recovery_approval()

    return expected_branch_id


def require_recovery_approval() -> None:
    if os.getenv("LOANLENS_BASELINE_ADOPTION_CONFIRM") != BASELINE_CONFIRMATION:
        raise RuntimeError("Explicit baseline-adoption confirmation is missing.")
    if os.getenv("SNAPSHOT_VERIFICATION_CONFIRMATION") != SNAPSHOT_VERIFICATION_CONFIRMATION:
        raise RuntimeError("Explicit Neon snapshot verification is missing.")

    snapshot_reference = os.getenv("NEON_SNAPSHOT_REFERENCE", "")
    if (
        not snapshot_reference
        or snapshot_reference != snapshot_reference.strip()
        or any(ord(character) < 32 for character in snapshot_reference)
    ):
        raise RuntimeError("A clean, non-empty Neon snapshot reference is required.")


def validate_revision_state(
    revisions: Sequence[str],
    mode: MigrationMode,
    known_revisions: Collection[str],
) -> str:
    if len(revisions) != 1:
        raise RuntimeError("Production must have exactly one Alembic revision row.")

    current_revision = revisions[0]
    allowed_revisions = RECOVERY_REVISIONS if mode == "recovery" else known_revisions
    if current_revision not in allowed_revisions:
        raise RuntimeError(
            "Production Alembic revision is not an allowed "
            + mode
            + " migration state: "
            + current_revision
        )
    return current_revision
