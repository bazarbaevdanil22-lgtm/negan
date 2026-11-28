import asyncio
import csv
import io
from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analysis_profile, auth, db, google_oauth, insights, mailboxes, telegram, tickets
from .imports import MAX_BYTES, parse_file
from .models import Appeal, AppealInput, Category, Channel, Emotion, Priority, Source, TicketStatus
from .nlp import local_analysis

STATIC = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    auth.initialize()
    telegram.initialize()
    db.initialize()
    google_oauth.initialize()
    mailboxes.initialize()
    stopping = asyncio.Event()
    worker = asyncio.create_task(mailboxes.worker(stopping))
    try:
        yield
    finally:
        stopping.set()
        await worker


app = FastAPI(title="Система анализа обращений", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=STATIC), name="static")
app.include_router(auth.router)
app.include_router(telegram.bots_router)
app.include_router(telegram.webhook_router)
app.include_router(tickets.router)
app.include_router(mailboxes.router)
app.include_router(insights.router)
workspace = APIRouter(prefix="/api", dependencies=[Depends(auth.require_login)])
CurrentUser = Annotated[int, Depends(auth.require_login)]


@app.middleware("http")
async def disable_api_caching(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


class Filters(BaseModel):
    q: str = Field(default="", max_length=250)
    emotion: Emotion | None = None
    category: Category | None = None
    priority: Priority | None = None
    channel: Channel | None = None
    source: Source | None = None
    status: TicketStatus | None = None
    unresolved: bool = False


class PageFilters(Filters):
    limit: int = Field(default=8, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


@app.get("/healthz", include_in_schema=False)
def health():
    return {"status": "ok"}


@app.get("/", include_in_schema=False)
def home(session: auth.SessionCookie = None):
    page = "index.html" if auth.current_login(session) else "sign-in.html"
    return FileResponse(STATIC.parent / page, headers={"Cache-Control": "no-store"})


@workspace.get("/dashboard")
def dashboard(user_id: CurrentUser, source: Source | None = None):
    return db.dashboard(user_id, source)


@workspace.get("/appeals")
def list_appeals(filters: Annotated[PageFilters, Query()], user_id: CurrentUser):
    items, total = db.select(user_id, filters, limit=filters.limit, offset=filters.offset)
    return {"items": items, "total": total}


@workspace.post("/appeals", response_model=Appeal, status_code=201)
def create_appeal(appeal: AppealInput, user_id: CurrentUser):
    result = analysis_profile.analyzer_for(user_id).analyze(appeal.text)
    with db.connect() as connection:
        return db.insert(connection, appeal.model_dump(), result, datetime.now(db.LOCAL_TZ).isoformat(), user_id=user_id)


@workspace.get("/config")
def config(user_id: CurrentUser):
    return {"llm_enabled": analysis_profile.analyzer_for(user_id).enabled}


@workspace.post("/import")
def import_appeals(file: Annotated[UploadFile, File()], user_id: CurrentUser):
    content = file.file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "Файл превышает 5 МБ.")
    try:
        appeals, errors = parse_file(file.filename or "", content)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    texts = [appeal.text for _, appeal in appeals]
    # Batch processing is always local so large files finish quickly.
    results = [local_analysis(text) for text in texts]
    now = datetime.now(db.LOCAL_TZ).isoformat()
    with db.connect() as connection:
        for (_, appeal), result in zip(appeals, results):
            db.insert(connection, appeal.model_dump(), result, now, user_id=user_id)
    return {"imported": len(appeals), "errors": errors}


@workspace.get("/export")
def export_appeals(filters: Annotated[Filters, Query()], user_id: CurrentUser):
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["ID", "Дата", "Имя", "Канал", "Текст", "Тональность", "Эмоция", "Оценка (%)",
                     "Жалоба", "Категория", "Приоритет", "Статус", "Триггеры", "Черновик ответа",
                     "Тема письма", "Email отправителя"])

    def safe(value):
        if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
            return "'" + value
        return value

    for item in db.select(user_id, filters):
        writer.writerow(map(safe, [
            item.id, item.created_at.isoformat(), item.customer, item.channel, item.text, item.sentiment,
            item.emotion, item.probability, "Да" if item.complaint else "Нет", item.category,
            item.priority, item.status, ", ".join(item.triggers), item.draft,
            item.email_subject or "", item.email_sender or "",
        ]))
    return Response(output.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="appeals.csv"'})


app.include_router(workspace)
