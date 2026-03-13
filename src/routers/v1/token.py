from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.jwt import create_access_token, verify_password
from src.configurations.database import get_async_session
from src.services import SellerService

token_router = APIRouter(prefix="/token", tags=["auth"])

DBSession = Annotated[AsyncSession, Depends(get_async_session)]


class TokenRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


@token_router.post("/", response_model=TokenResponse)
async def get_token(credentials: TokenRequest, session: DBSession):
    seller = await SellerService(session).get_seller_by_email(credentials.email)
    if not seller or not verify_password(credentials.password, seller.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    token = create_access_token({"sub": str(seller.id), "email": seller.e_mail})
    return TokenResponse(access_token=token)
