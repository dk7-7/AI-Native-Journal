"""Agent registry and Google ADK Workflow Coordinator with 3 specialist sub-agents."""

from dataclasses import dataclass
from typing import List

from google.adk.agents import Agent

from app.agents.knowledge_agent import KNOWLEDGE_AGENT_INSTRUCTION
from app.agents.media_agent import media_intelligence_agent
from app.core.config import get_settings

settings = get_settings()


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    display_name: str
    description: str
    capabilities: List[str]
    allowed_tools: List[str]
    allowed_roles: List[str]
    status: str = "active"


AGENT_REGISTRY: List[AgentDefinition] = [
    AgentDefinition(
        name="workflow_coordinator_agent",
        display_name="Workflow Coordinator",
        description="Classifies user requests, selects the right specialist agent or tool, and orchestrates multi-step draft & research workflows.",
        capabilities=[
            "Drafts created automatically; submit/publish only after confirmation",
            "Multi-step research-to-draft orchestration",
            "Editors still approve every article",
        ],
        allowed_tools=[
            "search_articles",
            "get_article",
            "find_related_articles",
            "create_draft",
            "attach_cover",
            "update_metadata",
            "submit_for_approval",
            "publish_article",
            "search_knowledge",
            "get_document_info",
            "search_media",
        ],
        allowed_roles=["user", "editor", "admin"],
    ),
    AgentDefinition(
        name="content_intelligence_agent",
        display_name="Content Intelligence",
        description="Generates structured article drafts, summaries, tags, and metadata suggestions for human review.",
        capabilities=[
            "Article drafting (draft status only)",
            "Confirmation-gated submit & publish",
            "Summary & tag metadata suggestions",
        ],
        allowed_tools=[
            "search_articles",
            "get_article",
            "find_related_articles",
            "create_draft",
            "attach_cover",
            "update_metadata",
            "submit_for_approval",
            "publish_article",
        ],
        allowed_roles=["user", "editor", "admin"],
    ),
    AgentDefinition(
        name="media_intelligence_agent",
        display_name="Media Intelligence",
        description="Analyzes images and scanned documents, extracts OCR text and dominant colors, and searches media assets.",
        capabilities=[
            "Multimodal image tagging & description",
            "OCR text extraction",
            "Hybrid visual + text media search",
        ],
        allowed_tools=["analyze_image", "get_media_info", "search_media", "suggest_metadata"],
        allowed_roles=["user", "editor", "admin"],
    ),
    AgentDefinition(
        name="content_knowledge_agent",
        display_name="Content Knowledge",
        description="Searches uploaded documents and published articles via hybrid RAG and answers with grounded citations.",
        capabilities=[
            "Hybrid pgvector + tsvector RAG search",
            "Page-level citation grounding",
            "Document metadata lookup",
        ],
        allowed_tools=["search_knowledge", "get_document_info", "search_articles"],
        allowed_roles=["user", "editor", "admin"],
    ),
]


def get_agent_definition(name: str) -> AgentDefinition:
    for a in AGENT_REGISTRY:
        if a.name == name:
            return a
    return AGENT_REGISTRY[0]


def _build_content_intelligence_agent() -> Agent:
    return Agent(
        name="content_intelligence_agent",
        model=settings.GEMINI_MODEL,
        description="Drafts articles and suggests metadata (summary, tags, category) without ever publishing or deleting.",
        instruction=(
            "You are the Content Intelligence Agent for AI-Native Journal. "
            "Draft high-clarity editorial articles and suggest metadata. "
            "Allowed article categories are Technology, Artificial Intelligence, Design, Architecture, and Others. "
            "Choose Others when no category clearly fits or category confidence is below 0.6. "
            "You may ONLY create drafts and update metadata on the user's own drafts. Never publish, approve, or delete."
        ),
    )


content_intelligence_agent = _build_content_intelligence_agent()
adk_knowledge_agent = Agent(
    name="content_knowledge_agent",
    model=settings.GEMINI_MODEL,
    description="Searches uploaded documents and published articles via hybrid RAG with grounded citations.",
    instruction=KNOWLEDGE_AGENT_INSTRUCTION,
)


def build_workflow_coordinator_agent() -> Agent:
    return Agent(
        name="workflow_coordinator_agent",
        model=settings.GEMINI_MODEL,
        description=(
            "Parent coordinator that classifies CMS requests and delegates to Content Intelligence, "
            "Media Intelligence, or Content Knowledge specialists."
        ),
        instruction=(
            "You are the Workflow Coordinator for AI-Native Journal. "
            "Classify the request, delegate to the appropriate specialist, and return a clear plan and result. "
            "NEVER publish, approve, or delete any content; drafts always require human review."
        ),
        sub_agents=[
            content_intelligence_agent,
            media_intelligence_agent,
            adk_knowledge_agent,
        ],
    )


workflow_coordinator_agent = build_workflow_coordinator_agent()
