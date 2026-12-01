import pytest
from httpx import AsyncClient


async def test_get_categories_empty(client: AsyncClient):
    # Act
    response = await client.get("/categories/")

    # Assert
    assert response.status_code == 200
    assert response.json() == []


async def test_categories_full_crud_lifecycle(
    client: AsyncClient,
    auth_headers: dict[str, str],
    admin_headers: dict[str, str],
):
    # 1. Create (201)
    create_resp = await client.post(
        "/categories/",
        json={"name": "Електроніка"},
        headers=auth_headers,
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["name"] == "Електроніка"
    category_id = created["id"]

    # 2. Get list (200)
    list_resp = await client.get("/categories/")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    # 3. Get by ID (200)
    get_resp = await client.get(f"/categories/{category_id}")
    assert get_resp.status_code == 200
    assert get_resp.json()["name"] == "Електроніка"

    # 4. Update (200)
    update_resp = await client.put(
        f"/categories/{category_id}",
        json={"name": "Побутова техніка"},
        headers=auth_headers,
    )
    assert update_resp.status_code == 200
    assert update_resp.json()["name"] == "Побутова техніка"

    # 5. Delete (204) — лише admin
    delete_resp = await client.delete(
        f"/categories/{category_id}",
        headers=admin_headers,
    )
    assert delete_resp.status_code == 204

    # 6. Verify deleted -> 404
    after_delete_resp = await client.get(f"/categories/{category_id}")
    assert after_delete_resp.status_code == 404
    assert after_delete_resp.json()["detail"] == "Category not found"


async def test_get_category_not_found(client: AsyncClient):
    response = await client.get("/categories/99999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Category not found"


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"name": ""},  # порушення min_length=1
        {"name": "x" * 101},  # порушення max_length=100
        {},  # відсутнє обов'язкове поле name
    ],
)
async def test_create_category_validation_error(
    client: AsyncClient,
    auth_headers: dict[str, str],
    invalid_payload: dict,
):
    response = await client.post(
        "/categories/",
        json=invalid_payload,
        headers=auth_headers,
    )
    assert response.status_code == 422


async def test_create_category_unauthorized(client: AsyncClient):
    response = await client.post("/categories/", json={"name": "Без токена"})
    assert response.status_code == 401


async def test_delete_category_forbidden_for_regular_user(
    client: AsyncClient,
    auth_headers: dict[str, str],
    admin_headers: dict[str, str],
):
    # Arrange: створюємо категорію авторизованим користувачем
    create_resp = await client.post(
        "/categories/",
        json={"name": "Категорія для перевірки RBAC"},
        headers=auth_headers,
    )
    assert create_resp.status_code == 201
    category_id = create_resp.json()["id"]

    # Act: звичайний користувач (role="user") пробує видалити
    delete_resp = await client.delete(
        f"/categories/{category_id}",
        headers=auth_headers,
    )

    # Assert: 403 Forbidden
    assert delete_resp.status_code == 403
    assert delete_resp.json()["detail"] == "Admin privileges required"

    # Прибираємо створений запис через admin
    cleanup_resp = await client.delete(
        f"/categories/{category_id}",
        headers=admin_headers,
    )
    assert cleanup_resp.status_code == 204
