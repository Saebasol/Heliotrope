from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from yggdrasil.domain.entities.galleryinfo import Galleryinfo
from yggdrasil.domain.exceptions import SourceUnavailable
from yggdrasil.infrastructure.sqlalchemy.repositories.deletion import (
    SADeletionRepository,
)

from heliotrope.infrastructure.sanic.app import Heliotrope


@pytest_asyncio.fixture()
async def deleted_gallery(
    asgi_client: httpx.AsyncClient,
    heliotrope: Heliotrope,
    sample_galleryinfo: Galleryinfo,
):
    await SADeletionRepository(heliotrope.ctx.sa).mark_galleryinfo_deleted(
        sample_galleryinfo.id
    )
    await heliotrope.ctx.mongodb_repository.delete_info(sample_galleryinfo.id)
    heliotrope.config.DISABLE_ORIGIN_FALLBACK = True
    return sample_galleryinfo


@pytest.mark.asyncio
async def test_deleted_gallery_is_hidden_from_lists(
    asgi_client: httpx.AsyncClient, deleted_gallery: Galleryinfo
):
    ids = await asgi_client.get("/api/hitomi/id")
    page = await asgi_client.get("/api/hitomi/list/1")

    assert ids.status_code == 200
    assert ids.content == b""
    assert page.status_code == 200
    assert page.json() == {"items": [], "count": 0}


@pytest.mark.asyncio
async def test_deleted_gallery_is_hidden_from_search(
    asgi_client: httpx.AsyncClient, deleted_gallery: Galleryinfo
):
    query = {"query": ["artist:tamano_kedama"]}
    search = await asgi_client.post("/api/hitomi/search?offset=1", json=query)
    random = await asgi_client.post("/api/hitomi/random", json=query)

    assert search.status_code == 200
    assert search.json() == {"results": [], "count": 0}
    assert random.status_code == 404


@pytest.mark.asyncio
async def test_deleted_gallery_remains_available_by_id(
    asgi_client: httpx.AsyncClient,
    heliotrope: Heliotrope,
    deleted_gallery: Galleryinfo,
    monkeypatch: pytest.MonkeyPatch,
):
    origin = AsyncMock()
    monkeypatch.setattr(
        heliotrope.ctx.hitomi_la_galleryinfo_repository, "get_galleryinfo", origin
    )
    gallery = await asgi_client.get(f"/api/hitomi/galleryinfo/{deleted_gallery.id}")
    info = await asgi_client.get(f"/api/hitomi/info/{deleted_gallery.id}")

    assert gallery.status_code == 200
    assert gallery.json()["id"] == deleted_gallery.id
    assert info.status_code == 200
    assert info.json()["title"] == deleted_gallery.title
    assert info.json()["id"] == deleted_gallery.id
    assert await heliotrope.ctx.mongodb_repository.count_info() == 0
    origin.assert_not_awaited()


@pytest.mark.asyncio
async def test_transient_origin_error(
    asgi_client: httpx.AsyncClient,
    heliotrope: Heliotrope,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        heliotrope.ctx.hitomi_la_galleryinfo_repository,
        "get_galleryinfo",
        AsyncMock(side_effect=SourceUnavailable()),
    )

    response = await asgi_client.get("/api/hitomi/galleryinfo/1")

    assert response.status_code == 503
    assert response.json()["message"] == "Source temporarily unavailable."
