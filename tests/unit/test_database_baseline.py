import pytest

from loanlens.db.production_migration_guard import (
    BASELINE_CONFIRMATION,
    RECOVERY_REVISIONS,
    REPOSITORY,
    SNAPSHOT_VERIFICATION_CONFIRMATION,
    require_migration_context,
    validate_revision_state,
)
from scripts.adopt_database_baseline import (
    require_authorized_invocation,
)


def set_valid_recovery_environment(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_REPOSITORY", REPOSITORY)
    monkeypatch.setenv("GITHUB_REF", "refs/heads/main")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("EXPECTED_NEON_BRANCH_ID", "br-blue-sea-a11x1ewe")
    monkeypatch.setenv("CONFIRMED_NEON_BRANCH_ID", "br-blue-sea-a11x1ewe")
    monkeypatch.setenv("LOANLENS_BASELINE_ADOPTION_CONFIRM", BASELINE_CONFIRMATION)
    monkeypatch.setenv(
        "SNAPSHOT_VERIFICATION_CONFIRMATION",
        SNAPSHOT_VERIFICATION_CONFIRMATION,
    )
    monkeypatch.setenv("NEON_SNAPSHOT_REFERENCE", "snapshot-approval-record")


@pytest.mark.parametrize(
    ("name", "value", "message"),
    [
        ("GITHUB_ACTIONS", "false", "restricted to GitHub Actions"),
        ("GITHUB_REPOSITORY", "someone/else", "restricted to the LoanLens repository"),
        ("GITHUB_REF", "refs/heads/feature", "restricted to the main branch"),
        ("APP_ENV", "local", "requires APP_ENV=production"),
        ("CONFIRMED_NEON_BRANCH_ID", "br-wrong-target", "does not match"),
        ("EXPECTED_NEON_BRANCH_ID", "not-a-branch", "missing or invalid"),
        ("LOANLENS_BASELINE_ADOPTION_CONFIRM", "no", "confirmation is missing"),
        ("SNAPSHOT_VERIFICATION_CONFIRMATION", "no", "snapshot verification is missing"),
        ("NEON_SNAPSHOT_REFERENCE", "   ", "snapshot reference is required"),
        ("NEON_SNAPSHOT_REFERENCE", "snapshot\nreference", "snapshot reference is required"),
        ("GITHUB_EVENT_NAME", "push", "Unsupported GitHub Actions event"),
    ],
)
def test_baseline_adoption_rejects_unauthorized_context(monkeypatch, name, value, message):
    set_valid_recovery_environment(monkeypatch)
    monkeypatch.setenv(name, value)

    with pytest.raises(RuntimeError, match=message):
        require_authorized_invocation()


def test_baseline_adoption_requires_explicit_target(monkeypatch):
    set_valid_recovery_environment(monkeypatch)

    assert require_authorized_invocation() == "br-blue-sea-a11x1ewe"


def test_recovery_revision_states_are_explicit():
    known_revisions = {"6878995c625f", "33ec77a979cc"}
    for revision in RECOVERY_REVISIONS:
        assert validate_revision_state([revision], "recovery", known_revisions) == revision

    with pytest.raises(RuntimeError, match="exactly one"):
        validate_revision_state([], "recovery", RECOVERY_REVISIONS)
    with pytest.raises(RuntimeError, match="exactly one"):
        validate_revision_state(
            ["1b6a7ac4af1c", "6878995c625f"],
            "recovery",
            RECOVERY_REVISIONS,
        )
    with pytest.raises(RuntimeError, match="not an allowed recovery"):
        validate_revision_state(["unknown"], "recovery", RECOVERY_REVISIONS)


def test_standard_migration_rejects_missing_revision():
    with pytest.raises(RuntimeError, match="not an allowed standard"):
        validate_revision_state(
            ["1b6a7ac4af1c"],
            "standard",
            {"6878995c625f", "33ec77a979cc"},
        )


def test_standard_migration_allows_known_repository_revision():
    assert (
        validate_revision_state(
            ["6878995c625f"],
            "standard",
            {"6878995c625f", "33ec77a979cc"},
        )
        == "6878995c625f"
    )


def test_automatic_workflow_requires_production_target(monkeypatch):
    set_valid_recovery_environment(monkeypatch)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_run")
    monkeypatch.delenv("CONFIRMED_NEON_BRANCH_ID")
    monkeypatch.delenv("LOANLENS_BASELINE_ADOPTION_CONFIRM")
    monkeypatch.delenv("SNAPSHOT_VERIFICATION_CONFIRMATION")
    monkeypatch.delenv("NEON_SNAPSHOT_REFERENCE")

    assert require_migration_context("standard") == "br-blue-sea-a11x1ewe"


def test_recovery_mode_rejects_automatic_workflow(monkeypatch):
    set_valid_recovery_environment(monkeypatch)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_run")

    with pytest.raises(RuntimeError, match="restricted to workflow_dispatch"):
        require_migration_context("recovery")
