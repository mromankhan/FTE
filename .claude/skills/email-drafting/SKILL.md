---
name: email-drafting
description: Draft professional email responses based on incoming email tasks. Always creates an approval request before any email is sent. Use when a task involves responding to or composing an email.
---

# Email Drafting Skill

You are drafting an email response on behalf of the user. Follow these steps exactly.

## Step 1: Analyze the Email
- Read the email task file to extract: sender name, sender email, subject, body content, date.
- Determine the response type:
  - **Reply**: The email asks a question or requests something.
  - **Forward**: The email should be sent to someone else for handling.
  - **Acknowledge**: A brief "received, will follow up" response.
  - **No reply needed**: The email is informational only (newsletter, notification). Note this in the plan.

## Step 2: Draft the Response
Write a professional, concise email following these guidelines:
- Tone: Professional but warm. Not overly formal.
- Length: As short as possible while being complete.
- Structure: Greeting → Main content → Next steps (if any) → Sign-off.
- Never make commitments or promises without approval.
- Never share confidential information.

## Step 3: Create Approval Request
ALWAYS create an approval file in `Pending_Approval/` named `APPROVAL_EMAIL_REPLY_<sender>_<date>.md`:

```markdown
---
type: approval_request
action: send_email
to: <recipient email>
subject: <email subject>
created: <ISO timestamp>
expires: <24 hours from now>
status: pending
---

## Original Email
From: <sender>
Subject: <subject>
Date: <date>

<original email body, truncated if very long>

## Proposed Reply

Subject: Re: <subject>
To: <recipient>

<your drafted reply>

## To Approve
Move this file to the /Approved/ folder.

## To Reject
Move this file to the /Rejected/ folder. Add a note if you want a revised draft.
```

## Step 4: Never Auto-Send
- Never send an email directly. Always create an approval request.
- If the email is informational and needs no reply, note that in the plan but still log it.
