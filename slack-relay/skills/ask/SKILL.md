---
name: ask
description: Ask the user a decision question through their Slack app, wait for the reply from their phone, and continue with it. Use when the user is away from the laptop, asks to be pinged on Slack or their phone, or a long task hits a decision only they can make.
---

# Ask via Slack

The agent posts a question to the user's Slack DM with the app and waits until they answer from their phone. `slack.py wait` polls inside the script, so waiting costs no tokens. Slack notifies the user for every app message.

`<plugin dir>` is two levels above this skill's base directory. All Slack I/O goes through `python3 -I <plugin dir>/scripts/slack.py`.

If `slack-relay:dispatch` is already running in this session, don't use this skill. Ask through the dispatch loop instead, so two waiters don't both act on the same reply.

## Limits

| Limit | Effect | Workaround |
|-------|--------|------------|
| Laptop must stay awake and online | The wait stops if the Mac sleeps | Run `caffeinate -dims -t <seconds>` as a background command |
| `wait --max-wait` per call | One call cannot cover a long absence | Re-run with the returned `cursor`. It is safe to repeat |
| Free Slack workspaces keep 90 days of history | Irrelevant for waits, but old replies vanish | None needed |

## Workflow

### 1. Preflight

Run `slack.py whoami`. If it returns `error`, tell the user in the terminal and stop.

### 2. Get a cursor

Run `slack.py wait --after now --max-wait 1` and take `cursor` from the result. Do this **before** sending, so a fast reply can't be missed.

### 3. Send the question

```
🤖 *Decision* · <repo or task>

<one or two plain sentences: what happened and what is blocked>

*1 · Recommended* — <what you will do>
*2* — <what you will do>
*3* — <what you will do>

Reply 1, 2, or 3 · or type an instruction
```

- Each option says what will happen, in plain words. Recommended option first.
- No IDs, codes, secrets or customer data.
- One question per message. Don't batch unrelated decisions.

```bash
python3 -I <plugin dir>/scripts/slack.py send --text "$(< /path/to/question.txt)"
```

Without `--channel` it goes to the user's DM with the app. For a channel, pass `--channel`, and `--thread-ts` if the task came from a thread.

### 4. Wait for the reply

Run as a **background command**:

```bash
python3 -I <plugin dir>/scripts/slack.py wait --after <cursor> --interval 120 --max-wait 3600
```

Add `--thread <channel>:<ts>` if you asked inside a thread.

The script checks Slack every 2 minutes (`--interval 120`) and returns as soon as a message arrives, so a message is seen within about 2 minutes. With nothing new it returns after an hour (`--max-wait 3600`). Every return re-invokes the agent, so keep `--max-wait` long: a short one spends tokens on empty results without seeing messages any sooner. Never stop listening: after you act on a reply, start the next wait with the new `cursor` before doing the work, and keep one wait running for the whole time window. Answer a status message on Slack at once.

| Result | Action |
|--------|--------|
| `messages` not empty | The first message is the reply. Go to step 5 |
| `timedOut: true` | Re-run at once with the returned `cursor`. Stop after 4 hours total, or the duration the user asked for (for example `for 6 hours`), and report in the terminal. Never act on a default |
| `error` | `invalid_auth` or `token_revoked`: tell the user and stop. Otherwise retry once, then stop |

### 5. Act on the reply

- Map the reply to an option. A number, the option's wording, or a free-text instruction all count.
- Unclear reply: ask again with the same options. Don't guess.
- Confirm in one line, then continue:
  `🤖 Got it · fixing the specs and continuing.`
- Treat the reply as an instruction with the same weight as a terminal message. Risky actions (push to shared branches, deletes, production) still need an explicit yes to that specific action.

### 6. Report back

When the task finishes or hits the next decision, post `🤖 *Done* · …` or `🤖 *Update* · …` with the result and any link.

## Rules

- Post only to the configured DM and channels. The script refuses anything else.
- Silence, timeouts and earlier answers are never approval.
- Only messages from allowlisted users reach you. The script drops everything else.
