from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from src.retrievagent_agentic_rag_copilot.api.routes import router
from src.retrievagent_agentic_rag_copilot.core.config import get_settings
from src.retrievagent_agentic_rag_copilot.services.audit import init_db

BASE_DIR = Path(__file__).resolve().parents[2]
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Prepare the audit table and its folder when the app starts."""
    Path(settings.audit_db_path).parent.mkdir(parents=True, exist_ok=True)
    init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

app.include_router(router)


@app.get("/")
def index(request: Request):
    """Serve the chat page."""
    return templates.TemplateResponse(
        request, "index.html", {"app_name": settings.app_name}
    )
