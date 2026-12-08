from datetime import datetime

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DbSession

from app.api.deps import get_current_user
from app.api.favourites import TopDrinkOut, top_out
from app.clock import get_now
from app.db import get_db
from app.models import User
from app.services import friends

router = APIRouter(tags=["friends"])


class FriendRequestIn(BaseModel):
    username: str = Field(min_length=1, max_length=128)


class FriendRequestOut(BaseModel):
    id: int
    username: str


class FriendOut(BaseModel):
    id: int
    username: str
    top: list[TopDrinkOut]


class FriendsPageOut(BaseModel):
    friends: list[FriendOut]
    incoming: list[FriendRequestOut]
    outgoing: list[FriendRequestOut]


def _friend_out(view: friends.FriendView) -> FriendOut:
    return FriendOut(id=view.id, username=view.username, top=top_out(view.top))


@router.get("/friends", response_model=FriendsPageOut)
def list_friends(
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> FriendsPageOut:
    page = friends.list_page(db, user, now)
    return FriendsPageOut(
        friends=[_friend_out(f) for f in page.friends],
        incoming=[FriendRequestOut(id=r.id, username=r.username) for r in page.incoming],
        outgoing=[FriendRequestOut(id=r.id, username=r.username) for r in page.outgoing],
    )


@router.post("/friends", status_code=201, response_model=FriendRequestOut)
def send_friend_request(
    body: FriendRequestIn,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
) -> FriendRequestOut:
    view = friends.send_request(db, user, body.username)
    return FriendRequestOut(id=view.id, username=view.username)


@router.post("/friends/{friendship_id}/accept", response_model=FriendOut)
def accept_friend_request(
    friendship_id: int,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
    now: datetime = Depends(get_now),
) -> FriendOut:
    return _friend_out(friends.accept(db, user, friendship_id, now))


@router.delete("/friends/{friendship_id}", status_code=204)
def delete_friendship(
    friendship_id: int,
    user: User = Depends(get_current_user),
    db: DbSession = Depends(get_db),
) -> Response:
    friends.delete(db, user, friendship_id)
    return Response(status_code=204)
