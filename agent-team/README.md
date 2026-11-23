# agent-team

A delivery team for any project, as three roles that share one task pool. Each role runs in its own session, started by you, so you can watch all of them.

| Role | Skill | Where it runs | Job |
|---|---|---|---|
| PM / architect | `/agent-team:pm` | its own session | Plan, design, create and triage issues, review PRs, gate dev → main, and tell you which prompts to start next |
| Engineer | `/agent-team:engineer` | its own session | Data / backend / distributed-systems implementation; picks a task, branches, merges to dev, reports on the issue |
| QA | `/agent-team:qa` | its own session | Tests features, E2E and integration, files bugs and gap tasks, issues verdicts |

The roles never start each other, never spawn subagents or background sessions, and cannot message one another. The task pool is the only channel: every state change is an issue comment and a label move, and each role re-reads its issue for new comments before each step. You read everything in the pool and in the sessions themselves.

The PM can watch the team: `/loop /agent-team:pm Monitor the pool` re-reads the pool on a schedule, answers questions, reviews finished PRs, re-orders and assigns tasks by labels and comments, and tells you which new session to start. Engineers can keep watching for new work with `/loop /agent-team:engineer Take the next ready issue and keep watching`. Both loops only read and update the pool.

## How the team works

```
        you start each session
   PM session ─ plan, issues, review ─┐
                                      ▼
                          task pool (GitHub Issues)
                                      ▲
   engineer sessions ×N ── comments, labels, PRs into dev
   QA session ───────────── verdicts, bugs (role:eng), gaps (role:pm)
```

- **Task pool**: GitHub Issues, driven through `gh` (falls back to `TASKS.md` without a remote).
- **Branches**: `dev/<YYYYMMDD>-<issue>` from the latest `main`; `feature/<issue>-<slug>` from the dev branch.
- **Merging**: engineer merges feature → dev after green checks; docs-only changes merge directly. The PM opens dev → main after QA signs off and merges it only when you say to.
- **Rules baked in**: no code comments, no agent attribution in commits or PRs, no schema or migration files (raised as `role:pm` issues for you to decide).

The full contract is in [`references/protocol.md`](references/protocol.md). Edit it to change labels, branch names or merge rules for every role at once.

## Install

Add this repo as a marketplace and install:

```
/plugin marketplace add /Users/fredbot/work/skills
/plugin install agent-team@fred-skills
```

Requires `gh` authenticated (`gh auth status`) in projects that use GitHub Issues.

## Use

```
/agent-team:pm Plan <goal>, create the issues, and tell me what to start.
/agent-team:engineer Take #12.
/agent-team:qa Verify #12.
```
