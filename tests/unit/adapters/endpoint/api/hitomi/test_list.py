import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sanic.exceptions import InvalidUsage

from heliotrope.adapters.endpoint.api.hitomi.list import HitomiListView


@pytest.fixture
def repository():
    repository = AsyncMock()
    repository.count_info.return_value = 1_000_000
    repository.get_list_info.return_value = []
    return repository


@pytest.fixture
def request_stub(repository):
    return SimpleNamespace(
        app=SimpleNamespace(ctx=SimpleNamespace(mongodb_repository=repository))
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("index, expected_page", [(1, 0), (2, 1), (100, 99)])
async def test_list_counts_without_loading_ids(
    request_stub, repository, index, expected_page
):
    response = await HitomiListView().get(request_stub, index)

    assert response.status == 200
    assert json.loads(response.body) == {"items": [], "count": 1_000_000}
    repository.count_info.assert_awaited_once_with()
    repository.get_list_info.assert_awaited_once_with(expected_page, 15)
    repository.get_all_info_ids.assert_not_called()


@pytest.mark.asyncio
async def test_list_keeps_item_payload(request_stub, repository, sample_info):
    repository.count_info.return_value = 1
    repository.get_list_info.return_value = [sample_info]

    response = await HitomiListView().get(request_stub, 1)

    payload = json.loads(response.body)
    assert payload["count"] == 1
    assert payload["items"] == [sample_info.to_dict()]
    repository.get_all_info_ids.assert_not_called()


@pytest.mark.asyncio
async def test_empty_list_returns_zero_count(request_stub, repository):
    repository.count_info.return_value = 0

    response = await HitomiListView().get(request_stub, 1)

    assert json.loads(response.body) == {"items": [], "count": 0}
    repository.get_list_info.assert_awaited_once_with(0, 15)


@pytest.mark.asyncio
@pytest.mark.parametrize("index", [0, -1, 2**63])
async def test_invalid_index_does_not_query_database(request_stub, repository, index):
    with pytest.raises(InvalidUsage):
        await HitomiListView().get(request_stub, index)

    repository.count_info.assert_not_called()
    repository.get_list_info.assert_not_called()
    repository.get_all_info_ids.assert_not_called()


@pytest.mark.asyncio
async def test_out_of_range_list_uses_count_only(request_stub, repository):
    repository.count_info.return_value = 1

    with pytest.raises(InvalidUsage):
        await HitomiListView().get(request_stub, 9999999)

    repository.count_info.assert_awaited_once_with()
    repository.get_list_info.assert_not_called()
    repository.get_all_info_ids.assert_not_called()
