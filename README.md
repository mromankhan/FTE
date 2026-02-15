# Personal AI Employee - Digital FTE

An autonomous AI agent that manages personal and business affairs 24/7 using Claude Code as the reasoning engine and Obsidian as the management dashboard.

**Tier: Silver**

## Architecture

```
External Sources (Gmail, WhatsApp, LinkedIn, Files)
        |
        v
  Perception Layer (Python Watchers)
        |
        v
  Obsidian Vault (Local Markdown - Memory & GUI)
   /Needs_Action/ -> /Plans/ -> /Pending_Approval/ -> /Done/
        |
        v
  Reasoning Layer (Claude Code + Agent Skills)
        |
        v
  Action Layer (MCP Servers - Email, Browser)
        |
        v
  Human-in-the-Loop (Approval workflow)
```

### Components

| Component | Technology | Purpose |
|-----------|-----------|---------|
| Brain | Claude Code | Reasoning engine, task processing |
| Memory/GUI | Obsidian (local markdown) | Dashboard, knowledge base |
| Gmail Watcher | Python + Gmail API | Monitor unread important emails |
| WhatsApp Watcher | Python + Playwright | Monitor WhatsApp for keyword messages |
| LinkedIn Watcher | Python + Playwright | Monitor notifications + auto-post |
| File Watcher | Python + watchdog | Monitor drop folder for new files |
| Email MCP | Node.js + Gmail API | Send/draft/search emails |
| Orchestrator | Python | Coordinate watchers, trigger Claude, execute approved actions |
| Agent Skills | SKILL.md files | task-processing, email-drafting, dashboard-update, linkedin-posting |

## Prerequisites

- Python 3.13+
- Node.js v24+ LTS
- Claude Code (active subscription)
- Obsidian v1.10.6+ (free)

## Setup

### 1. Clone and install dependencies

```bash
git clone <repo-url>
cd FTE

# Python dependencies
uv sync

# Install Playwright browsers
playwright install chromium

# Email MCP server
cd mcp-servers/email-mcp && npm install && cd ../..
```

### 2. Configure environment

```bash
cp .env.example .env
# Edit .env with your settings
```

### 3. Gmail Setup

Follow the instructions in `docs/GMAIL_SETUP.md` to:
1. Create a Google Cloud project
2. Enable the Gmail API
3. Download OAuth credentials to `credentials/credentials.json`
4. Run first-time auth: `uv run python -m watchers.gmail_watcher --setup`

### 4. WhatsApp Setup (Silver tier)

```bash
# First-time: scan QR code to link WhatsApp Web
uv run python -m watchers.whatsapp_watcher --setup
```

### 5. LinkedIn Setup (Silver tier)

```bash
# First-time: log in to LinkedIn
uv run python -m watchers.linkedin_watcher --setup
```

## Usage

### Run the Orchestrator

```bash
# Development mode (dry run, no real actions)
uv run python orchestrator.py

# Single cycle
uv run python orchestrator.py --once
```

### Run Watchers

```bash
# Individual watchers
uv run python -m watchers.gmail_watcher
uv run python -m watchers.filesystem_watcher
uv run python -m watchers.whatsapp_watcher
uv run python -m watchers.linkedin_watcher

# Single check (for testing)
uv run python -m watchers.gmail_watcher --once
```

### LinkedIn Auto-Posting

```bash
# Post directly (goes through approval workflow in DRY_RUN)
uv run python -m watchers.linkedin_watcher --post "Your post content here"

# Post from a file
uv run python -m watchers.linkedin_watcher --post-file path/to/post.md
```

### Keep Watchers Alive with PM2

```bash
npm install -g pm2

pm2 start "uv run python -m watchers.gmail_watcher" --name gmail
pm2 start "uv run python -m watchers.filesystem_watcher" --name files
pm2 start "uv run python -m watchers.whatsapp_watcher" --name whatsapp
pm2 start "uv run python -m watchers.linkedin_watcher" --name linkedin
pm2 start "uv run python orchestrator.py" --name orchestrator

pm2 save
pm2 startup
```

## Vault Folder Structure

```
AI_Employee_Vault/
  Dashboard.md            # Real-time system status
  Company_Handbook.md     # Rules of engagement
  Business_Goals.md       # Objectives and metrics
  Inbox/                  # Drop folder for files
  Needs_Action/           # Watchers create tasks here
  Plans/                  # Claude creates execution plans
  In_Progress/            # Tasks being worked on
  Pending_Approval/       # Actions awaiting human review
  Approved/               # Human-approved actions
  Rejected/               # Rejected actions
  Done/                   # Completed tasks
  Logs/                   # JSON audit trail
  Accounting/             # Financial records
  Invoices/               # Generated invoices
  Briefings/              # CEO briefings
```

## Human-in-the-Loop (HITL) Workflow

All sensitive actions go through approval:

1. AI detects a task (e.g., email needs reply)
2. AI drafts a response and creates an approval file in `Pending_Approval/`
3. User reviews the draft in Obsidian
4. User moves file to `Approved/` (or `Rejected/`)
5. Orchestrator executes the approved action via MCP
6. Result is logged and files move to `Done/`

**Always requires approval**: sending emails, payments, social media posts, contacting people, file deletions.

## Security

- All credentials stored in `.env` (never committed to git)
- `.gitignore` excludes `.env`, `credentials/`, and log files
- `DRY_RUN=true` mode prevents real actions during development
- HITL pattern prevents unauthorized external actions
- All actions logged to `Vault/Logs/` with timestamps and actor info
- Session data for WhatsApp/LinkedIn stored locally only

## Agent Skills

| Skill | Description |
|-------|-------------|
| task-processing | Process tasks from Needs_Action, create plans, handle lifecycle |
| email-drafting | Draft email replies with HITL approval |
| dashboard-update | Refresh Dashboard.md with current vault state |
| linkedin-posting | Generate LinkedIn posts for sales with HITL approval |

## MCP Servers

| Server | Tools | Status |
|--------|-------|--------|
| email-mcp | send_email, draft_email, search_emails, get_email | Implemented |

Configure in `.mcp.json` at the project root.

## Project Structure

```
FTE/
  .claude/skills/         # Agent Skills (SKILL.md files)
  .mcp.json               # MCP server configuration
  watchers/               # Python watcher scripts
    base_watcher.py       # Abstract base class
    gmail_watcher.py      # Gmail monitoring
    whatsapp_watcher.py   # WhatsApp monitoring (Playwright)
    linkedin_watcher.py   # LinkedIn monitoring + auto-posting
    filesystem_watcher.py # File drop monitoring
  mcp-servers/
    email-mcp/            # Gmail MCP server (Node.js)
  orchestrator.py         # Master coordination process
  scripts/                # Batch scripts and scheduling
  credentials/            # OAuth tokens (gitignored)
  docs/                   # Setup documentation
  AI_Employee_Vault/      # Obsidian vault (the system's brain)
```
