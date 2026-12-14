"""Application operations for posts."""

from collections.abc import Callable
from sqlite3 import Connection

from app.db.database import get_connection
from app.domain.models import Post
from app.services.moderation import SpamFilter, normalize_verdict


def build_post(user_id: int, content: str) -> Post:
    """Build a validated post model without persisting it."""
    return Post(user_id=user_id, content=content)


class PostStore:
    def __init__(
        self,
        spam_filter: SpamFilter,
        connection_factory: Callable[[], Connection] = get_connection,
    ) -> None:
        self.spam_filter = spam_filter
        self.connection_factory = connection_factory

    def _status(self, content: str) -> str:
        try:
            result = normalize_verdict(self.spam_filter.check(content))
            return result.verdict
        except Exception:
            return "unchecked"

    def create(self, user_id: int, content: str) -> Post:
        status = self._status(content)
        with self.connection_factory() as connection:
            cursor = connection.execute(
                """
                INSERT INTO post (user_id, content, spam_status)
                VALUES (?, ?, ?)
                """,
                (user_id, content, status),
            )
            row = connection.execute(
                "SELECT id, user_id, content, created_at, spam_status FROM post WHERE id = ?",
                (cursor.lastrowid,),
            ).fetchone()
        return Post(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            content=str(row["content"]),
            created_at=row["created_at"],
            spam_status=str(row["spam_status"]),
        )

    def patch(self, post_id: int, content: str) -> Post | None:
        status = self._status(content)
        with self.connection_factory() as connection:
            row = connection.execute(
                "SELECT id FROM post WHERE id = ?", (post_id,)
            ).fetchone()
            if row is None:
                return None
            connection.execute(
                "UPDATE post SET content = ?, spam_status = ? WHERE id = ?",
                (content, status, post_id),
            )
            row = connection.execute(
                "SELECT id, user_id, content, created_at, spam_status FROM post WHERE id = ?",
                (post_id,),
            ).fetchone()
        return Post(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            content=str(row["content"]),
            created_at=row["created_at"],
            spam_status=str(row["spam_status"]),
        )