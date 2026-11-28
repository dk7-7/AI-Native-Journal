"""Reindex all uploaded documents and published articles with heading-aware/contextual chunks."""

import asyncio
from sqlalchemy import select

from app.ai.cache import bump_corpus_version
from app.db.models.content import Content, ContentStatus
from app.db.models.document import Document
from app.db.session import async_session_factory
from app.services.knowledge_service import KnowledgeService


async def reindex_all() -> None:
    async with async_session_factory() as db:
        ks = KnowledgeService(db)

        uploads = (
            await db.execute(select(Document).where(Document.source_type == "upload"))
        ).scalars().all()
        for doc in uploads:
            print(f"Reindexing upload: {doc.title} ({doc.id})")
            await ks.index_document(doc.id)

        articles = (
            await db.execute(
                select(Content).where(
                    Content.status == ContentStatus.PUBLISHED,
                    Content.is_deleted.is_(False),
                )
            )
        ).scalars().all()
        for art in articles:
            print(f"Reindexing article: {art.title} ({art.slug})")
            await ks.index_published_article(art)
        await db.commit()
        bump_corpus_version()
        print(f"Done: {len(uploads)} uploads, {len(articles)} articles reindexed.")


if __name__ == "__main__":
    asyncio.run(reindex_all())
