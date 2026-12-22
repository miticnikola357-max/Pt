"""Location Changer: a map in your browser that sets the location of a connected iPhone."""

import asyncio
import logging
import threading
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from phone import Phone, explain

HOST, PORT = "127.0.0.1", 8765
STATIC = Path(__file__).parent / "static"
log = logging.getLogger(__name__)


class Location(BaseModel):
    latitude: float = Field(ge=-90, le=90, allow_inf_nan=False)
    longitude: float = Field(ge=-180, le=180, allow_inf_nan=False)


def create_app(phone) -> FastAPI:
    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await phone.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def only_this_page(request: Request, call_next):
        # Keep other websites open in the browser from moving the phone.
        own = {f"{HOST}:{PORT}", f"localhost:{PORT}"}
        origin = request.headers.get("origin")
        if request.headers.get("host") not in own or (origin and origin not in {f"http://{h}" for h in own}):
            return JSONResponse({"error": "Not allowed"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception):
        return JSONResponse({"error": explain(error)}, status_code=500)

    async def run(action):
        try:
            await action
        except Exception as error:
            log.warning("request failed", exc_info=True)
            return JSONResponse({"error": explain(error)}, status_code=502)
        return await phone.status()

    @app.get("/api/status")
    async def status():
        return await phone.status()

    @app.post("/api/location")
    async def set_location(location: Location):
        return await run(phone.set(location.latitude, location.longitude))

    @app.delete("/api/location")
    async def clear_location():
        return await run(phone.clear())

    @app.get("/")
    async def index():
        return FileResponse(STATIC / "index.html")

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app


async def serve() -> None:
    # Phone is created inside the running loop: Python 3.9 ties its lock to the current one.
    config = uvicorn.Config(
        create_app(Phone()), host=HOST, port=PORT, log_level="warning", timeout_graceful_shutdown=3
    )
    await uvicorn.Server(config).serve()


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    url = f"http://{HOST}:{PORT}"
    print(f"\nLocation Changer is running at {url}")
    print("Keep this window open. Press Ctrl+C to stop and restore the real location.\n")
    threading.Timer(1.5, webbrowser.open, [url]).start()
    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
