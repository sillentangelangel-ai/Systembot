import os
import io
import re
import asyncio
from datetime import timedelta
import aiohttp
from aiohttp import web
import discord
from discord.ext import commands
from discord.ui import Select, View
from PIL import Image, ImageDraw, ImageFont
import cairosvg
import arabic_reshaper
from bidi.algorithm import get_display

# =====================================================================
# إعداد البوت والـ Intents
# =====================================================================
intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True

bot = commands.Bot(command_prefix="#", intents=intents, help_command=None)

# أكواد Lucide SVG المطلوبة لتحويلها إلى PNG ورفعها تلقائياً كإيموجيات للبوت
LUCIDE_SVGS = {
    "lucide_info": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
    "lucide_msg_off": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 19H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.7.7 0 0 1 2 21.286V5a2 2 0 0 1 1.184-1.826"/><path d="m2 2 20 20"/><path d="M8.656 3H20a2 2 0 0 1 2 2v11.344"/></svg>',
    "lucide_file_text": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="Gray" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>',
}

# قاموس لتخزين الإيموجيات بعد التحويل والرفع
BOT_EMOJIS = {}


def shape_ar(text: str) -> str:
    """تشكيل وعكس النص العربي ليظهر متصلاً وصحيحاً داخل الصور"""
    if not text:
        return ""
    if any("\u0600" <= ch <= "\u06FF" for ch in text):
        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    return text


def get_font(size: int) -> ImageFont.FreeTypeFont:
    """البحث عن خط يدعم العربية والإنجليزية على النظام أو في مجلد المشروع"""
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
    """تحويل أكواد Lucide SVG إلى PNG ورفعها تلقائياً لإيموجيات البوت"""
    try:
        existing_emojis = await bot.fetch_application_emojis()
        existing_map = {e.name: e for e in existing_emojis}

        for name, svg_data in LUCIDE_SVGS.items():
            png_bytes = cairosvg.svg2png(bytestring=svg_data.encode("utf-8"))
            # حفظ نسخة PNG محلياً أيضاً
            with open(f"{name}.png", "wb") as f:
                f.write(png_bytes)

            if name in existing_map:
                BOT_EMOJIS[name] = existing_map[name]
            else:
                created = await bot.create_application_emoji(name=name, image=png_bytes)
                BOT_EMOJIS[name] = created
        print("Lucide SVG converted to PNG and synced with Bot Application Emojis.")
    except Exception as e:
        print(f"Emoji sync note: {e}")


# =====================================================================
# رسم الأيقونات الهندسية النظيفة داخل البطاقات (بدون إيموجيات آيفون)
# =====================================================================
def draw_vector_icon(draw: ImageDraw.Draw, icon_type: str, cx: int, cy: int):
    color = (255, 255, 255, 255)
    w = 3

    if icon_type == "failed":
        s = 12
        draw.line([(cx - s, cy - s), (cx + s, cy + s)], fill=color, width=w)
        draw.line([(cx + s, cy - s), (cx - s, cy + s)], fill=color, width=w)

    elif icon_type == "ban":
        r = 15
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=w)
        draw.line([(cx - 10, cy - 10), (cx + 10, cy + 10)], fill=color, width=w)

    elif icon_type == "muted":
        draw.polygon(
            [(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12),
             (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)],
            outline=color,
            width=2,
        )
        draw.line([(cx + 6, cy - 5), (cx + 14, cy + 5)], fill=color, width=2)
        draw.line([(cx + 14, cy - 5), (cx + 6, cy + 5)], fill=color, width=2)

    elif icon_type == "unmuted":
        draw.polygon(
            [(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12),
             (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)],
            outline=color,
            width=2,
        )
        draw.arc([cx + 2, cy - 7, cx + 10, cy + 7], start=-60, end=60, fill=color, width=2)
        draw.arc([cx + 5, cy - 11, cx + 16, cy + 11], start=-60, end=60, fill=color, width=2)

    elif icon_type == "locked":
        draw.rounded_rectangle([cx - 11, cy - 2, cx + 11, cy + 13], radius=3, outline=color, width=2)
        draw.arc([cx - 7, cy - 13, cx + 7, cy + 2], start=180, end=360, fill=color, width=2)
        draw.ellipse([cx - 2, cy + 3, cx + 2, cy + 7], fill=color)

    elif icon_type == "unlocked":
        draw.rounded_rectangle([cx - 11, cy - 2, cx + 11, cy + 13], radius=3, outline=color, width=2)
        draw.arc([cx - 7, cy - 15, cx + 7, cy], start=180, end=330, fill=color, width=2)
        draw.ellipse([cx - 2, cy + 3, cx + 2, cy + 7], fill=color)


# =====================================================================
# توليد بطاقات الحالة (Ban / Mute / Unmute / Lock / Unlock / Failed)
# =====================================================================
def create_status_card(status_type: str, badge_text: str, title: str, subtitle: str, user_avatar_bytes=None):
    width, height = 650, 160
    img = Image.new("RGBA", (width, height), (20, 21, 25, 255))
    draw = ImageDraw.Draw(img)

    themes = {
        "failed":   ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "ban":      ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "muted":    ((32, 16, 18, 255), (219, 53, 62, 255), (139, 23, 30, 255)),
        "unmuted":  ((13, 30, 24, 255), (40, 199, 133, 255), (16, 124, 76, 255)),
        "locked":   ((35, 30, 15, 255), (222, 163, 40, 255), (145, 95, 12, 255)),
        "unlocked": ((13, 30, 24, 255), (40, 199, 133, 255), (16, 124, 76, 255)),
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

    # معالجة السطور المتعددة في النص الفرعي
    lines = subtitle.split("\n")
    for idx, line in enumerate(lines):
        draw.text((125, 98 + (idx * 20)), shape_ar(line), fill=(165, 165, 170, 255), font=font_sub, anchor="lm")

    if user_avatar_bytes:
        try:
            av_img = Image.open(io.BytesIO(user_avatar_bytes)).convert("RGBA").resize((76, 76))
            mask = Image.new("L", (76, 76), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 76, 76], fill=255)
            draw.ellipse([width - 110, 32, width - 30, 112], outline=border_color, width=3)
            img.paste(av_img, (width - 108, 34), mask)
        except Exception as e:
            print(f"Avatar error: {e}")

    output = io.BytesIO()
    img.save(output, format="PNG")
    output.seek(0)
    return output


# =====================================================================
# توليد كرت الإحصائيات / البروفايل (بدون كلمة AURA وبدون إيموجيات آيفون)
# =====================================================================
def create_profile_card(username, avatar_bytes, level_text="1", voice_prog=0.75, chat_prog=0.55):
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

    draw.text((width - 120, 22), "ROLE ACCESS", fill=(160, 160, 180, 255), font=f_small)
    draw.rounded_rectangle([width - 140, 50, width - 35, 76], radius=13, outline=(220, 170, 60, 255), width=2)
    draw.text((width - 87, 63), "ROLE OWNED", fill=(220, 170, 60, 255), font=f_small, anchor="mm")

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
    draw.text((175, 106), f"LV {level_text}", fill=(20, 20, 25, 255), font=f_level, anchor="mm")

    # VOICE
    draw.rounded_rectangle([148, 140, 156, 151], radius=4, outline=(50, 220, 200, 255), width=2)
    draw.line([(152, 151), (152, 156)], fill=(50, 220, 200, 255), width=2)
    draw.text((165, 142), "VOICE", fill=(50, 220, 200, 255), font=f_stat)

    bar_v_w = int(270 * voice_prog)
    draw.rounded_rectangle([220, 142, 490, 154], radius=6, fill=(40, 45, 60, 255))
    draw.rounded_rectangle([220, 142, 220 + bar_v_w, 154], radius=6, fill=(40, 210, 180, 255))
    draw.text((530, 146), f"{int(voice_prog * 100)}/s", fill=(200, 200, 220, 255), font=f_stat, anchor="lm")
    draw.line([(634, 146), (639, 151), (648, 140)], fill=(50, 220, 150, 255), width=2)

    # CHAT
    draw.rounded_rectangle([146, 180, 158, 190], radius=3, outline=(230, 70, 170, 255), width=2)
    draw.text((165, 182), "CHAT", fill=(230, 70, 170, 255), font=f_stat)

    bar_c_w = int(270 * chat_prog)
    draw.rounded_rectangle([220, 182, 490, 194], radius=6, fill=(40, 45, 60, 255))
    draw.rounded_rectangle([220, 182, 220 + bar_c_w, 194], radius=6, fill=(230, 70, 170, 255))
    draw.text((530, 186), f"{int(chat_prog * 100)}/s", fill=(200, 200, 220, 255), font=f_stat, anchor="lm")
    draw.line([(634, 186), (639, 191), (648, 180)], fill=(50, 220, 150, 255), width=2)

    output = io.BytesIO()
    img.save(output, format="PNG")
    output.seek(0)
    return output


# =====================================================================
# قائمة اختيار سبب البان المنسدلة (بإيموجيات Lucide المحولة)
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

        selected_reason = self.values[0]

        try:
            await self.target.ban(reason=f"{selected_reason} | By: {self.author}")
            card = create_status_card(
                status_type="ban",
                badge_text="BANNED",
                title="Banned",
                subtitle=f"{self.target.display_name}\nReason: {selected_reason}",
                user_avatar_bytes=self.av_bytes,
            )
            await interaction.response.edit_message(
                attachments=[discord.File(card, filename="banned_confirmed.png")],
                view=None,
            )
        except Exception as e:
            card = create_status_card("failed", "FAILED", "Error", str(e))
            await interaction.response.edit_message(
                attachments=[discord.File(card, filename="ban_error.png")],
                view=None,
            )


class BanReasonView(View):
    def __init__(self, author: discord.Member, target: discord.Member, av_bytes):
        super().__init__(timeout=60)
        self.add_item(BanReasonSelect(author, target, av_bytes))


# =====================================================================
# الأحداث والأوامر
# =====================================================================
@bot.event
async def on_ready():
    await setup_lucide_emojis()
    print(f"Bot is online as {bot.user}")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    content = message.content.strip()

    # دعم أمر "برا @user"
    if content.startswith("برا ") or content == "برا":
        ctx = await bot.get_context(message)
        if message.mentions:
            await ban_member(ctx, member=message.mentions[0])
        else:
            card = create_status_card("failed", "BANNED", "Usage", "#ban @user or برا @user")
            await message.reply(file=discord.File(card, filename="usage_ban.png"))
        return

    # دعم "قفل" و "فتح" بدون بادئة أو بالبادئة
    if content == "قفل":
        ctx = await bot.get_context(message)
        await lock_channel(ctx)
        return

    if content == "فتح":
        ctx = await bot.get_context(message)
        await unlock_channel(ctx)
        return

    await bot.process_commands(message)


# 1. أمر البان (#ban @user)
@bot.command(name="ban")
async def ban_member(ctx, member: discord.Member = None):
    if not member:
        card = create_status_card("failed", "BANNED", "Usage", "#ban @user or برا @user")
        await ctx.reply(file=discord.File(card, filename="usage_ban.png"))
        return

    if not ctx.author.guild_permissions.ban_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, filename="failed_permission.png"))
        return

    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, filename="failed_hierarchy.png"))
        return

    av_bytes = None
    try:
        av_bytes = await member.display_avatar.read()
    except Exception:
        pass

    card = create_status_card(
        status_type="ban",
        badge_text="BANNED",
        title="Ban",
        subtitle=f"{member.display_name}\nChoose a reason from the menu below",
        user_avatar_bytes=av_bytes,
    )
    view = BanReasonView(ctx.author, member, av_bytes)
    await ctx.reply(file=discord.File(card, filename="ban_prompt.png"), view=view)


# 2. أمر الميوت (#mute @user [time])
@bot.command(name="mute")
async def mute_member(ctx, member: discord.Member = None, duration: str = None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #mute @user [10m]", "")
        await ctx.reply(file=discord.File(card, filename="usage_mute.png"))
        return

    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, filename="failed_permission.png"))
        return

    if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
        card = create_status_card("failed", "FAILED", "You can not use this on a", "member higher than you")
        await ctx.reply(file=discord.File(card, filename="failed_hierarchy.png"))
        return

    minutes = 10
    if duration:
        match = re.match(r"(\d+)([mh])?", duration.lower())
        if match:
            val, unit = match.groups()
            minutes = int(val) * 60 if unit == "h" else int(val)

    av_bytes = None
    try:
        av_bytes = await member.display_avatar.read()
    except Exception:
        pass

    try:
        await member.timeout(timedelta(minutes=minutes), reason=f"Muted by {ctx.author}")
        card = create_status_card(
            status_type="muted",
            badge_text="MUTED",
            title="Muted",
            subtitle=f"{member.display_name}\nDuration {minutes}m",
            user_avatar_bytes=av_bytes,
        )
        await ctx.reply(file=discord.File(card, filename="muted.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, filename="failed_mute.png"))


# 3. أمر فك الكتم (#unmute @user)
@bot.command(name="unmute")
async def unmute_member(ctx, member: discord.Member = None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #unmute @user", "")
        await ctx.reply(file=discord.File(card, filename="usage_unmute.png"))
        return

    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, filename="failed_permission.png"))
        return

    av_bytes = None
    try:
        av_bytes = await member.display_avatar.read()
    except Exception:
        pass

    try:
        await member.timeout(None, reason=f"Unmuted by {ctx.author}")
        card = create_status_card(
            status_type="unmuted",
            badge_text="UNMUTED",
            title="Unmuted",
            subtitle=f"{member.display_name}",
            user_avatar_bytes=av_bytes,
        )
        await ctx.reply(file=discord.File(card, filename="unmuted.png"))
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, filename="failed_unmute.png"))


# 4. أمر قفل الروم (#قفل أو #lock)
@bot.command(name="قفل", aliases=["lock"])
async def lock_channel(ctx):
    if not ctx.author.guild_permissions.manage_channels:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, filename="failed_lock.png"))
        return

    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)

    card = create_status_card("locked", "LOCKED", "Channel locked", "Members can not send messages here")
    await ctx.reply(file=discord.File(card, filename="locked.png"))


# 5. أمر فتح الروم (#فتح أو #unlock)
@bot.command(name="فتح", aliases=["unlock"])
async def unlock_channel(ctx):
    if not ctx.author.guild_permissions.manage_channels:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, filename="failed_unlock.png"))
        return

    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = True
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)

    card = create_status_card("unlocked", "UNLOCKED", "Channel unlocked", "Members can send messages again")
    await ctx.reply(file=discord.File(card, filename="unlocked.png"))


# 6. أمر الأفاتار (#avatar @user)
@bot.command(name="avatar")
async def show_avatar(ctx, member: discord.Member = None):
    member = member or ctx.author
    embed = discord.Embed(title=f"{member.name}", color=0x5865F2)
    embed.set_image(url=member.display_avatar.url)
    await ctx.reply(embed=embed)


# 7. أمر البروفايل (#profile @user)
@bot.command(name="profile", aliases=["احصائيات", "صور"])
async def show_profile(ctx, member: discord.Member = None):
    member = member or ctx.author
    av_bytes = None
    try:
        av_bytes = await member.display_avatar.read()
    except Exception:
        pass

    card = create_profile_card(
        username=member.name,
        avatar_bytes=av_bytes,
        level_text="3",
        voice_prog=0.82,
        chat_prog=0.64,
    )
    await ctx.reply(file=discord.File(card, filename="profile.png"))


# =====================================================================
# خادم الويب لـ Render و UptimeRobot + تشغيل البوت
# =====================================================================
async def handle_health(request):
    return web.Response(text="Bot is running!", status=200)


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", handle_health)
    app.router.add_head("/", handle_health)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT", 10000))
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


async def main():
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise RuntimeError("DISCORD_TOKEN environment variable is missing!")
    await start_web_server()
    async with bot:
        await bot.start(token)


if __name__ == "__main__":
    asyncio.run(main())
