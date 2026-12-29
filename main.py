import os
import io
import re
import json
import asyncio
from datetime import datetime, timedelta, timezone
from aiohttp import web
import discord
from discord.ext import commands, tasks
from discord.ui import Select, View
from PIL import Image, ImageDraw, ImageFont
import cairosvg
import arabic_reshaper
from bidi.algorithm import get_display

# =====================================================================
# إعدادات البوت الأساسية
# =====================================================================
PREFIX = "#"
STATS_FILE = "stats_data.json"
SECURITY_FILE = "security_data.json"
MEDIA_ROLE_NAMES = ["صور", "Media", "Photos", "Images"]
SELF_LOG_DISCONNECT = True

# حدد هنا رومات اللوقات بنفسك: ضع ID الروم (int) أو اسمه (str) أو None لتعطيل اللوق
LOG_CHANNEL_CONFIG = {
    "mute": "mute-logs",
    "deafen": "deafen-logs",
    "move": "move-logs",
    "disconnect": "disconnect-logs",
    "security": "log-mklba",
    "mod": "mod-logs",
    "message": "message-logs",
    "channel": "channel-logs",
    "member": "member-logs",
    "role": "role-logs",
    "ban": "ban-logs",
}

intents = discord.Intents.default()
intents.message_content = True
intents.members = True
intents.guilds = True
intents.voice_states = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)

# =====================================================================
# جميع أيقونات Lucide SVG (بدون إيموجيات آيفون)
# =====================================================================
LUCIDE_SVGS = {
    "lucide_shield_check": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>',
    "lucide_gavel": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m14 13-8.381 8.38a1 1 0 0 1-3.001-3l8.384-8.381"/><path d="m16 16 6-6"/><path d="m21.5 10.5-8-8"/><path d="m8 8 6-6"/><path d="m8.5 7.5 8 8"/></svg>',
    "lucide_clock": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/></svg>',
    "lucide_lock": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="16" r="1"/><rect x="3" y="10" width="18" height="12" rx="2"/><path d="M7 10V7a5 5 0 0 1 10 0v3"/></svg>',
    "lucide_unlock": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="16" r="1"/><rect width="18" height="12" x="3" y="10" rx="2"/><path d="M7 10V7a5 5 0 0 1 9.33-2.5"/></svg>',
    "lucide_trash": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 11v6"/><path d="M14 11v6"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M3 6h18"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/></svg>',
    "lucide_volume_2": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4.702a.705.705 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.705.705 0 0 0 11 19.298z"/><path d="M16 9a5 5 0 0 1 0 6"/><path d="M19.364 18.364a9 9 0 0 0 0-12.728"/></svg>',
    "lucide_volume_x": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 4.702a.7.7 0 0 0-1.203-.498L6.413 7.587A1.4 1.4 0 0 1 5.416 8H3a1 1 0 0 0-1 1v6a1 1 0 0 0 1 1h2.416a1.4 1.4 0 0 1 .997.413l3.383 3.384A.7.7 0 0 0 11 19.298z"/><path d="m16.5 14.5 5-5"/><path d="m16.5 9.5 5 5"/></svg>',
    "lucide_mic": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19v3"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><rect x="9" y="2" width="6" height="13" rx="3"/></svg>',
    "lucide_mic_off": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19v3"/><path d="M15 9.34V5a3 3 0 0 0-5.68-1.33"/><path d="M16.95 16.95A7 7 0 0 1 5 12v-2"/><path d="M18.89 13.23A7 7 0 0 0 19 12v-2"/><path d="m2 2 20 20"/><path d="M9 9v3a3 3 0 0 0 5.12 2.12"/></svg>',
    "lucide_headphones": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/></svg>',
    "lucide_headphone_off": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 14h-1.343"/><path d="M9.128 3.47A9 9 0 0 1 21 12v3.343"/><path d="m2 2 20 20"/><path d="M20.414 20.414A2 2 0 0 1 19 21h-1a2 2 0 0 1-2-2v-3"/><path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 2.636-6.364"/></svg>',
    "lucide_move": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 3 4 7l4 4"/><path d="M4 7h16"/><path d="m16 21 4-4-4-4"/><path d="M20 17H4"/></svg>',
    "lucide_log_out": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m16 17 5-5-5-5"/><path d="M21 12H9"/><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/></svg>',
    "lucide_shield_alert": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#EF4444" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="M12 8v4"/><path d="M12 16h.01"/></svg>',
    "lucide_user_cog": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m14.305 19.53.923-.382"/><path d="m15.228 16.852-.923-.383"/><path d="m16.852 15.228-.383-.923"/><path d="m16.852 20.772-.383.924"/><path d="m19.148 15.228.383-.923"/><path d="m19.53 21.696-.382-.924"/><path d="M2 21a8 8 0 0 1 10.434-7.62"/><path d="m20.772 16.852.924-.383"/><path d="m20.772 19.148.924.383"/><circle cx="10" cy="8" r="5"/><circle cx="18" cy="18" r="3"/></svg>',
    "lucide_users": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 21a6 6 0 0 0-12 0"/><path d="M22 17a6 6 0 0 0-6-6 4 4 0 1 0-3.2-6.4"/><circle cx="8" cy="11" r="4"/></svg>',
    "lucide_folder": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 20a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.9a2 2 0 0 1-1.69-.9L9.6 3.9A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2Z"/></svg>',
    "lucide_calendar": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2v3"/><path d="M16 2v3"/><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18"/></svg>',
    "lucide_rotate_ccw": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/></svg>',
    "lucide_info": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/></svg>',
    "lucide_msg_off": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M19 19H6.828a2 2 0 0 0-1.414.586l-2.202 2.202A.7.7 0 0 1 2 21.286V5a2 2 0 0 1 1.184-1.826"/><path d="m2 2 20 20"/><path d="M8.656 3H20a2 2 0 0 1 2 2v11.344"/></svg>',
    "lucide_file_text": '<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="#9CA3AF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z"/><path d="M14 2v5a1 1 0 0 0 1 1h5"/><path d="M10 9H8"/><path d="M16 13H8"/><path d="M16 17H8"/></svg>',
}

BOT_EMOJIS = {}
PNG_ICONS = {}
voice_sessions = {}
channel_start_times = {}
bot_ignore_role_change = set()
message_cache = {}


def ic(name: str) -> str:
    e = BOT_EMOJIS.get(name)
    return str(e) if e else "•"


# =====================================================================
# إدارة ملفات JSON للإحصائيات والأمان
# =====================================================================
def load_json(path: str, default):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return default


def save_json(path: str, data):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"JSON save error ({path}): {e}")


STATS = load_json(STATS_FILE, {})
SECURITY_DATA = load_json(SECURITY_FILE, {"offenses": {}, "pending_restores": []})


def get_user_stats(guild_id: int, user_id: int) -> dict:
    g_key, u_key = str(guild_id), str(user_id)
    STATS.setdefault(g_key, {})
    STATS[g_key].setdefault(u_key, {"chat": 0, "voice_seconds": 0})
    return STATS[g_key][u_key]


def add_chat_msg(guild_id: int, user_id: int):
    st = get_user_stats(guild_id, user_id)
    st["chat"] += 1
    save_json(STATS_FILE, STATS)


def add_voice_seconds(guild_id: int, user_id: int, seconds: int):
    if seconds <= 0:
        return
    st = get_user_stats(guild_id, user_id)
    st["voice_seconds"] += seconds
    save_json(STATS_FILE, STATS)


# =====================================================================
# إصلاح انعكاس الكلام العربي في الصور (Pillow)
# =====================================================================
def shape_ar(text: str) -> str:
    if not text:
        return ""
    if ":" in text and any("\u0600" <= ch <= "\u06FF" for ch in text):
        prefix_part, rest = text.split(":", 1)
        if not any("\u0600" <= ch <= "\u06FF" for ch in prefix_part):
            shaped_rest = get_display(arabic_reshaper.reshape(rest.strip()), base_dir="R")
            return f"{prefix_part}: {shaped_rest}"
    if any("\u0600" <= ch <= "\u06FF" for ch in text):
        return get_display(arabic_reshaper.reshape(text), base_dir="R")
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


def render_svg_icon(name: str, color_hex: str = "#9CA3AF", size: int = 22) -> Image.Image | None:
    cache_key = f"{name}_{color_hex}_{size}"
    if cache_key in PNG_ICONS:
        return PNG_ICONS[cache_key]
    svg = LUCIDE_SVGS.get(name)
    if not svg:
        return None
    svg_colored = re.sub(r'stroke="[^"]+"', f'stroke="{color_hex}"', svg)
    try:
        png_bytes = cairosvg.svg2png(bytestring=svg_colored.encode("utf-8"), output_width=size, output_height=size)
        img = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
        PNG_ICONS[cache_key] = img
        return img
    except Exception:
        return None


async def setup_lucide_emojis():
    try:
        existing_emojis = await bot.fetch_application_emojis()
        existing_map = {e.name: e for e in existing_emojis}
        for name, svg_data in LUCIDE_SVGS.items():
            png_bytes = cairosvg.svg2png(bytestring=svg_data.encode("utf-8"))
            if name in existing_map:
                BOT_EMOJIS[name] = existing_map[name]
            else:
                BOT_EMOJIS[name] = await bot.create_application_emoji(name=name, image=png_bytes)
                await asyncio.sleep(0.3)
        print(f"Synced {len(BOT_EMOJIS)} Lucide icons.")
    except Exception as e:
        print(f"Emoji sync note: {e}")


# =====================================================================
# رسم الكروت وصور اللوقات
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
        draw.polygon([(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12), (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)], outline=color, width=2)
        draw.line([(cx + 6, cy - 5), (cx + 14, cy + 5)], fill=color, width=2)
        draw.line([(cx + 14, cy - 5), (cx + 6, cy + 5)], fill=color, width=2)
    elif icon_type in ("unmuted", "role_add", "clear"):
        draw.polygon([(cx - 14, cy - 5), (cx - 7, cy - 5), (cx + 1, cy - 12), (cx + 1, cy + 12), (cx - 7, cy + 5), (cx - 14, cy + 5)], outline=color, width=2)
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


def paste_round_avatar(img: Image.Image, av_bytes: bytes | None, x: int, y: int, size: int = 34, border_color=None):
    draw = ImageDraw.Draw(img)
    if border_color:
        draw.ellipse([x - 2, y - 2, x + size + 2, y + size + 2], outline=border_color, width=2)
    if av_bytes:
        try:
            av = Image.open(io.BytesIO(av_bytes)).convert("RGBA").resize((size, size))
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, size, size], fill=255)
            img.paste(av, (x, y), mask)
            return
        except Exception:
            pass
    draw.ellipse([x, y, x + size, y + size], fill=(60, 63, 70, 255))


async def build_voice_section_image(title: str, subtitle_icon: str, subtitle_text: str, duration_str: str, members_data: list[dict], extra_section: dict | None = None) -> io.BytesIO:
    width = 620
    visible_members = members_data[:8]
    extra_count = max(0, len(members_data) - len(visible_members))
    rows_h = len(visible_members) * 48 + (28 if extra_count else 0)
    extra_h = 0
    if extra_section:
        extra_vis = extra_section["members"][:4]
        extra_h = 105 + len(extra_vis) * 46

    height = 128 + rows_h + extra_h
    img = Image.new("RGBA", (width, height), (20, 21, 24, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([6, 6, width - 6, height - 6], radius=16, fill=(20, 21, 24, 255), outline=(42, 44, 49, 255), width=2)

    f_title = get_font(22)
    f_sub = get_font(15)
    f_dur = get_font(19)
    f_name = get_font(18)
    f_lbl = get_font(12)

    y = 26
    if extra_section:
        draw.text((26, y), "FROM", fill=(150, 154, 162, 255), font=f_lbl)
        y += 26

    vol_icon = render_svg_icon("lucide_volume_2", "#22C55E", 26)
    if vol_icon:
        img.paste(vol_icon, (26, y), vol_icon)
    draw.text((62, y + 12), shape_ar(title), fill=(255, 255, 255, 255), font=f_title, anchor="lm")
    draw.text((width - 26, y + 12), duration_str, fill=(34, 197, 94, 255), font=f_dur, anchor="rm")
    y += 38

    sub_ic = render_svg_icon(subtitle_icon, "#9CA3AF", 18)
    if sub_ic:
        img.paste(sub_ic, (28, y), sub_ic)
    draw.text((54, y + 9), shape_ar(subtitle_text), fill=(156, 163, 175, 255), font=f_sub, anchor="lm")
    y += 38

    for m in visible_members:
        paste_round_avatar(img, m.get("av"), 28, y, 34, (239, 68, 68, 255) if m.get("highlight") else None)
        draw.text((76, y + 17), shape_ar(m["name"]), fill=(235, 237, 240, 255), font=f_name, anchor="lm")
        ix = width - 34
        if m.get("deaf"):
            dic = render_svg_icon("lucide_headphone_off", "#EF4444" if m.get("highlight") else "#9CA3AF", 20)
            if dic:
                img.paste(dic, (ix - 20, y + 7), dic)
                ix -= 34
        if m.get("mute"):
            mic = render_svg_icon("lucide_mic_off", "#EF4444" if m.get("highlight") else "#9CA3AF", 20)
            if mic:
                img.paste(mic, (ix - 20, y + 7), mic)
        y += 48

    if extra_count:
        draw.text((28, y + 10), f"+{extra_count} more", fill=(156, 163, 175, 255), font=f_sub)
        y += 32

    if extra_section:
        y += 8
        draw.line([(24, y), (width - 24, y)], fill=(46, 48, 54, 255), width=2)
        y += 20
        draw.text((26, y), "TO", fill=(150, 154, 162, 255), font=f_lbl)
        y += 26
        if vol_icon:
            img.paste(vol_icon, (26, y), vol_icon)
        draw.text((62, y + 12), shape_ar(extra_section["title"]), fill=(255, 255, 255, 255), font=f_title, anchor="lm")
        draw.text((width - 26, y + 12), extra_section["duration"], fill=(34, 197, 94, 255), font=f_dur, anchor="rm")
        y += 38
        mic_to = render_svg_icon("lucide_move", "#9CA3AF", 18)
        if mic_to:
            img.paste(mic_to, (28, y), mic_to)
        draw.text((54, y + 9), shape_ar(extra_section["subtitle"]), fill=(156, 163, 175, 255), font=f_sub, anchor="lm")
        y += 38
        for m in extra_section["members"][:4]:
            paste_round_avatar(img, m.get("av"), 28, y, 34, (239, 68, 68, 255) if m.get("highlight") else None)
            draw.text((76, y + 17), shape_ar(m["name"]), fill=(235, 237, 240, 255), font=f_name, anchor="lm")
            y += 46

    out = io.BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    return out


def create_security_summary_card(action_title: str, exec_name: str, exec_av, victim_name: str, victim_av, room_name: str, offense_num: int, roles_removed_count: int, in_room_count: int, incident_id: int):
    width, height = 760, 310
    img = Image.new("RGBA", (width, height), (24, 25, 28, 255))
    draw = ImageDraw.Draw(img)
    draw.rounded_rectangle([6, 6, width - 6, height - 6], radius=16, fill=(24, 25, 28, 255), outline=(48, 50, 56, 255), width=2)

    f_xs = get_font(13)
    f_sm = get_font(16)
    f_md = get_font(24)

    draw.ellipse([26, 26, 36, 36], fill=(235, 69, 75, 255))
    draw.text((46, 31), "Meklaba", fill=(195, 198, 204, 255), font=f_xs, anchor="lm")
    now_utc = datetime.now(timezone.utc).strftime("%b %d, %Y • %H:%M UTC")
    draw.text((width - 26, 31), now_utc, fill=(145, 148, 154, 255), font=f_xs, anchor="rm")

    draw.text((26, 66), shape_ar(action_title), fill=(255, 255, 255, 255), font=f_md, anchor="lm")
    draw.rounded_rectangle([24, 96, width - 24, 168], radius=12, fill=(32, 34, 38, 255))

    paste_round_avatar(img, exec_av, 40, 110, 44, (235, 69, 75, 255))
    draw.text((98, 122), shape_ar(exec_name), fill=(255, 255, 255, 255), font=f_sm, anchor="lm")
    draw.text((98, 145), "Executor", fill=(235, 69, 75, 255), font=f_xs, anchor="lm")

    draw.ellipse([364, 116, 396, 148], fill=(55, 25, 28, 255), outline=(235, 69, 75, 255), width=2)
    mid_ic = render_svg_icon("lucide_mic_off" if "Mute" in action_title else "lucide_log_out", "#EF4444", 18)
    if mid_ic:
        img.paste(mid_ic, (371, 123), mid_ic)

    paste_round_avatar(img, victim_av, 430, 110, 44, (88, 101, 242, 255))
    draw.text((488, 122), shape_ar(victim_name), fill=(255, 255, 255, 255), font=f_sm, anchor="lm")
    draw.text((488, 145), "Victim", fill=(88, 101, 242, 255), font=f_xs, anchor="lm")

    draw.text((28, 190), "Room", fill=(145, 148, 154, 255), font=f_xs)
    draw.text((28, 212), shape_ar(room_name), fill=(255, 255, 255, 255), font=f_sm)

    draw.text((430, 190), "Offense", fill=(145, 148, 154, 255), font=f_xs)
    draw.text((430, 212), f"#{offense_num}", fill=(240, 178, 50, 255), font=f_sm)

    draw.text((28, 242), "Roles removed", fill=(145, 148, 154, 255), font=f_xs)
    draw.text((28, 264), str(roles_removed_count), fill=(255, 255, 255, 255), font=f_sm)

    draw.text((430, 242), "Roles return", fill=(145, 148, 154, 255), font=f_xs)
    draw.text((430, 264), "in 84h", fill=(255, 255, 255, 255), font=f_sm)

    draw.text((28, 294), f"In room • {in_room_count}", fill=(145, 148, 154, 255), font=f_xs, anchor="lm")
    draw.text((width - 28, 294), f"#{incident_id}", fill=(115, 118, 124, 255), font=f_xs, anchor="rm")

    out = io.BytesIO()
    img.save(out, format="PNG")
    out.seek(0)
    return out


def create_profile_card(username: str, avatar_bytes, level: int, voice_minutes: int, chat_msgs: int, has_media_role: bool):
    width, height = 720, 240
    img = Image.new("RGBA", (width, height), (20, 20, 25, 255))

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

    paste_round_avatar(img, avatar_bytes, 35, 55, 90, (140, 90, 250, 255))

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
# نظام اللوقات المحددة يدوياً + المكلبة
# =====================================================================
def get_log_channel(guild: discord.Guild, key: str) -> discord.TextChannel | None:
    cfg = LOG_CHANNEL_CONFIG.get(key)
    if not cfg:
        return None
    if isinstance(cfg, int) or (isinstance(cfg, str) and cfg.isdigit()):
        ch = guild.get_channel(int(cfg))
        return ch if isinstance(ch, discord.TextChannel) else None
    return discord.utils.find(lambda c: isinstance(c, discord.TextChannel) and c.name == str(cfg), guild.channels)


def format_duration_since(channel_id: int) -> str:
    start = channel_start_times.get(channel_id)
    if not start:
        return "00:00"
    secs = int(asyncio.get_running_loop().time() - start)
    h, rem = divmod(secs, 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


async def collect_members_snapshot(channel: discord.VoiceChannel | discord.StageChannel | None, target_id: int | None = None) -> list[dict]:
    if not channel:
        return []
    result = []
    for m in channel.members[:10]:
        av = None
        try:
            av = await m.display_avatar.read()
        except Exception:
            pass
        result.append({
            "name": m.display_name,
            "av": av,
            "mute": bool(m.voice and (m.voice.mute or m.voice.self_mute)),
            "deaf": bool(m.voice and (m.voice.deaf or m.voice.self_deaf)),
            "highlight": (target_id is not None and m.id == target_id),
        })
    return result


async def find_audit_executor(guild: discord.Guild, action: discord.AuditLogAction, target_id: int | None = None):
    await asyncio.sleep(0.7)
    try:
        async for entry in guild.audit_logs(limit=6, action=action):
            if (datetime.now(timezone.utc) - entry.created_at).total_seconds() < 10:
                if target_id is None or (entry.target and entry.target.id == target_id):
                    return entry.user
    except Exception:
        pass
    return None


async def send_embed_log(guild: discord.Guild, key: str, title: str, icon_key: str, fields_text: str, color: int = 0x2B2D31, thumb_url: str | None = None):
    ch = get_log_channel(guild, key)
    if not ch:
        return
    embed = discord.Embed(
        title=f"{ic(icon_key)} {title}",
        description=fields_text,
        color=color,
        timestamp=datetime.now(timezone.utc),
    )
    if thumb_url:
        embed.set_thumbnail(url=thumb_url)
    embed.set_footer(text=f"System Logs • {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")
    try:
        await ch.send(embed=embed)
    except Exception as e:
        print(f"Log send error ({key}): {e}")


async def send_mod_log(guild: discord.Guild, title: str, icon_key: str, executor: discord.Member, target_text: str, details: str):
    await send_embed_log(
        guild,
        "mod",
        title,
        icon_key,
        (
            f"{ic('lucide_users')} **Target:** {target_text}\n"
            f"{ic('lucide_shield_check')} **By:** {executor.mention}\n"
            f"{ic('lucide_info')} **Details:** {details}"
        ),
        color=0x2B2D31,
    )


async def handle_security_abuse(member: discord.Member, executor: discord.Member, action_label: str, channel: discord.VoiceChannel | discord.StageChannel | None, restored_roles: list[discord.Role] | None = None):
    guild = member.guild
    if not executor or executor.bot or executor.id == guild.owner_id or executor.guild_permissions.administrator:
        return

    sec_ch = get_log_channel(guild, "security")
    g_key, u_key = str(guild.id), str(executor.id)
    SECURITY_DATA["offenses"].setdefault(g_key, {})
    SECURITY_DATA["offenses"][g_key][u_key] = SECURITY_DATA["offenses"][g_key].get(u_key, 0) + 1
    offense_num = SECURITY_DATA["offenses"][g_key][u_key]
    incident_id = int(datetime.now(timezone.utc).timestamp() * 1000) % 10**18

    removable_roles = [
        r for r in executor.roles
        if not r.is_default() and not r.managed and r < guild.me.top_role
    ]
    removed_ids = [r.id for r in removable_roles]
    removed_mentions = "\n".join(f"• {r.mention}" for r in removable_roles) if removable_roles else "None"

    if removable_roles:
        bot_ignore_role_change.add((guild.id, executor.id))
        try:
            await executor.remove_roles(*removable_roles, reason=f"Meklaba Security (#{offense_num})")
        except Exception:
            pass
        await asyncio.sleep(1.2)
        bot_ignore_role_change.discard((guild.id, executor.id))

    restore_at = datetime.now(timezone.utc) + timedelta(hours=84)
    if removed_ids:
        SECURITY_DATA["pending_restores"].append({
            "guild_id": guild.id,
            "user_id": executor.id,
            "role_ids": removed_ids,
            "restore_at": restore_at.timestamp(),
        })
    save_json(SECURITY_FILE, SECURITY_DATA)

    if not sec_ch:
        return

    cat_text = f"{channel.category.name} :\n`{channel.category.id}`" if (channel and channel.category) else "None"
    ch_text = f"{ic('lucide_volume_2')} {channel.mention}" if channel else "Unknown"
    now_str = datetime.now().strftime("%A, %B %d, %Y at %I:%M %p")
    ret_str = f"in 3 days ({restore_at.strftime('%B %d, %Y at %I:%M %p')})"
    reverted_roles_txt = f"\n**Reverted Roles:** {', '.join(r.mention for r in restored_roles)}" if restored_roles else ""

    embed = discord.Embed(
        title=f"{ic('lucide_shield_alert')} Unauthorized Moderation Detected",
        description=(
            "A verified permission abuse incident triggered an immediate security response.\n\n"
            f"**Executor**\n{executor.mention}\n`{executor.id}`\n\n"
            f"**Victim**\n{member.mention}\n`{member.id}`\n\n"
            f"**Action**\n{action_label} (reverted){reverted_roles_txt}\n\n"
            f"**Voice Channel**\n{ch_text}\n\n"
            f"**Category**\n{cat_text}\n\n"
            f"**Time**\n{now_str}\n\n"
            f"**Roles Removed**\n{removed_mentions}\n\n"
            f"**Whitelisted Roles Kept**\nNone\n\n"
            f"**Offense**\n#{offense_num} • duration ×7\n\n"
            f"**Roles Return**\n{ret_str}"
        ),
        color=0xED4245,
        timestamp=datetime.now(timezone.utc),
    )
    embed.set_author(name=executor.display_name, icon_url=executor.display_avatar.url)
    embed.set_footer(text=f"Meklaba • Today at {datetime.now().strftime('%I:%M %p')}")

    exec_av = await executor.display_avatar.read() if executor.display_avatar else None
    vic_av = await member.display_avatar.read() if member.display_avatar else None
    card = create_security_summary_card(
        action_title="Member Muted" if "Mute" in action_label else ("Roles Removed" if "Role" in action_label else "Member Disconnected"),
        exec_name=executor.display_name,
        exec_av=exec_av,
        victim_name=member.display_name,
        victim_av=vic_av,
        room_name=channel.name if channel else "Server Roles",
        offense_num=offense_num,
        roles_removed_count=len(removed_ids),
        in_room_count=len(channel.members) if channel else 0,
        incident_id=incident_id,
    )
    embed.set_image(url="attachment://incident.png")
    await sec_ch.send(embed=embed, file=discord.File(card, "incident.png"))


@tasks.loop(minutes=5)
async def check_role_restores():
    now_ts = datetime.now(timezone.utc).timestamp()
    remaining = []
    changed = False

    for item in SECURITY_DATA.get("pending_restores", []):
        if now_ts >= item["restore_at"]:
            changed = True
            guild = bot.get_guild(item["guild_id"])
            if guild:
                member = guild.get_member(item["user_id"])
                restored_count = 0
                if member:
                    roles = [guild.get_role(rid) for rid in item["role_ids"]]
                    roles = [r for r in roles if r and r < guild.me.top_role]
                    if roles:
                        bot_ignore_role_change.add((guild.id, member.id))
                        try:
                            await member.add_roles(*roles, reason="Meklaba timer expired")
                            restored_count = len(roles)
                        except Exception:
                            pass
                        await asyncio.sleep(1.0)
                        bot_ignore_role_change.discard((guild.id, member.id))
                sec_ch = get_log_channel(guild, "security")
                if sec_ch:
                    emb = discord.Embed(
                        title=f"{ic('lucide_user_cog')} Roles Restored",
                        description=(
                            f"{ic('lucide_users')} **Member:** <@{item['user_id']}>\n"
                            f"{ic('lucide_shield_check')} **By:** Meklaba timer\n"
                            f"**Roles:** {restored_count}"
                        ),
                        color=0x2B2D31,
                        timestamp=datetime.now(timezone.utc),
                    )
                    emb.set_footer(text=f"System • {datetime.now().strftime('%B %d, %Y at %I:%M %p')}")
                    await sec_ch.send(embed=emb)
        else:
            remaining.append(item)

    if changed:
        SECURITY_DATA["pending_restores"] = remaining
        save_json(SECURITY_FILE, SECURITY_DATA)


# =====================================================================
# قائمة أسباب البان
# =====================================================================
class BanReasonSelect(Select):
    def __init__(self, author: discord.Member, target: discord.Member, av_bytes):
        self.author = author
        self.target = target
        self.av_bytes = av_bytes

        options = [
            discord.SelectOption(label="الحاد", description="سب الدين او الالحاد", value="سب الدين او الالحاد", emoji=BOT_EMOJIS.get("lucide_msg_off")),
            discord.SelectOption(label="نشر", description="نشر سيرفرات", value="نشر سيرفرات", emoji=BOT_EMOJIS.get("lucide_file_text")),
            discord.SelectOption(label="اخرى", description="سبب آخر مع صورة اثبات", value="سبب آخر مع صورة اثبات", emoji=BOT_EMOJIS.get("lucide_info")),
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
            await send_mod_log(interaction.guild, "Member Banned", "lucide_gavel", self.author, f"{self.target} (`{self.target.id}`)", reason)
        except Exception as e:
            card = create_status_card("failed", "FAILED", "Error", str(e))
            await interaction.response.edit_message(attachments=[discord.File(card, "ban_error.png")], view=None)


class BanReasonView(View):
    def __init__(self, author: discord.Member, target: discord.Member, av_bytes):
        super().__init__(timeout=60)
        self.add_item(BanReasonSelect(author, target, av_bytes))


# =====================================================================
# دوال الأوامر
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


async def run_help(ctx):
    p = PREFIX
    embed = discord.Embed(
        title=f"{ic('lucide_info')} قائمة الأوامر (عربي / إنجليزي)",
        description=f"البادئة: `{p}` أو `.` — وتشتغل كلها **بدون بادئة** أيضاً.",
        color=0x2B2D31,
    )
    embed.add_field(
        name=f"{ic('lucide_gavel')} الحظر والطرد والفك",
        value=(
            f"• `{p}ban @user` / `برا @user` / `باند @user` — حظر بقائمة أسباب\n"
            f"• `{p}unban <ID/الاسم>` / `تعال` / `فك_باند` — فك الحظر\n"
            f"• `{p}kick @user` / `طرد @user` — طرد عضو\n"
            f"• `{p}invite` / `دعوة` — رابط دعوة لإعادة الدخول"
        ),
        inline=False,
    )
    embed.add_field(
        name=f"{ic('lucide_mic_off')} الكتم وفك الكتم",
        value=(
            f"• `{p}mute @user [10m]` / `ميوت @user [10m]` — كتم مؤقت\n"
            f"• `{p}unmute @user` / `تكلم @user` / `فك_ميوت @user` — فك الكتم"
        ),
        inline=False,
    )
    embed.add_field(
        name=f"{ic('lucide_user_cog')} الرتب والرومات",
        value=(
            f"• `{p}role @user @role` / `رول @user @role` — إعطاء/تبديل رتبة\n"
            f"• `{p}unrole @user @role` / `سحب_رول @user @role` — سحب رتبة\n"
            f"• `{p}صور [@user]` / `media` — تبديل رتبة الصور\n"
            f"• `{p}lock` / `قفل` — قفل الروم\n"
            f"• `{p}unlock` / `فتح` — فتح الروم"
        ),
        inline=False,
    )
    embed.add_field(
        name=f"{ic('lucide_trash')} المسح والإحصائيات",
        value=(
            f"• `{p}clear <عدد>` / `مسح <عدد>` — مسح عدد من الرسائل\n"
            f"• `امسحلي` / `امسحلي_رسايلك` — مسح رسائلك أنت فقط في الروم\n"
            f"• `{p}clearbot` — مسح جميع رسائل البوت في الروم\n"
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
    async for entry in ctx.guild.bans():
        u = entry.user
        if (q.isdigit() and u.id == int(q)) or (u.name.lower() == q.lower()) or (str(u).lower() == q.lower()):
            target_entry = entry
            break
    if not target_entry:
        card = create_status_card("failed", "FAILED", "Not Found", "User is not in ban list")
        await ctx.reply(file=discord.File(card, "unban_not_found.png"))
        return
    u = target_entry.user
    av_bytes = await u.display_avatar.read() if u.display_avatar else None
    await ctx.guild.unban(u, reason=f"Unbanned by {ctx.author}")
    card = create_status_card("unmuted", "UNBANNED", "Unbanned", f"{u.name} ({u.id})", av_bytes)
    await ctx.reply(file=discord.File(card, "unbanned.png"))
    await send_mod_log(ctx.guild, "Member Unbanned", "lucide_rotate_ccw", ctx.author, f"{u} (`{u.id}`)", "Unbanned")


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
    await member.kick(reason=f"{reason} | By: {ctx.author}")
    card = create_status_card("kick", "KICKED", "Kicked", f"{member.display_name}", av_bytes)
    await ctx.reply(file=discord.File(card, "kicked.png"))
    await send_mod_log(ctx.guild, "Member Kicked", "lucide_log_out", ctx.author, f"{member} (`{member.id}`)", reason)


async def run_invite(ctx):
    if not ctx.author.guild_permissions.create_instant_invite:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    inv = await ctx.channel.create_invite(max_uses=1, unique=True, reason=f"Requested by {ctx.author}")
    card = create_status_card("unlocked", "INVITE", "Invite Created", f"Single-use invite for {ctx.channel.name}")
    await ctx.reply(content=str(inv.url), file=discord.File(card, "invite.png"))


async def run_mute(ctx, member: discord.Member | None, duration: str | None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #mute @user [10m]", "Example: ميوت @user 10m")
        await ctx.reply(file=discord.File(card, "usage_mute.png"))
        return
    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    minutes = 10
    if duration:
        m = re.match(r"^(\d+)([mh])?$", duration.lower())
        if m:
            val, unit = m.groups()
            minutes = int(val) * 60 if unit == "h" else int(val)
    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    await member.timeout(timedelta(minutes=minutes), reason=f"Muted by {ctx.author}")
    card = create_status_card("muted", "MUTED", "Muted", f"{member.display_name}\nDuration {minutes}m", av_bytes)
    await ctx.reply(file=discord.File(card, "muted.png"))
    await send_mod_log(ctx.guild, "Member Muted", "lucide_mic_off", ctx.author, member.mention, f"Duration: {minutes}m")


async def run_unmute(ctx, member: discord.Member | None):
    if not member:
        card = create_status_card("failed", "FAILED", "Usage: #unmute @user", "Example: تكلم @user")
        await ctx.reply(file=discord.File(card, "usage_unmute.png"))
        return
    if not ctx.author.guild_permissions.moderate_members:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    av_bytes = await member.display_avatar.read() if member.display_avatar else None
    await member.timeout(None, reason=f"Unmuted by {ctx.author}")
    card = create_status_card("unmuted", "UNMUTED", "Unmuted", f"{member.display_name}", av_bytes)
    await ctx.reply(file=discord.File(card, "unmuted.png"))
    await send_mod_log(ctx.guild, "Member Unmuted", "lucide_mic", ctx.author, member.mention, "Timeout removed")


async def run_role(ctx, member: discord.Member | None, role: discord.Role | None, remove_only: bool = False):
    if not member or not role:
        card = create_status_card("failed", "FAILED", "Usage: #role @user @role", "Mention member and role")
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
    bot_ignore_role_change.add((ctx.guild.id, member.id))
    try:
        if remove_only or role in member.roles:
            await member.remove_roles(role, reason=f"By {ctx.author}")
            card = create_status_card("role_remove", "ROLE REMOVED", "Removed Role", f"{member.display_name} - {role.name}", av_bytes)
            await send_mod_log(ctx.guild, "Role Removed", "lucide_user_cog", ctx.author, member.mention, f"Removed {role.mention}")
        else:
            await member.add_roles(role, reason=f"By {ctx.author}")
            card = create_status_card("role_add", "ROLE ADDED", "Added Role", f"{member.display_name} - {role.name}", av_bytes)
            await send_mod_log(ctx.guild, "Role Added", "lucide_user_cog", ctx.author, member.mention, f"Added {role.mention}")
        await ctx.reply(file=discord.File(card, "role_result.png"))
    finally:
        await asyncio.sleep(1.0)
        bot_ignore_role_change.discard((ctx.guild.id, member.id))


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
    deleted = await ctx.channel.purge(limit=amount + 1)
    count = max(0, len(deleted) - 1)
    card = create_status_card("clear", "CLEARED", "Messages Cleared", f"Deleted {count} messages")
    await send_mod_log(ctx.guild, "Messages Cleared", "lucide_trash", ctx.author, ctx.channel.mention, f"Deleted {count} messages")
    msg = await ctx.channel.send(file=discord.File(card, "cleared.png"))
    await asyncio.sleep(5)
    try:
        await msg.delete()
    except Exception:
        pass


async def run_clear_self(ctx, limit: int = 300):
    """يمسح رسائل صاحب الأمر فقط في الروم الحالي"""
    target_id = ctx.author.id
    deleted_count = 0
    to_delete = []

    try:
        async for msg in ctx.channel.history(limit=limit):
            if msg.author.id == target_id:
                to_delete.append(msg)

        if not to_delete:
            card = create_status_card("failed", "EMPTY", "No Messages", "لا توجد رسائل لك في آخر السجل")
            reply = await ctx.reply(file=discord.File(card, "no_self_msgs.png"))
            await asyncio.sleep(4)
            try:
                await reply.delete()
            except Exception:
                pass
            return

        now_utc = datetime.now(timezone.utc)
        recent_msgs = [m for m in to_delete if (now_utc - m.created_at).days < 14]
        older_msgs = [m for m in to_delete if (now_utc - m.created_at).days >= 14]

        if recent_msgs and ctx.guild.me.guild_permissions.manage_messages:
            for i in range(0, len(recent_msgs), 100):
                chunk = recent_msgs[i:i + 100]
                try:
                    await ctx.channel.delete_messages(chunk)
                    deleted_count += len(chunk)
                    await asyncio.sleep(0.5)
                except Exception:
                    older_msgs.extend(chunk)
        else:
            older_msgs.extend(recent_msgs)

        for msg in older_msgs:
            try:
                await msg.delete()
                deleted_count += 1
                await asyncio.sleep(0.35)
            except Exception:
                pass

        card = create_status_card("clear", "SELF CLEARED", "Your Messages Deleted", f"Deleted {deleted_count} of your messages")
        await send_mod_log(
            ctx.guild,
            "Self Messages Cleared",
            "lucide_trash",
            ctx.author,
            f"{ctx.author.mention} in {ctx.channel.mention}",
            f"Deleted {deleted_count} own messages",
        )
        reply = await ctx.channel.send(file=discord.File(card, "clearself.png"))
        await asyncio.sleep(5)
        try:
            await reply.delete()
        except Exception:
            pass
    except Exception as e:
        card = create_status_card("failed", "FAILED", "Error", str(e))
        await ctx.reply(file=discord.File(card, "clearself_err.png"))


async def run_clear_bot(ctx):
    if not ctx.author.guild_permissions.manage_messages:
        card = create_status_card("failed", "FAILED", "ما عندك صلاحية.", "")
        await ctx.reply(file=discord.File(card, "failed_perm.png"))
        return
    deleted_count = 0
    async for msg in ctx.channel.history(limit=None):
        if msg.author.id == bot.user.id:
            try:
                await msg.delete()
                deleted_count += 1
                await asyncio.sleep(0.25)
            except Exception:
                pass
    card = create_status_card("clear", "BOT CLEARED", "Bot Messages Deleted", f"Deleted {deleted_count} messages")
    await send_mod_log(ctx.guild, "Bot Messages Cleared", "lucide_trash", ctx.author, ctx.channel.mention, f"Deleted {deleted_count} bot messages")
    reply = await ctx.channel.send(file=discord.File(card, "clearbot.png"))
    await asyncio.sleep(5)
    try:
        await reply.delete()
    except Exception:
        pass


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
    await send_mod_log(ctx.guild, "Channel Locked", "lucide_lock", ctx.author, ctx.channel.mention, "Send messages disabled")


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
    await send_mod_log(ctx.guild, "Channel Unlocked", "lucide_unlock", ctx.author, ctx.channel.mention, "Send messages enabled")


async def run_avatar(ctx, member: discord.Member | None):
    target = member or ctx.author
    embed = discord.Embed(title=target.display_name, color=0x2B2D31)
    embed.set_image(url=target.display_avatar.url)
    await ctx.reply(embed=embed)


async def run_media_role(ctx, member: discord.Member | None):
    target = member or ctx.author
    role = discord.utils.find(lambda r: r.name in MEDIA_ROLE_NAMES, ctx.guild.roles)
    if not role:
        role = await ctx.guild.create_role(name="صور", reason="Auto-created media role")
    av_bytes = await target.display_avatar.read() if target.display_avatar else None
    bot_ignore_role_change.add((ctx.guild.id, target.id))
    try:
        if role in target.roles:
            await target.remove_roles(role, reason=f"Toggled by {ctx.author}")
            card = create_status_card("role_remove", "ROLE REMOVED", "Removed Media Role", f"{target.display_name} - {role.name}", av_bytes)
        else:
            await target.add_roles(role, reason=f"Toggled by {ctx.author}")
            card = create_status_card("role_add", "ROLE ADDED", "Added Media Role", f"{target.display_name} - {role.name}", av_bytes)
        await ctx.reply(file=discord.File(card, "media_role.png"))
    finally:
        await asyncio.sleep(1.0)
        bot_ignore_role_change.discard((ctx.guild.id, target.id))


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
# مستمعات اللوقات الكاملة (رسائل - قنوات - أعضاء - رتب - بان - صوت)
# =====================================================================
@bot.event
async def on_message_delete(message: discord.Message):
    if not message.guild or message.author.bot:
        return
    cached = message_cache.pop(message.id, None)
    content = message.content or (cached["content"] if cached else "*No text / Attachment*")
    author = message.author
    executor = await find_audit_executor(message.guild, discord.AuditLogAction.message_delete, author.id)
    by_txt = executor.mention if executor else "Unknown / Self"
    await send_embed_log(
        message.guild,
        "message",
        "Message Deleted",
        "lucide_trash",
        (
            f"{ic('lucide_users')} **Author:** {author.mention} (`{author.id}`)\n"
            f"{ic('lucide_folder')} **Channel:** {message.channel.mention}\n"
            f"{ic('lucide_shield_check')} **Deleted By:** {by_txt}\n"
            f"{ic('lucide_file_text')} **Content:**\n```{content[:1500]}```"
        ),
        color=0xED4245,
        thumb_url=author.display_avatar.url,
    )


@bot.event
async def on_bulk_message_delete(messages: list[discord.Message]):
    if not messages:
        return
    guild = messages[0].guild
    channel = messages[0].channel
    await send_embed_log(
        guild,
        "message",
        "Bulk Messages Deleted",
        "lucide_trash",
        f"{ic('lucide_folder')} **Channel:** {channel.mention}\n{ic('lucide_info')} **Count:** `{len(messages)}`",
        color=0xED4245,
    )


@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if not after.guild or after.author.bot:
        return
    if before.content == after.content:
        return
    old_txt = before.content or "*Empty*"
    new_txt = after.content or "*Empty*"
    await send_embed_log(
        after.guild,
        "message",
        "Message Edited",
        "lucide_file_text",
        (
            f"{ic('lucide_users')} **Author:** {after.author.mention} (`{after.author.id}`)\n"
            f"{ic('lucide_folder')} **Channel:** {after.channel.mention}\n"
            f"**Before:**\n```{old_txt[:900]}```\n"
            f"**After:**\n```{new_txt[:900]}```"
        ),
        color=0xF59E0B,
        thumb_url=after.author.display_avatar.url,
    )


@bot.event
async def on_guild_channel_create(channel: discord.abc.GuildChannel):
    executor = await find_audit_executor(channel.guild, discord.AuditLogAction.channel_create, channel.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(
        channel.guild,
        "channel",
        "Channel Created",
        "lucide_folder",
        f"**Name:** `{channel.name}` (`{channel.id}`)\n**Type:** `{channel.type}`\n**By:** {by_txt}",
        color=0x22C55E,
    )


@bot.event
async def on_guild_channel_delete(channel: discord.abc.GuildChannel):
    executor = await find_audit_executor(channel.guild, discord.AuditLogAction.channel_delete, channel.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(
        channel.guild,
        "channel",
        "Channel Deleted",
        "lucide_trash",
        f"**Name:** `{channel.name}` (`{channel.id}`)\n**Type:** `{channel.type}`\n**By:** {by_txt}",
        color=0xED4245,
    )


@bot.event
async def on_guild_channel_update(before: discord.abc.GuildChannel, after: discord.abc.GuildChannel):
    changes = []
    if before.name != after.name:
        changes.append(f"**Name:** `{before.name}` -> `{after.name}`")
    if getattr(before, "topic", None) != getattr(after, "topic", None):
        changes.append("**Topic Updated**")
    if not changes:
        return
    executor = await find_audit_executor(after.guild, discord.AuditLogAction.channel_update, after.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(
        after.guild,
        "channel",
        "Channel Updated",
        "lucide_info",
        f"**Channel:** {after.mention}\n**By:** {by_txt}\n" + "\n".join(changes),
        color=0x3B82F6,
    )


@bot.event
async def on_member_join(member: discord.Member):
    await send_embed_log(
        member.guild,
        "member",
        "Member Joined",
        "lucide_users",
        f"**Member:** {member.mention} (`{member.id}`)\n**Account Created:** <t:{int(member.created_at.timestamp())}:R>",
        color=0x22C55E,
        thumb_url=member.display_avatar.url,
    )


@bot.event
async def on_member_remove(member: discord.Member):
    executor = await find_audit_executor(member.guild, discord.AuditLogAction.kick, member.id)
    by_txt = f"Kicked by {executor.mention}" if executor else "Left server"
    await send_embed_log(
        member.guild,
        "member",
        "Member Left",
        "lucide_log_out",
        f"**Member:** {member} (`{member.id}`)\n**Status:** {by_txt}",
        color=0xED4245,
        thumb_url=member.display_avatar.url,
    )


@bot.event
async def on_member_ban(guild: discord.Guild, user: discord.User):
    executor = await find_audit_executor(guild, discord.AuditLogAction.ban, user.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(
        guild,
        "ban",
        "Member Banned",
        "lucide_gavel",
        f"**User:** {user} (`{user.id}`)\n**By:** {by_txt}",
        color=0xED4245,
        thumb_url=user.display_avatar.url,
    )


@bot.event
async def on_member_unban(guild: discord.Guild, user: discord.User):
    executor = await find_audit_executor(guild, discord.AuditLogAction.unban, user.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(
        guild,
        "ban",
        "Member Unbanned",
        "lucide_rotate_ccw",
        f"**User:** {user} (`{user.id}`)\n**By:** {by_txt}",
        color=0x22C55E,
        thumb_url=user.display_avatar.url,
    )


@bot.event
async def on_guild_role_create(role: discord.Role):
    executor = await find_audit_executor(role.guild, discord.AuditLogAction.role_create, role.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(role.guild, "role", "Role Created", "lucide_user_cog", f"**Role:** {role.mention} (`{role.id}`)\n**By:** {by_txt}", color=0x22C55E)


@bot.event
async def on_guild_role_delete(role: discord.Role):
    executor = await find_audit_executor(role.guild, discord.AuditLogAction.role_delete, role.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(role.guild, "role", "Role Deleted", "lucide_trash", f"**Role:** `{role.name}` (`{role.id}`)\n**By:** {by_txt}", color=0xED4245)


@bot.event
async def on_guild_role_update(before: discord.Role, after: discord.Role):
    if before.name == after.name and before.color == after.color:
        return
    executor = await find_audit_executor(after.guild, discord.AuditLogAction.role_update, after.id)
    by_txt = executor.mention if executor else "Unknown"
    await send_embed_log(after.guild, "role", "Role Updated", "lucide_user_cog", f"**Role:** {after.mention}\n**Name:** `{before.name}` -> `{after.name}`\n**By:** {by_txt}", color=0x3B82F6)


@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    if before.nick != after.nick:
        await send_embed_log(
            after.guild,
            "member",
            "Nickname Changed",
            "lucide_users",
            f"**Member:** {after.mention}\n**Before:** `{before.nick or before.name}`\n**After:** `{after.nick or after.name}`",
            color=0x3B82F6,
            thumb_url=after.display_avatar.url,
        )

    if before.roles == after.roles:
        return
    if (after.guild.id, after.id) in bot_ignore_role_change:
        return

    added_roles = [r for r in after.roles if r not in before.roles and not r.is_default()]
    removed_roles = [r for r in before.roles if r not in after.roles and not r.is_default() and not r.managed]

    executor = await find_audit_executor(after.guild, discord.AuditLogAction.member_role_update, after.id)
    by_txt = executor.mention if executor else "Unknown"

    if added_roles:
        await send_embed_log(
            after.guild,
            "role",
            "Member Roles Added",
            "lucide_user_cog",
            f"**Member:** {after.mention}\n**Added:** {', '.join(r.mention for r in added_roles)}\n**By:** {by_txt}",
            color=0x22C55E,
        )

    if removed_roles:
        await send_embed_log(
            after.guild,
            "role",
            "Member Roles Removed",
            "lucide_user_cog",
            f"**Member:** {after.mention}\n**Removed:** {', '.join(r.mention for r in removed_roles)}\n**By:** {by_txt}",
            color=0xF59E0B,
        )
        if executor and not executor.bot and executor.id != after.guild.owner_id and not executor.guild_permissions.administrator:
            restorable = [r for r in removed_roles if r < after.guild.me.top_role]
            if restorable:
                bot_ignore_role_change.add((after.guild.id, after.id))
                try:
                    await after.add_roles(*restorable, reason="Meklaba: reverted unauthorized role removal")
                except Exception:
                    pass
                await asyncio.sleep(1.0)
                bot_ignore_role_change.discard((after.guild.id, after.id))
            room = after.voice.channel if after.voice else None
            await handle_security_abuse(after, executor, "Role Removal", room, restored_roles=restorable)


@bot.event
async def on_voice_state_update(member: discord.Member, before: discord.VoiceState, after: discord.VoiceState):
    if member.bot:
        return
    guild = member.guild
    key = (guild.id, member.id)
    now = asyncio.get_running_loop().time()

    if before.channel is None and after.channel is not None:
        voice_sessions[key] = now
        channel_start_times.setdefault(after.channel.id, now)
    elif before.channel is not None and after.channel is None:
        start = voice_sessions.pop(key, None)
        if start:
            add_voice_seconds(guild.id, member.id, int(now - start))
        if len(before.channel.members) == 0:
            channel_start_times.pop(before.channel.id, None)

    footer_str = f"System • {datetime.now().strftime('%B %d, %Y at %I:%M %p')}"

    if before.mute != after.mute:
        executor = await find_audit_executor(guild, discord.AuditLogAction.member_update, member.id)
        by_text = executor.mention if executor else member.mention
        by_name = executor.display_name if executor else member.display_name
        room = after.channel or before.channel
        ch = get_log_channel(guild, "mute")
        members_snap = await collect_members_snapshot(room, member.id)
        dur = format_duration_since(room.id) if room else "00:00"

        if after.mute:
            if ch:
                card = await build_voice_section_image(room.name if room else "Room", "lucide_mic_off", f"Muted by {by_name}", dur, members_snap)
                emb = discord.Embed(
                    title=f"{ic('lucide_mic_off')} Member Muted",
                    description=f"{ic('lucide_volume_2')} **Room:** {room.mention if room else 'Unknown'}\n{ic('lucide_users')} **Member:** {member.mention}\n{ic('lucide_shield_check')} **By:** {by_text}",
                    color=0x2B2D31,
                )
                emb.set_image(url="attachment://voice_log.png")
                emb.set_footer(text=footer_str)
                await ch.send(embed=emb, file=discord.File(card, "voice_log.png"))
            if executor and executor.id != member.id:
                try:
                    await member.edit(mute=False, reason="Meklaba: reverted unauthorized voice mute")
                except Exception:
                    pass
                await handle_security_abuse(member, executor, "Voice Mute", room)
        else:
            if ch:
                card = await build_voice_section_image(room.name if room else "Room", "lucide_mic", f"Unmuted by {by_name}", dur, members_snap)
                emb = discord.Embed(
                    title=f"{ic('lucide_mic')} Member Unmuted",
                    description=f"{ic('lucide_volume_2')} **Room:** {room.mention if room else 'Unknown'}\n{ic('lucide_users')} **Member:** {member.mention}\n{ic('lucide_shield_check')} **By:** {by_text}",
                    color=0x2B2D31,
                )
                emb.set_image(url="attachment://voice_log.png")
                emb.set_footer(text=footer_str)
                await ch.send(embed=emb, file=discord.File(card, "voice_log.png"))

    if before.deaf != after.deaf:
        executor = await find_audit_executor(guild, discord.AuditLogAction.member_update, member.id)
        by_text = executor.mention if executor else member.mention
        by_name = executor.display_name if executor else member.display_name
        room = after.channel or before.channel
        ch = get_log_channel(guild, "deafen")
        members_snap = await collect_members_snapshot(room, member.id)
        dur = format_duration_since(room.id) if room else "00:00"

        if after.deaf:
            if ch:
                card = await build_voice_section_image(room.name if room else "Room", "lucide_headphone_off", f"Deafened by {by_name}", dur, members_snap)
                emb = discord.Embed(
                    title=f"{ic('lucide_headphone_off')} Member Deafened",
                    description=f"{ic('lucide_volume_2')} **Room:** {room.mention if room else 'Unknown'}\n{ic('lucide_users')} **Member:** {member.mention}\n{ic('lucide_shield_check')} **By:** {by_text}",
                    color=0x2B2D31,
                )
                emb.set_image(url="attachment://voice_log.png")
                emb.set_footer(text=footer_str)
                await ch.send(embed=emb, file=discord.File(card, "voice_log.png"))
            if executor and executor.id != member.id:
                try:
                    await member.edit(deafen=False, reason="Meklaba: reverted unauthorized voice deafen")
                except Exception:
                    pass
                await handle_security_abuse(member, executor, "Voice Deafen", room)
        else:
            if ch:
                card = await build_voice_section_image(room.name if room else "Room", "lucide_headphones", f"Undeafened by {by_name}", dur, members_snap)
                emb = discord.Embed(
                    title=f"{ic('lucide_headphones')} Member Undeafened",
                    description=f"{ic('lucide_volume_2')} **Room:** {room.mention if room else 'Unknown'}\n{ic('lucide_users')} **Member:** {member.mention}\n{ic('lucide_shield_check')} **By:** {by_text}",
                    color=0x2B2D31,
                )
                emb.set_image(url="attachment://voice_log.png")
                emb.set_footer(text=footer_str)
                await ch.send(embed=emb, file=discord.File(card, "voice_log.png"))

    if before.channel is not None and after.channel is not None and before.channel.id != after.channel.id:
        executor = await find_audit_executor(guild, discord.AuditLogAction.member_move)
        by_text = executor.mention if executor else member.mention
        by_name = executor.display_name if executor else member.display_name
        ch = get_log_channel(guild, "move")
        if ch:
            from_snap = await collect_members_snapshot(before.channel)
            to_snap = await collect_members_snapshot(after.channel, member.id)
            card = await build_voice_section_image(
                before.channel.name,
                "lucide_log_out",
                f"{member.display_name} left",
                format_duration_since(before.channel.id),
                from_snap,
                extra_section={
                    "title": after.channel.name,
                    "duration": format_duration_since(after.channel.id),
                    "subtitle": f"Moved by {by_name}",
                    "members": to_snap,
                },
            )
            emb = discord.Embed(
                title=f"{ic('lucide_move')} Member Moved",
                description=(
                    f"{ic('lucide_users')} **Member:** {member.mention}\n"
                    f"{ic('lucide_log_out')} **From:** {before.channel.mention}\n"
                    f"{ic('lucide_volume_2')} **To:** {after.channel.mention}\n"
                    f"{ic('lucide_shield_check')} **By:** {by_text}"
                ),
                color=0x2B2D31,
            )
            emb.set_image(url="attachment://move_log.png")
            emb.set_footer(text=footer_str)
            await ch.send(embed=emb, file=discord.File(card, "move_log.png"))

    if before.channel is not None and after.channel is None:
        executor = await find_audit_executor(guild, discord.AuditLogAction.member_disconnect, member.id)
        is_self = (executor is None or executor.id == member.id)
        by_text = member.mention if is_self else executor.mention
        by_name = "Self" if is_self else executor.display_name
        ch = get_log_channel(guild, "disconnect")
        if ch and (not is_self or SELF_LOG_DISCONNECT):
            snap = await collect_members_snapshot(before.channel)
            card = await build_voice_section_image(
                before.channel.name,
                "lucide_log_out",
                f"Disconnected by {by_name}",
                format_duration_since(before.channel.id),
                snap,
            )
            emb = discord.Embed(
                title=f"{ic('lucide_log_out')} Member Disconnected",
                description=(
                    f"{ic('lucide_volume_2')} **Room:** {before.channel.mention}\n"
                    f"{ic('lucide_users')} **Member:** {member.mention}\n"
                    f"{ic('lucide_shield_check')} **By:** {by_text}"
                ),
                color=0x2B2D31,
            )
            emb.set_image(url="attachment://disconnect_log.png")
            emb.set_footer(text=footer_str)
            await ch.send(embed=emb, file=discord.File(card, "disconnect_log.png"))
        if not is_self:
            await handle_security_abuse(member, executor, "Voice Disconnect", before.channel)


# =====================================================================
# التشغيل ومعالجة الرسائل
# =====================================================================
@bot.event
async def on_ready():
    await setup_lucide_emojis()
    if not check_role_restores.is_running():
        check_role_restores.start()
    print(f"Bot ready: {bot.user}")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot or not message.guild:
        return

    message_cache[message.id] = {"content": message.content, "author_id": message.author.id}
    if len(message_cache) > 5000:
        oldest_key = next(iter(message_cache))
        message_cache.pop(oldest_key, None)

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
    if cmd in ("امسحلي", "امسح_لي", "امسحلي_رسايلك"):
        await run_clear_self(ctx)
        return
    if cmd in ("clearbot",):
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
