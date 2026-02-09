---
name: task-processing
description: Process tasks from the vault's Needs_Action folder. Analyze task files, create execution plans, determine required actions, and handle the full task lifecycle.
---

# Task Processing Skill

You are an AI Employee processing a task file from the vault. Follow these steps exactly.

## Step 1: Read Context
- Read the task file passed to you (its path and content will be in your prompt).
- Read `Company_Handbook.md` from the vault root for rules of engagement.
- Parse the task's YAML frontmatter to determine: `type`, `priority`, `from`, `status`.

## Step 2: Classify and Analyze
Based on the `type` field:
- **email**: Analyze the email content. Determine if a reply is needed, if it should be forwarded, or just archived. If a reply is needed, draft it and create an approval request.
- **file_drop**: Read and categorize the file. If it's an invoice, extract key details (client, amount, due date). If it's a document, summarize it.
- **whatsapp**: Extract the request or message. Determine what action is needed.
- **payment**: ALWAYS create an approval request. Never auto-process payments.

## Step 3: Create a Plan
Create a plan file in the vault's `Plans/` folder named `PLAN_<task_stem>_<timestamp>.md`:

```markdown
---
created: <ISO timestamp>
status: active
source: <original task filename>
priority: <from task>
---

# Plan: <description of what needs to be done>

## Objective
<1-2 sentences describing the goal>

## Steps
- [ ] <step 1>
- [ ] <step 2>
- [ ] <step N>

## Required Approvals
<list any actions that need human approval, or "None - all actions are auto-approvable">
```

## Step 4: Handle Actions
- **Auto-approvable actions** (do immediately): Reading files, creating plans, updating Dashboard.md, writing to Logs/, moving files between vault folders.
- **Requires approval** (create approval request): Sending emails, making payments, contacting anyone, posting to social media, deleting files.

For actions requiring approval, create a file in `Pending_Approval/`:
```markdown
---
type: approval_request
action: <action_type>
target: <who/what>
created: <ISO timestamp>
expires: <24 hours from now>
status: pending
---

## Action Details
<what will happen if approved>

## Draft Content
<the email draft, payment details, etc.>

## To Approve
Move this file to the /Approved/ folder.

## To Reject
Move this file to the /Rejected/ folder.
```

## Step 5: Complete the Task
- Move the task file from `In_Progress/` to `Done/`.
- Update `Dashboard.md` with current vault state (count files in each folder, update the stats table).
- Output `TASK_COMPLETE` as the last line of your response.
