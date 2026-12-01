"""Your questions, each with the place where its answer is: the yardstick for retrieval."""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Case:
    q: str
    expect: list[dict] = field(default_factory=list)

    @property
    def answerable(self) -> bool:
        return bool(self.expect)

    # Compatibility aliases for existing code and tests.
    @property
    def question(self) -> str:
        return self.q

    @property
    def expected(self) -> list[dict]:
        return self.expect


def load_cases(path: Path) -> list[Case]:
    cases = []

    with path.open(encoding="utf-8-sig") as file:
        for number, line in enumerate(file, start=1):
            if not line.strip():
                continue

            try:
                row = json.loads(line)
                question = row["q"].strip()
            except (json.JSONDecodeError, KeyError, AttributeError) as exc:
                raise ValueError(f"{path} line {number}: not a JSON object with a 'q'") from exc

            if "TODO" in json.dumps(row).upper():
                continue

            cases.append(Case(question, list(row.get("expect") or [])))

    return cases


def matches(expect: dict, row: dict) -> bool:
    """Check whether a result comes from the expected document and page."""

    def normalize(value: str) -> str:
        return re.sub(r"[^a-z0-9]", "", str(value).lower())

    wanted = normalize(expect.get("doc", ""))

    place = normalize(" ".join(str(row.get(key) or "") for key in ("document", "url", "path")))

    if not wanted or wanted not in place:
        return False

    page = expect.get("page")

    if page is not None:
        start = row.get("page_no")
        end = row.get("page_end", start)

        if start is None or not int(start) <= int(page) <= int(end or start):
            return False

    return True


def first_hit(case: Case, rows: list[dict]) -> int | None:
    """Return the rank of the first matching result, or None."""

    for rank, row in enumerate(rows, start=1):
        if any(matches(expect, row) for expect in case.expect):
            return rank

    return None


def summarise(ranks: list[int | None], k: int = 5) -> dict[str, float]:
    """Calculate hit@k and mean reciprocal rank."""

    if not ranks:
        return {"hit": 0.0, "mrr": 0.0}

    hit = sum(rank is not None and rank <= k for rank in ranks) / len(ranks)

    mrr = sum(1 / rank for rank in ranks if rank is not None) / len(ranks)

    return {
        "hit": round(hit, 3),
        "mrr": round(mrr, 3),
    }
