from contextlib import asynccontextmanager
from collections.abc import Callable

from fastapi import FastAPI
import os
from pathlib import Path

from app.api.feed import router as feed_router
from app.api.moderation import router as moderation_router
from app.api.movies import router as movies_router
from app.api.posts import router as posts_router
from app.api.search import router as search_router
from app.db.database import DB_PATH, get_connection, init_db
from app.search.encoder import get_sentence_transformer_encoder
from app.search.movie_repository import MovieLensMovieRepository
from app.search.movie_service import MovieSearchService
from app.search.repository import SQLitePostRepository
from app.search.service import SearchService
from app.services.llm import OpenAICompatibleLLM
from app.services.moderation import (
    ClassifierSpamFilter,
    LLMSpamFilter,
)
from app.services.posts import PostStore


def build_search_service() -> SearchService:
    return SearchService(SQLitePostRepository(), get_sentence_transformer_encoder())


def build_movie_search_service() -> MovieSearchService:
    return MovieSearchService(
        MovieLensMovieRepository(),
        get_sentence_transformer_encoder(),
    )


def create_app(
    search_service_factory: Callable[[], SearchService] = build_search_service,
    database_initializer: Callable[[], None] = init_db,
    movie_search_service_factory: Callable[
        [], MovieSearchService
    ] = build_movie_search_service,
    llm: object | None = None,
    spam_filter: object | None = None,
    classifier_spam_filter: object | None = None,
    llm_spam_filter: object | None = None,
    post_store: object | None = None,
    db_path: Path | str = DB_PATH,
    connection_factory: Callable[[], object] | None = None,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        database_initializer()
        search_service = search_service_factory()
        search_service.build_index()
        app.state.search_service = search_service
        movie_search_service = movie_search_service_factory()
        movie_search_service.build_index()
        app.state.movie_search_service = movie_search_service
        yield

    app = FastAPI(title="InstaKill", lifespan=lifespan)
    app.include_router(feed_router)
    app.include_router(posts_router)
    app.include_router(moderation_router)
    app.include_router(search_router)
    app.include_router(movies_router)

    llm_client = llm if llm is not None else OpenAICompatibleLLM()
    classifier_filter = (
        classifier_spam_filter
        if classifier_spam_filter is not None
        else ClassifierSpamFilter()
    )
    llm_filter = (
        llm_spam_filter
        if llm_spam_filter is not None
        else LLMSpamFilter(llm_client)
    )
    active_filter = spam_filter
    if active_filter is None:
        mode = os.getenv("SPAM_FILTER", "classifier").strip().lower()
        if mode == "llm":
            active_filter = llm_filter
        elif mode == "off":
            active_filter = None
        else:
            active_filter = classifier_filter

    if active_filter is None:
        class OffSpamFilter:
            def check(self, text: str):
                return "unchecked"

        active_filter = OffSpamFilter()

    def default_connection_factory():
        return get_connection(db_path)

    app.state.llm = llm_client
    app.state.classifier_spam_filter = classifier_filter
    app.state.llm_spam_filter = llm_filter
    app.state.post_store = (
        post_store
        if post_store is not None
        else PostStore(
            active_filter,
            connection_factory if connection_factory is not None else default_connection_factory,
        )
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
