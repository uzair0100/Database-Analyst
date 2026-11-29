"""The web server: ask by text or voice, fetch audio, list and add sources.

Why: thin layer over the pipelines and the registry. Sources named in .env are
registered, and the speech models loaded, once when the server starts.
"""
import logging
import shutil
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import UPLOAD_DIR
from app.sources import registry, saved
from app.voice import pipeline as voice_pipeline
from app.voice import tts

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)
MAX_AUDIO_BYTES = 10 * 1024 * 1024


@asynccontextmanager
async def lifespan(app):
    registry.register_defaults()
    saved.register_saved()
    voice_pipeline.load_models()
    yield


app = FastAPI(title="Voice Data Analyst", lifespan=lifespan)

# Browsers block calls between different ports unless the server allows the origin.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class Question(BaseModel):
    question: str
    session_id: str | None = None


class NewSource(BaseModel):
    conn_string: str


def summary(source):
    return {"name": source.name, "engine": source.engine, "tables": len(source.profile["tables"])}


def register(target, name=None, keep=False):
    """Add a source, turning failures into a 400 without leaking a password.

    keep: an uploaded file, to be registered again after a restart.
    """
    try:
        source = registry.add_source(target, name)
        if keep:
            saved.remember(source.name, source.path)
        return summary(source)
    except Exception as error:
        message = registry.mask(str(error).split("\n")[0])
        raise HTTPException(400, f"Could not add the source: {message}")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/ask_text")
def ask_text(body: Question):
    return voice_pipeline.answer_typed(body.question, body.session_id)


@app.post("/ask_voice")
def ask_voice(audio: UploadFile, session_id: str | None = Form(None)):
    data = audio.file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "The recording is too large")
    try:
        return voice_pipeline.answer_voice(data, session_id)
    except ValueError as error:
        raise HTTPException(400, str(error))


@app.get("/audio/{audio_id}.wav")
def get_audio(audio_id: str):
    data = tts.AUDIO.get(audio_id)
    if data is None:
        raise HTTPException(404, "That audio is no longer available")
    return Response(data, media_type="audio/wav")


@app.get("/sources")
def list_sources():
    return [summary(source) for source in registry.SOURCES.values()]


@app.post("/sources")
def add_source(body: NewSource):
    return register(body.conn_string)


@app.post("/sources/upload")
def upload_source(file: UploadFile):
    name = Path(file.filename or "").name  # drop any folder part
    suffix = Path(name).suffix.lower()
    if suffix not in registry.FILE_SUFFIXES:
        raise HTTPException(400, "Upload a .csv, .sqlite, .db or .duckdb file")
    stem = registry.slug(Path(name).stem)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    target, number = UPLOAD_DIR / f"{stem}{suffix}", 2
    while target.exists():  # never overwrite an earlier upload
        target, number = UPLOAD_DIR / f"{stem}_{number}{suffix}", number + 1
    with target.open("wb") as out:
        shutil.copyfileobj(file.file, out)
    return register(target, stem, keep=True)
