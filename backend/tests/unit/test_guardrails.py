from app.agents.guardrails import is_tool_allowed


def test_agent_allowlist_forbids_publish_and_delete():
    assert is_tool_allowed("content_agent", "create_draft") is True
    assert is_tool_allowed("content_agent", "publish_content") is False
    assert is_tool_allowed("content_agent", "delete_content") is False
    assert is_tool_allowed("workflow_coordinator", "submit_for_approval") is True
    assert is_tool_allowed("workflow_coordinator", "publish_content") is False
    assert is_tool_allowed("knowledge_agent", "search_knowledge") is True
    assert is_tool_allowed("knowledge_agent", "create_draft") is False
