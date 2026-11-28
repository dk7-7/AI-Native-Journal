"""Audit agent runs, pending actions, conversations, and agent-created drafts for user isolation.

Usage:
    uv run python -m scripts.audit_agent_isolation --dry-run
    uv run python -m scripts.audit_agent_isolation
"""

import argparse
import asyncio

from sqlalchemy import select

from app.db.models.agent_run import AgentConversation, AgentPendingAction, AgentRun
from app.db.models.content import Content
from app.db.models.user import User
from app.db.session import async_session_factory


async def main(dry_run: bool) -> None:
    async with async_session_factory() as db:
        users = {
            u.id: u
            for u in (await db.execute(select(User))).scalars().all()
        }
        runs = list((await db.execute(select(AgentRun))).scalars().all())
        actions = list((await db.execute(select(AgentPendingAction))).scalars().all())
        convs = list((await db.execute(select(AgentConversation))).scalars().all())

        run_by_id = {r.id: r for r in runs}
        issues = 0

        for r in runs:
            if not r.user_id or r.user_id not in users:
                issues += 1
                print(f"[RUN ORPHAN] {r.id} user_id={r.user_id}")

        for a in actions:
            r = run_by_id.get(a.run_id)
            if not a.user_id or a.user_id not in users or (r and a.user_id != r.user_id):
                issues += 1
                print(f"[ACTION MISMATCH] action={a.id} user_id={a.user_id} run_user_id={r.user_id if r else None}")
                if not dry_run and r and r.user_id in users:
                    a.user_id = r.user_id

        for c in convs:
            if not c.user_id or c.user_id not in users:
                issues += 1
                print(f"[CONV ORPHAN] {c.id} user_id={c.user_id}")

        # Check agent-created drafts vs run.user_id
        for r in runs:
            did = (r.result or {}).get("draft_id")
            if did:
                c = (await db.execute(select(Content).where(Content.id == did))).scalar_one_or_none()
                if c and c.author_id != r.user_id:
                    issues += 1
                    print(f"[DRAFT MISMATCH] run={r.id} run_user={r.user_id} content={c.id} author={c.author_id} title={c.title!r}")

        # Explicitly inspect Goku / Eternal Ascent drafts
        goku_rows = (
            await db.execute(
                select(Content).where(
                    Content.title.ilike("%Goku%") | Content.title.ilike("%Eternal Ascent%")
                )
            )
        ).scalars().all()
        print(f"\nGoku / Eternal Ascent drafts ({len(goku_rows)}):")
        for g in goku_rows:
            owner = users.get(g.author_id)
            print(f"  - {g.id} | {g.title!r} | author={owner.email if owner else g.author_id} | status={g.status.value}")

        if not dry_run and issues:
            await db.commit()
        print(f"\nAudit complete: {issues} issue(s) found (dry_run={dry_run}).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Audit agent user isolation.")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    asyncio.run(main(dry_run=args.dry_run))
