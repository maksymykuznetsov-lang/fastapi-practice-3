import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from models.user import User
from utils.security import get_password_hash


async def test_register_success(client: AsyncClient):
    # Arrange
    payload = {
        "email": "newuser@example.com",
        "password": "StrongPassword123",
        "first_name": "Maksym",
        "phone": "+380991112233",
    }

    # Act
    response = await client.post("/auth/register", json=payload)
    data = response.json()

    # Assert
    assert response.status_code == 201
    assert data["email"] == payload["email"]
    assert data["first_name"] == payload["first_name"]
    assert data["role"] == "user"
    assert data["is_active"] is True
    assert "id" in data
    assert "hashed_password" not in data


async def test_register_duplicate_email(client: AsyncClient):
    # Arrange
    payload = {
        "email": "duplicate@example.com",
        "password": "StrongPassword123",
        "first_name": "UserOne",
    }
    first_response = await client.post("/auth/register", json=payload)
    assert first_response.status_code == 201

    # Act
    second_response = await client.post("/auth/register", json=payload)

    # Assert
    assert second_response.status_code == 400
    assert second_response.json()["detail"] == "User with this email already exists"


@pytest.mark.parametrize(
    "invalid_payload",
    [
        {"email": "not-an-email", "password": "Pass123", "first_name": "Test"},
        {"email": "valid@example.com", "password": "Pass123"},  # без first_name
    ],
)
async def test_register_validation_error(client: AsyncClient, invalid_payload: dict):
    response = await client.post("/auth/register", json=invalid_payload)
    assert response.status_code == 422


async def test_login_success(client: AsyncClient):
    # Arrange
    register_payload = {
        "email": "loginuser@example.com",
        "password": "MySecretPassword123",
        "first_name": "LoginUser",
    }
    await client.post("/auth/register", json=register_payload)

    # Act (OAuth2PasswordRequestForm очікує form-data через параметр data=)
    response = await client.post(
        "/auth/login",
        data={
            "username": register_payload["email"],
            "password": register_payload["password"],
        },
    )
    data = response.json()

    # Assert
    assert response.status_code == 200
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.parametrize(
    "username,password",
    [
        ("nonexistent@example.com", "SomePass123"),
        ("wrongpass@example.com", "WrongPassword"),
    ],
)
async def test_login_invalid_credentials(
    client: AsyncClient,
    db_session: AsyncSession,
    username: str,
    password: str,
):
    # Arrange
    user = User(
        email="wrongpass@example.com",
        hashed_password=get_password_hash("CorrectPassword123"),
        first_name="ExistingUser",
        is_active=True,
        role="user",
    )
    db_session.add(user)
    await db_session.commit()

    # Act
    response = await client.post(
        "/auth/login",
        data={"username": username, "password": password},
    )

    # Assert
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"
