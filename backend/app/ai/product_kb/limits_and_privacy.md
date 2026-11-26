---
title: AI Limits, Citations, and Privacy
topics: limits, privacy, security, api key, secrets, citations, hallucinations, grounding
roles: visitor, user, editor, admin
routes: /, /articles, /knowledge
related: How do I ask the library a question?, What is AI-Native Journal?, How does publishing work?
---

AI-Native Journal is designed for grounded, verifiable answers:

- **Published-Only Public Answers:** Public Q&A on [/](/), [/articles](/articles), and the floating Library Assistant only reads `published` articles and `public` knowledge—never unpublished drafts or rejected items.
- **Citations & Refusals:** Answers include clickable source chips. When the library lacks enough information, the assistant refuses clearly instead of guessing.
- **Server-Side Keys & Privacy:** Your Gemini API key (`GOOGLE_API_KEY`) stays strictly on the FastAPI backend and is never sent to the browser. All inputs and outputs are sanitized against HTML and prompt injection.
