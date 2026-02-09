#!/usr/bin/env node

/**
 * Email MCP Server - Gmail integration for the AI Employee.
 *
 * Provides tools for:
 *   - send_email: Send an email via Gmail
 *   - draft_email: Create a draft in Gmail
 *   - search_emails: Search Gmail messages
 *   - get_email: Get full content of a specific email
 *
 * Requires OAuth2 credentials (token.json) created by the Gmail watcher setup.
 *
 * Environment variables:
 *   GMAIL_CREDENTIALS_PATH - path to OAuth client credentials.json
 *   GMAIL_TOKEN_PATH       - path to token.json (from OAuth flow)
 *   DRY_RUN                - if "true", log actions without executing
 */

import { McpServer } from "@modelcontextprotocol/sdk/server/mcp.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import { google } from "googleapis";
import { readFileSync, writeFileSync, existsSync } from "fs";
import { z } from "zod";

// --- Configuration ---

const CREDENTIALS_PATH =
  process.env.GMAIL_CREDENTIALS_PATH || "../../credentials/credentials.json";
const TOKEN_PATH =
  process.env.GMAIL_TOKEN_PATH || "../../credentials/token.json";
const DRY_RUN = (process.env.DRY_RUN || "true").toLowerCase() === "true";

// --- Gmail Auth ---

function getGmailService() {
  if (!existsSync(CREDENTIALS_PATH)) {
    throw new Error(
      `Credentials file not found: ${CREDENTIALS_PATH}. ` +
        `Run the Gmail watcher --setup first.`
    );
  }
  if (!existsSync(TOKEN_PATH)) {
    throw new Error(
      `Token file not found: ${TOKEN_PATH}. ` +
        `Run the Gmail watcher --setup first to complete OAuth.`
    );
  }

  const credentials = JSON.parse(readFileSync(CREDENTIALS_PATH, "utf-8"));
  const token = JSON.parse(readFileSync(TOKEN_PATH, "utf-8"));

  const { client_id, client_secret } =
    credentials.installed || credentials.web || {};
  if (!client_id || !client_secret) {
    throw new Error("Invalid credentials.json format.");
  }

  const oauth2Client = new google.auth.OAuth2(
    client_id,
    client_secret,
    "http://localhost"
  );
  oauth2Client.setCredentials(token);

  return google.gmail({ version: "v1", auth: oauth2Client });
}

// --- Helpers ---

function encodeEmail({ to, subject, body, cc, bcc }) {
  const lines = [
    `To: ${to}`,
    cc ? `Cc: ${cc}` : null,
    bcc ? `Bcc: ${bcc}` : null,
    `Subject: ${subject}`,
    "MIME-Version: 1.0",
    'Content-Type: text/plain; charset="UTF-8"',
    "",
    body,
  ]
    .filter(Boolean)
    .join("\r\n");

  return Buffer.from(lines).toString("base64url");
}

// --- MCP Server ---

const server = new McpServer({
  name: "email-mcp",
  version: "1.0.0",
});

// Tool: send_email
server.tool(
  "send_email",
  "Send an email via Gmail. Requires prior HITL approval for new contacts.",
  {
    to: z.string().describe("Recipient email address"),
    subject: z.string().describe("Email subject line"),
    body: z.string().describe("Email body text"),
    cc: z.string().optional().describe("CC recipients (comma-separated)"),
    bcc: z.string().optional().describe("BCC recipients (comma-separated)"),
  },
  async ({ to, subject, body, cc, bcc }) => {
    if (DRY_RUN) {
      return {
        content: [
          {
            type: "text",
            text: `[DRY RUN] Would send email:\n  To: ${to}\n  Subject: ${subject}\n  Body: ${body.slice(0, 200)}...`,
          },
        ],
      };
    }

    try {
      const gmail = getGmailService();
      const raw = encodeEmail({ to, subject, body, cc, bcc });

      const result = await gmail.users.messages.send({
        userId: "me",
        requestBody: { raw },
      });

      return {
        content: [
          {
            type: "text",
            text: `Email sent successfully!\n  Message ID: ${result.data.id}\n  To: ${to}\n  Subject: ${subject}`,
          },
        ],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: `Failed to send email: ${error.message}`,
          },
        ],
        isError: true,
      };
    }
  }
);

// Tool: draft_email
server.tool(
  "draft_email",
  "Create an email draft in Gmail (does not send).",
  {
    to: z.string().describe("Recipient email address"),
    subject: z.string().describe("Email subject line"),
    body: z.string().describe("Email body text"),
    cc: z.string().optional().describe("CC recipients"),
  },
  async ({ to, subject, body, cc }) => {
    if (DRY_RUN) {
      return {
        content: [
          {
            type: "text",
            text: `[DRY RUN] Would create draft:\n  To: ${to}\n  Subject: ${subject}`,
          },
        ],
      };
    }

    try {
      const gmail = getGmailService();
      const raw = encodeEmail({ to, subject, body, cc });

      const result = await gmail.users.drafts.create({
        userId: "me",
        requestBody: { message: { raw } },
      });

      return {
        content: [
          {
            type: "text",
            text: `Draft created!\n  Draft ID: ${result.data.id}\n  To: ${to}\n  Subject: ${subject}`,
          },
        ],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: `Failed to create draft: ${error.message}`,
          },
        ],
        isError: true,
      };
    }
  }
);

// Tool: search_emails
server.tool(
  "search_emails",
  "Search Gmail messages using Gmail query syntax (e.g., 'from:user@example.com subject:invoice').",
  {
    query: z.string().describe("Gmail search query"),
    max_results: z
      .number()
      .optional()
      .default(5)
      .describe("Maximum number of results (default 5)"),
  },
  async ({ query, max_results }) => {
    try {
      const gmail = getGmailService();

      const list = await gmail.users.messages.list({
        userId: "me",
        q: query,
        maxResults: max_results,
      });

      const messages = list.data.messages || [];
      if (messages.length === 0) {
        return {
          content: [{ type: "text", text: "No messages found." }],
        };
      }

      const results = [];
      for (const msg of messages) {
        const full = await gmail.users.messages.get({
          userId: "me",
          id: msg.id,
          format: "metadata",
          metadataHeaders: ["From", "Subject", "Date"],
        });

        const headers = {};
        for (const h of full.data.payload?.headers || []) {
          headers[h.name] = h.value;
        }

        results.push(
          `- **${headers.Subject || "(no subject)"}**\n  From: ${headers.From || "?"}\n  Date: ${headers.Date || "?"}\n  ID: ${msg.id}`
        );
      }

      return {
        content: [
          {
            type: "text",
            text: `Found ${messages.length} message(s):\n\n${results.join("\n\n")}`,
          },
        ],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: `Search failed: ${error.message}`,
          },
        ],
        isError: true,
      };
    }
  }
);

// Tool: get_email
server.tool(
  "get_email",
  "Get the full content of a specific email by its Gmail message ID.",
  {
    message_id: z.string().describe("Gmail message ID"),
  },
  async ({ message_id }) => {
    try {
      const gmail = getGmailService();

      const msg = await gmail.users.messages.get({
        userId: "me",
        id: message_id,
        format: "full",
      });

      const headers = {};
      for (const h of msg.data.payload?.headers || []) {
        headers[h.name.toLowerCase()] = h.value;
      }

      // Extract body
      let body = msg.data.snippet || "";
      const payload = msg.data.payload || {};

      if (
        payload.mimeType === "text/plain" &&
        payload.body?.data
      ) {
        body = Buffer.from(payload.body.data, "base64url").toString("utf-8");
      } else if (payload.parts) {
        for (const part of payload.parts) {
          if (part.mimeType === "text/plain" && part.body?.data) {
            body = Buffer.from(part.body.data, "base64url").toString("utf-8");
            break;
          }
        }
      }

      return {
        content: [
          {
            type: "text",
            text: `**From**: ${headers.from || "?"}\n**To**: ${headers.to || "?"}\n**Subject**: ${headers.subject || "(no subject)"}\n**Date**: ${headers.date || "?"}\n\n---\n\n${body}`,
          },
        ],
      };
    } catch (error) {
      return {
        content: [
          {
            type: "text",
            text: `Failed to get email: ${error.message}`,
          },
        ],
        isError: true,
      };
    }
  }
);

// --- Start Server ---

async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Email MCP server started (stdio transport)");
}

main().catch((err) => {
  console.error("Fatal error:", err);
  process.exit(1);
});
