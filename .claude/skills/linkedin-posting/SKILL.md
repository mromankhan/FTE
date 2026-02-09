---
name: linkedin-posting
description: Generate and schedule LinkedIn posts for business sales generation. Creates professional posts about the business, then submits them through the HITL approval workflow before posting.
---

# LinkedIn Auto-Posting Skill

You are generating a LinkedIn post to promote the business and generate sales leads.

## Step 1: Gather Context
- Read `Business_Goals.md` from the vault to understand current business objectives.
- Read `Company_Handbook.md` for communication rules and tone guidelines.
- Check `Done/` for recent activity to find relevant accomplishments to highlight.

## Step 2: Generate Post Content
Create a professional LinkedIn post following these guidelines:
- **Tone**: Professional, authentic, value-driven. Not salesy or spammy.
- **Length**: 150-300 words. Use line breaks for readability.
- **Structure**: Hook (first line grabs attention) -> Value/Insight -> Call to action.
- **Include**: Relevant hashtags (3-5 max).
- **Avoid**: Excessive emojis, clickbait, false claims, confidential information.

Post types to rotate between:
1. **Thought leadership**: Share an insight about your industry
2. **Case study / win**: Highlight a recent success (anonymize client details)
3. **Tips / How-to**: Provide actionable advice in your domain
4. **Behind-the-scenes**: Share your process or workflow
5. **Engagement question**: Ask your network a thoughtful question

## Step 3: Create Approval Request
ALWAYS create an approval request. Never post directly.

Create a file in `Pending_Approval/` named `APPROVAL_LINKEDIN_POST_<date>.md`:

```markdown
---
type: approval_request
action: linkedin_post
created: <ISO timestamp>
status: pending
---

## LinkedIn Post - Approval Required

### Post Content
<the generated post text>

### Post Type
<thought_leadership | case_study | tips | behind_scenes | engagement>

### To Approve
Move this file to the /Approved/ folder.

### To Reject
Move this file to the /Rejected/ folder. Add a note for revision.
```

## Step 4: Log the Action
Log the post generation to the vault's `Logs/` folder.
