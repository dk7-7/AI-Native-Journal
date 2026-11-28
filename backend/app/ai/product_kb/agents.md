---
title: AI Agents, Submit, and Publish Confirmation
topics: agents, ai agents, workflow coordinator, submit, publish, confirmation, approval
roles: user, editor, admin
routes: /agents, /approvals, /content
related: Article Lifecycle and Publishing Flow, Who can approve articles?
---

# Can agents publish for me?
Agents can **draft**, **submit for editor approval**, and **publish approved articles** only when you explicitly ask in your task prompt and **confirm** the pending action card on [/agents](/agents).

## Who can use the general agents?
Authors and editors can use the **My Agents** tab and its drafting and research agents. Admins use the **Admin Assistant** only; the general coordinator rejects admin requests with `Admins use the Admin Assistant.` Admins can still view their own **Run History** and inspect cross-user runs in read-only **All Users' Activity**.

## Why didn't my agent publish?
1. **Confirmation required:** Agents never submit or publish silently. After creating a draft or preparing a publish action, the run pauses in `Awaiting confirmation` until you click **Confirm** (valid for 15 minutes).
2. **Editor approval required:** Only **editors** (or admins) can approve articles. If you ask an agent to `"Write an article about X and publish it"`, the agent creates a draft, asks you to confirm **Submit for editor approval**, waits for an editor to approve it, and then sends you an **"Approved. Publish now?"** notification so you can confirm publishing.
3. **Article edited after creation:** If you edit an article while a pending action is waiting, confirmation is rejected for safety and you should re-run the agent.

## What can admins ask the Admin Assistant to do?
Admins use the **Admin Assistant** only on [/agents](/agents) (`admin_assistant_agent`, backed by `/api/v1/admin/assistant/*`, returning `404` to non-admins). Its toolset contains only user and approval tools (no drafting, submit, or publish tools). Admins can:
- **List users & inspect roles:** `"List all users with their roles"` or `"Who are the editors?"` (runs immediately, returns an interactive user table).
- **Change roles or account status:** `"Make priya@example.com an editor"` (creates a confirmation card; applies only after clicking **Confirm**, never grants `admin` or modifies the admin's own account).
- **Manage pending approvals:** `"Show pending approvals"`, `"Approve 'Title'"`, or `"Reject 'Title' because ..."` (approve/reject are confirmation-gated and cannot approve the admin's own authored articles).

## Can other users see my agent runs?
No. All agent runs, conversations, pending confirmation cards, and live run status are strictly isolated per user. Other users cannot view, retry, cancel, or confirm your runs. Admins use the **Admin Assistant** only and have a separate read-only **All Users' Activity** tab for oversight; viewing another user's run is logged in the audit trail.
