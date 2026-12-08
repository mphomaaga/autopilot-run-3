"""Friend requests and who can see whose top 5."""

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.errors import ApiError
from app.models import Friendship, User
from app.services import favourites
from app.services.favourites import TopDrink


@dataclass(frozen=True)
class FriendView:
    id: int
    username: str
    top: list[TopDrink]


@dataclass(frozen=True)
class RequestView:
    id: int
    username: str


@dataclass(frozen=True)
class FriendsPage:
    friends: list[FriendView]
    incoming: list[RequestView]
    outgoing: list[RequestView]


def _exists_error() -> ApiError:
    return ApiError(
        409, "friendship_exists", "You are already friends, or a request is already open."
    )


def _not_found() -> ApiError:
    return ApiError(404, "friendship_not_found", "That friend request does not exist.")


def _get_for_member(db: DbSession, user: User, friendship_id: int) -> Friendship:
    """The friendship, or 404 if it doesn't exist or the user isn't one of the two people."""
    friendship = db.get(Friendship, friendship_id)
    if friendship is None or user.id not in (friendship.requester_id, friendship.receiver_id):
        raise _not_found()
    return friendship


def _find_between(db: DbSession, a: int, b: int) -> int | None:
    """The id of the friendship between two users, in either direction."""
    return db.scalar(
        select(Friendship.id).where(
            or_(
                (Friendship.requester_id == a) & (Friendship.receiver_id == b),
                (Friendship.requester_id == b) & (Friendship.receiver_id == a),
            )
        )
    )


def send_request(db: DbSession, user: User, username: str) -> RequestView:
    other = db.scalar(select(User).where(User.username_key == username.lower()))
    if other is None:
        raise ApiError(404, "user_not_found", "Nobody has that username.")
    if other.id == user.id:
        raise ApiError(409, "cannot_friend_self", "You cannot send a request to yourself.")
    existing = _find_between(db, user.id, other.id)
    if existing is not None:
        raise _exists_error()
    friendship = Friendship(requester_id=user.id, receiver_id=other.id, status="pending")
    db.add(friendship)
    try:
        db.commit()
    except IntegrityError:
        # A request between the same two people arrived at the same time.
        db.rollback()
        raise _exists_error() from None
    return RequestView(id=friendship.id, username=other.username)


def accept(db: DbSession, user: User, friendship_id: int, now: datetime) -> FriendView:
    friendship = _get_for_member(db, user, friendship_id)
    if friendship.receiver_id != user.id:
        raise ApiError(
            403, "not_receiver", "Only the person who received the request can accept it."
        )
    if friendship.status != "accepted":
        friendship.status = "accepted"
        db.commit()
    requester = db.get(User, friendship.requester_id)
    return FriendView(
        id=friendship.id,
        username=requester.username,
        top=favourites.top_five(db, requester.id, now),
    )


def delete(db: DbSession, user: User, friendship_id: int) -> None:
    """Decline, cancel or remove: all three delete the record."""
    friendship = _get_for_member(db, user, friendship_id)
    db.delete(friendship)
    db.commit()


def list_page(db: DbSession, user: User, now: datetime) -> FriendsPage:
    friendships = db.scalars(
        select(Friendship).where(
            or_(Friendship.requester_id == user.id, Friendship.receiver_id == user.id)
        )
    ).all()
    other_ids = {
        f.receiver_id if f.requester_id == user.id else f.requester_id for f in friendships
    }
    users = {u.id: u for u in db.scalars(select(User).where(User.id.in_(other_ids)))}

    friends: list[tuple[Friendship, User]] = []
    incoming: list[tuple[Friendship, User]] = []
    outgoing: list[tuple[Friendship, User]] = []
    for f in friendships:
        other = users[f.receiver_id if f.requester_id == user.id else f.requester_id]
        if f.status == "accepted":
            friends.append((f, other))
        elif f.receiver_id == user.id:
            incoming.append((f, other))
        else:
            outgoing.append((f, other))

    def by_name(pair: tuple[Friendship, User]) -> tuple[str, int]:
        return (pair[1].username.lower(), pair[1].id)

    return FriendsPage(
        friends=[
            FriendView(f.id, other.username, favourites.top_five(db, other.id, now))
            for f, other in sorted(friends, key=by_name)
        ],
        incoming=[RequestView(f.id, other.username) for f, other in sorted(incoming, key=by_name)],
        outgoing=[RequestView(f.id, other.username) for f, other in sorted(outgoing, key=by_name)],
    )
