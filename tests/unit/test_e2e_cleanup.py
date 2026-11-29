from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, call

import pytest
from yggdrasil.infrastructure.sqlalchemy.base import Base

from tests.e2e.conftest import asgi_client


@pytest.mark.asyncio
@pytest.mark.parametrize("seed_fails", [False, True])
async def test_e2e_cleanup_resets_physical_storage_even_if_setup_fails(
    sample_galleryinfo, sample_info, seed_fails
):
    connection = SimpleNamespace(run_sync=AsyncMock())
    engine = MagicMock()
    engine.begin.return_value.__aenter__.return_value = connection
    sa = SimpleNamespace(create_all_table=AsyncMock(), engine=engine)
    collection = SimpleNamespace(create_index=AsyncMock(), drop=AsyncMock())
    gallery_repository = SimpleNamespace(
        add_galleryinfo=AsyncMock(), delete_galleryinfo=AsyncMock()
    )
    app = SimpleNamespace(
        router=SimpleNamespace(reset=MagicMock()),
        signal_router=SimpleNamespace(reset=MagicMock()),
        _startup=AsyncMock(),
        _server_event=AsyncMock(),
        ctx=SimpleNamespace(
            sa=sa,
            mongodb=SimpleNamespace(collection=collection),
            sa_galleryinfo_repository=gallery_repository,
            mongodb_repository=SimpleNamespace(add_info=AsyncMock()),
            pythonmonkey_resolved_image_repository=SimpleNamespace(
                javascript_interpreter=SimpleNamespace(refresh_gg_js=AsyncMock())
            ),
        ),
    )
    if seed_fails:
        gallery_repository.add_galleryinfo.side_effect = RuntimeError("seed failed")

    fixture = asgi_client.__wrapped__(app, sample_galleryinfo, sample_info)
    if seed_fails:
        with pytest.raises(RuntimeError, match="seed failed"):
            await anext(fixture)
    else:
        await anext(fixture)
        connection.run_sync.assert_not_called()
        await fixture.aclose()

    connection.run_sync.assert_awaited_once_with(Base.metadata.drop_all)
    collection.drop.assert_awaited_once_with()
    gallery_repository.delete_galleryinfo.assert_not_called()
    assert app._server_event.await_args_list[-2:] == [
        call("shutdown", "before"),
        call("shutdown", "after"),
    ]
