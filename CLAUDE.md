# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Personal AI Employee (Digital FTE) system that creates an autonomous agent using Claude Code as the reasoning engine and Obsidian as the management dashboard. The system monitors personal/business communications (Gmail, WhatsApp), manages tasks, handles approvals, and executes actions through MCP servers.

**Core Architecture**: Perception (Watchers) → Reasoning (Claude Code) → Action (MCP Servers)

## Critical Development Principles

### Security First
- **NEVER** commit credentials, API keys, or tokens
- All sensitive data goes in `.env` files (add to `.gitignore` immediately)
- Banking/payment actions ALWAYS require human approval (HITL pattern)
- Use `DRY_RUN=true` environment variable during development
- Every action must be logged to `/Vault/Logs/YYYY-MM-DD.json`

### Human-in-the-Loop (HITL) Pattern
Sensitive actions require explicit approval:
1. Create approval file in `/Vault/Pending_Approval/`
2. User reviews and moves to `/Approved/` or `/Rejected/`
3. Orchestrator executes only approved actions
4. Log result and move to `/Done/`

**Always require approval for**: payments, emails to new contacts, social media posts/replies, file deletions, bulk operations

### Agent Skills Architecture
All AI functionality MUST be implemented as Agent Skills (not inline code). Skills are reusable, testable modules that encapsulate specific capabilities. See `platform.claude.com/docs/en/agents-and-tools/agent-skills/overview` for details.

## Vault Structure (Obsidian)

The Obsidian vault is the system's memory and GUI:

```
/Vault/
├── Dashboard.md              # Real-time summary (bank balance, tasks, messages)
├── Company_Handbook.md        # Rules of engagement for the AI
├── Business_Goals.md          # Objectives, metrics, audit rules
├── /Needs_Action/            # Watchers drop new tasks here
├── /Plans/                   # Claude creates execution plans here
├── /In_Progress/             # Tasks currently being worked
├── /Pending_Approval/        # Actions awaiting human review
├── /Approved/                # Human-approved actions ready to execute
├── /Rejected/                # Rejected actions (for learning)
├── /Done/                    # Completed tasks (archive)
├── /Logs/                    # Audit trail (JSON format)
├── /Accounting/              # Financial records
├── /Invoices/                # Generated invoices
└── /Briefings/               # Weekly CEO briefings
```

## Key Components

### 1. Watchers (Perception Layer)
Lightweight Python scripts that monitor external sources and create `.md` files in `/Needs_Action/`:

- **gmail_watcher.py**: Monitors Gmail for unread important messages
- **whatsapp_watcher.py**: Uses Playwright to detect urgent WhatsApp messages
- **filesystem_watcher.py**: Monitors drop folders for new files
- **finance_watcher.py**: Tracks bank transactions

All watchers inherit from `BaseWatcher` class with:
- `check_for_updates()`: Poll external source
- `create_action_file()`: Write `.md` to `/Needs_Action/`
- `run()`: Continuous loop with error handling

### 2. Orchestrator (Master Process)
`orchestrator.py` is the main control loop:
- Monitors `/Needs_Action/` folder for new tasks
- Triggers Claude Code to process tasks
- Watches `/Approved/` folder to execute actions via MCP
- Implements scheduling (cron-like) for periodic tasks
- Manages state files for Ralph Wiggum loops

### 3. MCP Servers (Action Layer)
Model Context Protocol servers execute external actions. Configure in `~/.config/claude-code/mcp.json`:

**Required servers**:
- `email-mcp`: Send/draft emails (Gmail API)
- `browser-mcp`: Navigate websites, fill forms (Playwright)
- `calendar-mcp`: Schedule events
- `filesystem`: Read/write vault files (built-in)

**Optional servers** (Silver/Gold tier):
- `slack-mcp`: Team communications
- `odoo-mcp`: Accounting system integration (Gold tier)
- `social-mcp`: LinkedIn/Twitter posting (Silver tier)

### 4. Ralph Wiggum Loop (Autonomous Execution)
A Stop hook pattern that keeps Claude iterating until tasks complete:

**How it works**:
1. Orchestrator creates state file with task prompt
2. Claude processes task
3. Stop hook intercepts exit
4. Checks completion condition (file in `/Done/` or `<promise>TASK_COMPLETE</promise>`)
5. If incomplete, re-inject prompt and continue
6. If complete or max iterations reached, allow exit

Reference: `github.com/anthropics/claude-code/tree/main/.claude/plugins/ralph-wiggum`

## Development Commands

### Setup (First Time)
```bash
# Install dependencies
npm install -g pm2  # Process manager for watchers
pip install watchdog playwright google-api-python-client

# Create Obsidian vault
mkdir -p Vault/{Needs_Action,Plans,In_Progress,Pending_Approval,Approved,Rejected,Done,Logs,Accounting,Invoices,Briefings}

# Create .env file (NEVER commit this)
cat > .env << EOF
GMAIL_CLIENT_ID=your_client_id
GMAIL_CLIENT_SECRET=your_client_secret
BANK_API_TOKEN=your_token
WHATSAPP_SESSION_PATH=/secure/path/session
DRY_RUN=true
EOF

# Initialize git and ignore sensitive files
git init
echo ".env" >> .gitignore
echo "Vault/Logs/" >> .gitignore
echo "**/credentials.json" >> .gitignore
```

### Running Watchers
```bash
# Start watchers with PM2 (keeps them alive)
pm2 start gmail_watcher.py --interpreter python3 --name gmail
pm2 start whatsapp_watcher.py --interpreter python3 --name whatsapp
pm2 start filesystem_watcher.py --interpreter python3 --name files

# Save PM2 config for auto-start on reboot
pm2 save
pm2 startup

# Monitor watchers
pm2 status
pm2 logs

# Stop all watchers
pm2 stop all
```

### Running Orchestrator
```bash
# Development mode (dry run, no real actions)
DRY_RUN=true python orchestrator.py

# Production mode
DRY_RUN=false python orchestrator.py
```

### Testing
```bash
# Test a single watcher manually
python gmail_watcher.py --once  # Run one check cycle

# Trigger Claude processing manually
claude --cwd /path/to/Vault "Check /Needs_Action and process pending tasks"

# Test MCP server connection
claude "Use the email MCP to draft a test message"
```

## File Naming Conventions

Watchers and Claude create files following these patterns:
- Tasks: `EMAIL_<id>.md`, `WHATSAPP_<id>.md`, `FILE_<name>.md`
- Plans: `PLAN_<description>.md`
- Approvals: `APPROVAL_<action>_<target>_<date>.md`
- Logs: `YYYY-MM-DD.json`
- Briefings: `YYYY-MM-DD_Monday_Briefing.md`

All task files include YAML frontmatter:
```yaml
---
type: email | whatsapp | payment | social
from: sender_identifier
subject: brief_description
received: ISO_timestamp
priority: high | medium | low
status: pending | in_progress | completed | rejected
---
```

## Error Handling

### Retry Logic
Use `@with_retry` decorator for transient errors:
```python
@with_retry(max_attempts=3, base_delay=1, max_delay=60)
def call_api():
    # API call here
```

### Graceful Degradation
- Gmail API down → Queue emails locally
- Banking API timeout → NEVER auto-retry payments, require fresh approval
- Claude unavailable → Watchers continue collecting, queue grows
- Vault locked → Write to temp folder, sync later

### Process Monitoring
`watchdog.py` monitors and restarts critical processes if they crash. Runs continuously and alerts humans on failures.

## Tier-Specific Features

**Bronze (MVP)**:
- Single watcher (Gmail OR filesystem)
- Basic Claude reasoning
- Vault folder structure
- All functionality as Agent Skills

**Silver (Functional)**:
- 2+ watchers (Gmail + WhatsApp + LinkedIn)
- Plan.md generation
- One MCP server (email)
- HITL approval workflow
- LinkedIn auto-posting
- Scheduled tasks (cron)

**Gold (Autonomous)**:
- Full cross-domain integration
- Multiple MCP servers
- Weekly CEO Briefing with accounting audit
- Odoo Community integration (self-hosted accounting)
- Facebook/Instagram/Twitter integration
- Ralph Wiggum autonomous loops
- Error recovery

**Platinum (Production)**:
- Cloud VM deployment (24/7 operation)
- Work-zone specialization (Cloud drafts, Local approves)
- Vault sync via Git/Syncthing
- Claim-by-move rule for multi-agent coordination
- Cloud Odoo deployment with HTTPS
- Health monitoring and alerting

## Code Patterns

### Base Watcher Template
```python
from base_watcher import BaseWatcher
from pathlib import Path

class MyWatcher(BaseWatcher):
    def __init__(self, vault_path: str):
        super().__init__(vault_path, check_interval=60)
        # Initialize API clients

    def check_for_updates(self) -> list:
        # Poll external source
        # Return list of new items
        pass

    def create_action_file(self, item) -> Path:
        # Create .md file in self.needs_action
        # Return filepath
        pass
```

### MCP Action Execution
```python
# In orchestrator.py or action handler
if DRY_RUN:
    logger.info(f'[DRY RUN] Would execute: {action}')
    return

# Execute via MCP
result = await mcp_client.execute(action)

# Log result
log_entry = {
    "timestamp": datetime.now().isoformat(),
    "action_type": action['type'],
    "actor": "claude_code",
    "result": result.status,
    "approved_by": "human"
}
```

### Approval File Creation
```python
approval_content = f'''---
type: approval_request
action: {action_type}
target: {target}
created: {datetime.now().isoformat()}
expires: {(datetime.now() + timedelta(days=1)).isoformat()}
status: pending
---

## Action Details
{details}

## To Approve
Move this file to /Approved folder.

## To Reject
Move this file to /Rejected folder.
'''
```

## Common Workflows

### Invoice Generation Flow
1. WhatsApp watcher detects "invoice" keyword → creates `/Needs_Action/WHATSAPP_*.md`
2. Orchestrator triggers Claude
3. Claude reads request + `/Accounting/Rates.md` → generates invoice PDF → creates approval request
4. Human moves approval file to `/Approved/`
5. Orchestrator calls email MCP to send invoice
6. Claude logs transaction → moves files to `/Done/` → updates Dashboard

### Weekly CEO Briefing
1. Cron triggers orchestrator Sunday 11 PM
2. Claude reads `/Business_Goals.md`, `/Done/*`, `/Accounting/Current_Month.md`
3. Calculates revenue, identifies bottlenecks, checks subscriptions
4. Generates `/Briefings/YYYY-MM-DD_Monday_Briefing.md`
5. Updates Dashboard with summary

### Payment Processing
1. Finance watcher detects new invoice → `/Needs_Action/PAYMENT_*.md`
2. Claude checks amount against rules in `Company_Handbook.md`
3. If < $50 and recurring → auto-approve, if > $50 → create approval request
4. Human approves
5. Browser MCP logs into payment portal, navigates to payment form, fills details
6. STOPS before clicking "Submit" → creates final approval
7. Human confirms → MCP clicks submit → logs result

## Resources

**Prerequisites**:
- Claude Code fundamentals: `agentfactory.panaversity.org/docs/AI-Tool-Landscape/claude-code-features-and-workflows`
- MCP introduction: `modelcontextprotocol.io/introduction`
- Agent Skills: `platform.claude.com/docs/en/agents-and-tools/agent-skills/overview`
- Playwright automation: `playwright.dev/python/docs/intro`
- Gmail API: `developers.google.com/gmail/api/quickstart`

**Advanced**:
- Ralph Wiggum reference: `github.com/anthropics/claude-code/tree/main/.claude/plugins/ralph-wiggum`
- MCP server examples: `github.com/anthropics/mcp-servers`
- Odoo API (Gold tier): `odoo.com/documentation/19.0/developer/reference/external_api.html`

## Platform Notes

- **Platform**: Windows (win32)
- **Python**: Use version 3.13 or higher
- **Node.js**: v24+ LTS required for MCP servers
- **Paths**: Use forward slashes in code, backslashes in Windows-specific commands
- **Process management**: PM2 works cross-platform for keeping watchers alive

## Submission Checklist

When ready to submit hackathon project:
- [ ] All secrets in `.env` (not committed)
- [ ] README.md with setup instructions
- [ ] Demo video (5-10 minutes)
- [ ] Security disclosure in README
- [ ] Tier declaration (Bronze/Silver/Gold/Platinum)
- [ ] GitHub repository (public or judge access)
- [ ] Submit form: `forms.gle/JR9T1SJq5rmQyGkGA`
