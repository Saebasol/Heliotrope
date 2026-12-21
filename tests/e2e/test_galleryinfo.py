from dataclasses import replace
from unittest.mock import AsyncMock

import httpx
import pytest
from yggdrasil.domain.entities.galleryinfo import Galleryinfo

from tests.conftest import *


@pytest.mark.asyncio
async def test_galleryinfo_not_in_local(asgi_client: httpx.AsyncClient):
    response = await asgi_client.get("/api/hitomi/galleryinfo/1")
    assert response.status_code == 200


@pytest.mark.asyncio
async def test_galleryinfo_in_local(
    asgi_client: httpx.AsyncClient, sample_galleryinfo: Galleryinfo
):
    response = await asgi_client.get(f"/api/hitomi/galleryinfo/{sample_galleryinfo.id}")
    assert response.status_code == 200
    assert response.json()["id"] == sample_galleryinfo.id
    assert response.json()["nhentaigalleryid"] == sample_galleryinfo.nhentaigalleryid


@pytest.mark.asyncio
async def test_galleryinfo_from_origin_with_nhentaigalleryid(
    asgi_client: httpx.AsyncClient,
    heliotrope,
    sample_galleryinfo: Galleryinfo,
    monkeypatch,
):
    origin = replace(sample_galleryinfo, id=sample_galleryinfo.id + 1)
    monkeypatch.setattr(
        heliotrope.ctx.hitomi_la_galleryinfo_repository,
        "get_galleryinfo",
        AsyncMock(return_value=origin),
    )

    response = await asgi_client.get(f"/api/hitomi/galleryinfo/{origin.id}")

    assert response.status_code == 200
    assert response.json()["id"] == origin.id
    assert response.json()["nhentaigalleryid"] == origin.nhentaigalleryid


@pytest.mark.asyncio
async def test_galleryinfo_with_null_nhentaigalleryid(
    asgi_client: httpx.AsyncClient, heliotrope, sample_galleryinfo: Galleryinfo
):
    legacy = replace(
        sample_galleryinfo, id=sample_galleryinfo.id + 1, nhentaigalleryid=None
    )
    await heliotrope.ctx.sa_galleryinfo_repository.add_galleryinfo(legacy)

    response = await asgi_client.get(f"/api/hitomi/galleryinfo/{legacy.id}")

    assert response.status_code == 200
    assert response.json()["nhentaigalleryid"] is None


@pytest.mark.asyncio
async def test_galleryinfo_from_origin_with_null_nhentaigalleryid(
    asgi_client: httpx.AsyncClient,
    heliotrope,
    sample_galleryinfo: Galleryinfo,
    monkeypatch: pytest.MonkeyPatch,
):
    origin = replace(
        sample_galleryinfo, id=sample_galleryinfo.id + 1, nhentaigalleryid=None
    )
    monkeypatch.setattr(
        heliotrope.ctx.hitomi_la_galleryinfo_repository,
        "get_galleryinfo",
        AsyncMock(return_value=origin),
    )

    response = await asgi_client.get(f"/api/hitomi/galleryinfo/{origin.id}")

    assert response.status_code == 200
    assert response.json()["nhentaigalleryid"] is None


@pytest.mark.asyncio
async def test_galleryinfo_not_found(asgi_client: httpx.AsyncClient):
    response = await asgi_client.get("/api/hitomi/galleryinfo/999999999")
    assert response.status_code == 404
