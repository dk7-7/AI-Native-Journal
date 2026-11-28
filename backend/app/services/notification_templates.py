from typing import Any, Dict, Tuple

NOTIFICATION_CATEGORIES = ("review", "publishing", "account", "documents")

EVENT_TO_CATEGORY: Dict[str, str] = {
    "article_submitted": "review",
    "article_approved": "publishing",
    "article_approved_publish_ready": "publishing",
    "article_rejected": "publishing",
    "article_published": "publishing",
    "article_unpublished": "publishing",
    "article_reset": "publishing",
    "cover_alt_missing": "publishing",
    "role_changed": "account",
    "account_status_changed": "account",
    "welcome": "account",
    "document_indexed": "documents",
    "document_failed": "documents",
}

CATEGORY_META: Dict[str, Dict[str, Any]] = {
    "review": {
        "label": "Review activity",
        "description": "New article submissions waiting in the editorial queue.",
        "roles": ("editor", "admin"),
    },
    "publishing": {
        "label": "Publishing & approvals",
        "description": "Approval decisions, rejection notes, and publishing status updates.",
        "roles": ("user", "editor", "admin"),
    },
    "account": {
        "label": "Account & security",
        "description": "Role updates, account status changes, and onboarding.",
        "roles": ("user", "editor", "admin"),
    },
    "documents": {
        "label": "Documents & indexing",
        "description": "Knowledge Assistant document indexing results.",
        "roles": ("user", "editor", "admin"),
    },
}


def render_notification(event_type: str, ctx: Dict[str, Any]) -> Tuple[str, str]:
    """Return (title, body) for a notification event type."""
    title = str(ctx.get("title") or "Untitled").strip()
    actor_name = str(ctx.get("actor_name") or "Someone").strip()
    reason = str(ctx.get("reason") or "").strip()
    new_role = str(ctx.get("new_role") or "").strip().capitalize()
    is_active = ctx.get("is_active")
    filename = str(ctx.get("filename") or "Document").strip()

    if event_type == "article_submitted":
        return (
            "Article submitted for review",
            f"{actor_name} submitted {title} for review.",
        )
    if event_type == "article_approved":
        return (
            "Article approved",
            f"Your article {title} was approved. You can publish it now.",
        )
    if event_type == "article_approved_publish_ready":
        return (
            "Approved. Publish now?",
            f"Your article {title} was approved by an editor. Confirm to publish it live.",
        )
    if event_type == "article_rejected":
        note = f" Reason: {reason}" if reason else ""
        return (
            "Article returned with notes",
            f"Your article {title} was returned with notes.{note}",
        )
    if event_type == "article_published":
        return (
            "Article published",
            f"{title} is now live in the library.",
        )
    if event_type == "article_unpublished":
        return (
            "Article unpublished",
            f"{title} was unpublished by an admin.",
        )
    if event_type == "article_reset":
        return (
            "Approval reset after edit",
            f"Editing reset approval on {title}. Submit it again.",
        )
    if event_type == "cover_alt_missing":
        return (
            "Cover alt text required",
            f"Add alt text to publish {title}.",
        )
    if event_type == "role_changed":
        return (
            "Role updated",
            f"Your role is now {new_role}.",
        )
    if event_type == "account_status_changed":
        state_word = "reactivated" if is_active else "deactivated"
        return (
            f"Account {state_word}",
            f"Your account was {state_word} by an administrator.",
        )
    if event_type == "document_indexed":
        return (
            "Document indexed",
            f"{filename} is ready for Q&A.",
        )
    if event_type == "document_failed":
        return (
            "Document indexing failed",
            f"Indexing failed for {filename}. Reindex?",
        )
    if event_type == "welcome":
        return (
            "Welcome to AI-Native Journal",
            "Welcome! Create your first article.",
        )
    return (
        str(ctx.get("custom_title") or "Notification"),
        str(ctx.get("custom_body") or ""),
    )
