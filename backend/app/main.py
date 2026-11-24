from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import models  # noqa: F401 – registrace modelů
from .config import get_settings
from .db import Base, engine
from .routers import children, exercises, folders


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(engine)
    get_settings().upload_path.mkdir(parents=True, exist_ok=True)
    yield


app = FastAPI(title="Ukazálek API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(children.router)
app.include_router(folders.router)
app.include_router(exercises.router)


@app.get("/api/health")
def health():
    return {"status": "ok", "llm_provider": get_settings().llm_provider}
