from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from database import initialize_database
from routes.auth import router as auth_router
from routes.drivers import router as drivers_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield


app = FastAPI(title="Gophers", lifespan=lifespan)
app.include_router(auth_router)
app.include_router(drivers_router)


@app.get("/api/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


client_directory = Path(__file__).resolve().parent.parent / "client"
app.mount("/", StaticFiles(directory=client_directory, html=True), name="client")