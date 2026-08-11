#!/usr/bin/env python3
"""
Discord Reaction Role Script
=============================

A one-shot (non-persistent) script that adds or removes a Discord role
from every user who reacted to a specific message.

It logs in, does the work, logs the results, and exits. It is NOT a
long-running bot -- there is no on_message / on_ready event loop left
listening after the job finishes.

Usage:
    python role_script.py --server-id 123 --message-id 456 \
        --channel-id 789 --role-id 111 --action ADD

Required environment variable:
    DISCORD_BOT_TOKEN   Your bot's token (see README.md for setup)

See README.md for full setup instructions (creating a bot, inviting it,
enabling intents, and getting the IDs you need).
"""

import argparse
import asyncio
import logging
import os
import sys
from datetime import datetime

import discord

try:
    from dotenv import load_dotenv
    load_dotenv()  # loads DISCORD_BOT_TOKEN from a local .env file, if present
except ImportError:
    pass  # python-dotenv is optional; env vars can also be exported manually

# ---------------------------------------------------------------------------
# Logging setup: prints to console AND writes a timestamped log file so you
# have a permanent record of which users were changed.
# ---------------------------------------------------------------------------
LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)
log_filename = os.path.join(
    LOG_DIR, f"role_script_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ],
)
log = logging.getLogger("role_script")


def parse_args():
    parser = argparse.ArgumentParser(
        description="Add or remove a Discord role from everyone who reacted to a message."
    )
    parser.add_argument("--server-id", required=True, type=int, help="Discord server (guild) ID")
    parser.add_argument("--channel-id", required=True, type=int, help="Channel ID the message is in")
    parser.add_argument("--message-id", required=True, type=int, help="Message ID that was reacted to")
    parser.add_argument("--role-id", required=True, type=int, help="Role ID to add or remove")
    parser.add_argument(
        "--action",
        required=True,
        choices=["ADD", "REMOVE"],
        type=str.upper,
        help="Whether to ADD or REMOVE the role",
    )
    parser.add_argument(
        "--emoji",
        default=None,
        help="Optional: only count reactions with this specific emoji (default: all emojis on the message)",
    )
    return parser.parse_args()


async def gather_reactors(message: discord.Message, emoji_filter: str | None) -> set[discord.abc.User]:
    """Collect the unique set of users who reacted to the message (excluding bots)."""
    reactors: dict[int, discord.abc.User] = {}

    for reaction in message.reactions:
        emoji_str = str(reaction.emoji)
        if emoji_filter and emoji_str != emoji_filter:
            continue

        async for user in reaction.users():
            if user.bot:
                continue
            reactors[user.id] = user

    return set(reactors.values())


async def run(args):
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        log.error("DISCORD_BOT_TOKEN environment variable is not set. See README.md.")
        sys.exit(1)

    intents = discord.Intents.default()
    intents.members = True  # needed to fetch/modify member roles
    intents.reactions = True
    intents.guilds = True

    client = discord.Client(intents=intents)
    summary = {"added": [], "removed": [], "skipped": [], "failed": []}

    @client.event
    async def on_ready():
        log.info(f"Logged in as {client.user} (id={client.user.id})")
        try:
            guild = client.get_guild(args.server_id) or await client.fetch_guild(args.server_id)
        except discord.NotFound:
            log.error(f"Server with ID {args.server_id} not found, or bot is not a member of it.")
            await client.close()
            return
        except discord.Forbidden:
            log.error(f"Bot does not have access to server ID {args.server_id}.")
            await client.close()
            return

        try:
            channel = guild.get_channel(args.channel_id) or await guild.fetch_channel(args.channel_id)
        except discord.NotFound:
            log.error(f"Channel with ID {args.channel_id} not found in server {guild.name}.")
            await client.close()
            return
        except discord.Forbidden:
            log.error(f"Bot does not have permission to view channel ID {args.channel_id}.")
            await client.close()
            return

        try:
            message = await channel.fetch_message(args.message_id)
        except discord.NotFound:
            log.error(f"Message with ID {args.message_id} not found in channel {channel.name}.")
            await client.close()
            return
        except discord.Forbidden:
            log.error(f"Bot does not have permission to read message history in {channel.name}.")
            await client.close()
            return

        role = guild.get_role(args.role_id)
        if role is None:
            log.error(f"Role with ID {args.role_id} not found in server {guild.name}.")
            await client.close()
            return

        log.info(
            f"Target message found (channel=#{channel.name}, author={message.author}). "
            f"Collecting reactors..."
        )

        users = await gather_reactors(message, args.emoji)
        log.info(f"Found {len(users)} unique (non-bot) user(s) who reacted.")

        if not users:
            log.warning("No reactors found -- nothing to do.")
            await client.close()
            return

        for user in users:
            try:
                member = guild.get_member(user.id) or await guild.fetch_member(user.id)
            except discord.NotFound:
                log.warning(f"User {user} (id={user.id}) reacted but is no longer a member of the server. Skipping.")
                summary["skipped"].append(f"{user} (id={user.id}) - left server")
                continue
            except Exception as e:
                log.error(f"Failed to fetch member {user} (id={user.id}): {e}")
                summary["failed"].append(f"{user} (id={user.id}) - fetch error: {e}")
                continue

            has_role = role in member.roles

            try:
                if args.action == "ADD":
                    if has_role:
                        log.info(f"{member} already has role '{role.name}'. Skipping.")
                        summary["skipped"].append(f"{member} (id={member.id}) - already had role")
                    else:
                        await member.add_roles(role, reason="Reaction role script (ADD)")
                        log.info(f"Added role '{role.name}' to {member} (id={member.id}).")
                        summary["added"].append(f"{member} (id={member.id})")
                else:  # REMOVE
                    if not has_role:
                        log.info(f"{member} does not have role '{role.name}'. Skipping.")
                        summary["skipped"].append(f"{member} (id={member.id}) - did not have role")
                    else:
                        await member.remove_roles(role, reason="Reaction role script (REMOVE)")
                        log.info(f"Removed role '{role.name}' from {member} (id={member.id}).")
                        summary["removed"].append(f"{member} (id={member.id})")
            except discord.Forbidden:
                log.error(
                    f"Missing permissions to modify roles for {member} (id={member.id}). "
                    f"Check that the bot's role is ABOVE '{role.name}' in the role list."
                )
                summary["failed"].append(f"{member} (id={member.id}) - forbidden (role hierarchy?)")
            except discord.HTTPException as e:
                log.error(f"Discord API error while updating {member} (id={member.id}): {e}")
                summary["failed"].append(f"{member} (id={member.id}) - HTTP error: {e}")

        log.info("=" * 60)
        log.info("SUMMARY")
        log.info(f"  Added:   {len(summary['added'])}")
        log.info(f"  Removed: {len(summary['removed'])}")
        log.info(f"  Skipped: {len(summary['skipped'])}")
        log.info(f"  Failed:  {len(summary['failed'])}")
        log.info(f"Full log written to: {log_filename}")
        log.info("=" * 60)

        await client.close()

    await client.start(token)


def main():
    args = parse_args()
    try:
        asyncio.run(run(args))
    except discord.LoginFailure:
        log.error("Login failed -- check that DISCORD_BOT_TOKEN is correct.")
        sys.exit(1)
    except KeyboardInterrupt:
        log.warning("Interrupted by user.")
        sys.exit(1)


if __name__ == "__main__":
    main()
