# agent-team

A delivery team for any project, as three roles that share one task pool.

| Role | Skill | Subagent | Job |
|---|---|---|---|
| PM / architect | `/agent-team:pm` | (runs in your session) | Plan, design, create and triage issues, assign and parallelize agents, review PRs, gate dev → main |
| Engineer | `/agent-team:engineer` | `agent-team:engineer` | Data / backend / distributed-systems implementation; picks tasks, branches, merges to dev, reports, repeats |
| QA | `/agent-team:qa` | `agent-team:qa` | Tests features, E2E and integration, files bugs and gap tasks, issues verdicts |

The PM runs in your main session and spawns engineer and QA agents. Each can also be run alone: `/agent-team:engineer`, `/agent-team:qa`.

## How the team works

```
          plan, issues, assign
   PM  ───────────────────────────►  engineer ×N (parallel, worktrees)
    ▲                                    │ feature → dev, merge on green CI
    │ verdicts, gaps                     ▼  (docs merge without CI)
    └──────────────  QA  ◄──── role:qa issue ──┘
                      │ bugs (role:eng)
                      └────────────► back into the pool, PM triages
```

- **Task pool**: GitHub Issues, driven through `gh` (falls back to `TASKS.md` without a remote).
- **Branches**: `dev/<YYYYMMDD>-<issue>` from the latest `main`; `feature/<issue>-<slug>` from the dev branch.
- **Merging**: engineer merges feature → dev after green checks; docs-only changes merge directly. Only the PM merges dev → main, after QA signs off.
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
/agent-team:pm Build <goal>. Plan it, create the issues, and run the team.
/agent-team:engineer Take the next ready issue.
/agent-team:qa Verify what landed on the latest dev branch.
```
