from pydantic import BaseModel

from .books import ReturnedBook

__all__ = [
    "IncomingSeller",
    "ReturnedSeller",
    "ReturnedSellerWithBooks",
    "ReturnedAllSellers",
    "UpdateSeller",
]


class BaseSeller(BaseModel):
    first_name: str
    last_name: str
    e_mail: str


class IncomingSeller(BaseSeller):
    password: str


class ReturnedSeller(BaseSeller):
    id: int

    model_config = {"from_attributes": True}


class ReturnedSellerWithBooks(ReturnedSeller):
    books: list[ReturnedBook] = []


class ReturnedAllSellers(BaseModel):
    sellers: list[ReturnedSeller]


class UpdateSeller(BaseModel):
    first_name: str
    last_name: str
    e_mail: str
