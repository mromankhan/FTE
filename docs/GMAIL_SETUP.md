# Gmail API Setup Guide

Follow these steps to enable Gmail monitoring for the AI Employee.

## 1. Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **Select a Project** > **New Project**
3. Name it "AI Employee" and click **Create**
4. Make sure the new project is selected

## 2. Enable the Gmail API

1. Go to **APIs & Services** > **Library**
2. Search for "Gmail API"
3. Click on it and press **Enable**

## 3. Configure OAuth Consent Screen

1. Go to **APIs & Services** > **OAuth consent screen**
2. Select **External** user type (or **Internal** if you have Google Workspace)
3. Fill in:
   - App name: `AI Employee`
   - User support email: your email
   - Developer contact: your email
4. Click **Save and Continue**
5. On the **Scopes** page, click **Add or Remove Scopes**
6. Add: `https://www.googleapis.com/auth/gmail.readonly`
7. Click **Save and Continue**
8. On **Test users**, click **Add Users** and add your Gmail address
9. Click **Save and Continue**

## 4. Create OAuth Credentials

1. Go to **APIs & Services** > **Credentials**
2. Click **Create Credentials** > **OAuth 2.0 Client ID**
3. Application type: **Desktop app**
4. Name: `AI Employee Desktop`
5. Click **Create**
6. Click **Download JSON**

## 5. Save Credentials

1. Create the `credentials/` folder in the project root (if not already there)
2. Save the downloaded JSON file as:
   ```
   credentials/credentials.json
   ```
   This file is already in `.gitignore` and will NOT be committed.

## 6. Authenticate

Run the setup command:
```bash
uv run python -m watchers.gmail_watcher --setup
```

This opens a browser window. Sign in with your Google account and grant permission. A `token.json` file will be saved automatically.

## 7. Test

Run a single check:
```bash
uv run python -m watchers.gmail_watcher --once
```

You should see any unread important emails appear as `.md` files in `AI_Employee_Vault/Needs_Action/`.

## 8. Run Continuously

```bash
uv run python -m watchers.gmail_watcher
```

The watcher checks every 120 seconds by default. Change this with the `GMAIL_CHECK_INTERVAL` env variable.

## Troubleshooting

- **"Credentials file not found"**: Make sure `credentials/credentials.json` exists
- **"Access blocked"**: Add your email as a test user in the OAuth consent screen (Step 3.8)
- **Token expired**: Delete `credentials/token.json` and re-run `--setup`
- **Quota exceeded**: Gmail API allows 10,000 queries/day for free
