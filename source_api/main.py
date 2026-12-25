"""A stand-in for the old HR system: a small paginated API with synthetic data."""

from fastapi import FastAPI, HTTPException, Query

from source_api.generate import api_records


def create_app(fail_once_on_page: int | None = 2) -> FastAPI:
    """Page 2 fails the first time it is requested, to show that the pipeline retries."""
    app = FastAPI(title="Legacy HR API (synthetic data)")
    records = api_records()
    already_failed = False

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/employees")
    def employees(page: int = Query(1, ge=1), page_size: int = Query(50, ge=1, le=100)) -> dict:
        nonlocal already_failed
        if page == fail_once_on_page and not already_failed:
            already_failed = True
            raise HTTPException(503, "Temporarily unavailable")
        start = (page - 1) * page_size
        return {"total": len(records), "page": page, "items": records[start : start + page_size]}

    return app


app = create_app()
