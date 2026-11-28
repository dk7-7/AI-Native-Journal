"""Find (and optionally delete as owner) agent-created drafts whose originating task had no writing intent.

Usage:
    uv run python -m scripts.find_misrouted_drafts --dry-run
    uv run python -m scripts.find_misrouted_drafts --delete --owner-email admin@aicms.dev
"""

import argparse
import asyncio
import re
from typing import Optional

from sqlalchemy import delete, select

from app.db.models.agent_run import AgentRun
from app.db.models.content import Content, ContentStatus
from app.db.models.user import User
from app.db.session import async_session_factory

_WRITING_INTENT_RE = re.compile(
    r"\b(?:write|draft|compose)\b|\bgenerate\s+(?:an?\s+)?(?:article|post|blog|story|draft)\b|\bcreate\s+(?:an?\s+)?(?:article|post|blog|draft)\b",
    re.I,
)


async def find_misrouted_drafts(*, dry_run: bool = True, owner_email: Optional[str] = None) -> int:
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

        misrouted: list[tuple[Content, Optional[AgentRun]]] = []
        for d in drafts:
            r = run_by_draft.get(d.id)
            if r and not _WRITING_INTENT_RE.search(r.task or ""):
                misrouted.append((d, r))

        print(f"Found {len(misrouted)} misrouted agent draft(s):")
        for d, r in misrouted:
            task_preview = (r.task if r else "<unknown>")[:80]
            print(f"  - {d.id} | '{d.title}' | task='{task_preview}'")

        if dry_run or not misrouted:
            return len(misrouted)

        if not owner_email:
            print("Pass --owner-email <email> to confirm owner deletion.")
            return len(misrouted)

        owner = (
            await db.execute(select(User).where(User.email == owner_email))
        ).scalar_one_or_none()
        if not owner:
            print(f"Owner '{owner_email}' not found.")
            return len(misrouted)

        owned_ids = [d.id for d, _ in misrouted if d.author_id == owner.id]
        if owned_ids:
            await db.execute(delete(Content).where(Content.id.in_(owned_ids)))
            await db.commit()
        print(f"Deleted {len(owned_ids)} misrouted draft(s) owned by {owner_email}.")
        return len(owned_ids)


def main() -> None:
    parser = argparse.ArgumentParser(description="Find misrouted agent-created drafts.")
    parser.add_argument("--dry-run", action="store_true", default=True)
    parser.add_argument("--delete", action="store_true", help="Delete misrouted drafts owned by --owner-email")
    parser.add_argument("--owner-email", type=str, default=None)
    args = parser.parse_args()
    asyncio.run(find_misrouted_drafts(dry_run=not args.delete, owner_email=args.owner_email))


if __name__ == "__main__":
    main()
