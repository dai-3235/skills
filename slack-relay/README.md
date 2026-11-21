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

It checks the app, keeps the Mac awake, and starts Claude Code with `dispatch` for 8 hours. The optional second argument catches up on messages from the last 2 hours. Then send tasks from your phone:

```
api: fix the failing auth test and run the suite
docs: write a README for the export module
what's the status of the build?
```

Plain-word commands: `status`, `cancel`, `stop`. Slack's message box reserves a leading `/`, so don't rely on slash commands.

## Channels (group use)

1. Create a channel, invite the app (`/invite @Claude Relay`).
2. Run `python3 -I <plugin dir>/scripts/slack.py discover` to get the channel ID, and add it to `channel_ids`.
3. Messages in that channel are obeyed only from senders in `user_ids`. Anyone else is ignored.

Replies go top-level, or into the thread when you started the task inside a thread.

## Security

A Slack message here can make the agent run commands on your laptop. Safeguards:

- Allowlist of user IDs and channel IDs. Everyone else is dropped before the agent sees them.
- Tasks run only in configured `workspaces`.
- Push to shared branches, deletes, deploys and production actions need an explicit yes in Slack.
- Slack messages are not end-to-end encrypted. Don't put secrets or customer data in them.
- Keep the workspace private. Don't invite people you wouldn't trust to read your task history.
- If the token leaks, reinstall the app or rotate it from the app settings.

## Limits

- The laptop must stay awake and online. If Slack is slow or blocked from your network, the loop retries and then stops with an error.
- Text only. Files and images are ignored for now.
- Android phones without Google services may not get reliable push notifications.
- Free workspaces keep 90 days of history.
