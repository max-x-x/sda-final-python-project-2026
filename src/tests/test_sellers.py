import pytest
from fastapi import status
from sqlalchemy import select

from src.auth.jwt import get_password_hash
from src.models.books import Book
from src.models.sellers import Seller

API_V1_URL_PREFIX = "/api/v1/seller"
TOKEN_URL = "/api/v1/token/"


# ── Вспомогательные функции ──────────────────────────────────────────────────

async def _create_seller(db_session, email="test@example.com", password="secret") -> Seller:
    seller = Seller(
        first_name="Ivan",
        last_name="Petrov",
        e_mail=email,
        password=get_password_hash(password),
    )
    db_session.add(seller)
    await db_session.commit()
    return seller


# ── POST /seller ─────────────────────────────────────────────────────────────

@pytest.mark.asyncio()
async def test_create_seller(async_client):
    data = {
        "first_name": "Anna",
        "last_name": "Smirnova",
        "e_mail": "anna@example.com",
        "password": "strongpass",
    }
    response = await async_client.post(f"{API_V1_URL_PREFIX}/", json=data)

    assert response.status_code == status.HTTP_201_CREATED

    result = response.json()
    assert result["first_name"] == "Anna"
    assert result["last_name"] == "Smirnova"
    assert result["e_mail"] == "anna@example.com"
    assert "id" in result
    assert "password" not in result  # пароль не должен возвращаться!


# ── GET /seller ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio()
async def test_get_all_sellers(db_session, async_client):
    seller1 = await _create_seller(db_session, email="s1@example.com")
    seller2 = await _create_seller(db_session, email="s2@example.com")

    response = await async_client.get(f"{API_V1_URL_PREFIX}/")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "sellers" in data
    assert len(data["sellers"]) == 3
    # Пароль не должен возвращаться ни в одном из продавцов
    for s in data["sellers"]:
        assert "password" not in s


# ── GET /seller/{seller_id} (требует JWT) ────────────────────────────────────

@pytest.mark.asyncio()
async def test_get_single_seller(db_session, async_client):
    seller = await _create_seller(db_session, email="single@example.com")
    book = Book(title="Test Book", author="Author", year=2024, pages=200, seller_id=seller.id)
    db_session.add(book)
    await db_session.commit()

    response = await async_client.get(f"{API_V1_URL_PREFIX}/{seller.id}")

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert data["id"] == seller.id
    assert data["first_name"] == seller.first_name
    assert "password" not in data
    assert "books" in data
    assert len(data["books"]) == 1
    assert data["books"][0]["title"] == "Test Book"
    assert data["books"][0]["seller_id"] == seller.id


@pytest.mark.asyncio()
async def test_get_single_seller_not_found(async_client):
    response = await async_client.get(f"{API_V1_URL_PREFIX}/999999")
    assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.asyncio()
async def test_get_single_seller_requires_auth(db_session, async_client_real_auth):
    """Эндпоинт должен требовать JWT токен."""
    seller = await _create_seller(db_session, email="auth_test@example.com")

    response = await async_client_real_auth.get(f"{API_V1_URL_PREFIX}/{seller.id}")
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


# ── PUT /seller/{seller_id} ──────────────────────────────────────────────────

@pytest.mark.asyncio()
async def test_update_seller(db_session, async_client):
    seller = await _create_seller(db_session, email="update@example.com")

    data = {"first_name": "Updated", "last_name": "Name", "e_mail": "updated@example.com"}
    response = await async_client.put(f"{API_V1_URL_PREFIX}/{seller.id}", json=data)

    assert response.status_code == status.HTTP_200_OK
    result = response.json()
    assert result["first_name"] == "Updated"
    assert result["last_name"] == "Name"
    assert result["e_mail"] == "updated@example.com"
    assert "password" not in result


@pytest.mark.asyncio()
async def test_update_seller_not_found(async_client):
    data = {"first_name": "X", "last_name": "Y", "e_mail": "x@example.com"}
    response = await async_client.put(f"{API_V1_URL_PREFIX}/999999", json=data)
    assert response.status_code == status.HTTP_404_NOT_FOUND


# ── DELETE /seller/{seller_id} ───────────────────────────────────────────────

@pytest.mark.asyncio()
async def test_delete_seller(db_session, async_client):
    seller = await _create_seller(db_session, email="delete@example.com")
    seller_id = seller.id
    book = Book(title="Book to delete", author="Author", year=2024, pages=100, seller_id=seller_id)
    db_session.add(book)
    await db_session.commit()

    response = await async_client.delete(f"{API_V1_URL_PREFIX}/{seller_id}")
    assert response.status_code == status.HTTP_204_NO_CONTENT

    # Продавец удалён
    db_session.expire_all()
    deleted_seller = await db_session.get(Seller, seller_id)
    assert deleted_seller is None

    # Книги тоже удалены (cascade)
    all_books = await db_session.execute(select(Book).where(Book.seller_id == seller_id))
    assert len(all_books.scalars().all()) == 0


@pytest.mark.asyncio()
async def test_delete_seller_not_found(async_client):
    response = await async_client.delete(f"{API_V1_URL_PREFIX}/999999")
    assert response.status_code == status.HTTP_404_NOT_FOUND


# ── POST /token ──────────────────────────────────────────────────────────────

@pytest.mark.asyncio()
async def test_get_token(db_session, async_client_real_auth):
    seller = await _create_seller(db_session, email="token@example.com", password="mypassword")

    response = await async_client_real_auth.post(TOKEN_URL, json={"email": "token@example.com", "password": "mypassword"})

    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio()
async def test_get_token_wrong_password(db_session, async_client_real_auth):
    await _create_seller(db_session, email="wrong_pass@example.com", password="correct")

    response = await async_client_real_auth.post(TOKEN_URL, json={"email": "wrong_pass@example.com", "password": "wrong"})

    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio()
async def test_get_token_unknown_email(async_client_real_auth):
    response = await async_client_real_auth.post(TOKEN_URL, json={"email": "nobody@example.com", "password": "pass"})
    assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.asyncio()
async def test_protected_endpoint_with_valid_token(db_session, async_client_real_auth):
    """Проверяем, что GET /seller/{id} доступен с валидным токеном."""
    seller = await _create_seller(db_session, email="jwt_ok@example.com", password="pass123")

    # Получаем токен
    token_response = await async_client_real_auth.post(TOKEN_URL, json={"email": "jwt_ok@example.com", "password": "pass123"})
    token = token_response.json()["access_token"]

    # Запрашиваем данные о продавце с токеном
    response = await async_client_real_auth.get(
        f"{API_V1_URL_PREFIX}/{seller.id}",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.json()["id"] == seller.id
