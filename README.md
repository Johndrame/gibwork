# Discord Reaction Role Script

A local, one-shot command-line script that adds or removes a Discord role
from every user who reacted to a specific message. It is **not** a
persistent bot — it logs in, does the job, logs the results, and exits.

## 1. Create a Discord Bot & get a token

1. Go to the [Discord Developer Portal](https://discord.com/developers/applications).
2. Click **New Application**, give it a name (e.g. `role-script`), and create it.
3. In the left sidebar, click **Bot** → **Add Bot** (or **Reset Token** if one already exists).
4. Under **Privileged Gateway Intents**, enable:
   - **Server Members Intent** (required to look up members and change roles)
5. Click **Reset Token** / **Copy** to get your bot token. Keep this secret.

## 2. Invite the bot to your server

1. In the Developer Portal, go to **OAuth2 → URL Generator**.
2. Under **Scopes**, check `bot`.
3. Under **Bot Permissions**, check:
   - `View Channels`
   - `Read Message History`
   - `Manage Roles`
4. Copy the generated URL, open it in a browser, and add the bot to your server.
5. **Important — role hierarchy:** In your server's *Server Settings → Roles*,
   drag the bot's role **above** any role you want it to add/remove. Discord
   does not allow a bot to manage a role positioned above its own.

## 3. Get the IDs you need

Enable Developer Mode in Discord: **User Settings → Advanced → Developer Mode**.
Then right-click to copy:

- **Server ID**: right-click the server icon → *Copy Server ID*
- **Channel ID**: right-click the channel → *Copy Channel ID*
- **Message ID**: right-click the message → *Copy Message ID*
- **Role ID**: *Server Settings → Roles* → right-click the role → *Copy Role ID*

## 4. Install & configure

```bash
git clone <this-repo-url>
cd discord-role-script
python3 -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Set your bot token as an environment variable. Either:

**Option A — `.env` file (recommended for local dev):**
```bash
cp .env.example .env
# then edit .env and paste your token in
```

**Option B — export directly in your shell:**
```bash
export DISCORD_BOT_TOKEN="your_token_here"     # macOS/Linux
setx DISCORD_BOT_TOKEN "your_token_here"       # Windows (new shell needed after)
```

Never commit your token to git — `.env` is already in `.gitignore`.

## 5. Run it

```bash
python3 role_script.py \
  --server-id 123456789012345678 \
  --channel-id 234567890123456789 \
  --message-id 345678901234567890 \
  --role-id 456789012345678901 \
  --action ADD
```

Use `--action REMOVE` to remove the role instead. Use the optional
`--emoji "👍"` flag to only count one specific reaction emoji instead of
every reaction on the message.

### Example: removing a role
```bash
python3 role_script.py \
  --server-id 123456789012345678 \
  --channel-id 234567890123456789 \
  --message-id 345678901234567890 \
  --role-id 456789012345678901 \
  --action REMOVE
```

## What it does

1. Logs in as the bot.
2. Fetches the target server, channel, and message.
3. Collects the unique set of (non-bot) users who reacted to the message.
4. For each user, adds or removes the specified role:
   - Users who **already have** the role (on ADD) or **don't have** it
     (on REMOVE) are skipped without error.
   - Users who reacted but have since left the server are skipped and logged.
   - Any permission or API errors are caught, logged, and the script
     continues with the next user instead of crashing.
5. Prints a summary (added / removed / skipped / failed) and exits.

## Logs

Every run writes a timestamped log file to `logs/role_script_YYYYMMDD_HHMMSS.log`
containing every action taken, plus the console output. Use these logs as
your record of exactly which users were changed.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Login failed` | Double-check `DISCORD_BOT_TOKEN` is correct and not expired/reset. |
| `Server/Channel/Message not found` | Confirm the ID and that the bot has been invited to that server and can see that channel. |
| `Missing permissions... role hierarchy` | Move the bot's role above the target role in Server Settings → Roles. |
| No reactors found | Confirm the message actually has reactions, and that you copied the correct Message ID (not the channel or reply ID). |

## Notes

- Discord's **native poll** votes are separate from message reactions at
  the API level. If your use case is a poll (not emoji reactions), let me
  know and I can extend this to read poll answers via `message.poll` —
  the current version targets emoji reactions, which covers the reaction
  use case described in the brief.
