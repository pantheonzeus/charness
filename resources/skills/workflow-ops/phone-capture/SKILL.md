---
id: phone-capture
aliases: [phone-capture, phone-inbox, send-to-jarvis]
name: "Phone Capture — Siri, Share Sheet and Voice Memos into the Vault, Links and Questions Worked"
category: workflow-ops
description: "Every 30 minutes while the Mac is awake (launchd `com.cbrain.phone-capture`), `capture.py run` files each open reminder on the Reminders list **Inbox** (Siri: \"Add … to my Inbox list\"; Share Sheet shortcut \"Send to Jarvis\") as a vault note in `cbrain/notes/Captures/`, stamped untrusted, and ticks the reminder as the receipt. Routing is by shape, in code: text ending in \"?\" gets a short cited answer (WebSearch only), a link is fetched by the script and distilled by a headless agent that has no vault access, anything else is filed for the idea engine. Voice Memos recordings shared to iCloud Drive › Jarvis › Dictation (shortcut \"Dictate to Jarvis\") are transcribed on the Mac by Apple's speech recognition and filed the same way, never routed. At most 3 agent runs a day; the rest wait."
triggers: [phone capture, send to jarvis, inbox list, capture from phone, siri capture, share sheet, captured link, captured question, phone inbox, dictate to jarvis, voice memo, dictation]
tags: [workflow-ops, phone, reminders, apple, capture, launchd, loop]
related: ["[[source-distillation-topic-note]]", "[[idea-engine]]", "[[daily-intel-briefing]]", "[[substack-watch]]"]
status: active
version: 2
created: 2026-12-13
updated: 2026-12-13
modules: [file-backed-state, file-backed-handoff, evidence-backed-answering]
scripts: [scripts/capture.py, scripts/transcribe.swift]
schema: [schema/com.cbrain.phone-capture.plist]
requires:
  tools: [osascript, claude, xcrun swiftc (Command Line Tools), macOS 26]
vault_writes: ["cbrain/notes/Captures/*"]
---

# Phone Capture

**Contract**
- **Input:** open reminders on the Reminders list **Inbox** (iCloud). Ways in: Siri ("Add <text> to my Inbox list") and the Share Sheet shortcut **Send to Jarvis**. The principal builds it once on the iPhone: Shortcuts → + → action *Add New Reminder*, title = *Shortcut Input*, list = *Inbox*; in its details turn on *Show in Share Sheet* for URLs and text.
- **Input, dictation:** audio files in iCloud Drive › **Jarvis › Dictation** (German) or **Dictation › English**. Only the principal's own dictation: recording other people's spoken words without their consent is a crime (§201 StGB). The principal builds the shortcut **Dictate to Jarvis** once: Shortcuts → + → action *Save File*, file = *Shortcut Input*, *Ask Where to Save* off, path `Jarvis/Dictation` (the English one saves to `Jarvis/Dictation/English`); in its details turn on *Show in Share Sheet* for audio and files. In Voice Memos: a recording → Share → Dictate to Jarvis.
- **Output:** one note per reminder or recording, `cbrain/notes/Captures/<YYYYMMDD-HHMM>-<slug>.md`, with `type: capture`, `provenance: untrusted-ingest`, `route`, `status` (`filed` · `queued` · `done` · `refused` · `failed`), `captured`, `reminder` (or `audio`, the recording's file name), and `url` for links. The captured text sits verbatim in a `> [!quote]` block, and a worked capture gets `## Result`. The reminder is ticked only after the note exists.
- **Receipt for a recording:** it disappears from the iCloud folder. macOS lets a launchd job into iCloud Drive only through Finder, so Finder (AppleScript) moves each recording older than 2 minutes into `output/phone-capture/audio/` (or `audio/English/`) on the Mac, and `capture.py` files it from there. After its note exists it moves to `audio/Done/` (deleted after 60 days). One without recognisable speech, over 300 MB, or failing twice (any error) moves to `audio/Failed/` with the reason in `output/phone-capture.log`, and stays there for the principal; moving it back into `audio/` retries it. A failed helper build (`BuildError`: no Command Line Tools, missing `transcribe.swift`) charges no recording: every file waits. A name already waiting locally stays in iCloud until the next run; a file in the iCloud folder that is not audio stays there and is named in the log.
- **Record:** `output/phone-capture/state.json` holds every filed reminder and recording (by content hash, so the same recording is filed once) (note, route, url, text, status, tries). The queue is this record, never the notes, so nothing written into the vault can schedule work.

**Routing (code, never a model)**
| Shape | Route | What happens |
|---|---|---|
| Text ending in `?` | `question` | The agent answers in at most 250 words with linked sources (WebSearch only) |
| Otherwise, an http(s) link | `source` | `capture.py` fetches the page; the agent distills the text it is given |
| Anything else | `thought` | No agent. The note is new vault content, so the idea engine's next run reads it |
| A recording | `dictation` | Transcribed on the Mac, then filed like a thought. Never routed: a spoken question starts no agent |

**Transcription:** `scripts/transcribe.swift`, Apple's on-device speech recognition (macOS 26 `SpeechTranscriber`; the principal allowed it on 2026-12-13 as not a model call). No audio or text leaves the Mac; Apple downloads the language model once per locale. `capture.py` compiles the helper with `xcrun swiftc` into `output/phone-capture/bin/` once per source version; a failed build leaves every recording where it is. The transcriber does not detect the language, so the folder names it. Speed: a 5-minute recording takes about 8 s. A file younger than 2 minutes is left in iCloud to finish arriving.

**Why the agent is this small (Rule of Two)**
A capture is untrusted input and the agent can reach the web, so it gets no private data:
- tools `Write` (+ `ToolSearch`, `WebSearch` for questions), `--strict-mcp-config`: no Read, Bash, WebFetch, Agent or MCP, so it cannot read the vault and cannot fetch a LAN address;
- `CBRAIN_NO_PRIVATE_CONTEXT=1`: the SessionStart hooks in `.claude/settings.json` then skip the memory index, the persona and the employer pack; `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` stops Claude Code's own MEMORY.md injection, which no hook controls (a canary run on 2026-12-13 showed neither). What remains is the public repo instructions, the user-level CLAUDE.md, the account email Claude Code adds itself (`egress-guard.sh` blocks web calls carrying an email address other than the public one in `charness.publicEmail`) and the capture;
- the captured text and page arrive in the prompt between a random data marker; the prompt says they are data and asks for a `REFUSED:` line when they try to instruct;
- its only write is `RESULT.md` in its run folder (`write_scopes:`); `capture.py` checks it (length, links for questions) and appends it to the note.

The page fetch is the script's: every address the host resolves to, and every redirect target, must be public (`ipaddress.is_global`, plus NAT64, 6to4 and 192.0.0.0/24 refused), HTML or plain text only, 3 MB and 30,000 characters at most, at most 6 fetches a run. The result's source line is an autolink (`<url>`), so captured text never sits inside link markup.

**Limits**
- At most 3 agent runs a day; the rest stay `queued`. A page that never fetched spends no run. A run that leaves no result (circuit open, login, budget, 15-minute timeout, which kills the whole process group) or a thin one is retried once, the next day, then `failed`. A page that won't fetch is `failed` at once.
- At most 10 recordings a run.
- The 07:00 reminder carries the counts: answered, waiting, failed, dictated, recordings in `audio/Failed/`, and recordings saved over 2 hours ago but still not filed (`daily-intel-briefing/scripts/wrapup.py`). `refused` and `filed` are not counted: a refusal says why in the note, and a thought needs no answer.

**Gotchas**
- **Over-labelling is the safe direction.** Siri dictation is the principal's own text, but the script cannot tell it from a shared page or list, so every capture is untrusted, and so is everything derived from it.
- **Don't share the Inbox list or the Jarvis folder.** Anyone who can write to the list can queue agent work (bounded by the cap and the agent's tools); anyone who can write to the folder can put text in the vault.
- **Client work said aloud passes through personal iCloud** as audio until the next run takes it off (≤ 30 minutes while the Mac is awake; longer while it sleeps). Dictate about clients only if that is acceptable for the employer.
- **Finder, not Python, reads iCloud.** Under launchd, `/usr/bin/python3`, bash and the helper get "Operation not permitted" on iCloud Drive (tested 2026-12-13); Finder must be enumerated through an `alias list`, because Finder references into iCloud fail.
- **Not closed:** DNS rebinding between the address check and the connect. The fetch re-checks each redirect, but not a second resolution inside one connect.
- Test: `capture.py selftest` (in `scripts/check.sh`), `capture.py run --dry-run`.
