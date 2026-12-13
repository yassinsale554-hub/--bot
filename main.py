import discord
from discord.ext import commands
import os
import json
import datetime

TOKEN = os.getenv("TOKEN")
LOG_CHANNEL_ID = 1580293992224915470
OWNER_ID = 4897

intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

ban_count = {}

async def log_action(guild, text):
    ch = guild.get_channel(LOG_CHANNEL_ID)
    if ch:
        embed = discord.Embed(title="𝐑𝐀𝐐𝐄𝐄𝐁 LOG", description=text, color=0xFF0000, timestamp=datetime.datetime.now())
        await ch.send(embed=embed)

async def punish_admin(guild, member, reason):
    if member.id == OWNER_ID:
        return
    try:
        roles_to_remove = [r for r in member.roles if r.name != "@everyone"]
        await member.remove_roles(*roles_to_remove, reason="RAQEEB: تخريب")
        await log_action(guild, f"⚠️ تم سحب الرتب من {member.mention} \nالسبب: {reason}")
    except:
        pass

@bot.event
async def on_ready():
    print(f"RAQEEB - {bot.user} اشتغل ✅")
    await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="السيرفر | !help"))

@bot.event
async def on_member_ban(guild, user):
    async for entry in guild.audit_logs(limit=1, action=discord.AuditLogAction.ban):
        if entry.user.bot:
            return
        key = entry.user.id
        ban_count[key] = ban_count.get(key, 0) + 1
        await log_action(guild, f"🔨 {entry.user.mention} عمل بان لـ {user.mention}")
        if ban_count[key] >= 3:
            member = guild.get_member(entry.user.id)
            if member:
                await punish_admin(guild, member, "عمل بان كتير ورا بعض")
            ban_count[key] = 0

@bot.event
async def on_member_remove(member):
    async for entry in member.guild.audit_logs(limit=1, action=discord.AuditLogAction.kick):
        if entry.user.bot:
            return
        await log_action(member.guild, f"👢 {entry.user.mention} عمل كيك لـ {member.mention}")

@bot.event
async def on_guild_channel_delete(channel):
    async for entry in channel.guild.audit_logs(limit=1, action=discord.AuditLogAction.channel_delete):
        if entry.user.bot:
            return
        await log_action(channel.guild, f"🗑️ {entry.user.mention} مسح روم {channel.name}")
        member = channel.guild.get_member(entry.user.id)
        if member:
            await punish_admin(channel.guild, member, "مسح روم")

@bot.event
async def on_guild_role_delete(role):
    async for entry in role.guild.audit_logs(limit=1, action=discord.AuditLogAction.role_delete):
        if entry.user.bot:
            return
        await log_action(role.guild, f"🗑️ {entry.user.mention} مسح رتبة {role.name}")

@bot.event
async def on_message(message):
    if message.author.bot:
        return
    if "discord.gg/" in message.content and not message.author.guild_permissions.administrator:
        try:
            await message.delete()
            await message.channel.send(f"{message.author.mention} ممنوع تنشر لينكات سيرفرات هنا!", delete_after=5)
        except:
            pass
    await bot.process_commands(message)

@bot.command()
async def ping(ctx):
    await ctx.send(f"𝐑𝐀𝐐𝐄𝐄𝐁 شغال 🔥 | {round(bot.latency*1000)}ms")

@bot.command()
async def raqeeb(ctx):
    await ctx.send("𝐑𝐀𝐐𝐄𝐄𝐁 ONLINE 🔥 يا سبارك، أنا براقب كل حاجة")

@bot.command()
async def help(ctx):
    embed = discord.Embed(title="𝐑𝐀𝐐𝐄𝐄𝐁 - أوامر البوت", color=0x00FF00)
    embed.add_field(name="!ping", value="تشوف البوت شغال ولا لأ", inline=False)
    embed.add_field(name="!raqeeb", value="تتأكد ان الرقيب شغال", inline=False)
    embed.add_field(name="!backup", value="يعمل نسخة احتياطية", inline=False)
    embed.add_field(name="!lock / !unlock", value="يقفل ويفتح الروم", inline=False)
    embed.add_field(name="!clear <عدد>", value="يمسح رسايل", inline=False)
    await ctx.send(embed=embed)

@bot.command()
@commands.has_permissions(administrator=True)
async def backup(ctx):
    data = {"channels": [], "roles": []}
    for ch in ctx.guild.channels:
        data["channels"].append(ch.name)
    for r in ctx.guild.roles:
        data["roles"].append(r.name)
    with open("backup.json", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    await ctx.send("✅ اتعمل نسخة احتياطية يا سبارك")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=False)
    await ctx.send("🔒 الروم اتقفل")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    await ctx.channel.set_permissions(ctx.guild.default_role, send_messages=True)
    await ctx.send("🔓 الروم اتفتح")

@bot.command()
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int = 10):
    await ctx.channel.purge(limit=amount+1)
    await ctx.send(f"✅ اتمسح {amount} رسالة", delete_after=3)

bot.run(TOKEN)
