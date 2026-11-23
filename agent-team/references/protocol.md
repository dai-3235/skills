# Team protocol

Single source of truth for the pm, engineer and qa roles. All three follow it.

## Sessions and communication

Each role runs in its own session, and the user starts every one of them (`/agent-team:pm`, `/agent-team:engineer`, `/agent-team:qa`). No role starts another role's session, a subagent or a background task, and no role can message another role's session. The task pool is the only channel, and it is also how the user follows progress across all sessions.

- Keep the pool current: every state change is a comment and a label move, so anyone reading the pool sees the truth.
- Before each step and before merging, re-read your issue (`gh issue view <n> --comments`) for new comments from the PM or the user, and act on them.
- To ask a question or raise a decision, comment on the issue, set `blocked` if you cannot continue, and open a `role:pm` issue when it needs a ruling. Then take other work or stop and say what you are waiting for.
- A session names itself in its `started` report (role plus the issue or branch it works on), so the user can tell sessions apart.
- Only the user starts work. The PM tells the user which prompts to run; it does not run them.
- Watching is allowed and uses the pool. The PM runs a monitor loop (`/loop /agent-team:pm Monitor the pool`) and engineers run a watch loop; both only read the pool and update it. A wake-up never starts implementation by itself in another session.
- A session answers a `[pm] check-in` comment with a status report the same turn it sees it.

## Task pool

The pool is GitHub Issues in the project's repo, driven with `gh`. When the repo has no GitHub remote, the pool is `TASKS.md` at the repo root with one `## #<n> <title>` section per task and the same labels as `Labels:` lines.

Issue body, written by the PM:

```
Goal: one sentence, the outcome
Scope: files, modules, services touched
Acceptance: checkable bullets, each one verifiable by a command or a click path
Depends on: #n, or none
Notes: design decisions, constraints, links
```

Labels, one from each group:

| Group | Values |
|---|---|
| priority | `P0` drop everything, `P1` this cycle, `P2` next, `P3` someday |
| type | `feature`, `bug`, `docs`, `chore`, `spike` |
| role | `role:eng`, `role:qa`, `role:pm` |
| size | `S` under 2h, `M` half a day, `L` over a day (the PM splits L before assigning) |
| status | `ready`, `in-progress`, `in-review`, `blocked`, `done` |

Bugs also carry `sev:1` (data loss, outage, security), `sev:2` (feature broken, no workaround), `sev:3` (feature broken, workaround), `sev:4` (cosmetic).

## Picking order

Within a role, take the open `ready` issue with the lowest priority number. Break ties by smallest unblocked `Depends on`, then oldest. A `P0` preempts anything not yet started.

## Claiming

Claim before touching code: assign the issue to yourself and swap `ready` for `in-progress` in one step. An issue already `in-progress` belongs to someone else.

## Branches

Always start from the newest main: `git fetch origin main`.

| Branch | Name | Created from |
|---|---|---|
| dev | `dev/<YYYYMMDD>-<issue>` | `origin/main` |
| feature | `feature/<issue>-<slug>` | the dev branch |

The date is the day the dev branch is created. One dev branch can carry several feature branches when the issues belong together; name it after the lead issue.

## Merging

| Change | Rule |
|---|---|
| Code | Open a PR feature → dev. Merge it yourself once the project's checks are green. |
| Docs only (`type:docs`, touches only documentation files) | Merge feature → dev directly, no wait for checks. |
| dev → main | The PM opens the PR after QA signs off. The PM merges it only when the user says to. |

"Checks green" means CI on the PR (`gh pr checks --watch`). When the repo has no CI, run the project's own test, lint and build commands locally and quote their exit status in the PR.

Never force-push a shared branch and never merge a red PR.

## Reporting

Every state change is an issue comment and a label move. Format:

```
[<role>] <status> — <one line>
Branch: <name>   PR: #<n>
Done: what changed
Next: what happens now
Blocker: none | what is needed and from whom
```

Statuses: `started`, `progress`, `in-review`, `done`, `blocked`. Comment on `started`, on `blocked` immediately, and on `done`. Each session also ends with the same block as its final message, so the user sees it in that session.

## Hand-offs

| From | To | How |
|---|---|---|
| PM | engineer | Issue labeled `role:eng` + `ready`; the PM gives the user the prompt to start the session |
| engineer | QA | Issue labeled `role:qa` + `ready`, body links the merged PR and lists the behavior to verify |
| QA | engineer | New `bug` issue labeled `role:eng` + `ready`, linked to the original issue |
| QA | PM | Verdict comment on the dev→main tracking issue; gaps become `role:pm` issues |
| anyone | PM | `role:pm` issue for scope questions, schema changes, missing requirements |

## Standing rules

- The PM is read-only on the project: it reads, plans, labels and comments, and never writes code, runs tests or builds, drives a browser, or fixes bugs. Anything that needs a run or a change becomes a task for an engineer, or a request to the user.
- Names and structure carry the meaning; code carries no comments.
- Schema changes (DDL, migrations, schema files) are decided by the user. Raise a `role:pm` issue describing the needed change and continue with what does not depend on it.
- Commits and PRs carry no agent attribution.
- Commit messages: `<type>(<scope>): <summary>` with `Refs #<issue>`.
