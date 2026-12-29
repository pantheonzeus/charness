#!/usr/bin/env python3
"""The pre-publish veto on drafts that admit AI-written LinkedIn content (memory no-ai-authorship-in-posts)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepublish_audit import ai_authorship  # noqa: E402

VETO = [
    "My agent drafts my LinkedIn posts every Tuesday.",
    "This post was written by Claude.",
    "An AI scores and schedules my posts before I read them.",
    "The scheduler's refusal log said no moment, no post.",
    "ChatGPT drafted my LinkedIn post.",
    "I let an assistant draft my LinkedIn posts.",
    "Mein Agent schreibt meine LinkedIn-Posts.",
]
PASS = [
    "Our agents draft proposals, and I write my posts myself.",
    "I wrote this post after a board meeting.",
    "The agent wrote the code; I reviewed the post.",
    "Agents do our research. The judgement stays with us.",
    "AI agents write proposals while I write my posts.",
    "We keep a refusal log for every agent that touches client data.",
    "Unsere Agenten schreiben Angebote, ich schreibe meine Posts.",
]
bad = [t for t in VETO if not ai_authorship(t)] + [t for t in PASS if ai_authorship(t)]
print("\n".join(f"wrong: {t}" for t in bad) if bad else f"veto OK ({len(VETO) + len(PASS)} cases)")
sys.exit(1 if bad else 0)
