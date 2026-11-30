from typing import Annotated, Any, Literal

from fastapi import APIRouter, HTTPException, Query

from loanlens.api.deps import RepositoryDep
from loanlens.api.schemas import (
    DocumentListResponse,
    ParsedDocumentDetail,
    ParsedDocumentListResponse,
    Record,
)

router = APIRouter(prefix="/documents", tags=["documents"])


@router.get(
    "",
    response_model=DocumentListResponse | ParsedDocumentListResponse,
)
async def list_documents(
    repository: RepositoryDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    lender: Annotated[str | None, Query(max_length=100)] = None,
    scheme: Annotated[str | None, Query(max_length=200)] = None,
    doc_kind: Annotated[str | None, Query(max_length=50)] = None,
    language: Annotated[str | None, Query(max_length=10)] = None,
    sort_by: Annotated[
        Literal["external_id", "lender", "scheme", "max_amount", "published_on"],
        Query(),
    ] = "external_id",
    sort_order: Annotated[
        Literal["asc", "desc"],
        Query(),
    ] = "asc",
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict:
    if doc_kind is not None or language is not None:
        rows = await repository.search_parsed(
            q=q,
            doc_kind=doc_kind,
            language=language,
        )
    else:
        rows = await repository.search(
            q=q,
            lender=lender,
            scheme=scheme,
            sort_by=sort_by,
            sort_order=sort_order,
        )

    return {
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "items": rows[offset : offset + limit],
    }


@router.get("/stats")
async def get_document_stats(
    repository: RepositoryDep,
) -> dict[str, Any]:
    """Return aggregate statistics about stored documents."""
    return await repository.stats()


@router.get("/parsed", response_model=ParsedDocumentListResponse)
async def list_parsed_documents(
    repository: RepositoryDep,
    q: Annotated[str | None, Query(max_length=200)] = None,
    doc_kind: Annotated[str | None, Query(max_length=50)] = None,
    language: Annotated[str | None, Query(max_length=10)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> dict[str, Any]:
    """List successfully extracted source documents."""

    rows = await repository.search_parsed(
        q=q,
        doc_kind=doc_kind,
        language=language,
    )

    return {
        "total": len(rows),
        "limit": limit,
        "offset": offset,
        "items": rows[offset : offset + limit],
    }


@router.get("/parsed/{doc_id}", response_model=ParsedDocumentDetail)
async def get_parsed_document(
    doc_id: str,
    repository: RepositoryDep,
) -> dict:
    """Return a parsed document with its extracted page text."""

    document = await repository.get_parsed(doc_id)

    if document is None:
        raise HTTPException(
            status_code=404,
            detail=f"No parsed document with id '{doc_id}'.",
        )

    return document


@router.get("/{doc_id}", response_model=Record)
async def get_document(
    doc_id: str,
    repository: RepositoryDep,
) -> dict:
    record = await repository.get(doc_id)

    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"No document with id '{doc_id}'.",
        )

    return record
