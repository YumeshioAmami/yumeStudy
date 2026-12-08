import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .store import Store
from .graph import router as graph_router
from .settings import router as settings_router
from .sync import router as sync_router
from .workspace import router


def create_app():
    project = Path(__file__).resolve().parent.parent
    app = FastAPI(title="yumeStudy")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])
    app.state.store = Store(Path(os.environ.get("YUMESTUDY_DATA", project / "user_data")).resolve())
    app.include_router(router, prefix="/api/v1")
    app.include_router(graph_router, prefix="/api/v1")
    app.include_router(settings_router, prefix="/api/v1")
    app.include_router(sync_router, prefix="/api/v1")
    frontend = Path(os.environ.get("YUMESTUDY_WEB", project / "dist"))
    if (frontend / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


app = create_app()
