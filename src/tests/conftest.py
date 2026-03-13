"""Это модуль с фикстурами для пайтеста.
Фикстуры - это особые функции, которые не надо импортировать явно.
Сам пайтест подтягивает их по имени из файла conftest.py
"""

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from src.configurations.settings import settings
from src.models import books, sellers  # noqa
from src.models.base import BaseModel
from src.models.books import Book  # noqa F401
from src.models.sellers import Seller  # noqa F401

# NullPool — каждая сессия получает отдельный коннект и сразу его закрывает.
# Это исключает ошибку asyncpg "another operation is in progress",
# которая возникает при разделении одного коннекта между тестом и ASGI-хэндлером.
async_test_engine = create_async_engine(
    settings.database_test_url,
    echo=True,
    poolclass=NullPool,
)

async_test_session = async_sessionmaker(async_test_engine, expire_on_commit=False, autoflush=False)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def create_tables() -> None:
    """Create tables in DB."""
    async with async_test_engine.begin() as connection:
        await connection.run_sync(BaseModel.metadata.drop_all)
        await connection.run_sync(BaseModel.metadata.create_all)


@pytest_asyncio.fixture(scope="function", autouse=True)
async def cleanup_tables():
    """Очищает все таблицы после каждого теста."""
    yield
    async with async_test_engine.begin() as conn:
        for table in reversed(BaseModel.metadata.sorted_tables):
            await conn.execute(table.delete())


@pytest_asyncio.fixture(scope="function")
async def db_session():
    async with async_test_session() as session:
        yield session


# Переопределение get_async_session для тестов.
# Каждый запрос получает свою независимую сессию (как в реальном приложении).
@pytest.fixture(scope="function")
def override_get_async_session():
    async def _override_get_async_session():
        session = async_test_session()
        try:
            yield session
            await session.commit()
        except Exception:
            raise
        finally:
            await session.rollback()
            await session.close()

    return _override_get_async_session


@pytest_asyncio.fixture(scope="function")
async def authenticated_seller():
    """Создаёт продавца в БД — нужен для тестов, где мок подставляет seller_id."""
    from src.auth.jwt import get_password_hash

    async with async_test_session() as session:
        seller = Seller(
            first_name="Test",
            last_name="Seller",
            e_mail="authenticated@test.com",
            password=get_password_hash("testpassword"),
        )
        session.add(seller)
        await session.commit()
        return seller


@pytest.fixture(scope="function")
def test_app(override_get_async_session, authenticated_seller):
    from src.auth.jwt import get_current_seller_id
    from src.configurations.database import get_async_session
    from src.main import app

    app.dependency_overrides[get_async_session] = override_get_async_session
    app.dependency_overrides[get_current_seller_id] = lambda: authenticated_seller.id

    yield app

    app.dependency_overrides.clear()


# Фикстура для тестов с реальной JWT-авторизацией (не подменяет get_current_seller_id)
@pytest.fixture(scope="function")
def test_app_real_auth(override_get_async_session):
    from src.configurations.database import get_async_session
    from src.main import app

    app.dependency_overrides[get_async_session] = override_get_async_session

    yield app

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def async_client(test_app):
    transport = httpx.ASGITransport(app=test_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as test_client:
        yield test_client


# Клиент с реальной JWT-авторизацией
@pytest_asyncio.fixture(scope="function")
async def async_client_real_auth(test_app_real_auth):
    transport = httpx.ASGITransport(app=test_app_real_auth)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as test_client:
        yield test_client
