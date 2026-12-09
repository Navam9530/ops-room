# Ops Room

An incident response room: a commander who coordinates triage, investigation and communications, wide in the middle (the investigation lead has three analysts).

A sample family for Protean: 11 agents in 3 layers, and every agent that has sub-agents has at least two. It uses MCP servers, skills and hooks, so it can be used to try out each of them.

## The agents

```text
Incident Commander (commander)
├── Triage Lead (triage)
│   ├── Severity Rater (severity-rater)
│   └── Router (router)
├── Investigation Lead (investigation)
│   ├── Log Analyst (log-analyst)
│   ├── Metrics Analyst (metrics-analyst)
│   └── Change Auditor (change-auditor)
└── Communications Lead (comms)
    ├── Status Writer (status-writer)
    └── Stakeholder Liaison (stakeholder-liaison)
```

## MCP servers

| Agent | Server | Kind | What it does |
| --- | --- | --- | --- |
| Incident Commander | `incidents` | started by Protean, http | Opens, updates and lists the incidents of the session, in memory (Python, streamable HTTP). |
| Investigation Lead | `runbooks` | started by Protean, stdio | Six runbooks, searchable by symptom (Python, stdio). |

## Skills

| Agent | Skill | What it does |
| --- | --- | --- |
| Incident Commander | `postmortem-template` | The blameless post-mortem template (text only). |
| Severity Rater | `severity-matrix` | Computes SEV1 to SEV4 from impact, users and revenue risk (Python). |
| Log Analyst | `log-grep` | Searches a log with context (bash). |
| Metrics Analyst | `trend-check` | Direction and slope of a series of values (Python). |
| Status Writer | `status-update-style` | How a status update is written (text only). |

## Hooks

| Hook | Agent | Event | Command | What it does |
| --- | --- | --- | --- | --- |
| `compact-pre` | Investigation Lead | preCompact | `python3 compact.py pre` (in `hooks/investigation/compaction/`) | Logs why and how large the context was before it is compacted (Python). |
| `compact-post` | Investigation Lead | postCompact | `python3 compact.py post` (in `hooks/investigation/compaction/`) | Logs the result of compaction and the share of tokens saved; shares the folder `compaction`. |
| `pager` | Incident Commander | turnEnd | `bash page.sh` (in `hooks/commander/pager/`) | Pages the on-call channel when a turn ends badly; needs PAGER_URL (bash and curl). |
| `chat-stamp` | Incident Commander | agentEnd | `date -u +%FT%TZ >> "${TMPDIR:-/tmp}/ops-room-chats.log"` | No folder: one line in a log file when the commander ends, once per chat (shell one-liner). |

## What you need installed

- python3: Python 3.10 or newer
- bash: bash
- curl: curl

Nothing is installed for you: the servers and scripts use only the standard library of these tools.

## Values to set

Protean asks for a value for every name the family lists before it can be saved. They stay on your computer and are never published.

| Name | Where | What to put |
| --- | --- | --- |
| `PAGER_URL` | hook `pager` | A pager webhook URL. Anything that is not https is only printed. |

## Try it

- Alert: checkout latency p99 went from 400 ms to 6 s at 14:05 and 12 percent of requests time out. Start an incident.
- Users report they cannot log in since the 15:10 deploy. Run the incident and write the first status update.

## Files the hooks and servers write

Some scripts write logs or notes next to themselves. Those folders have a `.gitignore`, so they are not published.
