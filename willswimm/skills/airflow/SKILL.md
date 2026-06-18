---
name: willswim-airflow
description: Manage the local Airflow instance — restart, start, or stop. Use when the user asks to restart, start, or stop Airflow.
disable-model-invocation: true
allowed-tools: Bash(bash *)
---

Manage the local Airflow instance using the project script.

## Commands

- **restart** (default): stop all Airflow processes, then start fresh
- **stop**: kill all Airflow processes
- **start**: start Airflow standalone

## Steps

1. Run the appropriate command:

```bash
./scripts/airflow.sh restart
```

Or if the user asked to just stop:
```bash
./scripts/airflow.sh stop
```

Or if the user asked to just start:
```bash
./scripts/airflow.sh start
```

2. Wait ~15 seconds for the webserver to come up (on start/restart only)
3. Verify port 8081 is listening:

```bash
lsof -i :8081 -P | grep LISTEN
```

4. Report the result — Airflow UI is at http://localhost:8081
