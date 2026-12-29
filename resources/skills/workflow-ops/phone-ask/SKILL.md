---
id: phone-ask
aliases: [phone-ask, ask from phone, text a prompt]
name: "Phone Ask — Text Yourself \"Ask: …\", Get the Answer as a PDF by Mail"
category: workflow-ops
description: "Text yourself a message that starts with `Ask:` (iMessage, your own thread). The Messages watcher (`scripts/phone_play_watch.swift`, the only process with Full Disk Access) queues it, launchd `com.cbrain.phone-ask` runs it headless through `run_agent.sh` (job `phone-ask`: full read context of repo and vault, web search behind the egress guard, no shell, $8 / 45 min), and `phone_ask.py` prints the Markdown answer to PDF with headless Chrome and mails it to your own work address. Replies in the thread: on it, sent, or why not. 5 runs a day."
triggers: [ask from phone, text a prompt, phone prompt, ask jarvis by text, pdf by mail, mail me the answer, send the answer as pdf, phone ask, imessage prompt]
tags: [workflow-ops, phone, messages, imessage, launchd, loop, headless, pdf, mail]
related: ["[[phone-capture]]", "[[bender-go]]", "[[mail-triage]]"]
status: active
version: 1
created: 2026-12-19
updated: 2026-12-19
modules: [file-backed-state, file-backed-handoff]
scripts: [scripts/phone_ask.py]
schema: [schema/com.cbrain.phone-ask.plist]
requires:
  tools: [uv, claude, Google Chrome, xcrun swiftc (Command Line Tools)]
  auth: ["~/.config/mail-triage/send-token.json (gmail.send, the work mailbox)", "Full Disk Access for output/phone-play/bin/phone-play-watch", "Automation: python3 → Messages (already granted for phone-play)"]
vault_writes: []
---

# Phone Ask

**Contract**
- **Input:** an iMessage in your 1:1 thread with yourself (`~/.config/cbrain/imessage-to`) that starts with `Ask:` (any case), at most 4,000 characters after it. SMS, other threads and the Mac's own `Jarvis:` replies never count.
- **Output:** a PDF in your work mailbox (`git config charness.selfEmail`), subject `Jarvis: <answer title>`, the prompt quoted in the body. On disk: `output/phone-ask/<stamp>.md` (the answer) and `.pdf`, run state in `output/.runs/<stamp>-phone-ask/` (PROMPT.md, TASK.json, RESPONSE.md, run.log, claude.json = the ledger line, SENT.json).
- **Replies in the thread:** `Jarvis: on it.` (noting when the Mac was asleep or the text waited behind another Ask), then one of: `PDF sent to your work mail`; `failed (<reason>). No mail went out`; `answered, but the mail may not have gone out` (answer on the Mac); `answered but not mailed: credential-shaped text` (answer on the Mac, not run again); `the last Ask was interrupted` (on the next drain). A refusal also replies: over 12 hours old, over 4,000 characters, the same text within 24 hours, the daily cap, or no send login. Replies are fixed strings: the prompt is never echoed and never logged.
- **Agent:** `.claude/agents/phone-ask.md`. Tools: Read/Glob/Grep (repo and vault; most of the home folder denied, Bender's list), Write/Edit on its answer and checklist only, WebSearch/WebFetch behind the egress guard, which holds it to Bender's two extra checks (no vault client, contact or channel name in a query or URL, fails closed; URL paths ≤ 200 characters). No shell (left out of `--tools` and denied), no connectors, no vault writes, no way to send.
- **Budget:** $8 and 45 minutes per run (process group killed on timeout), 5 runs a day; a failed run counts.
- **Done when:** `SENT.json` exists in the run folder and the thread says sent.

**Flow (code, never a model)**
1. **Watcher** (`scripts/phone_play_watch.swift`, launchd `com.cbrain.phone-play`): every 3 s it reads new iMessages in your own thread and writes an `Ask:` text to `~/Library/Application Support/cbrain/phone-ask/spool/<rowid>.ask` as `{rowid, age, text, cut}` (cut: over 8,000 characters). It starts no process: Full Disk Access would pass to a child. Prompts are queued at any age, so a text sent while the Mac slept is answered when it wakes; at start it queues the last 12 hours again, so a restart loses none. Copies of one self-text are told apart by send time.
2. **Handler** (`phone_ask.py drain`, launchd `com.cbrain.phone-ask`, `/usr/bin/python3`, which already may drive Messages): one prompt at a time, oldest first. It skips a message it has seen and refuses, with a reply, a prompt that is over 12 hours old, over 4,000 characters or cut, the same text as one in the last 24 hours, or over the daily cap. Before paying for a run it checks that your own address and the send login exist. A failed, unsent or interrupted run forgets its text, so sending it again retries; an answer held for credential-shaped text does not. The prompt being worked is recorded as `inflight`, so a drain killed mid-run (reboot, logout, a plist reload) is reported on the next drain; the killed run's own process may still finish unseen.
3. **Run:** `run_agent.sh phone-ask` with the instruction in `run()`: answer first, `# ` title, sources as links, no raw HTML or images, keep personal career, memory and persona content out unless asked (it lands in the employer's mailbox).
4. **Deliver** (`phone_ask.py deliver <ROOT>` under `uv run`): holds back credential-shaped text (Bender's check; it also flags ordinary words such as "refresh_token", so such an answer stays on the Mac), prints with raw HTML and images switched off (markdown pinned to 3.11.4, whose pattern names this relies on), refuses the print if any tag outside a short list appears, and maps Chrome's DNS to nothing, so markup a web page slipped into the answer prints as text and loads nothing, then sends through the mail binding's Gmail send token to the one address in git config. A failed mail is retried by hand with the same command.

**Why the send skips the send gate** — approved by the principal on 2026-12-19. `send_gate.py` checks sends a model makes, and needs a yes per mail plus a clean outbound scan. Here the model cannot send; the script sends to one address it reads from config, never from the prompt or the answer, and texting the prompt is the yes. The outbound scan is not run: it flags every client name in mail to anyone outside that client, and this mail stays in the employer's own mailbox, with the same reader as the vault it came from.

**Gotchas**
- **The Mac must be awake.** Nothing runs while it sleeps; the text runs on wake if it is under 12 hours old, otherwise you get a reply that it was skipped.
- **Any process running as you can write the spool**, and a `.ask` file there runs with your authority. No scheduled job can (write-boundary hook, sandboxes); an interactive session could. An "on it" you did not ask for is the tell.
- **Rebuilding the watcher revokes its Full Disk Access.** After `python3 scripts/phone_play.py build`, grant it again (System Settings › Privacy & Security › Full Disk Access) and `launchctl kickstart -k gui/$(id -u)/com.cbrain.phone-play`. Until then "play 2" and `Ask:` both stop.
- **Anyone with your unlocked phone can run the harness** at up to 5 × $8 a day, and read the answers in your mail. That is the price of full context on this channel (principal's choice, 2026-12-19).
- **Employer-bound.** The send token and the mailbox are the current employer's; the loop is listed in the employer pack and stops at exit.
- **Personal questions land in the work mailbox.** The run is told to keep career and persona content out unless asked; asking for it puts it there.

**Tests:** `uv run --with markdown python3 resources/skills/workflow-ops/phone-ask/scripts/phone_ask.py selftest` (in `scripts/check.sh`: queue rules and every reply, replies never echo the prompt, the launch line keeps Bash out, the renderer drops raw HTML and images and refuses stray tags). Not tested by it: `deliver` itself (Chrome, Gmail); the first live Ask is that test. The watcher has a test mode: `PHONE_PLAY_DB=<fake chat.db> PHONE_PLAY_HANDLE=<handle> PHONE_PLAY_ONCE=1 phone-play-watch <play spool> <ask spool>`.
