from typing import Any, Dict, List, Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.tools.knowledge_tools import answer_with_rag_tool, search_knowledge
from app.db.models.user import User

KNOWLEDGE_AGENT_INSTRUCTION = (
    "Always call search_knowledge before answering factual questions. "
    "Answer only from the returned chunks, cite them, and state clearly when "
    "the knowledge base does not contain the answer."
)


class ContentKnowledgeAgent:
    """Read-only Content Knowledge Agent backed by KnowledgeService."""

    name = "content_knowledge_agent"
    instruction = KNOWLEDGE_AGENT_INSTRUCTION

    async def answer(
        self,
        db: AsyncSession,
        user: User,
        question: str,
        document_ids: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        return await answer_with_rag_tool(
            db=db, user=user, question=question, document_ids=document_ids
        )

    async def search(
        self,
        db: AsyncSession,
        user: User,
        query: str,
        document_ids: Optional[List[str]] = None,
        k: int = 5,
    ) -> List[Dict[str, Any]]:
        return await search_knowledge(
            db=db, user=user, query=query, document_ids=document_ids, k=k
        )


content_knowledge_agent = ContentKnowledgeAgent()
