---
title: Article Lifecycle and Publishing Flow
topics: lifecycle, publishing flow, workflow, flow, draft, submit, pending_review, approve, publish, unpublish, reject
roles: visitor, user, editor, admin
routes: /content/new, /content, /approvals, /articles
related: Who can approve articles?, What happens if my article is rejected?, What is AI Draft Assist?
---

Every article follows a clear 4-stage lifecycle:

`Draft → Submit for review → Editor approves → Author publishes`

1. **Draft (`draft`):** Create an article in [New Article](/content/new) using TipTap and optional Gemini AI Draft Assist, then click **Save Draft**.
2. **Submit (`pending_review`):** When ready, click **Submit for Approval** to send the draft to the editor queue.
3. **Editor Review (`approved` or rejected):** An independent editor reviews it in [Approvals](/approvals). Approval unlocks publishing; rejection returns the article to `draft` with reviewer notes explaining what to revise.
4. **Publish (`published`):** Back in your editor, click **Publish Live**. Publishing indexes the article into the library so it is searchable and askable on [/articles](/articles).

Important rules:
- Editing an `approved` or `published` article—including replacing or removing its cover image—resets its approval or unpublishes it, so changes are reviewed again.
- A cover image is optional, but if one is attached, **alt text** is required before you can publish.
- Unpublishing or deleting an article removes it from public search and library Q&A.
- Only **editors** (or admins) can approve articles; authors cannot approve their own work.
- **AI Agents:** When you explicitly ask an agent on [/agents](/agents) to submit or publish, it creates a confirmation-gated pending action (never publishing without editor approval and your explicit confirmation).
