from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.config import get_settings
from app.database import init_db
from app.api import auth, projects, chapters, characters, episodes, generation, novels
import os

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    os.makedirs("workdir", exist_ok=True)
    await init_db()
    yield
    # Shutdown


app = FastAPI(
    title="Anime Generator API",
    version="0.1.0",
    description="Web novel to anime video converter",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve generated media files
os.makedirs("workdir", exist_ok=True)
app.mount("/media", StaticFiles(directory="workdir"), name="media")

# Routes
app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(chapters.router)
app.include_router(characters.router)
app.include_router(episodes.router)
app.include_router(generation.router)
app.include_router(novels.router)


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
