"""Structured multi-step coordinator planner and attachment role classifier."""

import json
import logging
import re
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.ai.adk_agents import generate_structured_with_repair, has_adk_credentials

logger = logging.getLogger("aicms.agents.planner")

PlanAction = Literal[
    "create_draft",
    "attach_cover",
    "analyze_media",
    "search_media",
    "search_knowledge",
    "update_metadata",
    "submit_for_approval",
    "publish_article",
    "list_users",
    "get_user",
    "change_user_role",
    "set_user_active",
    "list_pending_approvals",
    "approve_articles",
    "reject_article",
    "chitchat",
    "unsupported",
    "no_match",
    "admin_redirect",
]

RequestType = Literal[
    "write_content",
    "media_task",
    "knowledge_question",
    "admin_query",
    "workflow_action",
    "chitchat",
    "unsupported",
    "no_match",
    "admin_redirect",
]


class RequestClassification(BaseModel):
    request_type: RequestType
    wants_new_article: bool = False
    writing_intent_evidence: Optional[str] = None


class PlannedStep(BaseModel):
    step_id: str
    action: PlanAction
    agent: str
    inputs: Dict[str, Any] = Field(default_factory=dict)
    depends_on: List[str] = Field(default_factory=list)


class ExecutionPlan(BaseModel):
    steps: List[PlannedStep] = Field(default_factory=list)
    notes: Optional[str] = None


_COVER_RE = re.compile(
    r"\b(cover(?:\s+image)?|use\s+as\s+cover|set\s+(?:the\s+)?cover|add\s+(?:the\s+)?cover)\b",
    re.I,
)
_SOURCE_RE = re.compile(r"\b(reference|summarize|source|based\s+on|using\s+this)\b", re.I)
_UNSUPPORTED_RE = re.compile(
    r"\b(tweet|post\s+to\s+x|send\s+email|email\s+it|slack|discord|delete\s+user|remove\s+user|reset\s+password|weather|stock\s+price)\b",
    re.I,
)
_WRITING_INTENT_RE = re.compile(
    r"\b(?:write|draft|compose)\b|\bgenerate\s+(?:an?\s+)?(?:article|post|blog|story|draft)\b|\bcreate\s+(?:an?\s+)?(?:article|post|blog|draft)\b|\bpublish\s+(?:an?\s+)?(?:article|post|blog)\s+about\b",
    re.I,
)
_CHITCHAT_RE = re.compile(
    r"^(?:hi|hello|hey|good\s+(?:morning|afternoon|evening)|thanks|thank\s+you|thx|bye|ok|okay|how\s+are\s+you)[!.? ]*$",
    re.I,
)
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_QUOTED_TASK_RE = re.compile(r"['\"]([^'\"]{2,200})['\"]")


async def classify_request_type(
    task: str,
    attachments: List[Dict[str, Any]],
    *,
    db: Optional[Any] = None,
    user: Optional[Any] = None,
    trace_id: Optional[str] = None,
) -> RequestClassification:
    """First, cheap request-type classifier. Rules/regexes first; LLM only if ambiguous."""
    raw = (task or "").strip()
    unquoted = _QUOTED_TASK_RE.sub(" ", raw)
    low = unquoted.lower().strip()

    if not low or _CHITCHAT_RE.match(low):
        return RequestClassification(request_type="chitchat", wants_new_article=False)

    # 1. Admin operations (rule-based, before any writing/LLM check)
    admin_steps = classify_admin_ops_intent(raw)
    if admin_steps is not None:
        if admin_steps[0].get("action") == "unsupported":
            return RequestClassification(request_type="unsupported", wants_new_article=False)
        return RequestClassification(request_type="admin_query", wants_new_article=False)

    # 2. Unsupported external/off-topic requests
    if _UNSUPPORTED_RE.search(low):
        return RequestClassification(request_type="unsupported", wants_new_article=False)

    # 3. Explicit writing intent (never triggered by topic words alone)
    m_write = _WRITING_INTENT_RE.search(unquoted)
    if m_write:
        return RequestClassification(
            request_type="write_content",
            wants_new_article=True,
            writing_intent_evidence=m_write.group(0),
        )

    # 4. Workflow actions on an existing draft (submit / publish / attach cover)
    if re.search(r"\b(submit|for\s+review|for\s+approval|publish|go\s+live|attach\s+cover|set\s+(?:the\s+)?cover)\b", low):
        return RequestClassification(request_type="workflow_action", wants_new_article=False)

    # 5. Media tasks
    if attachments or any(
        k in low for k in ("find image", "search media", "media library", "find photo", "analyze image", "ocr")
    ):
        return RequestClassification(request_type="media_task", wants_new_article=False)

    # 6. Knowledge questions
    if any(
        k in low
        for k in (
            "search knowledge",
            "search our knowledge",
            "knowledge base",
            "search docs",
            "search my documents",
            "search documents",
            "according to",
        )
    ):
        return RequestClassification(request_type="knowledge_question", wants_new_article=False)

    # 7. Ambiguous fallback: only use structured LLM classification if online & multi-word
    if has_adk_credentials() and len(low.split()) >= 4:
        try:
            parsed, _, _ = await generate_structured_with_repair(
                name="request_classifier_agent",
                instruction=(
                    "Classify the user's CMS request into request_type: "
                    "write_content, media_task, knowledge_question, admin_query, workflow_action, chitchat, unsupported, or no_match. "
                    "Set wants_new_article=true ONLY if the user explicitly asks to write, draft, compose, or generate a new article. "
                    "Topic words alone (like users, roles, governance) NEVER mean write_content."
                ),
                prompt=f"User message: {unquoted}",
                output_schema=RequestClassification,
                temperature=0.0,
                max_output_tokens=150,
                timeout=4.0,
                feature="coordinator",
                db=db,
                user=user,
                trace_id=trace_id,
            )
            if parsed:
                if parsed.request_type == "write_content" and not parsed.wants_new_article:
                    return RequestClassification(request_type="no_match", wants_new_article=False)
                if parsed.request_type == "write_content":
                    ev = (parsed.writing_intent_evidence or "").strip()
                    if not ev or ev.lower() not in low:
                        return RequestClassification(request_type="no_match", wants_new_article=False)
                return parsed
        except Exception as exc:
            logger.debug("LLM request classifier skipped: %s", exc)

    return RequestClassification(request_type="no_match", wants_new_article=False)


def classify_admin_ops_intent(task: str) -> Optional[List[Dict[str, Any]]]:
    """Rule-based admin-ops classifier (runs before any LLM call).

    Returns a list of plan steps if the task is an admin-ops request, or None.
    """
    raw = (task or "").strip()
    low = raw.lower()
    if not low:
        return None

    m_unsup = _UNSUPPORTED_RE.search(low)
    if m_unsup and any(k in low for k in ("delete user", "remove user", "reset password")):
        return [
            {
                "step_id": "step_1",
                "action": "unsupported",
                "agent": "admin_operations_agent",
                "inputs": {"requested": m_unsup.group(0)},
                "depends_on": [],
                "status": "pending",
            }
        ]

    emails = _EMAIL_RE.findall(raw)
    quoted = [m.group(1).strip() for m in _QUOTED_TASK_RE.finditer(raw)]

    # 1. List users / editors / authors / inactive
    if re.search(
        r"\b(list|show|give|get|all)\b.*\b(users?|editors?|authors?)\b|\bwho\s+(?:is|are)\s+(?:the\s+|an?\s+)?(?:editors?|authors?|admins?)\b|\busers?\s+and\s+(?:their\s+)?roles?\b",
        low,
    ) and not re.search(r"\b(make|change|promote|demote|set|activate|deactivate|delete)\b", low):
        role_filter: Optional[str] = None
        active_filter: Optional[bool] = None
        if re.search(r"\beditors?\b", low) and not re.search(r"\busers?\b", low):
            role_filter = "editor"
        elif re.search(r"\bauthors?\b", low) and not re.search(r"\busers?\b", low):
            role_filter = "user"
        if re.search(r"\binactive\b", low):
            active_filter = False
        elif re.search(r"\bactive\b", low) and "inactive" not in low:
            active_filter = True
        return [
            {
                "step_id": "step_1",
                "action": "list_users",
                "agent": "admin_operations_agent",
                "inputs": {"role": role_filter, "active": active_filter, "limit": 50},
                "depends_on": [],
                "status": "pending",
            }
        ]

    # 2. Get single user details / role history
    if re.search(r"\b(get|inspect|show|details?\s+(?:for|of)|role\s+history\s+(?:for|of))\s+user\b", low) or (
        emails and re.search(r"\b(role\s+history|user\s+info|details|about)\b", low)
    ):
        target = emails[0] if emails else (quoted[0] if quoted else raw.split()[-1])
        return [
            {
                "step_id": "step_1",
                "action": "get_user",
                "agent": "admin_operations_agent",
                "inputs": {"user_id_or_email": target},
                "depends_on": [],
                "status": "pending",
            }
        ]

    # 3. Change user role (make X an editor / author / admin, promote, demote, change role of X)
    m_role = re.search(
        r"\b(make|promote|demote|change\s+role(?:\s+of)?|set\s+role(?:\s+of)?)\b",
        low,
    )
    if m_role and (
        emails
        or re.search(r"\b(editor|author|user|admin|everyone)\b", low)
    ):
        new_role = "editor"
        if re.search(r"\badmin\b", low) and not re.search(r"\bas\s+admin\b", low):
            new_role = "admin"
        elif re.search(r"\b(author|regular\s+user|to\s+user)\b", low):
            new_role = "user"

        if re.search(r"\beveryone\b|\ball\s+users\b", low):
            return [
                {
                    "step_id": "step_1",
                    "action": "list_users",
                    "agent": "admin_operations_agent",
                    "inputs": {"limit": 50},
                    "depends_on": [],
                    "status": "pending",
                },
                {
                    "step_id": "step_2",
                    "action": "change_user_role",
                    "agent": "admin_operations_agent",
                    "inputs": {"bulk_from_list": True, "new_role": new_role},
                    "depends_on": ["step_1"],
                    "status": "pending",
                },
            ]

        target_val: Optional[str] = emails[0] if emails else (quoted[0] if quoted else None)
        if not target_val:
            m_name = re.search(
                r"(?:make|promote|demote|change\s+role\s+of|set\s+role\s+of)\s+([a-zA-Z0-9 ._\-]+?)\s+(?:an?\s+|to\s+)(?:editor|author|user|admin)\b",
                raw,
                re.I,
            )
            if m_name:
                target_val = m_name.group(1).strip()
        if not target_val:
            target_val = "me" if re.search(r"\bme\b", low) else ""

        return [
            {
                "step_id": "step_1",
                "action": "get_user",
                "agent": "admin_operations_agent",
                "inputs": {"user_id_or_email": target_val},
                "depends_on": [],
                "status": "pending",
            },
            {
                "step_id": "step_2",
                "action": "change_user_role",
                "agent": "admin_operations_agent",
                "inputs": {"user_id_or_email": target_val, "new_role": new_role},
                "depends_on": ["step_1"],
                "status": "pending",
            },
        ]

    # 4. Activate / Deactivate user
    if re.search(r"\b(deactivate|activate|disable|enable)\s+(?:user|account)?", low):
        active_flag = not bool(re.search(r"\b(deactivate|disable)\b", low))
        target_val = emails[0] if emails else (quoted[0] if quoted else "")
        if not target_val:
            m_name = re.search(
                r"(?:deactivate|activate|disable|enable)\s+(?:user\s+|account\s+)?([a-zA-Z0-9 ._\-@]+)",
                raw,
                re.I,
            )
            if m_name:
                target_val = m_name.group(1).strip()
        return [
            {
                "step_id": "step_1",
                "action": "set_user_active",
                "agent": "admin_operations_agent",
                "inputs": {"user_id_or_email": target_val, "active": active_flag},
                "depends_on": [],
                "status": "pending",
            }
        ]

    # 5. List pending approvals
    if re.search(r"\b(pending\s+approvals?|approval\s+queue|show\s+approvals?|list\s+approvals?|articles?\s+pending\s+review)\b", low) and not re.search(
        r"\bapprove\b|\breject\b", low
    ):
        return [
            {
                "step_id": "step_1",
                "action": "list_pending_approvals",
                "agent": "admin_operations_agent",
                "inputs": {},
                "depends_on": [],
                "status": "pending",
            }
        ]

    # 6. Reject article
    if re.search(r"\breject\b", low):
        reason = ""
        m_reason = re.search(r"\b(?:because|reason\s*:?|due\s+to)\s+(.+)$", raw, re.I)
        if m_reason:
            reason = m_reason.group(1).strip().strip("'\"")
        title_q = quoted[0] if quoted else None
        m_uuid = re.search(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", raw, re.I)
        return [
            {
                "step_id": "step_1",
                "action": "reject_article",
                "agent": "admin_operations_agent",
                "inputs": {
                    "content_id": m_uuid.group(0) if m_uuid else None,
                    "title_query": title_q,
                    "reason": reason,
                },
                "depends_on": [],
                "status": "pending",
            }
        ]

    # 7. Approve article(s)
    if re.search(r"\bapprove\b", low):
        title_q = quoted[0] if quoted else None
        author_q = None
        m_by = re.search(r"\bby\s+([a-zA-Z0-9 ._\-@]+)$", raw, re.I)
        if m_by:
            author_q = m_by.group(1).strip().strip("'\"")
        m_uuid = re.search(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", raw, re.I)
        steps_out: List[Dict[str, Any]] = []
        if author_q or re.search(r"\ball\s+pending\b", low):
            steps_out.append(
                {
                    "step_id": "step_1",
                    "action": "list_pending_approvals",
                    "agent": "admin_operations_agent",
                    "inputs": {"author_query": author_q},
                    "depends_on": [],
                    "status": "pending",
                }
            )
            steps_out.append(
                {
                    "step_id": "step_2",
                    "action": "approve_articles",
                    "agent": "admin_operations_agent",
                    "inputs": {
                        "content_ids": [m_uuid.group(0)] if m_uuid else [],
                        "title_query": title_q,
                        "author_query": author_q,
                    },
                    "depends_on": ["step_1"],
                    "status": "pending",
                }
            )
        else:
            steps_out.append(
                {
                    "step_id": "step_1",
                    "action": "approve_articles",
                    "agent": "admin_operations_agent",
                    "inputs": {
                        "content_ids": [m_uuid.group(0)] if m_uuid else [],
                        "title_query": title_q,
                        "author_query": author_q,
                    },
                    "depends_on": [],
                    "status": "pending",
                }
            )
        return steps_out

    return None


def classify_attachments(
    task: str, attachments: List[Dict[str, Any]]
) -> Dict[str, List[Dict[str, Any]]]:
    """Classify each attached file strictly from the user's typed task text.

    Never inspects OCR or image text for instructions.
    """
    low = (task or "").lower()
    has_cover_mention = bool(_COVER_RE.search(low))
    has_source_mention = bool(_SOURCE_RE.search(low))

    cover_files: List[Dict[str, Any]] = []
    source_files: List[Dict[str, Any]] = []
    analyze_files: List[Dict[str, Any]] = []

    images = [a for a in attachments if a.get("kind") == "image"]
    for a in attachments:
        if a.get("kind") == "image":
            if has_cover_mention and not cover_files:
                cover_files.append(a)
            elif len(images) == 1 and has_cover_mention:
                cover_files.append(a)
            elif has_source_mention:
                source_files.append(a)
            else:
                analyze_files.append(a)
        else:
            source_files.append(a)

    return {
        "cover": cover_files,
        "source": source_files,
        "analyze": analyze_files,
    }


def build_deterministic_plan(
    task: str,
    requested_agent: Optional[str],
    attachments: List[Dict[str, Any]],
    *,
    wants_write: bool,
    wants_submit: bool,
    wants_publish: bool,
    wants_approve: bool,
    target_id: Optional[str] = None,
    target_title: Optional[str] = None,
    request_type: Optional[RequestType] = None,
    writing_intent_evidence: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Build an ordered dependency-linked plan detecting every verb in the user's task."""
    low = (task or "").lower()
    roles = classify_attachments(task, attachments)
    steps: List[Dict[str, Any]] = []
    idx = 1

    def _next_id() -> str:
        nonlocal idx
        sid = f"step_{idx}"
        idx += 1
        return sid

    has_media_search = any(
        k in low for k in ("find image", "search media", "media library", "find photo")
    )
    has_kb_search = any(
        k in low for k in ("search knowledge", "search our knowledge", "knowledge base", "search docs")
    )
    wants_analyze_only = (
        bool(roles["analyze"])
        and not wants_submit
        and not wants_publish
        and not wants_approve
        and not re.search(r"\b(write|draft|create|generate|compose)\b", low)
    )

    # General coordinator never handles admin operations
    if request_type == "admin_query":
        return [
            {
                "step_id": _next_id(),
                "action": "admin_redirect",
                "agent": "workflow_coordinator_agent",
                "inputs": {},
                "depends_on": [],
                "status": "pending",
            }
        ]

    # Admin-ops rule-based classifier runs BEFORE any editorial/LLM fallback
    admin_steps = classify_admin_ops_intent(task)
    if admin_steps is not None:
        return [
            {
                "step_id": _next_id(),
                "action": "admin_redirect",
                "agent": "workflow_coordinator_agent",
                "inputs": {},
                "depends_on": [],
                "status": "pending",
            }
        ]

    if requested_agent == "media_intelligence_agent" and not wants_write and not wants_submit:
        if attachments:
            steps.append(
                {
                    "step_id": _next_id(),
                    "action": "analyze_media",
                    "agent": "media_intelligence_agent",
                    "inputs": {"media_ids": [a["id"] for a in attachments]},
                    "depends_on": [],
                    "status": "pending",
                }
            )
        else:
            steps.append(
                {
                    "step_id": _next_id(),
                    "action": "search_media",
                    "agent": "media_intelligence_agent",
                    "inputs": {"query": task},
                    "depends_on": [],
                    "status": "pending",
                }
            )
        return steps

    if requested_agent == "content_knowledge_agent" and not wants_write and not wants_submit:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "search_knowledge",
                "agent": "content_knowledge_agent",
                "inputs": {"query": task},
                "depends_on": [],
                "status": "pending",
            }
        )
        return steps

    if wants_approve:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "approve_articles",
                "agent": "content_intelligence_agent",
                "inputs": {"content_ids": [target_id] if target_id else []},
                "depends_on": [],
                "status": "pending",
            }
        )
        return steps

    if wants_analyze_only:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "analyze_media",
                "agent": "media_intelligence_agent",
                "inputs": {"media_ids": [a["id"] for a in roles["analyze"]]},
                "depends_on": [],
                "status": "pending",
            }
        )
        return steps

    if has_media_search and not wants_write and not wants_submit and not wants_publish:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "search_media",
                "agent": "media_intelligence_agent",
                "inputs": {"query": task},
                "depends_on": [],
                "status": "pending",
            }
        )
        return steps

    if has_kb_search and not wants_write and not wants_submit and not wants_publish:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "search_knowledge",
                "agent": "content_knowledge_agent",
                "inputs": {"query": task},
                "depends_on": [],
                "status": "pending",
            }
        )
        return steps

    # Multi-step editorial workflow
    analyze_step_id: Optional[str] = None
    if roles["cover"] or roles["source"] or roles["analyze"]:
        all_to_analyze = [
            a["id"]
            for a in (roles["cover"] + roles["source"] + roles["analyze"])
            if a.get("analysis_status") != "done"
        ]
        if all_to_analyze:
            analyze_step_id = _next_id()
            steps.append(
                {
                    "step_id": analyze_step_id,
                    "action": "analyze_media",
                    "agent": "media_intelligence_agent",
                    "inputs": {"media_ids": all_to_analyze},
                    "depends_on": [],
                    "status": "pending",
                }
            )

    if request_type == "chitchat":
        return [
            {
                "step_id": _next_id(),
                "action": "chitchat",
                "agent": "workflow_coordinator_agent",
                "inputs": {},
                "depends_on": [],
                "status": "pending",
            }
        ]
    if request_type == "unsupported":
        m_unsup = _UNSUPPORTED_RE.search(low)
        return [
            {
                "step_id": _next_id(),
                "action": "unsupported",
                "agent": "workflow_coordinator_agent",
                "inputs": {"requested": m_unsup.group(0) if m_unsup else task[:80]},
                "depends_on": [],
                "status": "pending",
            }
        ]
    if request_type == "no_match":
        return [
            {
                "step_id": _next_id(),
                "action": "no_match",
                "agent": "workflow_coordinator_agent",
                "inputs": {"task": task},
                "depends_on": [],
                "status": "pending",
            }
        ]
    if request_type == "knowledge_question":
        return [
            {
                "step_id": _next_id(),
                "action": "search_knowledge",
                "agent": "content_knowledge_agent",
                "inputs": {"query": task},
                "depends_on": [],
                "status": "pending",
            }
        ]

    draft_step_id: Optional[str] = None
    allow_write = (request_type == "write_content") or (request_type is None and wants_write)
    if allow_write and wants_write:
        draft_step_id = _next_id()
        steps.append(
            {
                "step_id": draft_step_id,
                "action": "create_draft",
                "agent": "content_intelligence_agent",
                "inputs": {
                    "topic": task,
                    "writing_intent_evidence": writing_intent_evidence or "",
                    "source_task": task,
                },
                "depends_on": [analyze_step_id] if analyze_step_id else [],
                "status": "pending",
            }
        )

    cover_step_id: Optional[str] = None
    if roles["cover"]:
        cover_step_id = _next_id()
        deps = [d for d in (draft_step_id, analyze_step_id) if d]
        steps.append(
            {
                "step_id": cover_step_id,
                "action": "attach_cover",
                "agent": "content_intelligence_agent",
                "inputs": {
                    "media_id": roles["cover"][0]["id"],
                    "target_id": target_id,
                    "target_title": target_title,
                },
                "depends_on": deps,
                "status": "pending",
            }
        )
    elif _COVER_RE.search(low) and not roles["cover"]:
        # User asked to add a cover image, but no image was attached
        cover_step_id = _next_id()
        steps.append(
            {
                "step_id": cover_step_id,
                "action": "attach_cover",
                "agent": "content_intelligence_agent",
                "inputs": {"media_id": None},
                "depends_on": [draft_step_id] if draft_step_id else [],
                "status": "pending",
            }
        )

    if wants_submit or (wants_publish and wants_write):
        deps = [d for d in (cover_step_id or draft_step_id,) if d]
        steps.append(
            {
                "step_id": _next_id(),
                "action": "submit_for_approval",
                "agent": "content_intelligence_agent",
                "inputs": {
                    "publish_when_approved": wants_publish,
                    "target_id": target_id,
                    "target_title": target_title,
                },
                "depends_on": deps,
                "status": "pending",
            }
        )
    elif wants_publish:
        deps = [d for d in (cover_step_id,) if d]
        steps.append(
            {
                "step_id": _next_id(),
                "action": "publish_article",
                "agent": "content_intelligence_agent",
                "inputs": {"target_id": target_id, "target_title": target_title},
                "depends_on": deps,
                "status": "pending",
            }
        )

    m_unsup = _UNSUPPORTED_RE.search(low)
    if m_unsup:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "unsupported",
                "agent": "workflow_coordinator_agent",
                "inputs": {"requested": m_unsup.group(0)},
                "depends_on": [],
                "status": "pending",
            }
        )

    if not steps:
        steps.append(
            {
                "step_id": _next_id(),
                "action": "no_match",
                "agent": "workflow_coordinator_agent",
                "inputs": {"task": task},
                "depends_on": [],
                "status": "pending",
            }
        )
    return steps


async def build_execution_plan(
    task: str,
    requested_agent: Optional[str],
    attachments: List[Dict[str, Any]],
    *,
    wants_write: bool,
    wants_submit: bool,
    wants_publish: bool,
    wants_approve: bool,
    target_id: Optional[str] = None,
    target_title: Optional[str] = None,
    request_type: Optional[RequestType] = None,
    writing_intent_evidence: Optional[str] = None,
    db: Optional[Any] = None,
    user: Optional[Any] = None,
    trace_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Produce a structured multi-step plan strictly locked to the classified request_type."""
    return build_deterministic_plan(
        task,
        requested_agent,
        attachments,
        wants_write=wants_write,
        wants_submit=wants_submit,
        wants_publish=wants_publish,
        wants_approve=wants_approve,
        target_id=target_id,
        target_title=target_title,
        request_type=request_type,
        writing_intent_evidence=writing_intent_evidence,
    )
