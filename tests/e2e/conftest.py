import httpx
import pytest_asyncio
from sanic import Sanic
from yggdrasil.domain.entities.galleryinfo import Galleryinfo
from yggdrasil.domain.entities.info import Info
from yggdrasil.infrastructure.sqlalchemy.base import Base

from heliotrope.infrastructure.sanic.app import Heliotrope
from heliotrope.infrastructure.sanic.bootstrap import create_app
from heliotrope.infrastructure.sanic.config import HeliotropeConfig
from tests.conftest import *

ASGI_HOST = "mockserver"
ASGI_PORT = 1234
ASGI_BASE_URL = f"http://{ASGI_HOST}:{ASGI_PORT}"
HOST = "127.0.0.1"
PORT = None


@pytest_asyncio.fixture()
async def heliotrope():
    Sanic.test_mode = True
    config = HeliotropeConfig()
    config.load_config_with_config_json("tests/config.json")
    heliotrope = create_app(config)
    heliotrope.asgi = True
    yield heliotrope
    Sanic.test_mode = False


@pytest_asyncio.fixture()
async def asgi_client(
    heliotrope: Heliotrope, sample_galleryinfo: Galleryinfo, sample_info: Info
):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=heliotrope, client=(ASGI_HOST, ASGI_PORT)),
        base_url=ASGI_BASE_URL,
        headers={"Host": f"{ASGI_HOST}:{ASGI_PORT}"},
    ) as client:
        heliotrope.router.reset()
        heliotrope.signal_router.reset()
        await heliotrope._startup()
        await heliotrope._server_event("init", "before")
        await heliotrope._server_event("init", "after")
        try:
            # Add sample data to the test repositories.
            await heliotrope.ctx.sa.create_all_table()
            await heliotrope.ctx.mongodb.collection.create_index([("id", -1)])
            await heliotrope.ctx.sa_galleryinfo_repository.add_galleryinfo(
                sample_galleryinfo
            )
            await heliotrope.ctx.mongodb_repository.add_info(sample_info)
            await heliotrope.ctx.pythonmonkey_resolved_image_repository.javascript_interpreter.refresh_gg_js()
            yield client
        finally:
            # Repository deletion is logical; physically reset the test schema so
            # gallery IDs and deletion markers cannot leak into the next test.
            try:
                async with heliotrope.ctx.sa.engine.begin() as conn:
                    await conn.run_sync(Base.metadata.drop_all)
            finally:
                try:
                    await heliotrope.ctx.mongodb.collection.drop()
                finally:
                    await heliotrope._server_event("shutdown", "before")
                    await heliotrope._server_event("shutdown", "after")
