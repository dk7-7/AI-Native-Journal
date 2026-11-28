"""Find (and optionally delete) agent-created drafts whose originating task contained admin-style phrases.

Usage:
    uv run python -m scripts.cleanup_misrouted_drafts --dry-run
    uv run python -m scripts.cleanup_misrouted_drafts --delete --owner-email admin@aicms.dev
"""

import argparse
import asyncio
import re
from typing import Optional

from sqlalchemy import delete, select

from app.db.models.agent_run import AgentRun
from app.db.models.content import Content, ContentStatus
from app.db.models.user import User, UserRole
from app.db.session import async_session_factory

_ADMIN_PHRASE_RE = re.compile(
    r"\b(list\s+users?|all\s+users?|users?\s+and\s+roles?|who\s+(?:is|are)\s+(?:the\s+)?editors?|pending\s+approvals?|change\s+role)\b",
    re.I,
)


async def cleanup_misrouted_drafts(
    *, dry_run: bool = True, owner_email: Optional[str] = None
) -> int:
    async with async_session_factory() as db:
        runs = (await db.execute(select(AgentRun).order_by(AgentRun.created_at.desc()))).scalars().all()
        drafts = (
            await db.execute(
                select(Content).where(
                    Content.created_by_agent.is_(True),
                    Content.status == ContentStatus.DRAFT,
                    Content.is_deleted.is_(False),
                )
            )
        ).scalars().all()

        run_by_draft: dict[str, AgentRun] = {}
        for r in runs:
            did = (r.result or {}).get("draft_id") if isinstance(r.result, dict) else None
            if did and did not in run_by_draft:
                run_by_draft[did] = r

        matches: list[tuple[Content, Optional[AgentRun]]] = []
        for d in drafts:
            r = run_by_draft.get(d.id)
            if r and _ADMIN_PHRASE_RE.search(r.task or ""):
                matches.append((d, r))

        admin_ids = set(
            (await db.execute(select(User.id).where(User.role == UserRole.ADMIN))).scalars().all()
        )
        review_runs = [
            r for r in runs
            if r.user_id in admin_ids and _ADMIN_PHRASE_RE.search(r.task or "")
            and r.agent_name != "admin_assistant_agent"
        ]

        print(f"Found {len(matches)} misrouted admin-phrase draft(s):")
        for d, r in matches:
            label = r.agent_name if r else "unknown agent"
            print(f"  - {d.id} | '{d.title}' | agent={label} | task='{(r.task if r else '')[:80]}'")
        print(f"Found {len(review_runs)} general-agent admin request run(s) for review:")
        for r in review_runs:
            print(f"  - {r.id} | agent={r.agent_name} | status={r.status} | task='{r.task[:80]}'")

        if dry_run or not matches:
            return len(matches)

        if not owner_email:
            print("Pass --owner-email <email> to delete owned drafts.")
            return len(matches)

        owner = (await db.execute(select(User).where(User.email == owner_email))).scalar_one_or_none()
        if not owner:
            print(f"Owner '{owner_email}' not found.")
            return len(matches)

        owned_ids = [d.id for d, _ in matches if d.author_id == owner.id]
        if owned_ids:
            await db.execute(delete(Content).where(Content.id.in_(owned_ids)))
            await db.commit()
        print(f"Deleted {len(owned_ids)} misrouted draft(s) owned by {owner_email}.")
        return len(owned_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean up misrouted admin-phrase drafts.")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--delete", action="store_true")
    parser.add_argument("--owner-email", type=str, default=None)
    args = parser.parse_args()
    asyncio.run(cleanup_misrouted_drafts(dry_run=not args.delete, owner_email=args.owner_email))


if __name__ == "__main__":
    main()
