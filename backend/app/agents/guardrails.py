from typing import Dict, Set

AGENT_TOOL_ALLOWLIST: Dict[str, Set[str]] = {
    "content_agent": {"get_content", "create_draft", "update_draft", "suggest_metadata"},
    "media_agent": {"get_media", "save_media_metadata"},
    "knowledge_agent": {"search_knowledge", "search_content"},
    "workflow_coordinator": {"submit_for_approval", "get_workflow_status"},
}

FORBIDDEN_TOOLS: Set[str] = {"publish_content", "delete_content", "delete_media"}


def is_tool_allowed(agent_name: str, tool_name: str) -> bool:
    if tool_name in FORBIDDEN_TOOLS:
        return False
    allowed = AGENT_TOOL_ALLOWLIST.get(agent_name, set())
    return tool_name in allowed
