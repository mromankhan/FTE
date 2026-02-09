---
name: dashboard-update
description: Update the Dashboard.md file with current vault state. Scans all vault folders to count pending tasks, approvals, and completed items. Use after processing tasks or when asked to refresh the dashboard.
---

# Dashboard Update Skill

Update the vault's `Dashboard.md` with the current state of all folders.

## Step 1: Scan Vault Folders
Count the `.md` files in each folder:
- `Needs_Action/` → pending tasks
- `In_Progress/` → active tasks
- `Pending_Approval/` → awaiting human review
- `Done/` → completed tasks (count only today's files by checking modification dates)
- `Approved/` → approved but not yet executed

## Step 2: Rewrite Dashboard.md
Overwrite the vault's `Dashboard.md` with this format:

```markdown
---
last_updated: <current ISO timestamp>
---

# AI Employee Dashboard

## Status
- **System**: Active
- **Last check**: <current date and time>
- **Pending Tasks**: <count from Needs_Action>

## Recent Activity
- [<timestamp>] <description of what just happened>

## Pending Approvals
<list each file in Pending_Approval with its action type, or "_None._" if empty>

## Quick Stats
| Metric | Value |
|--------|-------|
| Tasks completed today | <count> |
| Tasks pending | <count> |
| Tasks in progress | <count> |
| Approvals waiting | <count> |
```

## Step 3: Keep It Current
- Preserve the last 10 entries in "Recent Activity" (remove oldest if more than 10).
- Always include the current timestamp in `last_updated` frontmatter.
