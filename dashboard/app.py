import logging
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, HTTPException, Depends, Query
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from config import DASHBOARD_SECRET, HOST, PORT
from database import (
    get_overview_stats, get_items, get_item_detail, get_failed_items,
    get_digests, get_topic_pages, get_weekly_pages,
    retry_failed_item, retry_all_failed_items, reset_all_data,
)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

app = FastAPI(title="Instagram Archiver Dashboard")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


# --- 인증 ---

async def verify_auth(request: Request) -> None:
    """DASHBOARD_SECRET 설정 시 Bearer 토큰 또는 ?token= 쿼리 파라미터 검증."""
    if not DASHBOARD_SECRET:
        return

    # Bearer 토큰 확인
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer ") and auth_header[7:] == DASHBOARD_SECRET:
        return

    # 쿼리 파라미터 확인
    token = request.query_params.get("token", "")
    if token == DASHBOARD_SECRET:
        return

    raise HTTPException(status_code=401, detail="Unauthorized")


# --- 페이지 ---

@app.get("/", response_class=HTMLResponse)
async def index(request: Request, _: None = Depends(verify_auth)):
    """메인 대시보드 HTML."""
    stats = get_overview_stats()
    return templates.TemplateResponse("index.html", {
        "request": request,
        "stats": stats,
        "token": request.query_params.get("token", ""),
    })


# --- API 엔드포인트 ---

@app.get("/api/stats")
async def api_stats(_: None = Depends(verify_auth)):
    """전체 통계 JSON."""
    return get_overview_stats()


@app.get("/api/items")
async def api_items(
    request: Request,
    status: str | None = None,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    _: None = Depends(verify_auth),
):
    """항목 목록. HTMX 요청 시 HTML partial, 아니면 JSON."""
    data = get_items(status=status, page=page, per_page=per_page)

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "partial": "items_table",
            "rows": data["items"],
            "total": data["total"],
            "page": data["page"],
            "per_page": data["per_page"],
            "current_status": status,
            "token": request.query_params.get("token", ""),
        })

    return data


@app.get("/api/items/{item_id}")
async def api_item_detail(item_id: str, _: None = Depends(verify_auth)):
    """항목 상세 JSON."""
    item = get_item_detail(item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@app.get("/api/failed")
async def api_failed(request: Request, _: None = Depends(verify_auth)):
    """실패 항목."""
    items = get_failed_items()

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "partial": "failed_table",
            "failed_items": items,
            "token": request.query_params.get("token", ""),
        })

    return items


@app.get("/api/digests")
async def api_digests(
    request: Request,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    _: None = Depends(verify_auth),
):
    """다이제스트 목록."""
    data = get_digests(page=page, per_page=per_page)

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "partial": "digests_table",
            "rows": data["items"],
            "total": data["total"],
            "page": data["page"],
            "per_page": data["per_page"],
            "token": request.query_params.get("token", ""),
        })

    return data


@app.get("/api/curation/topics")
async def api_curation_topics(request: Request, _: None = Depends(verify_auth)):
    """주제별 페이지."""
    items = get_topic_pages()

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "partial": "curation_table",
            "topic_pages": items,
            "weekly_pages": [],
            "token": request.query_params.get("token", ""),
        })

    return items


@app.get("/api/curation/weekly")
async def api_curation_weekly(request: Request, _: None = Depends(verify_auth)):
    """주차별 페이지."""
    items = get_weekly_pages()

    if request.headers.get("HX-Request"):
        return templates.TemplateResponse("index.html", {
            "request": request,
            "partial": "weekly_table",
            "weekly_pages": items,
            "token": request.query_params.get("token", ""),
        })

    return items


@app.post("/api/retry/{item_id}")
async def api_retry(item_id: str, _: None = Depends(verify_auth)):
    """단일 리트라이."""
    success = retry_failed_item(item_id)
    if not success:
        raise HTTPException(status_code=404, detail="Item not found or not failed")
    return {"ok": True, "message": "pending으로 변경 완료"}


@app.post("/api/retry-all")
async def api_retry_all(_: None = Depends(verify_auth)):
    """전체 리트라이."""
    count = retry_all_failed_items()
    return {"ok": True, "count": count, "message": f"{count}건 pending으로 변경 완료"}


@app.post("/api/reset")
async def api_reset(request: Request, _: None = Depends(verify_auth)):
    """전체 데이터 초기화. Body에 {"confirm": "RESET"} 필수."""
    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="JSON body 필요")

    if body.get("confirm") != "RESET":
        raise HTTPException(status_code=400, detail='{"confirm": "RESET"} 값이 필요합니다')

    result = reset_all_data()
    total = sum(result.values())
    logger.warning("전체 데이터 초기화 실행: %s (총 %d건 삭제)", result, total)
    return {"ok": True, "deleted": result, "total": total}


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
