# Production migration recovery

## Verified state

- The original Alembic revision `1b6a7ac4af1c` was not recoverable from local Git
  objects, any of the 53 GitHub pull-request head refs, the relevant embedding
  pull request, GitHub Actions artifacts, or scoped local source/archive caches.
- The disposable Neon branch had `alembic_version=1b6a7ac4af1c` and the
  expected nullable `chunks.embedding vector(768)` column with its HNSW
  `vector_cosine_ops` index.
- A new revision, `33ec77a979cc`, follows the known revision
  `6878995c625f`. It is an explicit schema reconciliation, not a reconstruction
  of the missing revision. It validates existing objects and creates only
  missing objects; it does not remove or rewrite embedding data.
- On the authorized disposable branch, the old Alembic value was recorded,
  the schema was checked against ORM metadata, and the branch was baselined to
  `6878995c625f` before running the new revision. The upgrade completed and was
  repeatable. The branch finished at `33ec77a979cc`, with no schema drift;
  its 309 chunk rows and zero non-null vectors were unchanged.
- No production database or deployment was modified. Earlier production
  `/health` and `/ready` checks returned HTTP 503; the latest checks from this
  workspace timed out with HTTP 000, so the current endpoint status is
  unverified.

## Production change gate

Do not run a local Alembic command against production, manually stamp the
missing revision, or trigger a deployment until the repository owner explicitly
approves the baseline-adoption approach.

Before dispatching recovery, create a Neon snapshot or restore point and verify
its reference in the Neon console. The workflow requires a non-empty reference,
but does not call Neon to create the snapshot or verify that the supplied
reference exists. The manual recovery dispatch also requires the operator to
select `I_VERIFIED_THE_NEON_SNAPSHOT`; a blank, whitespace-padded, or
control-character reference is rejected. This is an operator attestation, not
automated Neon verification. If the snapshot cannot be created and verified,
stop.

If approved, run the one-time baseline adoption through the `workflow_dispatch`
entry on `main`. Supply the exact production Neon branch ID and select
`ADOPT_VERIFIED_SCHEMA_AS_687_BASELINE`; also provide the verified snapshot or
restore-point reference and select `I_VERIFIED_THE_NEON_SNAPSHOT`. Configure
the repository variable `LOANLENS_PRODUCTION_NEON_BRANCH_ID` with the exact
production branch ID; the supplied branch ID must match it. Configure the
GitHub `production` environment to require an operator reviewer for every
production CD run. The automatic `workflow_run` path uses that environment
approval as its operator gate; the reviewer must verify the latest snapshot
before approving. If the variable or required reviewer protection is absent,
do not enable production CD.

Both automatic and manual paths run a read-only preflight before migrations.
Standard mode checks the configured Neon branch ID, exactly one Alembic
version row, and that its revision is known to the checked-out migration
graph. Recovery mode instead permits only the three explicit recovery states
below, since the initial missing revision is intentionally absent from that
graph. Recovery dispatch repeats the checks inside the baseline adoption
transaction. A second standard preflight runs immediately before Alembic.
Any mismatch aborts before the corresponding write step.

The recovery revision states are explicit:

- **Initial recovery:** exactly one row at `1b6a7ac4af1c`. After schema checks
  pass, adoption changes only this `alembic_version` value to
  `6878995c625f`.
- **Idempotent baseline state:** exactly one row at `6878995c625f`. Adoption
  verifies the same schema and does not change the version row.
- **Idempotent completed state:** exactly one row at `33ec77a979cc`. Adoption
  verifies the same schema and does not change the version row; the subsequent
  migration is a no-op.
- Zero, multiple, or any other revision rows abort.

The guarded GitHub Actions operation must:

1. Verify the production target before any write.
2. Verify the nullable `vector(768)` column, expected cosine HNSW index, and
   zero differences between the production schema and current ORM metadata.
   Abort on any mismatch.
3. If at the initial revision, change only that metadata row to the known
   baseline `6878995c625f`; then run `alembic upgrade head`. The new revision
   validates the existing column and index before recording `33ec77a979cc`.
   Do not deploy if either stage fails.
4. Trigger the Render deployment only after the migration step succeeds, then
   verify the deployed commit and require `/health` and `/ready` to return HTTP
   200 with the database check true.

The change resets Alembic's recorded baseline; it does not establish or claim
the missing revision's original ancestry. It changes no application rows.
`33ec77a979cc` intentionally refuses downgrade because dropping the vector
column would discard stored vectors. If deployment recovery is needed, roll
back the application only and leave the database unchanged.

GitHub Actions remains the only production migration runner. The Docker
application container does not run Alembic at startup; the Compose migration
service is for local development only. Production migrations fail closed if
`LOANLENS_PRODUCTION_NEON_BRANCH_ID` is unset, or if the `production`
environment lacks the required operator approval protection.
