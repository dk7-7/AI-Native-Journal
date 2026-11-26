---
title: Notifications and Preferences
topics: notifications, notified, alerts, bell, email, digest, preferences, settings, approved, rejected
roles: visitor, user, editor, admin
routes: /notifications, /settings/notifications
related: How does publishing work?, What happens if my article is rejected?
---

AI-Native Journal keeps you updated with real-time in-app notifications (via the bell icon in the header, bottom-left toast alerts, and [/notifications](/notifications)) as well as optional email alerts.

What triggers notifications:
- **Authors:** Approval decisions (`article_approved`), rejection notes with the editor's reason (`article_rejected`), live publication confirmations (`article_published`), admin unpublish or edit resets, Knowledge Assistant document indexing results, and a welcome message after registering.
- **Editors & Admins:** New article submissions waiting in the review queue (`article_submitted`).
- **Account updates:** Role changes and account activation/deactivation notices.

Managing preferences & emails:
- Visit [Notification Preferences](/settings/notifications) (or click the gear icon in the bell dropdown) to toggle **In-app** and **Email** alerts per category, or choose an **Email digest** (`off`, `daily`, or `weekly`).
- **Why didn't I get an email?** Email alerts are opt-in per category in [Notification Preferences](/settings/notifications) (off by default), and emails are only sent when an email backend is configured on the server.
