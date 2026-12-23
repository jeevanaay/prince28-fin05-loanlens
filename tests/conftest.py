import pytest
from fastapi.testclient import TestClient

from loanlens.api.deps import (
    get_gateway,
    get_ingest_repo,
    get_manifest,
    get_queue,
    get_repo,
    get_retriever,
    get_usage_repo,
)
from loanlens.api.main import create_app
from loanlens.config import Settings
from loanlens.llm.gateway import FakeLLM, LLMGateway
from tests.unit.helpers import hit

# Loan scheme records used by document API tests.
SAMPLE = [
    {
        "id": "001",
        "lender": "State Bank of India",
        "scheme": "Student Loan Scheme",
        "title": "Alpha guideline",
        "source_url": "https://example.com/001",
        "licence": "Public",
        "published_on": "2025-03-01",
        "doc_type": "loan_scheme",
        "max_amount": 900000,
        "collateral_threshold": "Above 7.5 lakh",
        "margin_pct": 5.0,
        "moratorium": "12 months",
        "interest_rule": "Floating",
    },
    {
        "id": "002",
        "lender": "Bank of Baroda",
        "scheme": "A Scholar Scheme",
        "title": "Beta circular",
        "source_url": "https://example.com/002",
        "licence": "Public",
        "published_on": "2025-02-01",
        "doc_type": "loan_scheme",
        "max_amount": 700000,
        "collateral_threshold": "Up to 7.5 lakh",
        "margin_pct": 4.0,
        "moratorium": "6 months",
        "interest_rule": "Fixed",
    },
    {
        "id": "003",
        "lender": "Government of India",
        "scheme": "Vidya Government Scheme",
        "title": "Gamma notice",
        "source_url": "https://example.com/003",
        "licence": "Public",
        "published_on": "2025-01-01",
        "doc_type": "government_scheme",
        "max_amount": 500000,
        "collateral_threshold": "No collateral",
        "margin_pct": 0.0,
        "moratorium": "12 months",
        "interest_rule": "Subsidised",
    },
]


# Successfully extracted source documents.
PARSED_SAMPLE = [
    {
        "id": "DOC-001",
        "title": "Sample extracted guideline",
        "source_url": "https://example.com/doc-001",
        "licence": "Public",
        "doc_type": "source_document",
        "doc_kind": "guideline",
        "year": 2023,
        "language": "en",
        "summary": "Sample guideline for education loans.",
        "topics": ["education", "loans"],
        "scheme": "Sample Scheme",
        "max_amount": "No highest amount cap",
        "collateral_threshold": "No collateral required",
        "subsidy_income_limit": "Up to ₹8 lakh: 3% interest subsidy",
        "pages": [
            {
                "page_no": 1,
                "text": "Sample extracted document text for testing.",
                "headings": ["Introduction"],
            }
        ],
    },
    {
        "id": "DOC-002",
        "title": "Canara Bank education loan circular",
        "source_url": "https://example.com/doc-002",
        "licence": "Public",
        "doc_type": "source_document",
        "doc_kind": "circular",
        "year": 2024,
        "language": "en",
        "summary": "Canara Bank education loan circular.",
        "topics": ["education", "banking"],
        "scheme": "Canara Education Loan",
        "max_amount": "Up to 20 lakh",
        "collateral_threshold": "As per bank policy",
        "subsidy_income_limit": "Not specified",
        "pages": [],
    },
]


class FakeRepo:
    """In-memory implementation of the DocumentRepository interface."""

    def __init__(self, rows):
        self.rows = rows
        self.parsed_rows = PARSED_SAMPLE

    async def search(
        self,
        q=None,
        lender=None,
        scheme=None,
        sort_by="external_id",
        sort_order="asc",
    ):
        rows = list(self.rows)

        if q:
            rows = [r for r in rows if q.lower() in str(r).lower()]

        if lender:
            rows = [r for r in rows if lender.lower() in (r.get("lender") or "").lower()]

        if scheme:
            rows = [r for r in rows if scheme.lower() in (r.get("scheme") or "").lower()]

        sort_keys = {
            "external_id": "id",
            "lender": "lender",
            "scheme": "scheme",
            "max_amount": "max_amount",
            "published_on": "published_on",
        }

        field = sort_keys[sort_by]

        if sort_order == "desc":
            rows.sort(key=lambda r: r["id"])
            rows.sort(
                key=lambda r: (
                    r.get(field) is not None,
                    r.get(field) if r.get(field) is not None else 0,
                ),
                reverse=True,
            )
        else:
            rows.sort(key=lambda r: r["id"])
            rows.sort(
                key=lambda r: (
                    r.get(field) is None,
                    r.get(field) if r.get(field) is not None else 0,
                )
            )

        return rows

    async def search_parsed(
        self,
        q=None,
        doc_kind=None,
        language=None,
    ):
        rows = list(self.parsed_rows)

        if q:
            rows = [r for r in rows if q.lower() in str(r).lower()]

        if doc_kind:
            rows = [r for r in rows if r["doc_kind"] == doc_kind]

        if language:
            rows = [r for r in rows if r["language"] == language]

        return [
            {k: v for k, v in r.items() if k != "pages"}
            for r in sorted(rows, key=lambda r: r["id"])
        ]

    async def get(self, document_id):
        return next(
            (r for r in self.rows if r["id"] == document_id),
            None,
        )

    async def get_parsed(self, document_id):
        return next(
            (r for r in self.parsed_rows if r["id"] == document_id),
            None,
        )

    async def stats(self):
        lenders = sorted({r["lender"] for r in self.rows if r.get("lender")})

        schemes = {r["scheme"] for r in self.rows if r.get("scheme")}

        by_lender = [
            {
                "lender": lender,
                "count": sum(1 for r in self.rows if r.get("lender") == lender),
            }
            for lender in lenders
        ]

        types = sorted({r["doc_type"] for r in self.rows if r.get("doc_type")})

        by_type = [
            {
                "doc_type": doc_type,
                "count": sum(1 for r in self.rows if r.get("doc_type") == doc_type),
            }
            for doc_type in types
        ]

        return {
            "total_documents": len(self.rows),
            "unique_lenders": len(lenders),
            "unique_schemes": len(schemes),
            "documents_by_lender": by_lender,
            "documents_by_type": by_type,
        }


@pytest.fixture
def settings():
    # _env_file=None: ignore your local .env so tests behave the same everywhere
    return Settings(
        app_env="ci",
        database_url="postgresql://localhost:5432/unused",
        admin_token="test-token",  # pragma: allowlist secret
        _env_file=None,
    )


@pytest.fixture
def db_state():
    return {"up": True}


class FakeUsage:
    async def by_day(self, days=7):
        return [
            {
                "day": "2026-11-25",
                "calls": 3,
                "errors": 1,
                "fallbacks": 1,
                "tokens_in": 300,
                "tokens_out": 120,
                "cost_inr": 0.0642,
            }
        ]


@pytest.fixture
def llm():
    """The fake model behind /v1/chat in unit tests. Put strings or errors in llm.script."""
    return FakeLLM()


class FakeQueue:
    """Remembers which items were queued. No Redis anywhere near a unit test."""

    def __init__(self):
        self.items: list[int] = []

    async def put(self, item_ids):
        self.items += item_ids
        return len(item_ids)


class FakeIngestRepo:
    """Behaves like IngestRepository, with Python lists instead of tables."""

    def __init__(self):
        self.known = {"f-" + "a" * 20}  # one document is already in the database
        self.jobs: dict[str, list[dict]] = {}
        self.failed = [
            {
                "item": 7,
                "job_id": "old",
                "url": "https://x.test/bad.pdf",
                "path": "data/raw/x/bad.pdf",
                "attempts": 3,
                "error": "parse: corrupt",
            }
        ]

    async def known_ids(self):
        return self.known

    async def create(self, records):
        job_id = f"job{len(self.jobs) + 1}"
        self.jobs[job_id] = records
        return job_id, list(range(1, len(records) + 1))

    async def progress(self, job_id):
        if job_id not in self.jobs:
            return None
        counts = {"queued": len(self.jobs[job_id]), "running": 0, "done": 0, "skipped": 0}
        return {"job_id": job_id, "status": "working", "counts": counts | {"failed": 0}}

    async def dead_letter(self, *, job_id=None, limit=50):
        return self.failed[:limit]

    async def failed_records(self):
        return [{"url": item["url"], "path": item["path"]} for item in self.failed]


def manifest_line(n: int, **changes) -> dict:
    record = {
        "url": f"https://x.test/{n}.pdf",
        "source": "x",
        "licence": "CC BY 4.0",
        "path": f"data/raw/x/{n}.pdf",
        "sha256": str(n) * 64,
        "status": "downloaded",
    }
    return record | changes


MANIFEST = [
    manifest_line(1),
    manifest_line(2),
    manifest_line(3, sha256="a" * 64),  # already in the database
    manifest_line(4, status="failed"),  # never downloaded
]


class FakeRetriever:
    """Returns the hits a test puts in `hits`, and remembers what it was asked."""

    def __init__(self):
        self.hits = [
            hit(1, "Path parameters are declared with curly braces in the path."),
            hit(2, "Query parameters are the function parameters that are not in the path."),
        ]
        self.seen: list[dict] = []
        self.error: Exception | None = None
        self.settings = Settings(app_env="ci", database_url="postgresql://x/y", _env_file=None)

    async def search(self, query, *, k=5, filters=None, **options):
        self.seen.append({"query": query, "k": k, "filters": filters or {}, **options})
        if self.error:
            raise self.error
        return self.hits[:k]


@pytest.fixture
def retriever():
    return FakeRetriever()


@pytest.fixture
def queue():
    return FakeQueue()


@pytest.fixture
def ingest_repo():
    return FakeIngestRepo()


@pytest.fixture
def client(settings, db_state, llm, queue, ingest_repo, retriever):
    app = create_app(settings)
    app.dependency_overrides[get_repo] = lambda: FakeRepo(SAMPLE)
    app.dependency_overrides[get_gateway] = lambda: LLMGateway([llm])
    app.dependency_overrides[get_usage_repo] = lambda: FakeUsage()
    app.dependency_overrides[get_queue] = lambda: queue
    app.dependency_overrides[get_ingest_repo] = lambda: ingest_repo
    app.dependency_overrides[get_manifest] = lambda: MANIFEST
    app.dependency_overrides[get_retriever] = lambda: retriever
    with TestClient(app) as c:
        yield c
