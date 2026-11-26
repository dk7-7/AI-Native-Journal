from typing import Dict, Set, Tuple

from app.core.errors import PermissionDenied
from app.db.models.content import Content, ContentStatus
from app.db.models.user import User, UserRole

# Central transition policy: {(from_status, action): allowed_roles}
TRANSITION_POLICY: Dict[Tuple[ContentStatus, str], Set[UserRole]] = {
    (ContentStatus.DRAFT, "edit"): {UserRole.USER},
    (ContentStatus.REJECTED, "edit"): {UserRole.USER},
    (ContentStatus.APPROVED, "edit"): {UserRole.USER},
    (ContentStatus.PUBLISHED, "edit"): {UserRole.USER},
    (ContentStatus.DRAFT, "submit"): {UserRole.USER},
    (ContentStatus.PENDING_REVIEW, "approve"): {UserRole.EDITOR, UserRole.ADMIN},
    (ContentStatus.PENDING_REVIEW, "reject"): {UserRole.EDITOR, UserRole.ADMIN},
    (ContentStatus.APPROVED, "publish"): {UserRole.USER, UserRole.ADMIN},
    (ContentStatus.PUBLISHED, "unpublish"): {UserRole.USER, UserRole.ADMIN},
}


def get_user_capabilities(role: UserRole) -> Dict[str, bool]:
    return {
        "can_create_article": role == UserRole.USER,
        "can_review": role in (UserRole.EDITOR, UserRole.ADMIN),
        "can_manage_categories": role in (UserRole.EDITOR, UserRole.ADMIN),
        "can_manage_users": role == UserRole.ADMIN,
        "can_view_all_activity": role == UserRole.ADMIN,
        "can_use_ai_assist": role in (UserRole.USER, UserRole.EDITOR, UserRole.ADMIN),
    }


def assert_owner(content: Content, user: User) -> None:
    if content.author_id != user.id and user.role != UserRole.ADMIN:
        raise PermissionDenied("Only the article owner or admin can perform this action")


def check_transition_permission(content: Content, action: str, user: User) -> None:
    allowed = TRANSITION_POLICY.get((content.status, action), set())
    if user.role not in allowed:
        raise PermissionDenied(
            f"Role '{user.role.value}' cannot '{action}' content in status '{content.status.value}'"
        )
    if user.role == UserRole.USER and content.author_id != user.id:
        raise PermissionDenied("Users can only act on their own articles")
    if action in ("approve", "reject") and user.role == UserRole.EDITOR and content.author_id == user.id:
        raise PermissionDenied("Editors cannot approve or reject their own articles")
