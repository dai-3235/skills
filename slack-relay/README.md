# slack-relay

Drive Claude Code from your phone through a Slack app. Send a task (code, tests, docs, research), get the result back, answer the agent's questions. Works in a DM with the app or in a channel.

Modeled on `teams-relay`, with Slack instead of Teams. The app is a separate account, so your phone gets a real push notification for every agent message. No public server is needed: the laptop polls Slack over HTTPS.

| Skill | Use |
|-------|-----|
| `slack-relay:dispatch` | Listen for tasks, do them, report back |
| `slack-relay:ask` | One-off: ask a decision question and wait for the answer |

## One-time setup

1. Create a free Slack workspace at slack.com if you don't have one.
2. Go to https://api.slack.com/apps → **Create New App** → **From a manifest**, pick the workspace, and paste `slack-app-manifest.json` from this folder.
3. **Install to Workspace**, then copy the **Bot User OAuth Token** (`xoxb-...`) from *OAuth & Permissions*.
4. Create `~/.config/slack-relay/config.json` and `chmod 600` it:
   ```json
   {
     "token": "xoxb-...",
     "user_ids": ["U0123ABCD"],
     "channel_ids": [],
     "workspaces": { "api": "/Users/you/work/api", "docs": "/Users/you/work/docs" }
   }
   ```
   Your member ID: in Slack, open your profile → ⋮ → **Copy member ID**.
5. Open the app from the *Apps* section of the sidebar and send it a message so the DM exists.
6. Check it: `python3 -I <plugin dir>/scripts/slack.py whoami`.

`SLACK_BOT_TOKEN` in the environment overrides the token in the file. Don't commit the token.

## Run

```bash
alias relay-on="<plugin dir>/bin/relay-on"
relay-on 8
relay-on 8 2h
```

It checks the app, keeps the Mac awake, and runs the relay for 8 hours. The optional second argument catches up on messages from the last 2 hours. With no second argument, it carries on from where the last run stopped, if that was within 24 hours, so a restart doesn't miss or replay messages. Then send tasks from your phone:

```
api: fix the failing auth test and run the suite
docs: write a README for the export module
api: what's the status of the build?
```

Start a task with a workspace name and a colon. With one workspace configured, the name is optional. Without it, and with several workspaces, the relay asks which one.

Plain-word commands: `status`, `cancel`, `stop`. Slack's message box reserves a leading `/`, so don't rely on slash commands.

## How it works

`relay-on` runs `scripts/relay.py`, a small Python program that uses no Claude tokens while it waits.

- It checks Slack every 2 minutes.
- It answers `status`, `cancel` and `stop` itself.
- For each task, it posts `🤖 On it`, then starts a fresh `claude -p` run in that workspace. The run gets only the task and the last 12 messages of the conversation from the past 6 hours. Older history is ignored, so a run's context stays small however long the relay has been up.
- It posts the run's final message back to Slack.
- Tasks run one at a time. Tasks that arrive meanwhile are queued.

When a run needs a choice, it ends with a Decision question. Your reply resumes that same run. A run can't ask you anything mid-task.

Optional keys in `config.json`:

| Key | Default | Meaning |
|-----|---------|---------|
| `max_budget_usd` | `5` | Spending cap per run |
| `task_timeout_minutes` | `60` | A run is stopped after this long |
| `context_messages` | `12` | Recent messages a new run sees |
| `context_hours` | `6` | How far back those messages may go |
| `model` | Claude Code's default | Model for the runs |
| `tools` | Read, Glob, Grep, Edit, Write, NotebookEdit, WebSearch, TodoWrite, Bash | Built-in tools a run has. Add `WebFetch` for research that reads pages |
| `extra_allowed_tools` | none | More tool rules the runs may use, e.g. `"Bash(make lint:*)"` |
| `allowed_tools` | built-in list | Replaces the built-in read, edit and test rules |
| `claude` | `claude` | Path to the Claude Code CLI |

The relay saves its cursor, queue and pending questions in `~/.config/slack-relay/state.json`.

To check a task without Slack:

```bash
python3 -I <plugin dir>/scripts/relay.py try --workspace ~/work/api --text "run the tests and summarize failures"
```

The `dispatch` skill still works for running the relay inside an open Claude Code session. That session re-reads its whole history on every wake-up, so it costs far more tokens than `relay-on`.

## Channels (group use)

1. Create a channel, invite the app (`/invite @Claude Relay`).
2. Run `python3 -I <plugin dir>/scripts/slack.py discover` to get the channel ID, and add it to `channel_ids`.
3. Messages in that channel are obeyed only from senders in `user_ids`. Anyone else is ignored.

Replies go top-level, or into the thread when you started the task inside a thread.

## Security

A Slack message here can make the agent run commands on your laptop. Safeguards:

- Allowlist of user IDs and channel IDs. Everyone else is dropped before the agent sees them.
- Tasks run only in configured `workspaces`.
- Each run uses Claude Code's `--restricted` mode with `--strict-mcp-config`:
  - It loads none of your settings files, so it doesn't inherit their allow rules.
  - Its file tools can't reach outside the workspace.
  - It can't write git hooks or settings files.
  - It gets no MCP connectors (mail, drive, calendar).
- Each run may read, edit, commit and run tests in its workspace. Anything not on its allow list is denied, because no one is at the terminal to approve it.
- Tests run real code, and that code isn't sandboxed. Only point workspaces at repos you trust.
- `git push`, opening or merging PRs, deletes, `sudo` and installs are always denied. When a run needs one, it stops and asks with `Reply yes to run it`. Your `yes` resumes the run with that one exact command allowed, nothing broader.
- The relay, not the run, posts to Slack, and only to the channel the task came from.
- Slack messages are not end-to-end encrypted. Don't put secrets or customer data in them.
- Keep the workspace private. Don't invite people you wouldn't trust to read your task history.
- If the token leaks, reinstall the app or rotate it from the app settings.

## Limits

- The laptop must stay awake and online. If Slack is slow or blocked from your network, the relay retries and then stops with an error.
- Replies arrive up to 2 minutes after you send a message, plus the run's own time.
- Text only. Files and images are ignored for now.
- Android phones without Google services may not get reliable push notifications.
- Free workspaces keep 90 days of history.
