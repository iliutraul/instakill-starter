from typing import Annotated
from datetime import datetime

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

router = APIRouter()


class CreatePostRequest(BaseModel):
    user_id: int = Field(ge=1)
    content: str = Field(min_length=1)


class PatchPostRequest(BaseModel):
    content: str = Field(min_length=1)


class PostResponse(BaseModel):
    id: int
    user_id: int
    content: str
    created_at: datetime | None = None
    spam_status: str


@router.post("/posts", response_model=PostResponse)
def create_post(payload: CreatePostRequest, request: Request) -> PostResponse:
    try:
        post = request.app.state.post_store.create(payload.user_id, payload.content)
    except Exception as exc:
        raise HTTPException(status_code=500, detail="post could not be created") from exc
    return PostResponse.model_validate(post, from_attributes=True)


@router.patch("/posts/{post_id}", response_model=PostResponse)
def patch_post(post_id: int, payload: PatchPostRequest, request: Request) -> PostResponse:
    post = request.app.state.post_store.patch(post_id, payload.content)
    if post is None:
        raise HTTPException(status_code=404, detail="post not found")
    return PostResponse.model_validate(post, from_attributes=True)
