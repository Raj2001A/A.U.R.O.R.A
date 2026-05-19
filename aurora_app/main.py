from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from config.settings import settings
from logs.logger import logger
from aurora_app.routers import chat, voice, stream, health, memory
from aurora_app.routers import voice_ws, settings_router, directives_router, ingest_router
from auth import router as auth

from fastapi.staticfiles import StaticFiles

app = FastAPI(
    title=settings.APP_NAME,
    docs_url=f"{settings.API_PREFIX}/docs",
    openapi_url=f"{settings.API_PREFIX}/openapi.json",
)

# Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static UI mount
app.mount("/ui", StaticFiles(directory="static", html=True), name="ui")


def register_routers():
    app.include_router(auth.router, prefix=settings.API_PREFIX)
    app.include_router(chat.router, prefix=settings.API_PREFIX)
    app.include_router(stream.router, prefix=settings.API_PREFIX)
    app.include_router(voice.router, prefix=settings.API_PREFIX)
    app.include_router(voice_ws.router, prefix=settings.API_PREFIX)
    app.include_router(health.router, prefix=settings.API_PREFIX)
    app.include_router(memory.router, prefix=settings.API_PREFIX)
    app.include_router(settings_router.router, prefix=settings.API_PREFIX)
    app.include_router(directives_router.router, prefix=settings.API_PREFIX)
    app.include_router(ingest_router.router, prefix=settings.API_PREFIX)

register_routers()


# Startup / Shutdown
@app.on_event("startup")
async def startup_event():
    logger.info("A.U.R.O.R.A System Starting up...")
    from memory.db_session import init_db
    await init_db()
    logger.info("Database Initialized.")


@app.on_event("shutdown")
async def shutdown_event():
    logger.info("A.U.R.O.R.A System Shutting down...")


# Root
@app.get("/")
async def root():
    return {"status": "online", "system": "A.U.R.O.R.A", "ui": "/ui"}
