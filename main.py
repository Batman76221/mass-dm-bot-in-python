import discord
from discord import app_commands
import asyncio
import os
import time

ALLOWED_USER_ID = 'id here'  # Replace with your user ID (int)
BOT_TOKEN = 'token here'
MESSAGE_FILE = 'message.txt'

user_cooldowns: dict[int, float] = {}

intents = discord.Intents.default()
intents.guilds = True
intents.guild_messages = True
intents.dm_messages = True
intents.message_content = True
intents.members = True

client = discord.Client(intents=intents)
tree = app_commands.CommandTree(client)


def read_message_from_file() -> str:
    if not os.path.exists(MESSAGE_FILE):
        open(MESSAGE_FILE, 'w').close()
        print('Created message.txt')
        return ''
    with open(MESSAGE_FILE, 'r', encoding='utf-8') as f:
        return f.read().strip()


def is_on_cooldown(user_id: int) -> bool:
    cooldown = user_cooldowns.get(user_id)
    if not cooldown:
        return False
    if time.time() > cooldown:
        del user_cooldowns[user_id]
        return False
    return True


def set_cooldown(user_id: int, minutes: int):
    user_cooldowns[user_id] = time.time() + (minutes * 60)


async def register_commands():
    try:
        print('Started refreshing application (/) commands.')
        await tree.sync()
        print('Successfully reloaded application (/) commands.')
    except Exception as e:
        print(f'Error registering commands: {e}')


async def send_mass_dm(interaction: discord.Interaction, include_bots: bool = False):
    try:
        message = read_message_from_file()

        if not message:
            return await interaction.edit_original_response(content='The message file is empty. Please add content to message.txt')

        if len(message) > 2000:
            return await interaction.edit_original_response(content='Message in message.txt is too long. Maximum 2000 characters allowed.')

        guild = interaction.guild
        if not guild:
            return await interaction.edit_original_response(content='This command can only be used in a server.')

        print('Fetching all guild members...')
        async for _ in guild.fetch_members(limit=None):
            pass
        members = guild.members
        total_members = len(members)
        print(f'Total members fetched: {total_members}')

        if total_members == 0:
            return await interaction.edit_original_response(content='No members found to send DMs to.')

        preview = message[:150] + ('...' if len(message) > 150 else '')
        await interaction.edit_original_response(content=f'Starting mass DM to {total_members} members...\n**Message:**\n{preview}')

        success_count = 0
        fail_count = 0

        for member in members:
            try:
                if not include_bots and member.bot:
                    print(f'Skipping bot: {member}')
                    continue

                if member.id == client.user.id:
                    print(f'Skipping self: {member}')
                    continue

                print(f'Attempting to DM: {member} ({member.id})')
                await member.send(content=message)
                success_count += 1
                print(f'Successfully sent DM to: {member}')

                if success_count % 5 == 0:
                    await interaction.edit_original_response(
                        content=f'Progress: {success_count}/{total_members} messages sent successfully. {fail_count} failed.\n'
                                f'Last sent to: {member}\n'
                                f'Delay: 2 seconds between messages'
                    )

                await asyncio.sleep(2)

            except discord.HTTPException as e:
                print(f'❌ Failed to DM {member}: {e}')
                fail_count += 1

                if e.status == 429:
                    retry_after = e.retry_after or 10
                    print(f'Rate limited. Waiting {retry_after} seconds...')
                    await interaction.edit_original_response(
                        content=f'Rate limited. Waiting {retry_after} seconds before continuing...\nProgress: {success_count}/{total_members}'
                    )
                    await asyncio.sleep(retry_after + 1)

                if e.code == 50007:
                    print(f'{member} has DMs disabled')
                    continue

                if e.code == 50013:
                    print(f'Missing permissions for {member}')
                    continue

        final_message = (
            f'**Mass DM Completed!**\n'
            f'Successfully sent: {success_count}\n'
            f'Failed: {fail_count}\n'
            f'Total members processed: {total_members}\n'
            f'Cooldown: 30 minutes\n\n'
            f'*Failures are usually due to users having DMs disabled.*'
        )
        await interaction.edit_original_response(content=final_message)
        print(f'🎉 Mass DM completed: {success_count} success, {fail_count} failed')
        set_cooldown(interaction.user.id, 30)

    except Exception as e:
        print(f'Error in mass DM: {e}')
        await interaction.edit_original_response(content='An error occurred while sending mass DMs. Please check the console for details.')


@tree.command(name='massdm', description='Send a DM to all server members (Restricted)')
@app_commands.describe(include_bots='Whether to include bots in the DM (default: false)')
async def massdm(interaction: discord.Interaction, include_bots: bool = False):
    if interaction.user.id != ALLOWED_USER_ID:
        return await interaction.response.send_message('You are not authorized to use this command.', ephemeral=True)

    if is_on_cooldown(interaction.user.id):
        time_left = int((user_cooldowns[interaction.user.id] - time.time()) / 60) + 1
        return await interaction.response.send_message(
            f'This command is on cooldown. Please wait {time_left} minute(s) before using it again.', ephemeral=True
        )

    try:
        await interaction.response.defer(ephemeral=True)

        message = read_message_from_file()
        guild = interaction.guild
        async for _ in guild.fetch_members(limit=None):
            pass
        total_members = len(guild.members)

        preview = message[:200] + ('...' if len(message) > 200 else '')
        await interaction.edit_original_response(
            content=f'**Starting Mass DM Immediately**\n\n'
                    f'**Server:** {guild.name}\n'
                    f'**Total Members:** {total_members}\n'
                    f'**Include Bots:** {"Yes" if include_bots else "No"}\n\n'
                    f'**Message Content:**\n{preview}\n\n'
                    f'Starting to send DMs now...'
        )

        print(f'Starting mass DM in server: {guild.name} with {total_members} members')
        await send_mass_dm(interaction, include_bots)

    except Exception as e:
        print(f'Error starting mass DM: {e}')
        await interaction.edit_original_response(content='Error starting mass DM. Please check the console for details.')


@client.event
async def on_ready():
    print(f'Bot is online! Logged in as {client.user}')
    print(f'Mass DM commands loaded for user ID: {ALLOWED_USER_ID}')
    print(f'Reading messages from: {MESSAGE_FILE}')
    await register_commands()


client.run(BOT_TOKEN)
