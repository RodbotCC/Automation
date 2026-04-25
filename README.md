# Automation

Per-lead automation workspace for Comeketo Catering. Routines run on a daily
cycle against André's owned leads in Close.com.

## Layout

```
.env              # local secrets (gitignored)
.env.example      # template
autodre.txt       # inbox guardrails — source of truth for routines
scripts/          # runnable automation scripts
leads/<name>/     # one folder per lead
  lead.json       # latest Close lead payload (refreshed by sync_leads.py)
```

Routines read `leads/<name>/lead.json` (and `autodre.txt`) for context, then
write their own outputs as siblings inside the same folder.

## Setup

```
cp .env.example .env
# edit .env and paste your CLOSE_API_KEY and CLOSE_USER_ID
```

## Sync leads

Pulls every lead matching the André saved search and creates / refreshes
`leads/<name>/lead.json`. Idempotent.

```
python3 scripts/sync_leads.py
```
