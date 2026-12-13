import discord
from discord.ext import commands, tasks
from discord import app_commands
import json, sqlite3, random
from collections import defaultdict
from datetime import datetime

# ---------- الإعدادات ----------
with open("config.json") as f:
    config = json.load(f)

# ---------- قاعدة البيانات ----------
db = sqlite3.connect("database.db")
cur = db.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS levels (user_id INTEGER PRIMARY KEY, xp INTEGER, level INTEGER)")
cur.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, item TEXT, price TEXT, date TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS vacations (user_id INTEGER PRIMARY KEY, reason TEXT, end_date TEXT)")
cur.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT)")
for k in ["protection", "store", "leveling"]:
    cur.execute("INSERT OR IGNORE INTO settings VALUES (?, 'on')", (k,))
db.commit()
db.close()

def is_on(system):
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("SELECT value FROM settings WHERE key=?", (system,))
    r = cur.fetchone(); db.close()
    return r and r[0] == 'on'

async def log_action(guild, text):
    ch = guild.get_channel(config["LOG_CHANNEL"])
    if ch:
        await ch.send(embed=discord.Embed(title="🛡️ لوج", description=text, color=0x5865F2))

# ---------- البوت ----------
intents = discord.Intents.all()
bot = commands.Bot(command_prefix="!", intents=intents)

# متغيرات الحماية
ban_log = defaultdict(list)
msg_log = defaultdict(list)
bad_words = ["discord.gg/", "t.me/", "crypto", "free nitro", "steamcommunity"]

# ---------- أحداث عامة ----------
@bot.event
async def on_ready():
    print(f"✅ اشتغل: {bot.user}")
    try:
        synced = await bot.tree.sync()
        print(f"✅ تم مزامنة {len(synced)} أمر")
    except Exception as e:
        print(e)
    check_vacation.start()

# ---------- الحماية ----------
@bot.event
async def on_member_ban(guild, user):
    if not is_on("protection"):
        return
    async for entry in guild.audit_logs(action=discord.AuditLogAction.ban, limit=1):
        actor = entry.user
        if actor.bot:
            return
        now = datetime.now()
        ban_log[actor.id] = [t for t in ban_log[actor.id] if (now - t).seconds < config["NUKE_TIME"]]
        ban_log[actor.id].append(now)
        if len(ban_log[actor.id]) >= config["NUKE_BAN_LIMIT"]:
            member = guild.get_member(actor.id)
            if member:
                try:
                    await member.edit(roles=[])
                except:
                    pass
                await log_action(guild, f"🚨 Anti-Nuke: تم سحب رولات {actor.mention} - حاول يبند {len(ban_log[actor.id])} بسرعة")
                ban_log[actor.id].clear()

@bot.event
async def on_member_join(member):
    if not is_on("protection") or not member.bot:
        return
    async for entry in member.guild.audit_logs(action=discord.AuditLogAction.bot_add, limit=1):
        adder = entry.user
        if adder.bot:
            return
        if not member.public_flags.verified_bot:
            try: await member.ban(reason="بوت ترول")
            except: pass
            try: await adder.ban(reason="ضاف بوت ترول")
            except: pass
            await log_action(member.guild, f"🚨 Anti-Troll: تم تبنيد {member.mention} واللي ضافه {adder.mention}")

# ---------- الليفلينج + الحماية في الرسايل ----------
@bot.event
async def on_message(message):
    if message.author.bot or not message.guild:
        return

    # --- Anti-Spam + Anti-Links ---
    if is_on("protection"):
        now = datetime.now()
        msg_log[message.author.id] = [t for t in msg_log[message.author.id] if (now - t).seconds < 5]
        msg_log[message.author.id].append(now)
        if len(msg_log[message.author.id]) > 5:
            try: await message.delete()
            except: pass
            await message.channel.send(f"{message.author.mention} اهدى شوية، سبام ممنوع", delete_after=5)
            msg_log[message.author.id].clear()
            return
        low = message.content.lower()
        if any(w in low for w in bad_words):
            try: await message.delete()
            except: pass
            await message.channel.send(f"{message.author.mention} اللينكات / السكام ممنوع", delete_after=5)
            await log_action(message.guild, f"تم مسح رسالة سكام من {message.author.mention}: {message.content[:100]}")
            return

    # --- الليفلينج ---
    if is_on("leveling") and len(message.content) >= 5:
        xp_gain = random.randint(5, 15)
        db = sqlite3.connect("database.db"); cur = db.cursor()
        cur.execute("SELECT xp, level FROM levels WHERE user_id=?", (message.author.id,))
        row = cur.fetchone()
        if not row:
            cur.execute("INSERT INTO levels VALUES (?,?,?)", (message.author.id, xp_gain, 0))
            db.commit(); db.close()
        else:
            xp, level = row[0] + xp_gain, row[1]
            need = 100 * (level + 1)
            if xp >= need:
                level += 1
                xp = 0
                vip = message.guild.get_role(config["VIP_ROLE_ID"])
                if level >= config["VIP_LEVEL"] and vip and vip not in message.author.roles:
                    try: await message.author.add_roles(vip)
                    except: pass
                await message.channel.send(f"🎉 {message.author.mention} وصل ليفل **{level}**!", delete_after=10)
            cur.execute("UPDATE levels SET xp=?, level=? WHERE user_id=?", (xp, level, message.author.id))
            db.commit(); db.close()

    await bot.process_commands(message)

# ---------- أوامر المتجر ----------
@bot.tree.command(name="بيع", description="تسجيل طلب بيع جديد")
@app_commands.describe(المنتج="اسم المنتج", السعر="السعر", المشتري="مين اشترى")
async def sell(interaction: discord.Interaction, المنتج: str, السعر: str, المشتري: discord.Member):
    if not is_on("store"):
        return await interaction.response.send_message("النظام مقفول", ephemeral=True)
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("INSERT INTO orders (user_id, item, price, date) VALUES (?,?,?,?)", (المشتري.id, المنتج, السعر, datetime.now().strftime("%Y-%m-%d %H:%M")))
    db.commit(); db.close()
    embed = discord.Embed(title="✅ تم تسجيل طلب جديد", color=0x00ff00)
    embed.add_field(name="المنتج", value=المنتج)
    embed.add_field(name="السعر", value=السعر)
    embed.add_field(name="المشتري", value=المشتري.mention)
    embed.add_field(name="البائع", value=interaction.user.mention)
    await interaction.response.send_message(embed=embed)
    await log_action(interaction.guild, f"طلب جديد: {المنتج} - {السعر} - المشتري {المشتري.mention}")

@bot.tree.command(name="مبيعاتي", description="عرض آخر المبيعات")
async def my_sales(interaction: discord.Interaction):
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("SELECT item, price, date FROM orders ORDER BY id DESC LIMIT 10")
    rows = cur.fetchall(); db.close()
    if not rows:
        return await interaction.response.send_message("لسه مفيش مبيعات", ephemeral=True)
    txt = "\n".join([f"• {r[0]} - {r[1]} - {r[2]}" for r in rows])
    await interaction.response.send_message(embed=discord.Embed(title="📦 آخر المبيعات", description=txt, color=0x5865F2), ephemeral=True)

# ---------- أوامر الإجازة ----------
@bot.tree.command(name="اجازة", description="تسجيل إجازة أدمن - البوت هيفكرها ومش هيزعجك")
@app_commands.describe(السبب="سبب الإجازة", لحد_امتى="مثال: 2026-12-20")
async def vacation(interaction: discord.Interaction, السبب: str, لحد_امتى: str):
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("INSERT OR REPLACE INTO vacations VALUES (?,?,?)", (interaction.user.id, السبب, لحد_امتى))
    db.commit(); db.close()
    await interaction.response.send_message(f"✅ تمام {interaction.user.mention}، إجازتك متسجلة لحد {لحد_امتى} - السبب: {السبب}\nالبوت مش هيبعتلك أي إشعار لحد ما تخلص.", ephemeral=True)

@bot.tree.command(name="انهاء-اجازة", description="انهاء إجازتك")
async def end_vacation(interaction: discord.Interaction):
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("DELETE FROM vacations WHERE user_id=?", (interaction.user.id,))
    db.commit(); db.close()
    await interaction.response.send_message("✅ رجعت من الإجازة، نورت!", ephemeral=True)

@tasks.loop(hours=1)
async def check_vacation():
    db = sqlite3.connect("database.db"); cur = db.cursor()
    today = datetime.now().strftime("%Y-%m-%d")
    cur.execute("DELETE FROM vacations WHERE end_date < ?", (today,))
    db.commit(); db.close()

# ---------- أوامر الليفلينج ----------
@bot.tree.command(name="رانك", description="شوف ليفلك و XP بتاعك")
async def rank(interaction: discord.Interaction, عضو: discord.Member = None):
    target = عضو or interaction.user
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("SELECT xp, level FROM levels WHERE user_id=?", (target.id,))
    row = cur.fetchone(); db.close()
    if not row:
        return await interaction.response.send_message("لسه ملكش XP", ephemeral=True)
    embed = discord.Embed(title=f"📊 رانك {target.display_name}", color=0x5865F2)
    embed.add_field(name="الليفل", value=row[1])
    embed.add_field(name="XP", value=f"{row[0]} / {100 * (row[1]+1)}")
    embed.set_thumbnail(url=target.display_avatar.url)
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="توب", description="لوحة المتصدرين - Snow x Winter ستايل")
async def top(interaction: discord.Interaction):
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("SELECT user_id, xp, level FROM levels ORDER BY level DESC, xp DESC LIMIT 10")
    rows = cur.fetchall(); db.close()
    if not rows:
        return await interaction.response.send_message("لسه مفيش حد", ephemeral=True)
    embed = discord.Embed(title="🏆 SNOW x WINTER - لوحة المتصدرين", color=0x9b59ff)
    medals = ["🥇", "🥈", "🥉"]
    desc = ""
    for i, (uid, xp, lvl) in enumerate(rows):
        member = interaction.guild.get_member(uid)
        name = member.display_name if member else f"User {uid}"
        medal = medals[i] if i < 3 else f"#{i+1}"
        desc += f"{medal} **{name}** - ليفل {lvl} - {xp} XP\n"
    embed.description = desc
    await interaction.response.send_message(embed=embed)

# ---------- لوحة التحكم ----------
@bot.tree.command(name="تحكم", description="تشغيل / قفل أي نظام")
@app_commands.describe(النظام="protection / store / leveling", الحالة="on / off")
@app_commands.checks.has_permissions(administrator=True)
async def control(interaction: discord.Interaction, النظام: str, الحالة: str):
    if النظام not in ["protection", "store", "leveling"] or الحالة not in ["on", "off"]:
        return await interaction.response.send_message("اكتب: protection / store / leveling و on / off", ephemeral=True)
    db = sqlite3.connect("database.db"); cur = db.cursor()
    cur.execute("UPDATE settings SET value=? WHERE key=?", (الحالة, النظام))
    db.commit(); db.close()
    await interaction.response.send_message(f"✅ نظام {النظام} بقى **{الحالة}**", ephemeral=True)

# ---------- تشغيل ----------
bot.run(config["TOKEN"])
