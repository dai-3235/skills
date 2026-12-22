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
     "channel_ids": []
   }
   ```
   Your member ID: in Slack, open your profile → ⋮ → **Copy member ID**.
5. Open the app from the *Apps* section of the sidebar and send it a message so the DM exists.
6. Check it: `python3 -I <plugin dir>/scripts/slack.py whoami`.

`SLACK_BOT_TOKEN` in the environment overrides the token in the file. Don't commit the token.

## Run

Start the relay from inside the repo the tasks are for:

```bash
alias relay-on="<plugin dir>/bin/relay-on"
cd ~/work/api
relay-on 8
relay-on 8 2h
```

It checks the app, keeps the Mac awake, and runs the relay for 8 hours in that repo (the git root of the current folder). Every task runs there, with that repo's CLAUDE.md, memory and skills, so tasks need no workspace name. Slack shows which repo it is listening in. Keep the terminal open; Ctrl-C or `stop` ends it.

The optional second argument catches up on messages from the last 2 hours. With no second argument, it carries on from where the last run stopped, if that was within 24 hours, so a restart doesn't miss or replay messages. Then send tasks from your phone:

```
fix the failing auth test and run the suite
what's the status of the build?
```

Only one relay runs at a time, so Slack gets one answer per message. Starting a second one, in any repo, fails with a message naming the one that is running. To switch repos, stop the relay and start it in the other repo.

To serve several repos from one relay instead, list them under `workspaces` in `config.json` (for example `"workspaces": {"api": "/Users/you/work/api", "docs": "/Users/you/work/docs"}`) and run `python3 -I <plugin dir>/scripts/relay.py serve --hours 8` without `--workspace`. Then start each task with a workspace name and a colon, such as `api: fix the auth test`; without it, the relay asks which one.

Plain-word commands: `status`, `cancel`, `new`, `stop`. Slack's message box reserves a leading `/`, so don't rely on slash commands.

## How it works

`relay-on` runs `scripts/relay.py`, a small Python program that uses no Claude tokens while it waits.

- It checks Slack every 2 minutes.
- It answers `status`, `cancel`, `new` and `stop` itself.
- For each task, it posts `🤖 On it`, then starts a `claude -p` run in that workspace and posts the run's final message back to Slack.
- Tasks run one at a time. Tasks that arrive meanwhile are queued.

Claude runs only while it works on a task, so an idle relay costs nothing.

### Your rules and skills

Each run follows the same setup as a Claude Code session you start yourself in that workspace:

- **Instructions:** `~/.claude/CLAUDE.md`, then every `CLAUDE.md`, `.claude/CLAUDE.md` and `CLAUDE.local.md` from the top of the disk down to the workspace, with their `@file` imports.
- **Memory:** the workspace's `MEMORY.md` index from `~/.claude/projects/`. The run can read and save memory files there.
- **Skills:** the plugins enabled in your user and project settings, your skills in `~/.claude/skills`, and the project's `.claude/skills`. User and project skills appear as `user:<name>` and `project:<name>`.

The relay reads these files fresh for every run, so an edit applies to the next task. The relay's own rules come last. Where your instructions conflict with them, for example a rule that says to push after committing, the relay's rules win and the push still waits for your yes. Set `"load_user_setup": false` to run without any of it.

### Conversation memory

Tasks in the same conversation, meaning the DM or one thread, continue the same Claude session in the same workspace. A run remembers the earlier tasks and replies in full.

A run starts fresh, with only the last 12 messages from the past 6 hours of Slack as context, when:

- the last task in that conversation was more than 6 hours ago,
- the task is for a different workspace,
- the session has grown past `fresh_after_tokens`,
- the last run failed, or
- you send `new`.

When a run needs a choice, it ends with a Decision question. Your reply resumes that same run. A run can't ask you anything mid-task.

Optional keys in `config.json`:

| Key | Default | Meaning |
|-----|---------|---------|
| `max_budget_usd` | `5` | Spending cap per run |
| `task_timeout_minutes` | `60` | A run is stopped after this long |
| `context_messages` | `12` | Recent messages a fresh run sees |
| `context_hours` | `6` | How far back those messages may go, and how long a conversation is continued |
| `fresh_after_tokens` | `60000` | Start a fresh session once a conversation's context is this large |
| `load_user_setup` | `true` | Load your CLAUDE.md files, memory, plugins and skills into each run |
| `model` | the `model` in your user settings | Model for the runs |
| `tools` | Read, Glob, Grep, Edit, Write, NotebookEdit, WebSearch, TodoWrite, Skill, Bash | Built-in tools a run has. Add `WebFetch` for research that reads pages |
| `extra_allowed_tools` | none | More tool rules the runs may use, e.g. `"Bash(make lint:*)"` |
| `allowed_tools` | built-in list | Replaces the built-in read, edit and test rules |
| `claude` | `claude` | Path to the Claude Code CLI |

The relay saves its cursor, queue, pending questions and conversations in `~/.config/slack-relay/state.json`.

To check a task without Slack:

```bash
python3 -I <plugin dir>/scripts/relay.py try --workspace ~/work/api --text "run the tests and summarize failures"
```

The `dispatch` skill still works for running the relay inside an open Claude Code session. That session re-reads its whole history on every wake-up, so it costs far more tokens than `relay-on`.

`dispatch` reports cost too: each Done message ends with the task's cost, and the end summary gives `Cost this run`. Both come from `slack.py cost`, which reads the session's Claude Code transcript and prices its token usage at API rates:

```bash
python3 -I <plugin dir>/scripts/slack.py cost --since <Slack ts or ISO time> [--until <time>] [--transcript <file.jsonl>]
```

Without `--transcript` it reads the newest transcript of the current directory's project. The figure is an estimate, like `/cost`. Prices are in `PRICES` in `slack.py`; a model it doesn't know is listed under `unknownModels` rather than counted as free.

## Channels (group use)

1. Create a channel, invite the app (`/invite @Claude Relay`).
2. Run `python3 -I <plugin dir>/scripts/slack.py discover` to get the channel ID, and add it to `channel_ids`.
3. Messages in that channel are obeyed only from senders in `user_ids`. Anyone else is ignored.

Replies go top-level, or into the thread when you started the task inside a thread.

## Security

A Slack message here can make the agent run commands on your laptop. Safeguards:

- Allowlist of user IDs and channel IDs. Everyone else is dropped before the agent sees them.
- Tasks run only in the repo the relay was started in, or in the configured `workspaces`.
- Each run uses Claude Code's `--restricted` mode with `--strict-mcp-config`:
  - It loads none of your settings files, so it doesn't inherit their allow rules or hooks. The relay passes in only your instructions, memory, enabled plugins and model.
  - Its file tools can't reach outside the workspace. The exceptions are the workspace's memory folder, which it can also write, and the plugin and skill folders, which it can only read.
  - It can't write git hooks or settings files.
  - It gets no MCP connectors (mail, drive, calendar).
- Each run may read, edit, commit and run tests in its workspace. Anything not on its allow list is denied, because no one is at the terminal to approve it.
- Tests run real code, and that code isn't sandboxed. Only point workspaces at repos you trust.
- `git push`, opening or merging PRs, deletes, `sudo` and installs are always denied. When a run needs one, it stops and asks with `Reply yes to run it`. Your `yes` resumes the run with that one exact command allowed, nothing broader. The approval ends with that run: the next task in the same conversation has to ask again.
- The relay, not the run, posts to Slack, and only to the channel the task came from.
- Slack messages are not end-to-end encrypted. Don't put secrets or customer data in them.
- Keep the workspace private. Don't invite people you wouldn't trust to read your task history.
- If the token leaks, reinstall the app or rotate it from the app settings.

## Limits

- The laptop must stay awake and online. If Slack is slow or blocked from your network, the relay retries and then stops with an error.
- Replies arrive up to 2 minutes after you send a message with `relay-on`, or 1 minute with `dispatch`, plus the run's own time.
- Text only. Files and images are ignored for now.
- Android phones without Google services may not get reliable push notifications.
- Free workspaces keep 90 days of history.
