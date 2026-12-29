import os
import io
import re
import json
import asyncio
from datetime import timedelta
from aiohttp import web
import discord
from discord.ext import commands
from discord.ui import Select, View
from PIL import Image, ImageDraw, ImageFont
import cairosvg
import arabic_reshaper
from bidi.algorithm import get_display

# =====================================================================
# إعدادات البوت والملفات
# =====================================================================
PREFIX = "#"
STATS_FILE = "stats_data.json"
MEDIA_ROLE_NAMES = ["صور", "Media", "Photos", "Images"]

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

LUCIDE_SVGS = {
    "lucide_info": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
    "lucide_msg_off": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 19H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.7.7 0 0 1 2 21.286V5a2 2 0 0 1 1.184-1.826"/><path d="m2 2 20 20"/><path d="M8.656 3H20a2 2 0 0 1 2 2v11.344"/></svg>',
    "lucide_file_text": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>',
}

BOT_EMOJIS = {}
voice_sessions = {}


# =====================================================================
# حفظ وقراءة إحصائيات التفاعل الحقيقية
# =====================================================================
def load_stats() -> dict:
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def save_stats(data: dict):
    try:
        with open(STATS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"Stats save error: {e}")


STATS = load_stats()


def get_user_stats(guild_id: int, user_id: int) -> dict:
    g_key = str(guild_id)
    u_key = str(user_id)
    STATS.setdefault(g_key, {})
    STATS[g_key].setdefault(u_key, {"chat": 0, "voice_seconds": 0})
    return STATS[g_key][u_key]


def add_chat_msg(guild_id: int, user_id: int):
    st = get_user_stats(guild_id, user_id)
    st["chat"] += 1
    save_stats(STATS)


def add_voice_seconds(guild_id: int, user_id: int, seconds: int):
    if seconds <= 0:
        return
    st = get_user_stats(guild_id, user_id)
    st["voice_seconds"] += seconds
    save_stats(STATS)


# =====================================================================
# تشكيل النصوص والخطوط وتحويل Lucide SVG إلى PNG
# =====================================================================
def shape_ar(text: str) -> str:
    if not text:
        return ""
    if any("\u0600" <= ch <= "\u06FF" for ch in text):
        return get_display(arabic_reshaper.reshape(text))
    return text


def get_font(size: int) -> ImageFont.FreeTypeFont:
    font_paths = [
        "Cairo-Bold.ttf",
        "Cairo-Regular.ttf",
        "font.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "arial.ttf",
    ]
    for path in font_paths:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


async def setup_lucide_emojis():
    try:
        existing_emojis = await bot.fetch_application_emojis()
        existing_map = {e.name: e for e in existing_emojis}
        for name, svg_data in LUCIDE_SVGS.items():
            png_bytes = cairosvg.svg2png(bytestring=svg_data.encode("utf-8"))
            with open(f"{name}.png", "wb") as f:
                f.write(png_bytes)
            if name in existing_map:
                BOT_EMOJIS[name] = existing_map[name]
            else:
                BOT_EMOJIS[name] = await bot.create_application_emoji(name=name, image=png_bytes)
    except Exception as e:
        print(f"Emoji sync note: {e}")


# =====================================================================
# رسم الكروت (بدون إيموجيات آيفون)
# =====================================================================
def draw_vector_icon(draw: ImageDraw.Draw, icon_type: str, cx: int, cy: int):
    color = (255, 255, 255, 255)
    w = 3

    if icon_type == "failed":
        s = 12
        draw.line([(cx - s, cy - s), (cx + s, cy + s)], fill=color, width=w)
        draw.line([(cx + s, cy - s), (cx - s, cy + s)], fill=color, width=w)
    elif icon_type in ("ban", "kick"):
        r = 15
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=w)
        draw.line([(cx - 10, cy - 10), (cx + 10, cy + 10)], fill=color, width=w)
    elif icon_type == "muted":
        draw.polygon(
            [(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12),
             (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)],
            outline=color, width=2,
        )
        draw.line([(cx + 6, cy - 5), (cx + 14, cy + 5)], fill=color, width=2)
        draw.line([(cx + 14, cy - 5), (cx + 6, cy + 5)], fill=color, width=2)
    elif icon_type in ("unmuted", "role_add", "clear"):
        draw.polygon(
            [(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12),
             (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)],
            outline=color, width=2,
        )
        draw.arc([cx + 2, cy - 7, cx + 10, cy + 7], start=-60, end=60, fill=color, width=2)
        draw.arc([cx + 5, cy - 11, cx + 16, cy + 11], start=-60, end=60, fill=color, width=2)
    elif icon_type in ("locked", "role_remove"):
        draw.rounded_rectangle([cx - 11, cy - 2, cx + 11, cy + 13], radius=3, outline=color, width=2)
        draw.arc([cx - 7, cy - 13, cx + 7, cy + 2], start=180, end=360, fill=color, width=2)
        draw.ellipse([cx - 2, cy + 3, cx + 2, cy + 7], fill=color)
    elif icon_type == "unlocked":
        draw.rounded_rectangle([cx - 11, cy - 2, cx + 11, cy + 13], radius=3, outline=color, width=2)
        draw.arc([cx - 7, cy - 15, cx + 7, cy], start=180, end=330, fill=color, width=2)
        draw.ellipse([cx - 2, cy + 3, cx + 2, cy + 7], fill=color)


def create_status_card(status_type: str, badge_text: str, title: str, subtitle: str, user_avatar_bytes=None):
    width, height = 650, 160
    img = Image.new("RGBA", (width, height), (20, 21, 25, 255))
    draw = ImageDraw.Draw(img)

    themes = {
        "failed":      ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "ban":         ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "kick":        ((35, 24, 15, 255), (235, 110, 45, 255), (150, 62, 20, 255)),
        "muted":       ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "unmuted":     ((13, 30, 24, 255), (40, 199, 133, 255), (16, 124, 76, 255)),
        "role_add":    ((13, 30, 24, 255), (40, 199, 133, 255), (16, 124, 76, 255)),
        "role_remove": ((35, 30, 15, 255), (222, 163, 40, 255), (145, 95, 12, 255)),
        "clear":       ((18, 24, 38, 255), (88, 101, 242, 255), (45, 56, 150, 255)),
        "locked":      ((35, 30, 15, 255), (222, 163, 40, 255), (145, 95, 12, 255)),
        "unlocked":    ((13, 30, 24, 255), (40, 199, 133, 255), (16, 124, 76, 255)),
    }
    bg_color, border_color, icon_bg = themes.get(status_type, themes["failed"])

    draw.rounded_rectangle([10, 10, width - 10, height - 10], radius=16, fill=bg_color, outline=border_color, width=2)
    draw.rounded_rectangle([28, 35, 102, 109], radius=18, fill=icon_bg, outline=border_color, width=2)
    draw_vector_icon(draw, status_type, 65, 72)

    font_badge = get_font(11)
    font_title = get_font(24)
    font_sub = get_font(14)

    draw.text((125, 36), badge_text.upper(), fill=border_color, font=font_badge, anchor="lm")
    draw.text((125, 68), shape_ar(title), fill=(255, 255, 255, 255), font=font_title, anchor="lm")

    for idx, line in enumerate(subtitle.split("\n")):
        if line:
            draw.text((125, 98 + (idx * 20)), shape_ar(line), fill=(165, 165, 170, 255), font=font_sub, anchor="lm")

    if user_avatar_bytes:
        try:
            av_img = Image.open(io.BytesIO(user_avatar_bytes)).convert("RGBA").resize((76, 76))
            mask = Image.new("L", (76, 76), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 76, 76], fill=255)
            draw.ellipse([width - 110, 32, width - 30, 112], outline=border_color, width=3)
            img.paste(av_img, (width - 108, 34), mask)
        except Exception:
            pass

    out = io.BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    return out


def create_profile_card(username: str, avatar_bytes, level: int, voice_minutes: int, chat_msgs: int, has_media_role: bool):
    width, height = 720, 240
    img = Image.new("RGBA", (width, height), (20, 20, 25, 255))
    draw = ImageDraw.Draw(img)

    for x in range(width):
        r = int(25 + (x / width) * 20)
        g = int(12 + (x / width) * 15)
        b = int(45 + (x / width) * 35)
        for y in range(height):
            img.putpixel((x, y), (r, g, b, 255))

    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ImageDraw.Draw(overlay).rounded_rectangle([8, 8, width - 8, height - 8], radius=22, outline=(130, 80, 220, 180), width=3)
    img = Image.alpha_composite(img, overlay)
    draw = ImageDraw.Draw(img)

    f_small = get_font(10)
    f_name = get_font(22)
    f_level = get_font(13)
    f_stat = get_font(12)

    role_label = "ROLE OWNED" if has_media_role else "NO ROLE"
    role_color = (220, 170, 60, 255) if has_media_role else (140, 140, 150, 255)

    draw.text((width - 120, 22), "ROLE ACCESS", fill=(160, 160, 180, 255), font=f_small)
    draw.rounded_rectangle([width - 140, 50, width - 35, 76], radius=13, outline=role_color, width=2)
    draw.text((width - 87, 63), role_label, fill=role_color, font=f_small, anchor="mm")

    if avatar_bytes:
        try:
            av = Image.open(io.BytesIO(avatar_bytes)).convert("RGBA").resize((90, 90))
            mask = Image.new("L", (90, 90), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 90, 90], fill=255)
            draw.ellipse([32, 52, 128, 148], outline=(140, 90, 250, 255), width=3)
            img.paste(av, (35, 55), mask)
        except Exception:
            pass

    draw.text((145, 65), shape_ar(username), fill=(255, 255, 255, 255), font=f_name)
    draw.rounded_rectangle([145, 95, 205, 118], radius=11, fill=(210, 150, 40, 255))
    draw.text((175, 106), f"LV {level}", fill=(20, 20, 25, 255), font=f_level, anchor="mm")

    voice_prog = min(1.0, voice_minutes / 120.0)
    chat_prog = min(1.0, chat_msgs / 250.0)

    draw.text((145, 142), "VOICE", fill=(50, 220, 200, 255), font=f_stat)
    draw.rounded_rectangle([220, 142, 490, 154], radius=6, fill=(40, 45, 60, 255))
    draw.rounded_rectangle([220, 142, 220 + int(270 * voice_prog), 154], radius=6, fill=(40, 210, 180, 255))
    draw.text((530, 146), f"{voice_minutes}m", fill=(200, 200, 220, 255), font=f_stat, anchor="lm")

    draw.text((145, 182), "CHAT", fill=(230, 70, 170, 255), font=f_stat)
    draw.rounded_rectangle([220, 182, 490, 194], radius=6, fill=(40, 45, 60, 255))
    draw.rounded_rectangle([220, 182, 220 + int(270 * chat_prog), 194], radius=6, fill=(230, 70, 170, 255))
    draw.text((530, 186), f"{chat_msgs} msg", fill=(200, 200, 220, 255), font=f_stat, anchor="lm")

    out = io.BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    return out


# =====================================================================
# قائمة أسباب البان
# =====================================================================
class BanReasonSelect(Select):
    def __init__(self, author: discord.Member, target: discord.Member, av_bytes):
        self.author = author
        self.target = target
        self.av_bytes = av_bytes

        options = [
            discord.SelectOption(
                label="الحاد",
                description="سب الدين او الالحاد",
                value="سب الدين او الالحاد",
                emoji=BOT_EMOJIS.get("lucide_msg_off"),
            ),
            discord.SelectOption(
                label="نشر",
                description="نشر سيرفرات",
                value="نشر سيرفرات",
                emoji=BOT_EMOJIS.get("lucide_file_text"),
            ),
            discord.SelectOption(
                label="اخرى",
                description="سبب آخر مع صورة اثبات",
                value="سبب آخر مع صورة اثبات",
                emoji=BOT_EMOJIS.get("lucide_info"),
            ),
        ]
        super().__init__(placeholder="اختر السبب", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != self.author.id:
            await interaction.response.send_message("هذا الخيار مخصص لصاحب الأمر فقط.", ephemeral=True)
            return

        reason = self.values[0]
        try:
            await self.target.ban(reason=f"{reason} | By: {self.author}")
            card = create_status_card("ban", "BANNED", "Banned", f"{self.target.display_name}\nReason: {reason}", self.av_bytes)
            await interaction.response.edit_message(attachments=[discord.File(card, "banned.png")], view=None)
        except Exception as e:
            card = create_status_card("failed", "FAILED", "Error", str(e))
            await interaction.response.edit_message(attachments=[discord.File(card, "ban_error.png")], view=None)


class BanReasonView(View):
    def __init__(self, author: discord.Member, target: discord.Member, av_bytes):
        super().__init__(timeout=60)
        self.add_item(BanReasonSelect(author, target, av_bytes))


# =====================================================================
# دوال مساعدة للبحث عن الرتب
# =====================================================================
def resolve_role(guild: discord.Guild, message: discord.Message, query: str | None) -> discord.Role | None:
    if message.role_mentions:
        return message.role_mentions[0]
    if not query:
        return None
    q = query.strip().lstrip("<@&").rstrip(">")
    if q.isdigit():
        r = guild.get_role(int(q))
        if r:
            return r
    return discord.utils.find(lambda r: r.name.lower() == q.lower(), guild.roles)


# =====================================================================
# دوال تنفيذ الأوامر (تُستدعى ببادئة وبدون بادئة)
# =====================================================================
async def run_help(ctx):
    p = PREFIX
    embed = discord.Embed(
        title="قائمة الأوامر (عربي / إنجليزي)",
        description=f"البادئة: `{p}` — كل الأوامر تشتغل ببادئة وبدون بادئة (ويشتغل `.help`).",
        color=0x2B2D31,
    )
    embed.add_field(
        name="الحظر والطرد والفك",
        value=(
            f"• `{p}ban @user` / `برا @user` / `باند @user` — حظر بقائمة أسباب\n"
            f"• `{p}unban <ID/الاسم>` / `تعال` / `فك_باند` — فك الحظر\n"
            f"• `{p}kick @user` / `طرد @user` — طرد عضو\n"
            f"• `{p}invite` / `دعوة` — رابط دعوة لإعادة الدخول"
        ),
        inline=False,
    )
    embed.add_field(
        name="الكتم وفك الكتم",
        value=(
            f"• `{p}mute @user [10m]` / `ميوت @user [10m]` — كتم مؤقت\n"
            f"• `{p}unmute @user` / `تكلم @user` / `فك_ميوت @user` — فك الكتم"
        ),
        inline=False,
    )
    embed.add_field(
        name="الرتب والرومات",
        value=(
            f"• `{p}role @user @role` / `رول @user @role` — إعطاء/تبديل رتبة\n"
            f"• `{p}unrole @user @role` / `سحب_رول @user @role` — سحب رتبة\n"
            f"• `{p}lock` / `قفل` — قفل الروم\n"
            f"• `{p}unlock` / `فتح` — فتح الروم"
        ),
        inline=False,
    )
    embed.add_field(
        name="المسح والإحصائيات",
        value=(
            f"• `{p}clear <عدد>` / `مسح <عدد>` — مسح عدد محدد من الرسائل\n"
            f"• `{p}clearbot` / `امسحلي` — مسح جميع رسائل البوت في الروم\n"
            f"• `{p}صور [@user]` / `media` — تبديل رتبة الصور\n"
            f"• `{p}avatar [@user]` / `أفاتار` — صورة الحساب\n"
            f"• `{p}profile [@user]` / `احصائيات` — كرت التفاعل الحقيقي"
        ),
        inline=False,
    )
    await ctx.reply(embed=embed)


async def run_ban(ctx, member: discord.Member | None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage", "#ban @user or برا @user")
        await ctx.reply(file=discord.File(card, "usage_ban.png"))
        return
    if not ctx.author.guild_permissions.ban_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, "failed_hierarchy.png"))
        return

    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    card = create_status_card("ban", "BANNED", "Ban", f"{member.display_name}\nChoose a reason from the menu below", av_bytes)
    await ctx.reply(file=discord.File(card, "ban_prompt.png"), view=BanReasonView(ctx.author, member, av_bytes))


async def run_unban(ctx, query: str | None):
    if not query:
        card = create_status_card("failed", "FAILED", "Usage: #unban <ID/Name>", "Example: تعال 123456789")
        await ctx.reply(file=discord.File(card, "usage_unban.png"))
        return
    if not ctx.author.guild_permissions.ban_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return

    q = query.strip().lstrip("<@!").rstrip(">")
    target_entry = None
    try:
        async for entry in ctx.guild.bans():
            u = entry.user
            if (q.isdigit() and u.id == int(q)) or (u.name.lower() == q.lower()) or (str(u).lower() == q.lower()):
                target_entry = entry
                break
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "unban_fetch_err.png"))
        return

    if not target_entry:
        card = create_status_card("failed", "FAILED", "Not Found", "User is not in ban list")
        await ctx.reply(file=discord.File(card, "unban_not_found.png"))
        return

    u = target_entry.user
    av_bytes = await u.display_avatar.read() if u.display_avatar else None
    try:
        await ctx.guild.unban(u, reason=f"Unbanned by {ctx.author}")
        card = create_status_card("unmuted", "UNBANNED", "Unbanned", f"{u.name} ({u.id})", av_bytes)
        await ctx.reply(file=discord.File(card, "unbanned.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "unban_err.png"))


async def run_kick(ctx, member: discord.Member | None, reason: str = "Kicked"):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #kick @user", "Example: طرد @user")
        await ctx.reply(file=discord.File(card, "usage_kick.png"))
        return
    if not ctx.author.guild_permissions.kick_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, "failed_hierarchy.png"))
        return

    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    try:
        await member.kick(reason=f"{reason} | By: {ctx.author}")
        card = create_status_card("kick", "KICKED", "Kicked", f"{member.display_name}", av_bytes)
        await ctx.reply(file=discord.File(card, "kicked.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "kick_err.png"))


async def run_invite(ctx):
    if not ctx.author.guild_permissions.create_instant_invite:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    try:
        inv = await ctx.channel.create_invite(max_uses=1, unique=True, reason=f"Requested by {ctx.author}")
        card = create_status_card("unlocked", "INVITE", "Invite Created", f"Single-use invite for {ctx.channel.name}")
        await ctx.reply(content=str(inv.url), file=discord.File(card, "invite.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "invite_err.png"))


async def run_mute(ctx, member: discord.Member | None, duration: str | None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #mute @user [10m]", "Example: ميوت @user 10m")
        await ctx.reply(file=discord.File(card, "usage_mute.png"))
        return
    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, "failed_hierarchy.png"))
        return

    minutes = 10
    if duration:
        m = re.match(r"^(\d+)([mh])?$", duration.lower())
        if m:
            val, unit = m.groups()
            minutes = int(val) * 60 if unit == "h" else int(val)

    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    try:
        await member.timeout(timedelta(minutes=minutes), reason=f"Muted by {ctx.author}")
        card = create_status_card("muted", "MUTED", "Muted", f"{member.display_name}\nDuration {minutes}m", av_bytes)
        await ctx.reply(file=discord.File(card, "muted.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "error_mute.png"))


async def run_unmute(ctx, member: discord.Member | None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #unmute @user", "Example: تكلم @user")
        await ctx.reply(file=discord.File(card, "usage_unmute.png"))
        return
    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, "failed_hierarchy.png"))
        return

    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    try:
        await member.timeout(None, reason=f"Unmuted by {ctx.author}")
        card = create_status_card("unmuted", "UNMUTED", "Unmuted", f"{member.display_name}", av_bytes)
        await ctx.reply(file=discord.File(card, "unmuted.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "error_unmute.png"))


async def run_role(ctx, member: discord.Member | None, role: discord.Role | None, remove_only: bool = False):
    if not member or not role:
        usage = "Usage: #unrole @user @role" if remove_only else "Usage: #role @user @role"
        card = create_status_card("failed", "FAILED", usage, "Mention member and role")
        await ctx.reply(file=discord.File(card, "usage_role.png"))
        return
    if not ctx.author.guild_permissions.manage_roles:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if role >= ctx.guild.me.top_role:
        card = create_status_card("failed", "FAILED", "Role Hierarchy", "Role is higher than bot role")
        await ctx.reply(file=discord.File(card, "role_hier.png"))
        return

    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    try:
        if remove_only or role in member.roles:
            await member.remove_roles(role, reason=f"By {ctx.author}")
            card = create_status_card("role_remove", "ROLE REMOVED", "Removed Role", f"{member.display_name} - {role.name}", av_bytes)
        else:
            await member.add_roles(role, reason=f"By {ctx.author}")
            card = create_status_card("role_add", "ROLE ADDED", "Added Role", f"{member.display_name} - {role.name}", av_bytes)
        await ctx.reply(file=discord.File(card, "role_result.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "role_err.png"))


async def run_clear(ctx, amount_str: str | None):
    if not ctx.author.guild_permissions.manage_messages:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    if not amount_str or not amount_str.isdigit():
        card = create_status_card("failed", "FAILED", "Usage: #clear <number>", "Example: مسح 20")
        await ctx.reply(file=discord.File(card, "usage_clear.png"))
        return

    amount = max(1, min(500, int(amount_str)))
    try:
        deleted = await ctx.channel.purge(limit=amount + 1)
        count = max(0, len(deleted) - 1)
        card = create_status_card("clear", "CLEARED", "Messages Cleared", f"Deleted {count} messages")
        msg = await ctx.channel.send(file=discord.File(card, "cleared.png"))
        await asyncio.sleep(5)
        try:
            await msg.delete()
        except Exception:
            pass
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "clear_err.png"))


async def run_clear_bot(ctx):
    if not ctx.author.guild_permissions.manage_messages:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return

    deleted_count = 0
    try:
        async for msg in ctx.channel.history(limit=None):
            if msg.author.id == bot.user.id:
                try:
                    await msg.delete()
                    deleted_count += 1
                    await asyncio.sleep(0.25)
                except Exception:
                    pass
        card = create_status_card("clear", "BOT CLEARED", "Bot Messages Deleted", f"Deleted {deleted_count} messages")
        reply = await ctx.channel.send(file=discord.File(card, "clearbot.png"))
        await asyncio.sleep(5)
        try:
            await reply.delete()
        except Exception:
            pass
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "clearbot_err.png"))


async def run_lock(ctx):
    if not ctx.author.guild_permissions.manage_channels:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_lock.png"))
        return
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    card = create_status_card("locked", "LOCKED", "Channel locked", "Members can not send messages here")
    await ctx.reply(file=discord.File(card, "locked.png"))


async def run_unlock(ctx):
    if not ctx.author.guild_permissions.manage_channels:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_unlock.png"))
        return
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = True
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    card = create_status_card("unlocked", "UNLOCKED", "Channel unlocked", "Members can send messages again")
    await ctx.reply(file=discord.File(card, "unlocked.png"))


async def run_avatar(ctx, member: discord.Member | None):
    target = member or ctx.author
    embed = discord.Embed(title=target.display_name, color=0x2B2D31)
    embed.set_image(url=target.display_avatar.url)
    await ctx.reply(embed=embed)


async def run_media_role(ctx, member: discord.Member | None):
    target = member or ctx.author
    if target != ctx.author and not ctx.author.guild_permissions.manage_roles:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_role.png"))
        return

    role = discord.utils.find(lambda r: r.name in MEDIA_ROLE_NAMES, ctx.guild.roles)
    if not role:
        try:
            role = await ctx.guild.create_role(name="صور", reason="Auto-created media role")
        except Exception as e:
            card = create_status_card("failed", "FAILED", "Role Error", str(e))
            await ctx.reply(file=discord.File(card, "role_error.png"))
            return

    av_bytes = await target.display_avatar.read() if target.display_avatar else None
    try:
        if role in target.roles:
            await target.remove_roles(role, reason=f"Toggled by {ctx.author}")
            card = create_status_card("role_remove", "ROLE REMOVED", "Removed Media Role", f"{target.display_name} - {role.name}", av_bytes)
        else:
            await target.add_roles(role, reason=f"Toggled by {ctx.author}")
            card = create_status_card("role_add", "ROLE ADDED", "Added Media Role", f"{target.display_name} - {role.name}", av_bytes)
        await ctx.reply(file=discord.File(card, "media_role.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "role_err2.png"))


async def run_profile(ctx, member: discord.Member | None):
    target = member or ctx.author
    st = get_user_stats(ctx.guild.id, target.id)
    voice_minutes = st["voice_seconds"] // 60
    chat_msgs = st["chat"]
    level = max(1, (chat_msgs // 50) + (voice_minutes // 30) + 1)
    has_media_role = any(r.name in MEDIA_ROLE_NAMES for r in target.roles)
    av_bytes = await target.display_avatar.read() if target.display_avatar else None

    card = create_profile_card(target.display_name, av_bytes, level, voice_minutes, chat_msgs, has_media_role)
    await ctx.reply(file=discord.File(card, "profile.png"))


# =====================================================================
# تتبع التفاعل الصوتي والكتابي + دعم البادئة وبدونها
# =====================================================================
@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if member.bot:
        return
    key = (member.guild.id, member.id)
    now = asyncio.get_running_loop().time()

    if before.channel is None and after.channel is not None:
        voice_sessions[key] = now
    elif before.channel is not None and after.channel is None:
        start = voice_sessions.pop(key, None)
        if start:
            add_voice_seconds(member.guild.id, member.id, int(now - start))


@bot.event
async def on_ready():
    await setup_lucide_emojis()
    print(f"Bot ready: {bot.user}")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    add_chat_msg(message.guild.id, message.author.id)
    raw = message.content.strip()
    if raw.startswith(PREFIX):
        text = raw[len(PREFIX):].strip()
    elif raw.startswith("."):
        text = raw[1:].strip()
    else:
        text = raw

    parts = text.split()
    if not parts:
        return

    cmd = parts[0].lower()
    mention = message.mentions[0] if message.mentions else None
    ctx = await bot.get_context(message)

    if cmd in ("help", "هيلب", "الاوامر", "الأوامر"):
        await run_help(ctx)
        return
    if cmd in ("ban", "برا", "باند", "حظر"):
        await run_ban(ctx, mention)
        return
    if cmd in ("unban", "تعال", "فك_باند", "فك_حظر", "فكباند", "فكحظر"):
        query = " ".join(parts[1:]) if len(parts) > 1 else None
        await run_unban(ctx, query)
        return
    if cmd in ("kick", "طرد"):
        reason = " ".join(parts[2:]) if len(parts) > 2 else "Kicked"
        await run_kick(ctx, mention, reason)
        return
    if cmd in ("invite", "دعوة", "دعوه"):
        await run_invite(ctx)
        return
    if cmd in ("mute", "ميوت", "كتم"):
        dur = parts[2] if len(parts) >= 3 else (parts[1] if len(parts) == 2 and not mention else None)
        await run_mute(ctx, mention, dur)
        return
    if cmd in ("unmute", "تكلم", "فك_ميوت", "فك_كتم", "فكميوت", "فككتم"):
        await run_unmute(ctx, mention)
        return
    if cmd in ("role", "رول", "رتبة", "رتبه"):
        role_query = parts[2] if len(parts) >= 3 else (parts[1] if len(parts) == 2 and not mention else None)
        role = resolve_role(message.guild, message, role_query)
        await run_role(ctx, mention, role, remove_only=False)
        return
    if cmd in ("unrole", "سحب_رول", "شيل_رول", "فك_رول", "سحبرول", "شيلرول"):
        role_query = parts[2] if len(parts) >= 3 else (parts[1] if len(parts) == 2 and not mention else None)
        role = resolve_role(message.guild, message, role_query)
        await run_role(ctx, mention, role, remove_only=True)
        return
    if cmd in ("clear", "مسح", "purge"):
        amt = parts[1] if len(parts) > 1 else None
        await run_clear(ctx, amt)
        return
    if cmd in ("clearbot", "امسحلي", "امسح_لي", "امسحلي_رسايلك"):
        await run_clear_bot(ctx)
        return
    if cmd in ("قفل", "lock"):
        await run_lock(ctx)
        return
    if cmd in ("فتح", "unlock"):
        await run_unlock(ctx)
        return
    if cmd in ("avatar", "أفاتار", "افاتار"):
        await run_avatar(ctx, mention)
        return
    if cmd in ("صور", "media", "photos"):
        await run_media_role(ctx, mention)
        return
    if cmd in ("profile", "احصائيات", "إحصائيات", "stats"):
        await run_profile(ctx, mention)
        return

    if raw.startswith(PREFIX):
        await bot.process_commands(message)


# =====================================================================
# خادم الويب لـ Render + تشغيل البوت
# =====================================================================
async def handle_health(request):
    return web.Response(text="Bot is running!", status=200)


async def start_web_server():
    app = web.Application()
    app.router.add_route("*", "/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    await web.TCPSite(runner, "0.0.0.0", port).start()


async def main():
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN environment variable is missing!")
    await start_web_server()
    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
