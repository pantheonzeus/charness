---
name: blog-link-apply
description: Not an agent, never launched. The write identity under which blog_watch.py applies the links a blog-link run decided, through scripts/vault_api.py (CBRAIN_JOB=blog-link-apply), so the linker agent itself cannot write the vault. Do not delegate to it.
# Registry keys are required of every file here; this identity runs no model. `extends` only satisfies the registry.
extends: knowledge
budget_usd: 0
untrusted_ingest: true   # the text it appends was decided by an agent that read outside text
# Held by vault_api.py (scopes()): append-only, existing notes only, provenance kept.
write_scopes:
  - "cbrain/notes/Sources/Blogs/*/????-??-??-*.md"
  - "cbrain/projects/*.md"
  - "cbrain/Competitors/*.md"
  - "cbrain/Clients/*.md"
lane: A
level: L1
owner: principal
stop_when: "the blog-link job is retired"
evals: ["blog_watch.py selftest"]
---
Not an agent. If you were launched under this name, stop: report that `blog-link-apply` is a write identity for `resources/skills/research/blog-watch/scripts/blog_watch.py`, not a job, and do nothing else.
