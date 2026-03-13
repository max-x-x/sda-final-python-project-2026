__all__ = ["SellerService"]

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.auth.jwt import get_password_hash
from src.models.books import Book
from src.models.sellers import Seller
from src.schemas.sellers import IncomingSeller, UpdateSeller


class SellerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def add_seller(self, seller: IncomingSeller) -> Seller:
        new_seller = Seller(
            first_name=seller.first_name,
            last_name=seller.last_name,
            e_mail=seller.e_mail,
            password=get_password_hash(seller.password),
        )
        self.session.add(new_seller)
        await self.session.flush()
        return new_seller

    async def get_all_sellers(self) -> list[Seller]:
        query = select(Seller)
        result = await self.session.execute(query)
        return result.scalars().all()

    async def get_single_seller(self, seller_id: int) -> Seller | None:
        query = select(Seller).where(Seller.id == seller_id).options(selectinload(Seller.books))
        result = await self.session.execute(query)
        return result.scalar_one_or_none()

    async def update_seller(self, seller_id: int, data: UpdateSeller) -> Seller | None:
        if seller := await self.session.get(Seller, seller_id):
            seller.first_name = data.first_name
            seller.last_name = data.last_name
            seller.e_mail = data.e_mail
            await self.session.flush()
            return seller
        return None

    async def delete_seller(self, seller_id: int) -> bool:
        seller = await self.session.get(Seller, seller_id)
        if seller:
            await self.session.delete(seller)
            return True
        return False

    async def get_seller_by_email(self, email: str) -> Seller | None:
        query = select(Seller).where(Seller.e_mail == email)
        result = await self.session.execute(query)
        return result.scalar_one_or_none()
