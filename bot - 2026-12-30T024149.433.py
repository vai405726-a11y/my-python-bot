#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BD_NUMBERS_BOT 🇩🇪 — Standalone Telegram OTP Number Bot
Ready for Katabump / VPS / Termux

Features:
- Multi-country .txt upload & export with country flags
- Custom option/platform name when uploading .txt (caption, button, or direct text)
- Per-option OTP balance rate & number limit (1 / 2 / 3 / 5 / Unlimited)
- Fast O(1) rejection of numbers that already received an OTP in the group
- Group OTP format: masked first 4 digits + ★★★★★★ + [🔒 OTP] + [📱 Get Number] -> bot link
- Member Inbox DM: full unmasked number + OTP + "X পয়সা এড হয়েছে!" + Balance
- Changed numbers keep lastAssignedTo fallback so delayed OTPs still arrive in Inbox
- "📢 OTP Group" button appears ONLY underneath assigned/changed number cards (not reply keyboard)
- Multi-group/channel Force Join with Add/Delete (blocks Get Number until joined)
- In-place editMessageText on Number Change + Block Limit & Cooldown seconds
- Referral (copy_text + anonymous list + share), Withdraw (bKash/Rocket/Nagad/Binance)
- Balance in Taka/Poisha + USD, Dual Taka/Poisha selector on all Admin money actions
- Leaderboard shows numeric Telegram User ID + Admin Delete/Reset option
- Admin-configurable Withdraw schedule/date displayed on Balance & Withdraw
- Admin Add Method (text, video, photo, or APK/document) shown on Method button
- Admin Broadcast to All members or Group (re-sent fresh as bot, NO forward tag)
- Admin Add/Remove Admins directly from Admin Panel (with owner/self protection)
- Per-service OTP limit: max 1 OTP per service per number (e.g. 1 Facebook + 1 Instagram allowed; 2+ same service blocked)
- Instagram OTP detection with custom emoji + "Instagram" label + Option name shown in Group & Bot Inbox
- Same .txt file can be re-uploaded repeatedly under different options
- Admin Block, Unblock, and ALL Unblock (one tap to unblock everyone)
- Quiet Anti-Ad / Anti-Spam guard (silently blocks/deletes ad links & forwarded promos from non-admins)
- Per-minute Number Change limit (sliding 60s window) replacing total change limit
- Rolling backup (bot_data.backup.json) + auto-restore if deleted/corrupted
- Admin Bot Balance File Download (.json) & Upload/Restore (.json/.txt)
"""

import hashlib
import html
import json
import os
import re
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import requests

try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

# ===================== CONFIG (from ENV only — NO hardcoded tokens) =====================
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "8658616339:AAE2CXVHBYwCi_ZvsdNrM8hSDVGYD9kd1sg").strip()
PANEL_API_TOKEN = os.getenv("PANEL_API_TOKEN", "tnCoFqgtpdXFmMmEE3U7u7opNpibo5RJKg7cOdYZOzQ").strip()
PANEL_API_BASE_URL = os.getenv("PANEL_API_BASE_URL", "https://universalp.cc/crapi/viewstats").strip()
PANEL_RECORDS_LIMIT = int(os.getenv("PANEL_RECORDS_LIMIT", "50") or "50")
POLL_INTERVAL_SEC = max(5, int(os.getenv("POLL_INTERVAL_SEC", "12") or "12"))

DEFAULT_GROUP_ID = os.getenv("TELEGRAM_GROUP_ID", "-1003977127592").strip()
DEFAULT_GROUP_LINK = os.getenv("TELEGRAM_GROUP_LINK", "https://t.me/BD_NUMBERS_GROUP").strip()
DEFAULT_BOT_LINK = os.getenv("TELEGRAM_BOT_LINK", "https://t.me/new_1_otp_bot").strip()
ENV_ADMIN_IDS = [
    x.strip() for x in os.getenv("TELEGRAM_ADMIN_IDS", "8275537899").split(",") if x.strip().isdigit()
]

DATA_FILE = os.getenv("BOT_DATA_FILE", "bot_data.json")
BACKUP_FILE = os.getenv("BOT_BACKUP_FILE", "bot_data.backup.json")
DATA_LOCK = threading.RLock()

BOT_USERNAME: Optional[str] = None
ADMIN_STEPS: Dict[str, Dict[str, Any]] = {}
MEMBER_STEPS: Dict[str, Dict[str, Any]] = {}
PENDING_TXT_FILES: Dict[str, Dict[str, Any]] = {}

# ===================== COUNTRY FLAGS =====================
COUNTRY_PREFIXES: List[Tuple[str, str, str, str]] = [
    ("880", "BD", "Bangladesh", "🇧🇩"),
    ("971", "AE", "UAE", "🇦🇪"),
    ("966", "SA", "Saudi Arabia", "🇸🇦"),
    ("974", "QA", "Qatar", "🇶🇦"),
    ("965", "KW", "Kuwait", "🇰🇼"),
    ("380", "UA", "Ukraine", "🇺🇦"),
    ("375", "BY", "Belarus", "🇧🇾"),
    ("373", "MD", "Moldova", "🇲🇩"),
    ("374", "AM", "Armenia", "🇦🇲"),
    ("351", "PT", "Portugal", "🇵🇹"),
    ("353", "IE", "Ireland", "🇮🇪"),
    ("358", "FI", "Finland", "🇫🇮"),
    ("359", "BG", "Bulgaria", "🇧🇬"),
    ("234", "NG", "Nigeria", "🇳🇬"),
    ("254", "KE", "Kenya", "🇰🇪"),
    ("212", "MA", "Morocco", "🇲🇦"),
    ("213", "DZ", "Algeria", "🇩🇿"),
    ("91", "IN", "India", "🇮🇳"),
    ("92", "PK", "Pakistan", "🇵🇰"),
    ("62", "ID", "Indonesia", "🇮🇩"),
    ("63", "PH", "Philippines", "🇵🇭"),
    ("84", "VN", "Vietnam", "🇻🇳"),
    ("66", "TH", "Thailand", "🇹🇭"),
    ("60", "MY", "Malaysia", "🇲🇾"),
    ("44", "GB", "UK", "🇬🇧"),
    ("49", "DE", "Germany", "🇩🇪"),
    ("39", "IT", "Italy", "🇮🇹"),
    ("33", "FR", "France", "🇫🇷"),
    ("34", "ES", "Spain", "🇪🇸"),
    ("31", "NL", "Netherlands", "🇳🇱"),
    ("48", "PL", "Poland", "🇵🇱"),
    ("90", "TR", "Turkey", "🇹🇷"),
    ("592", "GY", "Guyana", "🇬🇾"),
    ("591", "BO", "Bolivia", "🇧🇴"),
    ("593", "EC", "Ecuador", "🇪🇨"),
    ("595", "PY", "Paraguay", "🇵🇾"),
    ("597", "SR", "Suriname", "🇸🇷"),
    ("598", "UY", "Uruguay", "🇺🇾"),
    ("501", "BZ", "Belize", "🇧🇿"),
    ("502", "GT", "Guatemala", "🇬🇹"),
    ("503", "SV", "El Salvador", "🇸🇻"),
    ("504", "HN", "Honduras", "🇭🇳"),
    ("505", "NI", "Nicaragua", "🇳🇮"),
    ("506", "CR", "Costa Rica", "🇨🇷"),
    ("507", "PA", "Panama", "🇵🇦"),
    ("509", "HT", "Haiti", "🇭🇹"),
    ("55", "BR", "Brazil", "🇧🇷"),
    ("52", "MX", "Mexico", "🇲🇽"),
    ("20", "EG", "Egypt", "🇪🇬"),
    ("27", "ZA", "South Africa", "🇿🇦"),
    ("7", "RU", "Russia / KZ", "🇷🇺"),
    ("1", "US", "USA / Canada", "🇺🇸"),
]

PRESET_FLAGS: List[Tuple[str, str, str]] = [
    ("AUTO", "Auto Detect", "🌐"),
    ("DE", "Germany", "🇩🇪"),
    ("GB", "UK", "🇬🇧"),
    ("IT", "Italy", "🇮🇹"),
    ("US", "USA", "🇺🇸"),
    ("BD", "Bangladesh", "🇧🇩"),
    ("IN", "India", "🇮🇳"),
    ("FR", "France", "🇫🇷"),
    ("NL", "Netherlands", "🇳🇱"),
    ("PL", "Poland", "🇵🇱"),
    ("TR", "Turkey", "🇹🇷"),
    ("RU", "Russia", "🇷🇺"),
    ("BR", "Brazil", "🇧🇷"),
    ("MY", "Malaysia", "🇲🇾"),
    ("ID", "Indonesia", "🇮🇩"),
    ("AM", "Armenia", "🇦🇲"),
]

# ===================== HELPERS =====================
def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()

def esc(val: Any) -> str:
    return html.escape(str(val or ""), quote=True)

def normalize_phone(raw: str) -> str:
    return re.sub(r"\D", "", str(raw or ""))

def detect_country(phone: str) -> Tuple[str, str, str]:
    digits = normalize_phone(phone)
    for prefix, code, name, flag in COUNTRY_PREFIXES:
        if digits.startswith(prefix):
            return code, name, flag
    return "INTL", "International", "🌐"

def short_country_name(name: str) -> str:
    clean = str(name or "").strip()
    if not clean or clean.lower() in ("international", "global"):
        return ""
    if clean.lower() == "united kingdom":
        return "UK"
    if re.match(r"^usa\s*/\s*canada$", clean, re.IGNORECASE):
        return "USA"
    if re.match(r"^russia\s*/\s*kz$", clean, re.IGNORECASE):
        return "Russia"
    return clean

def detect_dominant_country(numbers: List[str]) -> Tuple[str, str, str]:
    counts: Dict[Tuple[str, str, str], int] = {}
    for raw in numbers:
        info = detect_country(raw)
        counts[info] = counts.get(info, 0) + 1
    if not counts:
        return ("INTL", "International", "🌐")
    non_intl = {k: v for k, v in counts.items() if k[0] != "INTL"}
    pool = non_intl if non_intl else counts
    return max(pool.items(), key=lambda kv: kv[1])[0]

def compose_option_name_with_country(raw_name: str, dominant_country: Optional[Tuple[str, str, str]] = None) -> Tuple[str, str]:
    cleaned = re.sub(r"\s+", " ", str(raw_name or "").strip())
    m_flag = re.match(r"^([\U0001F1E6-\U0001F1FF]{2})\s*(.*)$", cleaned)
    explicit_flag = m_flag.group(1) if m_flag else None
    base_name = (m_flag.group(2) if m_flag else cleaned).strip()
    c_name = short_country_name(dominant_country[1]) if dominant_country else ""
    final_flag = explicit_flag or (dominant_country[2] if dominant_country and dominant_country[2] != "🌐" else "📱")

    if not c_name:
        return final_flag, (base_name or cleaned)
    low_base = base_name.lower()
    low_c = c_name.lower()
    if low_base.startswith(low_c + " ") or low_base == low_c or low_base.startswith(low_c + "-"):
        return final_flag, base_name
    for _, _, cname, _ in COUNTRY_PREFIXES:
        sc = short_country_name(cname).lower()
        fc = cname.lower()
        if (sc and (low_base.startswith(sc + " ") or low_base == sc)) or (fc and (low_base.startswith(fc + " ") or low_base == fc)):
            return final_flag, base_name
    return final_flag, f"{c_name} {base_name}".strip()

def natural_sort_key(text: str) -> List[Any]:
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", str(text or ""))]

def mask_phone(phone: str) -> str:
    """Group-only mask: keep first 4 digits followed by ★★★★★★."""
    digits = normalize_phone(phone)
    if len(digits) <= 4:
        return f"{digits}★★★★★★"
    return f"{digits[:4]}★★★★★★"

def extract_otp(message: str) -> str:
    if not message:
        return "—"
    patterns = [
        r"(?:FB|G|WA|TG|IG|OTP|CODE)[-\s:]*([0-9]{3}[\s-][0-9]{3})\b",
        r"(?:FB|G|WA|TG|IG|OTP|CODE)[-\s:]*([0-9]{4,8})\b",
        r"#([0-9]{4,8})\b",
        r"\b([0-9]{3}-[0-9]{3})\b",
        r"\b([0-9]{4}-[0-9]{4})\b",
        r"\b([0-9]{3}\s[0-9]{3})\b(?=.*(?:instagram|insta|facebook|fb|code|otp|verify|confirm))",
        r"(?:code|otp|pin|verification|confirm(?:ation)?)\D{0,20}([0-9]{3}[\s-][0-9]{3})\b",
        r"(?:code|otp|pin|verification|confirm(?:ation)?)\D{0,20}([0-9]{4,8})\b",
        r"\b([0-9]{5,8})\b",
        r"\b([0-9]{3}\s[0-9]{3})\b",
        r"\b([0-9]{4})\b",
    ]
    for pat in patterns:
        m = re.search(pat, message, re.IGNORECASE)
        if m and m.group(1):
            return re.sub(r"\s+", "", m.group(1))
    return "—"

KNOWN_BRANDS: List[Tuple[str, str, str, List[str]]] = [
    ("instagram", "Instagram", "📸", [r"\binstagram\b", r"\binsta\b", r"\big[-\s:]", r"\big\s*code\b", r"instagram\.com", r"^ig$"]),
    ("whatsapp", "WhatsApp", "💬", [r"\bwhatsapp\b", r"\bwa[-\s:]", r"^wa$"]),
    ("telegram", "Telegram", "✈️", [r"\btelegram\b", r"\btg[-\s:]", r"^tg$"]),
    ("google", "Google", "🔍", [r"\bgoogle\b", r"\bgmail\b", r"\bg-\d{4,8}\b"]),
    ("tiktok", "TikTok", "🎵", [r"\btiktok\b", r"\btik\s*tok\b"]),
    ("facebook", "Facebook", "📘", [r"\bfacebook\b", r"\bfb[-\s:]", r"\bfacebook\d*", r"^fb$"]),
]

def resolve_service_brand(cli: str, message: str = "", fallback_platform: str = "") -> Tuple[str, str, str]:
    combined_primary = f"{cli or ''}\n{message or ''}".strip()
    # Priority 1: Match specific brands from SMS cli + message together (so "Instagram" beats "Meta"/"Facebook" option name)
    if combined_primary:
        for key, name, icon, pats in KNOWN_BRANDS:
            for pat in pats:
                if re.search(pat, combined_primary, re.IGNORECASE):
                    return key, name, icon
        # Priority 2: Generic "Meta" without Instagram keywords maps to Facebook
        if re.search(r"\bmeta\b", combined_primary, re.IGNORECASE):
            return "facebook", "Facebook", "📘"
    # Priority 3: Check fallback platform/option name
    if fallback_platform:
        for key, name, icon, pats in KNOWN_BRANDS:
            for pat in pats:
                if re.search(pat, fallback_platform, re.IGNORECASE):
                    return key, name, icon
        if re.search(r"\bmeta\b", fallback_platform, re.IGNORECASE):
            return "facebook", "Facebook", "📘"
    clean_cli = re.sub(r"[\r\n]+", " ", str(cli or "")).strip()
    if clean_cli and not re.search(r"region:|total count:", clean_cli, re.IGNORECASE):
        return "other", clean_cli[:32], "📱"
    clean_plat = re.sub(r"[\r\n]+", " ", str(fallback_platform or "")).strip()
    if clean_plat and not re.search(r"region:|total count:", clean_plat, re.IGNORECASE):
        return "other", clean_plat[:32], "📱"
    return "facebook", "Service", "📱"

def format_service_icon_html(brand_key: str, fallback_icon: str) -> str:
    emojis = STORE["settings"].get("customEmojiIds") or {}
    raw_id = re.sub(r"\D", "", str(emojis.get(brand_key, "") or "")).strip()
    if raw_id:
        return f'<tg-emoji emoji-id="{raw_id}">{fallback_icon}</tg-emoji>'
    return fallback_icon

def get_service_icon(cli: str) -> str:
    _, _, icon = resolve_service_brand(cli)
    return icon

def format_taka_poisha(poisha: int) -> str:
    safe = int(round(poisha or 0))
    sign = "-" if safe < 0 else ""
    ab = abs(safe)
    taka = ab // 100
    rem = ab % 100
    return f"{sign}৳{ab / 100:.2f} ({sign}{taka} টাকা {rem} পয়সা)"

def format_compact_rate(poisha: int) -> str:
    safe = max(0, int(round(poisha or 0)))
    taka = safe // 100
    rem = safe % 100
    if taka == 0:
        return f"{rem} পয়সা"
    if rem == 0:
        return f"{taka} টাকা"
    return f"{taka} টাকা {rem} পয়সা"

def format_usd(poisha: int, usd_rate_bdt: float) -> str:
    rate = max(1.0, float(usd_rate_bdt or 120.0))
    return f"${(float(poisha or 0) / 100.0) / rate:.4f}"

def amount_to_poisha(raw_val: str, unit: str) -> int:
    val = float(str(raw_val).strip())
    if val < 0:
        raise ValueError("সঠিক সংখ্যা লিখুন।")
    return int(round(val * 100)) if unit == "taka" else int(round(val))

def build_tg_url(handle: str) -> str:
    cleaned = str(handle or "").strip()
    if cleaned.lower().startswith("https://t.me/"):
        return cleaned
    stripped = cleaned.lstrip("@")
    return f"https://t.me/{stripped}"

def parse_force_join_input(raw: str) -> Dict[str, str]:
    cleaned = str(raw or "").strip()
    if not cleaned:
        raise ValueError("চ্যানেল/গ্রুপের লিঙ্ক অথবা @username লিখুন।")
    if "|" in cleaned:
        left, right = [x.strip() for x in cleaned.split("|", 1)]
        if not left or not right.lower().startswith("https://t.me/"):
            raise ValueError("সঠিক ফরম্যাট দিন: -100xxxx | https://t.me/+inviteLink")
        return {"chatId": left, "url": right, "label": re.sub(r"^https://t\.me/", "", right, flags=re.I)}
    m_url = re.match(r"^https://t\.me/([a-zA-Z0-9_]+)$", cleaned, flags=re.I)
    if m_url:
        uname = m_url.group(1)
        return {"chatId": f"@{uname}", "url": f"https://t.me/{uname}", "label": f"@{uname}"}
    if re.match(r"^@[a-zA-Z0-9_]{3,}$", cleaned):
        uname = cleaned[1:]
        return {"chatId": f"@{uname}", "url": f"https://t.me/{uname}", "label": f"@{uname}"}
    if re.match(r"^https://t\.me/(\+|joinchat/)", cleaned, flags=re.I):
        raise ValueError("প্রাইভেট গ্রুপের জন্য ID ও লিঙ্ক দিন: -100xxxxxxxxxx | https://t.me/+inviteLink")
    raise ValueError("সঠিক @username অথবা https://t.me/channel লিঙ্ক দিন।")

def make_record_id(dt: str, num: str, cli: str, message: str) -> str:
    raw = f"{dt.strip()}|{normalize_phone(num)}|{cli.strip().lower()}|{message.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

def anon_code(user_id: str) -> str:
    digits = re.sub(r"\D", "", str(user_id or ""))
    return digits[-4:] if digits else "0000"

def slugify_option_id(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")
    return slug[:24] if slug else f"opt_{int(time.time()) % 100000}"

# ===================== PERSISTENT STORE WITH ROLLING BACKUP =====================
def default_store() -> Dict[str, Any]:
    return {
        "settings": {
            "botDisplayName": "BD_NUMBERS_BOT",
            "botFlag": "🇩🇪",
            "groupId": DEFAULT_GROUP_ID,
            "groupLink": DEFAULT_GROUP_LINK,
            "botLink": DEFAULT_BOT_LINK,
            "adminIds": list(ENV_ADMIN_IDS),
            "supportContacts": [
            {"label": "@Owner_BD_Admin", "handle": "@Owner_BD_Admin"},
            {"label": "BD Numbers Group", "handle": "https://t.me/BD_NUMBERS_GROUP"},
            ],
            "forceJoinLinks": [],
            "welcomeText": "স্বাগতম! 👋\n\nনিচের মেনু থেকে নাম্বার নিন, লিডারবোর্ড দেখুন অথবা যেকোনো প্রয়োজনে সাপোর্টে যোগাযোগ করুন।",
            "methodText": "📚 কাজ করার নিয়ম (Method):\n\n1. 📱 Get Number এ ক্লিক করুন।\n2. Platform ও দেশের পতাকা সিলেক্ট করুন।\n3. নাম্বারটি কপি করে কোড পাঠান।\n4. OTP আসলে ইনবক্স ও গ্রুপে চলে আসবে!",
            "methodMedia": None,
            "maskNumberInGroup": True,
            "sendUnmatchedToGroup": True,
            "otpRatePoisha": 50,
            "referBonusPoisha": 200,
            "minWithdrawPoisha": 5000,
            "withdrawScheduleText": "",
            "leaderboardHiddenIds": [],
            "usdRateBdt": 120.0,
            "maxNumbersPerMember": 3,
            "numbersPerList": 1,
            "maxChangesPerMinute": 12,
            "changeCooldownSec": 15,
            "antiAdGuardEnabled": True,
            "customEmojiIds": {},
            "panelTokenOverride": "",
        },
        "platforms": [
            {"id": "facebook55", "name": "Facebook55", "cliKeywords": ["facebook", "fb"], "flag": "🇩🇪", "active": True},
            {"id": "instagram", "name": "Instagram", "cliKeywords": ["instagram", "ig", "insta"], "flag": "🇬🇧", "active": True},
        ],
        "numbers": [],
        "records": [],
        "otpSeenNumbers": [],
        "otpSeenBrandKeys": [],
        "members": {},
        "withdrawRequests": [],
    }

def normalize_store(data: Dict[str, Any]) -> Dict[str, Any]:
    base = default_store()
    if not isinstance(data, dict):
        return base
    s = base["settings"]
    loaded_s = data.get("settings") if isinstance(data.get("settings"), dict) else {}
    s.update(loaded_s)
    if not s.get("botLink"):
        s["botLink"] = DEFAULT_BOT_LINK
    if ENV_ADMIN_IDS:
        s["adminIds"] = sorted(set(list(s.get("adminIds", [])) + ENV_ADMIN_IDS))
    if not isinstance(s.get("forceJoinLinks"), list):
        s["forceJoinLinks"] = []
    if not isinstance(s.get("leaderboardHiddenIds"), list):
        s["leaderboardHiddenIds"] = []
    else:
        s["leaderboardHiddenIds"] = [str(x).strip() for x in s["leaderboardHiddenIds"] if str(x).strip()]
    if not isinstance(s.get("withdrawScheduleText"), str):
        s["withdrawScheduleText"] = ""
    if s.get("methodMedia") is not None and not isinstance(s.get("methodMedia"), dict):
        s["methodMedia"] = None
    if not isinstance(data.get("platforms"), list) or not data["platforms"]:
        data["platforms"] = base["platforms"]
    if not isinstance(data.get("numbers"), list):
        data["numbers"] = []
    if not isinstance(data.get("records"), list):
        data["records"] = []
    if not isinstance(data.get("members"), dict):
        data["members"] = {}
    if not isinstance(data.get("withdrawRequests"), list):
        data["withdrawRequests"] = []
    if "maxChangesPerMinute" not in s or s.get("maxChangesPerMinute") is None:
        s["maxChangesPerMinute"] = 12
    # Seed persistent OTP-seen sets (per-service brand key prevents 2+ same service OTPs on 1 number)
    seen_nums: Set[str] = {normalize_phone(x) for x in data.get("otpSeenNumbers", []) if normalize_phone(x)}
    seen_brand_keys: Set[str] = set()
    for raw_k in data.get("otpSeenBrandKeys", []):
        parts = str(raw_k or "").split(":", 1)
        if len(parts) == 2:
            dk = normalize_phone(parts[0])
            bk = parts[1].strip().lower()
            if dk and bk:
                seen_brand_keys.add(f"{dk}:{bk}")
    for rec in data["records"]:
        d = normalize_phone(rec.get("num", ""))
        if d:
            seen_nums.add(d)
            bk = str(rec.get("brand") or "").strip().lower()
            if not bk:
                bk, _, _ = resolve_service_brand(rec.get("cli", ""), rec.get("message", ""), rec.get("platformName", ""))
            if bk:
                seen_brand_keys.add(f"{d}:{bk}")
    for n in data["numbers"]:
        d = normalize_phone(n.get("number", ""))
        if not d:
            continue
        if int(n.get("otpCount", 0) or 0) > 0:
            seen_nums.add(d)
        for bk in n.get("otpBrands") or []:
            b_clean = str(bk or "").strip().lower()
            if b_clean:
                seen_brand_keys.add(f"{d}:{b_clean}")
    data["otpSeenNumbers"] = list(seen_nums)[-50000:]
    data["otpSeenBrandKeys"] = list(seen_brand_keys)[-100000:]
    data["settings"] = s
    return data

def load_store() -> Dict[str, Any]:
    with DATA_LOCK:
        for path in (DATA_FILE, BACKUP_FILE):
            if os.path.exists(path):
                try:
                    with open(path, "r", encoding="utf-8") as f:
                        loaded = normalize_store(json.load(f))
                    if path == BACKUP_FILE:
                        save_store(loaded)
                    return loaded
                except Exception:
                    continue
        fresh = default_store()
        save_store(fresh)
        return fresh

def save_store(data: Dict[str, Any]) -> None:
    with DATA_LOCK:
        payload = json.dumps(data, ensure_ascii=False, indent=2)
        tmp = f"{DATA_FILE}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(payload)
        os.replace(tmp, DATA_FILE)
        try:
            btmp = f"{BACKUP_FILE}.tmp"
            with open(btmp, "w", encoding="utf-8") as f:
                f.write(payload)
            os.replace(btmp, BACKUP_FILE)
        except Exception:
            pass

STORE: Dict[str, Any] = load_store()

def is_admin(user_id: Any) -> bool:
    return str(user_id).strip() in [str(x) for x in STORE["settings"].get("adminIds", [])]

def get_effective_panel_token() -> str:
    return str(STORE["settings"].get("panelTokenOverride") or PANEL_API_TOKEN or "").strip()

def get_effective_otp_rate(platform_id: Optional[str]) -> int:
    if platform_id:
        p = next((x for x in STORE["platforms"] if x["id"] == platform_id), None)
        if p and isinstance(p.get("otpRatePoisha"), (int, float)):
            return max(0, int(round(p["otpRatePoisha"])))
    return max(0, int(round(STORE["settings"].get("otpRatePoisha", 50) or 0)))

def get_effective_number_limit(platform_id: Optional[str]) -> int:
    if platform_id:
        p = next((x for x in STORE["platforms"] if x["id"] == platform_id), None)
        if p and isinstance(p.get("maxNumbersPerMember"), (int, float)):
            return max(0, int(round(p["maxNumbersPerMember"])))
    return max(0, int(round(STORE["settings"].get("maxNumbersPerMember", 0) or 0)))

def get_withdraw_schedule_text() -> str:
    return str(STORE["settings"].get("withdrawScheduleText") or "").strip()

def get_or_create_platform_by_name(
    raw_name: str,
    flag: str = "📱",
    dominant_country: Optional[Tuple[str, str, str]] = None,
) -> Dict[str, Any]:
    # Keep the exact name written by admin (only trim whitespace & strip leading flag if pasted)
    cleaned = re.sub(r"\s+", " ", str(raw_name or "").strip())
    if not cleaned:
        raise ValueError("সঠিক অপশন নাম লিখুন।")
    m_flag = re.match(r"^([\U0001F1E6-\U0001F1FF]{2})\s*(.*)$", cleaned)
    explicit_flag = m_flag.group(1) if m_flag else None
    name = (m_flag.group(2) if m_flag and m_flag.group(2).strip() else cleaned).strip()
    resolved_flag = explicit_flag or (dominant_country[2] if dominant_country and dominant_country[2] != "🌐" else (flag or "📱"))
    if not name:
        raise ValueError("সঠিক অপশন নাম লিখুন।")
    low = name.lower()
    with DATA_LOCK:
        for p in STORE["platforms"]:
            if p["name"].strip().lower() in (low, cleaned.lower()):
                if resolved_flag and resolved_flag != "📱" and p.get("flag") != resolved_flag:
                    p["flag"] = resolved_flag
                    save_store(STORE)
                return p
        pid = slugify_option_id(name)
        base_id = pid
        idx = 2
        existing_ids = {p["id"] for p in STORE["platforms"]}
        while pid in existing_ids:
            pid = f"{base_id}_{idx}"
            idx += 1
        words = [w for w in re.split(r"[^a-z0-9]+", low) if len(w) >= 2]
        keywords = list(dict.fromkeys([low] + words))[:6]
        plat = {
            "id": pid,
            "name": name,
            "cliKeywords": keywords,
            "flag": resolved_flag or "📱",
            "active": True,
        }
        STORE["platforms"].append(plat)
        save_store(STORE)
        return plat

def upsert_member(user: Dict[str, Any]) -> Tuple[Dict[str, Any], bool]:
    uid = str(user["id"])
    with DATA_LOCK:
        existing = STORE["members"].get(uid)
        if existing:
            existing["lastActiveAt"] = now_iso()
            existing.setdefault("balancePoisha", 0)
            existing.setdefault("otpCount", 0)
            existing.setdefault("referCount", 0)
            existing.setdefault("referEarnedPoisha", 0)
            existing.setdefault("changeCount", 0)
            existing.setdefault("changeTimestamps", [])
            existing.setdefault("banned", False)
            save_store(STORE)
            return existing, False
        m = {
            "id": uid,
            "balancePoisha": 0,
            "otpCount": 0,
            "numbersClaimed": 0,
            "referCount": 0,
            "referEarnedPoisha": 0,
            "referredBy": None,
            "changeCount": 0,
            "changeTimestamps": [],
            "lastChangeAt": None,
            "banned": False,
            "joinedAt": now_iso(),
            "lastActiveAt": now_iso(),
        }
        STORE["members"][uid] = m
        save_store(STORE)
        return m, True

def export_balances_backup() -> Dict[str, Any]:
    with DATA_LOCK:
        return {
            "exportedAt": now_iso(),
            "version": 1,
            "members": [
                {
                    "id": str(m.get("id", uid)),
                    "balancePoisha": max(0, int(round(m.get("balancePoisha", 0)))),
                    "otpCount": max(0, int(round(m.get("otpCount", 0)))),
                    "numbersClaimed": max(0, int(round(m.get("numbersClaimed", 0)))),
                    "referCount": max(0, int(round(m.get("referCount", 0)))),
                    "referEarnedPoisha": max(0, int(round(m.get("referEarnedPoisha", 0)))),
                    "referredBy": m.get("referredBy"),
                    "changeCount": max(0, int(round(m.get("changeCount", 0)))),
                    "banned": bool(m.get("banned", False)),
                }
                for uid, m in STORE["members"].items()
            ],
            "forceJoinLinks": STORE["settings"].get("forceJoinLinks", []),
        }

def import_balances_backup(raw_text: str) -> Tuple[int, int]:
    cleaned = str(raw_text or "").strip()
    if not cleaned:
        raise ValueError("ফাইলটি খালি।")
    updated = 0
    created = 0

    def _upsert(entry: Dict[str, Any]) -> None:
        nonlocal updated, created
        uid = re.sub(r"\D", "", str(entry.get("id", "")))
        if not uid:
            return
        bal = max(0, int(round(float(entry.get("balancePoisha", entry.get("balance", 0)) or 0))))
        if uid in STORE["members"]:
            m = STORE["members"][uid]
            m["balancePoisha"] = bal
            for key in ("otpCount", "numbersClaimed", "referCount", "referEarnedPoisha", "changeCount"):
                if isinstance(entry.get(key), (int, float)):
                    m[key] = max(0, int(round(entry[key])))
            if entry.get("referredBy"):
                m["referredBy"] = str(entry["referredBy"])
            if isinstance(entry.get("banned"), bool):
                m["banned"] = entry["banned"]
            m["lastActiveAt"] = now_iso()
            updated += 1
        else:
            STORE["members"][uid] = {
                "id": uid,
                "balancePoisha": bal,
                "otpCount": max(0, int(entry.get("otpCount", 0) or 0)),
                "numbersClaimed": max(0, int(entry.get("numbersClaimed", 0) or 0)),
                "referCount": max(0, int(entry.get("referCount", 0) or 0)),
                "referEarnedPoisha": max(0, int(entry.get("referEarnedPoisha", 0) or 0)),
                "referredBy": entry.get("referredBy"),
                "changeCount": max(0, int(entry.get("changeCount", 0) or 0)),
                "lastChangeAt": None,
                "banned": bool(entry.get("banned", False)),
                "joinedAt": now_iso(),
                "lastActiveAt": now_iso(),
            }
            created += 1

    with DATA_LOCK:
        if cleaned.startswith("{") or cleaned.startswith("["):
            parsed = json.loads(cleaned)
            items = parsed if isinstance(parsed, list) else parsed.get("members", [])
            for item in items:
                if isinstance(item, dict):
                    _upsert(item)
            if isinstance(parsed, dict) and isinstance(parsed.get("forceJoinLinks"), list) and parsed["forceJoinLinks"]:
                STORE["settings"]["forceJoinLinks"] = parsed["forceJoinLinks"]
        else:
            for line in cleaned.splitlines():
                ln = line.strip()
                if not ln:
                    continue
                parts = [p for p in re.split(r"[,:\s]+", ln) if p]
                if len(parts) < 2:
                    continue
                uid = parts[0]
                val = float(parts[1])
                poisha = int(round(val * 100)) if ":" in ln else int(round(val))
                _upsert({"id": uid, "balancePoisha": poisha})
        save_store(STORE)
    return updated, created

# ===================== TELEGRAM API =====================
def tg_call(method: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 30) -> Any:
    if not TELEGRAM_BOT_TOKEN:
        raise RuntimeError("TELEGRAM_BOT_TOKEN missing in environment.")
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/{method}"
    r = requests.post(url, json=payload or {}, timeout=timeout)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(data.get("description") or f"Telegram error ({method})")
    return data.get("result")

def send_msg(chat_id: Any, text: str, extra: Optional[Dict[str, Any]] = None) -> None:
    body: Dict[str, Any] = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if extra:
        body.update(extra)
    try:
        tg_call("sendMessage", body, timeout=20)
    except Exception as exc:
        msg = str(exc).lower()
        if "<tg-emoji" in text and ("emoji" in msg or "document" in msg or "entity" in msg or "parse" in msg):
            body["text"] = re.sub(r"<tg-emoji[^>]*>(.*?)</tg-emoji>", r"\1", text)
            tg_call("sendMessage", body, timeout=20)
            return
        raise

def edit_msg(chat_id: Any, message_id: int, text: str, extra: Optional[Dict[str, Any]] = None) -> None:
    body: Dict[str, Any] = {
        "chat_id": chat_id,
        "message_id": message_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if extra:
        body.update(extra)
    try:
        tg_call("editMessageText", body, timeout=20)
    except Exception as exc:
        if "message is not modified" in str(exc).lower():
            return
        raise

def answer_cb(cb_id: str, text: str = "", show_alert: bool = False) -> None:
    try:
        tg_call("answerCallbackQuery", {"callback_query_id": cb_id, "text": text, "show_alert": show_alert}, timeout=8)
    except Exception:
        pass

def send_document_text(chat_id: Any, filename: str, content: str, caption: str, mime: str = "text/plain") -> None:
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendDocument"
    files = {"document": (filename, content.encode("utf-8"), mime)}
    data = {"chat_id": str(chat_id), "caption": caption, "parse_mode": "HTML"}
    r = requests.post(url, data=data, files=files, timeout=30)
    res = r.json()
    if not res.get("ok"):
        raise RuntimeError(res.get("description") or "sendDocument failed")

def send_clean_as_bot(target_chat_id: Any, source_msg: Dict[str, Any]) -> None:
    """Re-send any text, APK/document, video, photo, animation, audio, or voice directly as the bot (NO Forwarded from header)."""
    caption = source_msg.get("caption")
    cap_entities = source_msg.get("caption_entities")
    def _attach_caption(payload: Dict[str, Any]) -> Dict[str, Any]:
        if caption:
            payload["caption"] = caption
            if cap_entities:
                payload["caption_entities"] = cap_entities
        return payload

    if source_msg.get("document"):
        payload = _attach_caption({"chat_id": target_chat_id, "document": source_msg["document"]["file_id"]})
        tg_call("sendDocument", payload, timeout=30)
        return
    if source_msg.get("video"):
        payload = _attach_caption({"chat_id": target_chat_id, "video": source_msg["video"]["file_id"]})
        tg_call("sendVideo", payload, timeout=30)
        return
    if source_msg.get("photo"):
        best_photo = source_msg["photo"][-1]["file_id"]
        payload = _attach_caption({"chat_id": target_chat_id, "photo": best_photo})
        tg_call("sendPhoto", payload, timeout=30)
        return
    if source_msg.get("animation"):
        payload = _attach_caption({"chat_id": target_chat_id, "animation": source_msg["animation"]["file_id"]})
        tg_call("sendAnimation", payload, timeout=30)
        return
    if source_msg.get("audio"):
        payload = _attach_caption({"chat_id": target_chat_id, "audio": source_msg["audio"]["file_id"]})
        tg_call("sendAudio", payload, timeout=30)
        return
    if source_msg.get("voice"):
        payload = _attach_caption({"chat_id": target_chat_id, "voice": source_msg["voice"]["file_id"]})
        tg_call("sendVoice", payload, timeout=30)
        return
    if source_msg.get("text"):
        payload: Dict[str, Any] = {
            "chat_id": target_chat_id,
            "text": source_msg["text"],
            "disable_web_page_preview": True,
        }
        if source_msg.get("entities"):
            payload["entities"] = source_msg["entities"]
        tg_call("sendMessage", payload, timeout=20)
        return
    # Fallback: official copyMessage also strips Forwarded from attribution
    tg_call(
        "copyMessage",
        {
            "chat_id": target_chat_id,
            "from_chat_id": source_msg["chat"]["id"],
            "message_id": source_msg["message_id"],
        },
        timeout=30,
    )

def extract_method_media(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract saved method payload (text, video, photo, document/APK, animation, audio, voice) from admin message."""
    caption = (msg.get("caption") or "").strip()
    cap_entities = msg.get("caption_entities")
    if msg.get("video"):
        return {"type": "video", "fileId": msg["video"]["file_id"], "caption": caption, "captionEntities": cap_entities}
    if msg.get("photo"):
        return {"type": "photo", "fileId": msg["photo"][-1]["file_id"], "caption": caption, "captionEntities": cap_entities}
    if msg.get("document"):
        doc = msg["document"]
        return {"type": "document", "fileId": doc["file_id"], "fileName": doc.get("file_name", "file"), "caption": caption, "captionEntities": cap_entities}
    if msg.get("animation"):
        return {"type": "animation", "fileId": msg["animation"]["file_id"], "caption": caption, "captionEntities": cap_entities}
    if msg.get("audio"):
        return {"type": "audio", "fileId": msg["audio"]["file_id"], "caption": caption, "captionEntities": cap_entities}
    if msg.get("voice"):
        return {"type": "voice", "fileId": msg["voice"]["file_id"], "caption": caption, "captionEntities": cap_entities}
    if msg.get("text"):
        return {"type": "text", "text": msg["text"], "entities": msg.get("entities")}
    return None

def get_method_status_label() -> str:
    media = STORE["settings"].get("methodMedia")
    if isinstance(media, dict):
        t = media.get("type")
        labels = {
            "video": "ভিডিও",
            "photo": "ছবি",
            "document": f"ফাইল ({media.get('fileName') or 'file'})",
            "animation": "GIF / Animation",
            "audio": "অডিও",
            "voice": "ভয়েস",
            "text": "লেখা (Text)",
        }
        return labels.get(t, "সেট করা আছে")
    return "ডিফল্ট লেখা"

def send_saved_method(chat_id: Any) -> None:
    media = STORE["settings"].get("methodMedia")
    if isinstance(media, dict) and media.get("type"):
        mtype = media["type"]
        if mtype == "text":
            payload: Dict[str, Any] = {
                "chat_id": chat_id,
                "text": media.get("text") or STORE["settings"].get("methodText", "Method guide."),
                "disable_web_page_preview": True,
            }
            if media.get("entities"):
                payload["entities"] = media["entities"]
            tg_call("sendMessage", payload, timeout=20)
            return
        method_map = {
            "video": ("sendVideo", "video"),
            "photo": ("sendPhoto", "photo"),
            "document": ("sendDocument", "document"),
            "animation": ("sendAnimation", "animation"),
            "audio": ("sendAudio", "audio"),
            "voice": ("sendVoice", "voice"),
        }
        if mtype in method_map and media.get("fileId"):
            api_method, field = method_map[mtype]
            payload = {"chat_id": chat_id, field: media["fileId"]}
            if media.get("caption"):
                payload["caption"] = media["caption"]
                if media.get("captionEntities"):
                    payload["caption_entities"] = media["captionEntities"]
            tg_call(api_method, payload, timeout=30)
            return
    send_msg(chat_id, STORE["settings"].get("methodText", "Method guide."))

def start_broadcast_job(admin_chat_id: int, target: str, source_msg: Dict[str, Any]) -> None:
    if target == "group":
        gid = str(STORE["settings"].get("groupId") or "").strip()
        if not gid:
            send_msg(admin_chat_id, "❌ গ্রুপ Chat ID সেট করা নেই।")
            return
        try:
            send_clean_as_bot(gid, source_msg)
            send_msg(admin_chat_id, "✅ <b>গ্রুপে সফলভাবে পাঠানো হয়েছে!</b>\n<i>(বটের নিজের মেসেজ হিসেবে গেছে — কোনো Forward ট্যাগ নেই)</i>")
        except Exception as exc:
            send_msg(admin_chat_id, f"❌ গ্রুপে পাঠানো যায়নি: {esc(exc)}")
        return

    # target == "all": send to all non-banned members in background thread
    recipients = [str(m.get("id", uid)) for uid, m in list(STORE["members"].items()) if not m.get("banned")]
    if not recipients:
        send_msg(admin_chat_id, "⚠️ পাঠানোর মতো কোনো মেম্বার নেই।")
        return
    send_msg(admin_chat_id, f"📢 <b>Broadcast শুরু হয়েছে...</b>\nমোট মেম্বার: <b>{len(recipients)}</b> জন\n<i>(বটের নিজের মেসেজ হিসেবে পাঠানো হচ্ছে)</i>")

    def _worker() -> None:
        ok_cnt = 0
        fail_cnt = 0
        for rid in recipients:
            try:
                send_clean_as_bot(rid, source_msg)
                ok_cnt += 1
            except Exception:
                fail_cnt += 1
            time.sleep(0.05)
        try:
            send_msg(
                admin_chat_id,
                f"✅ <b>Broadcast সম্পন্ন হয়েছে!</b>\n"
                f"├ 👥 মোট: <b>{len(recipients)}</b> জন\n"
                f"├ ✔️ সফল: <b>{ok_cnt}</b> জন\n"
                f"└ ❌ ব্যর্থ: <b>{fail_cnt}</b> জন",
            )
        except Exception:
            pass

    threading.Thread(target=_worker, daemon=True).start()

def download_tg_file_text(file_id: str) -> str:
    info = tg_call("getFile", {"file_id": file_id}, timeout=12)
    fpath = info.get("file_path")
    if not fpath:
        raise RuntimeError("Could not resolve file path.")
    url = f"https://api.telegram.org/file/bot{TELEGRAM_BOT_TOKEN}/{fpath}"
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return r.text

# ===================== KEYBOARDS & FORCE JOIN =====================
def member_keyboard(user_id: str) -> Dict[str, Any]:
    # "📢 OTP Group" is intentionally removed from reply keyboard — shown ONLY under number cards.
    rows = [
        [{"text": "📱 Get Number"}, {"text": "💰 Balance"}],
        [{"text": "💸 Withdraw"}, {"text": "👥 রেফার"}],
        [{"text": "🏆 Leaderboard"}, {"text": "📚 Method"}],
        [{"text": "🆘 Support"}],
    ]
    if is_admin(user_id):
        rows.append([{"text": "⚙️ Admin Panel"}])
    return {"keyboard": rows, "resize_keyboard": True, "is_persistent": True}

def get_missing_force_join(user_id: int) -> List[Dict[str, str]]:
    if is_admin(user_id):
        return []
    links = STORE["settings"].get("forceJoinLinks") or []
    missing: List[Dict[str, str]] = []
    for item in links:
        chat_id = str(item.get("chatId", "")).strip()
        if not chat_id:
            continue
        target = chat_id if chat_id.startswith("@") or chat_id.startswith("-100") else f"@{chat_id}"
        try:
            res = tg_call("getChatMember", {"chat_id": target, "user_id": user_id}, timeout=8)
            if res.get("status") not in ("member", "administrator", "creator"):
                missing.append(item)
        except Exception:
            pass
    return missing

def send_force_join_prompt(chat_id: int, missing: List[Dict[str, str]]) -> None:
    rows = [[{"text": f"📢 Join {item.get('label') or item.get('chatId')}", "url": item.get("url")}] for item in missing]
    rows.append([{"text": "✅ Joined — Verify", "callback_data": "check_join"}])
    send_msg(
        chat_id,
        "⚠️ <b>নাম্বার নিতে ও বট ব্যবহার করতে প্রথমে নিচের সব গ্রুপ/চ্যানেলে জয়েন করুন:</b>",
        {"reply_markup": {"inline_keyboard": rows}},
    )

# ===================== NUMBERS & PLATFORMS =====================
def build_otp_used_set() -> Set[str]:
    used: Set[str] = {normalize_phone(x) for x in STORE.get("otpSeenNumbers", []) if normalize_phone(x)}
    for rec in STORE.get("records", []):
        d = normalize_phone(rec.get("num", ""))
        if d:
            used.add(d)
    for n in STORE.get("numbers", []):
        if int(n.get("otpCount", 0) or 0) > 0:
            d = normalize_phone(n.get("number", ""))
            if d:
                used.add(d)
    return used

def build_otp_used_brand_set() -> Set[Tuple[str, str]]:
    """Return set of (normalized_number, brand_key) pairs that already received 1 OTP."""
    used: Set[Tuple[str, str]] = set()
    for raw_k in STORE.get("otpSeenBrandKeys", []):
        parts = str(raw_k or "").split(":", 1)
        if len(parts) == 2:
            d = normalize_phone(parts[0])
            b = parts[1].strip().lower()
            if d and b:
                used.add((d, b))
    for rec in STORE.get("records", []):
        d = normalize_phone(rec.get("num", ""))
        if not d:
            continue
        b = str(rec.get("brand") or "").strip().lower()
        if not b:
            b, _, _ = resolve_service_brand(rec.get("cli", ""), rec.get("message", ""), rec.get("platformName", ""))
        if b:
            used.add((d, b))
    for n in STORE.get("numbers", []):
        d = normalize_phone(n.get("number", ""))
        if not d:
            continue
        for bk in n.get("otpBrands") or []:
            b_clean = str(bk or "").strip().lower()
            if b_clean:
                used.add((d, b_clean))
    return used

def bulk_add_numbers(platform_id: str, raw_text: str, override: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
    lines = re.split(r"[\r\n,;]+", raw_text or "")
    added = 0
    dupes = 0
    existing_other = 0
    invalid = 0
    by_flag: Dict[str, int] = {}
    samples: List[str] = []

    with DATA_LOCK:
        # Allow re-uploading the SAME numbers/file under a DIFFERENT option!
        # Only skip exact duplicates inside the SAME platform_id.
        existing_in_platform = {
            normalize_phone(n["number"])
            for n in STORE["numbers"]
            if n.get("platformId") == platform_id
        }
        existing_any_other = {
            normalize_phone(n["number"])
            for n in STORE["numbers"]
            if n.get("platformId") != platform_id
        }
        for line in lines:
            digits = normalize_phone(line)
            if len(digits) < 6 or len(digits) > 16:
                if line.strip():
                    invalid += 1
                continue
            if digits in existing_in_platform:
                dupes += 1
                continue
            if digits in existing_any_other:
                existing_other += 1
            if override and override.get("flag"):
                code = override.get("code", "CUSTOM")
                name = override.get("name", "Custom")
                flag = override["flag"]
            else:
                code, name, flag = detect_country(digits)
            STORE["numbers"].append({
                "id": f"n_{hashlib.md5((digits + platform_id + str(time.time()) + str(added)).encode()).hexdigest()[:10]}",
                "number": digits,
                "platformId": platform_id,
                "countryCode": code,
                "countryName": name,
                "flag": flag,
                "status": "available",
                "assignedTo": None,
                "lastAssignedTo": None,
                "otpCount": 0,
                "otpBrands": [],
            })
            existing_in_platform.add(digits)
            added += 1
            key = f"{flag} {name}"
            by_flag[key] = by_flag.get(key, 0) + 1
            if len(samples) < 5:
                samples.append(f"{flag} <code>+{digits}</code>")
        save_store(STORE)
    return {
        "added": added,
        "duplicates": dupes,
        "existingOther": existing_other,
        "skippedOtpUsed": 0,
        "otpUsedSamples": [],
        "invalid": invalid,
        "byFlag": by_flag,
        "samples": samples,
    }

def format_import_summary(plat_name: str, res: Dict[str, Any], file_name: str = "") -> str:
    skipped_total = int(res.get("duplicates", 0)) + int(res.get("invalid", 0))
    lines = [
        f"✅ <b>{esc(file_name or plat_name)} অ্যাড হয়েছে!</b>",
        f"🗂 <b>অপশন:</b> {esc(plat_name)}",
        f"➕ অ্যাড হয়েছে: <b>{res['added']}</b> টি",
    ]
    if res.get("existingOther", 0) > 0:
        lines.append(f"ℹ️ অন্য অপশনেও ছিল (নতুন অপশনেও অ্যাড হয়েছে): <b>{res['existingOther']}</b> টি")
    if skipped_total > 0:
        lines.append(f"🚫 বাদ পড়েছে: <b>{skipped_total}</b> টি (একই অপশনে ডুপ্লিকেট: {res.get('duplicates', 0)}, ভুল: {res.get('invalid', 0)})")
    if res.get("byFlag"):
        lines.append("🌍 <b>অটো পতাকা:</b> " + " · ".join(f"{k}: {v}" for k, v in res["byFlag"].items()))
    return "\n".join(lines)

def preview_numbers_check(raw_text: str) -> Dict[str, Any]:
    """Fast pre-check of a .txt file. Allows re-uploading files already added to another option!"""
    lines = [s.strip() for s in re.split(r"[\r\n,;]+", raw_text or "") if s.strip()]
    valid_nums: List[str] = []
    seen_file: Set[str] = set()
    dupes_in_file = 0
    existing_other = 0
    prev_otp = 0
    invalid = 0

    with DATA_LOCK:
        existing_all = {normalize_phone(n["number"]) for n in STORE["numbers"]}
        otp_used_set = build_otp_used_set()
        for line in lines:
            m = re.search(r"\+?\d[\d\s\-()]{5,20}\d", line)
            digits = normalize_phone(m.group(0) if m else line)
            if len(digits) < 7 or len(digits) > 16:
                invalid += 1
                continue
            if digits in seen_file:
                dupes_in_file += 1
                continue
            if digits in existing_all:
                existing_other += 1
            if digits in otp_used_set:
                prev_otp += 1
            seen_file.add(digits)
            valid_nums.append(digits)

    return {
        "total": len(lines),
        "validNumbers": valid_nums,
        "validCount": len(valid_nums),
        "existingOther": existing_other,
        "skippedOtpUsed": prev_otp,
        "duplicates": dupes_in_file,
        "invalid": invalid,
        "totalSkipped": dupes_in_file + invalid,
    }

def commit_pending_file_to_option(
    chat_id: int,
    uid: str,
    pending: Dict[str, Any],
    option_or_pid: str,
    is_existing_id: bool = False,
) -> None:
    pre = pending.get("preCheck")
    if not pre:
        pre = preview_numbers_check(download_tg_file_text(pending["fileId"]))
    dominant_country = detect_dominant_country(pre.get("validNumbers") or [])

    if is_existing_id:
        plat = next((p for p in STORE["platforms"] if p["id"] == option_or_pid), None)
        if not plat:
            raise ValueError("অপশন পাওয়া যায়নি।")
    else:
        plat = get_or_create_platform_by_name(option_or_pid, "📱", dominant_country)

    PENDING_TXT_FILES.pop(uid, None)
    res = bulk_add_numbers(plat["id"], "\n".join(pre["validNumbers"]), None)
    if (not plat.get("flag") or plat.get("flag") == "📱") and res.get("byFlag"):
        top_key = max(res["byFlag"].items(), key=lambda kv: kv[1])[0]
        top_flag = top_key.split(" ", 1)[0]
        if top_flag:
            plat["flag"] = top_flag
            save_store(STORE)

    pool_nums = [n for n in STORE["numbers"] if n.get("platformId") == plat["id"]]
    pool_total = len(pool_nums)
    pool_avail = sum(1 for n in pool_nums if n.get("status") == "available")
    flag_summary = ", ".join(f"{k} ({v})" for k, v in list((res.get("byFlag") or {}).items())[:6])
    fname = pending.get("fileName", "numbers.txt")
    dup_note = f" (একই অপশনে আগে থাকা {res['duplicates']} টি বাদ)" if res.get("duplicates", 0) > 0 else ""
    lines = [
        f"✅ {plat.get('flag', '📱')} <b>{esc(plat['name'])}</b> নামে সরাসরি লিস্টে সেভ হয়েছে!\n📄 <code>{esc(fname)}</code> — <b>{res['added']}</b> টি নাম্বার add হয়েছে{dup_note}",
        "",
        f"📊 {plat.get('flag', '📱')} <b>{esc(plat['name'])} pool</b> (<code>{esc(fname)}</code>):",
        f"├ 📄 মোট নম্বর: <b>{pool_total}</b> টি",
        f"├ ✅ Available: <b>{pool_avail}</b> টি" if flag_summary else f"└ ✅ Available: <b>{pool_avail}</b> টি",
    ]
    if flag_summary:
        lines.append(f"└ 🌍 অটো পতাকা: {flag_summary}")
    send_msg(
        chat_id,
        "\n".join(lines),
        {
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {"text": "🗑 অপশন ডিলিট", "callback_data": "adm:del_plat_menu"},
                        {"text": "⚙️ Admin Panel", "callback_data": "adm:home"},
                    ]
                ]
            }
        },
    )

def active_numbers_count(user_id: str, platform_id: Optional[str] = None) -> int:
    uid = str(user_id)
    return sum(
        1 for n in STORE["numbers"]
        if n.get("status") == "assigned"
        and n.get("assignedTo") == uid
        and (platform_id is None or n.get("platformId") == platform_id)
    )

def assign_number(platform_id: str, user_id: str, flag_filter: Optional[str] = None) -> Optional[Dict[str, Any]]:
    uid = str(user_id)
    with DATA_LOCK:
        for n in STORE["numbers"]:
            if n.get("platformId") == platform_id and n.get("status") == "available":
                if flag_filter and n.get("flag") != flag_filter:
                    continue
                n["status"] = "assigned"
                n["assignedTo"] = uid
                n["lastAssignedTo"] = uid
                n["assignedAt"] = now_iso()
                if uid in STORE["members"]:
                    STORE["members"][uid]["numbersClaimed"] = STORE["members"][uid].get("numbersClaimed", 0) + 1
                save_store(STORE)
                return n
    return None

ACTIVE_BATCHES: Dict[str, Dict[str, Any]] = {}

def get_effective_numbers_per_list() -> int:
    try:
        val = int(round(float(STORE["settings"].get("numbersPerList", 1) or 1)))
    except Exception:
        val = 1
    return min(20, max(1, val))

def assign_numbers_batch(platform_id: str, user_id: str, count: int, flag_filter: Optional[str] = None) -> List[Dict[str, Any]]:
    uid = str(user_id)
    safe_cnt = min(20, max(1, int(count or 1)))
    picked: List[Dict[str, Any]] = []
    now = now_iso()
    with DATA_LOCK:
        for n in STORE["numbers"]:
            if len(picked) >= safe_cnt:
                break
            if n.get("platformId") == platform_id and n.get("status") == "available":
                if flag_filter and n.get("flag") != flag_filter:
                    continue
                n["status"] = "assigned"
                n["assignedTo"] = uid
                n["lastAssignedTo"] = uid
                n["assignedAt"] = now
                picked.append(n)
        if picked:
            if uid in STORE["members"]:
                STORE["members"][uid]["numbersClaimed"] = STORE["members"][uid].get("numbersClaimed", 0) + len(picked)
            save_store(STORE)
    return picked

def release_number(num_id: str, mark_used: bool = True) -> None:
    with DATA_LOCK:
        for n in STORE["numbers"]:
            if n.get("id") == num_id:
                if n.get("assignedTo"):
                    # Keep lastAssignedTo so OTPs arriving after Change still reach member Inbox!
                    n["lastAssignedTo"] = n["assignedTo"]
                n["status"] = "used" if mark_used else "available"
                n["assignedTo"] = None
                save_store(STORE)
                return

def release_numbers_batch(num_ids: List[str], mark_used: bool = True) -> None:
    id_set = set(num_ids)
    changed = False
    with DATA_LOCK:
        for n in STORE["numbers"]:
            if n.get("id") in id_set:
                if n.get("assignedTo"):
                    n["lastAssignedTo"] = n["assignedTo"]
                n["status"] = "used" if mark_used else "available"
                n["assignedTo"] = None
                changed = True
        if changed:
            save_store(STORE)

def get_platform_countries(platform_id: str) -> List[Dict[str, Any]]:
    grouped: Dict[str, Dict[str, Any]] = {}
    for n in STORE["numbers"]:
        if n.get("platformId") != platform_id or n.get("status") != "available":
            continue
        key = f"{n.get('flag')}|{n.get('countryName')}"
        if key not in grouped:
            grouped[key] = {"flag": n.get("flag", "🌐"), "name": n.get("countryName", "Global"), "count": 0}
        grouped[key]["count"] += 1
    return list(grouped.values())

def find_platform_for_cli(cli: str) -> Optional[Dict[str, Any]]:
    low = (cli or "").lower()
    for p in STORE["platforms"]:
        if p["name"].lower() in low:
            return p
        for kw in p.get("cliKeywords", []):
            if kw and kw.lower() in low:
                return p
    return None

def number_batch_card_payload(entries: List[Dict[str, Any]], platform_name: str, platform_id: str, flag_filter: Optional[str] = None) -> Tuple[str, Dict[str, Any]]:
    rate_label = format_compact_rate(get_effective_otp_rate(platform_id))
    group_url = (STORE["settings"].get("groupLink") or DEFAULT_GROUP_LINK).strip()
    clean_title = re.sub(r"[\r\n]+", " ", str(platform_name or platform_id)).strip()
    header_flag = entries[0].get("flag", "🌐") if entries else "🌐"

    if len(entries) == 1:
        entry = entries[0]
        text = (
            f"{header_flag} <b>{esc(clean_title)}</b>\n\n"
            f"☎️ <b>Number:</b> <code>+{esc(entry['number'])}</code>\n"
            f"🌍 <b>Country:</b> {entry.get('flag', '🌐')} {esc(entry.get('countryName', 'Global'))}\n"
            f"💰 <b>প্রতি OTP রেট:</b> {rate_label}\n\n"
            "⏳ <i>OTP-এর জন্য অপেক্ষা করা হচ্ছে...</i>"
        )
        markup = {
            "reply_markup": {
                "inline_keyboard": [
                    [{"text": "📋 Copy Number", "copy_text": {"text": f"+{entry['number']}"}}],
                    [{"text": "📢 OTP Group", "url": group_url}],
                    [
                        {"text": "🔄 Change", "callback_data": f"change_num:{entry['id']}:{platform_id}"},
                        {"text": "🔙 Platforms", "callback_data": "show_platforms"},
                    ],
                ]
            }
        }
        return text, markup

    batch_key = hashlib.sha256(f"{platform_id}:{time.time()}:{entries[0]['id']}".encode("utf-8")).hexdigest()[:8]
    ACTIVE_BATCHES[batch_key] = {
        "platformId": platform_id,
        "numberIds": [e["id"] for e in entries],
        "flagFilter": flag_filter,
    }
    if len(ACTIVE_BATCHES) > 500:
        ACTIVE_BATCHES.pop(next(iter(ACTIVE_BATCHES)))

    num_lines = [f"{idx + 1}. {e.get('flag', '🌐')} <code>+{esc(e['number'])}</code>" for idx, e in enumerate(entries)]
    countries = []
    for e in entries:
        lbl = f"{e.get('flag', '🌐')} {e.get('countryName', 'Global')}"
        if lbl not in countries:
            countries.append(lbl)
    all_copy = "\n".join(f"+{e['number']}" for e in entries)

    text = (
        f"{header_flag} <b>{esc(clean_title)}</b> ({len(entries)} টি নাম্বার)\n\n"
        + "\n".join(num_lines)
        + f"\n\n🌍 <b>Country:</b> {esc(', '.join(countries))}\n"
        f"💰 <b>প্রতি OTP রেট:</b> {rate_label}\n\n"
        "⏳ <i>OTP-এর জন্য অপেক্ষা করা হচ্ছে...</i>"
    )
    copy_btns = [{"text": f"📋 Copy #{idx + 1}", "copy_text": {"text": f"+{e['number']}"}} for idx, e in enumerate(entries)]
    inline_rows: List[List[Dict[str, Any]]] = [copy_btns[i:i + 2] for i in range(0, len(copy_btns), 2)]
    inline_rows.append([{"text": f"📋 Copy All ({len(entries)})", "copy_text": {"text": all_copy}}])
    inline_rows.append([{"text": "📢 OTP Group", "url": group_url}])
    inline_rows.append([
        {"text": "🔄 Change", "callback_data": f"batch_chg:{batch_key}"},
        {"text": "🔙 Platforms", "callback_data": "show_platforms"},
    ])
    return text, {"reply_markup": {"inline_keyboard": inline_rows}}

def number_card_payload(entry: Dict[str, Any], platform_name: str, platform_id: str, user_id: str) -> Tuple[str, Dict[str, Any]]:
    return number_batch_card_payload([entry], platform_name, platform_id)

# ===================== OTP DELIVERY (ANONYMOUS) =====================
def format_group_otp(rec: Dict[str, Any]) -> str:
    # Always mask phone number in Group: first 4 digits + ★★★★★★
    # Shows custom emoji (if configured) + service name (e.g. Instagram / Facebook) + source Option name
    num = mask_phone(rec["num"])
    bkey, bname, bicon = resolve_service_brand(rec.get("cli", ""), rec.get("message", ""), rec.get("platformName", ""))
    icon_html = format_service_icon_html(bkey, bicon)
    opt_name = re.sub(r"[\r\n]+", " ", str(rec.get("platformName") or "")).strip()
    lines = [
        f"{rec['flag']} {icon_html} <b>{esc(bname)}</b>",
        f"<code>{esc(num)}</code>",
    ]
    if opt_name and not re.search(r"region:|total count:", opt_name, re.IGNORECASE):
        lines.append(f"📂 <b>Option:</b> {esc(opt_name)}")
    return "\n".join(lines)

def format_inbox_otp(rec: Dict[str, Any], credited_poisha: int, current_bal: int) -> str:
    # Full unmasked number inside member Inbox DM + custom emoji + service name + source Option name
    num = normalize_phone(rec["num"])
    bkey, bname, bicon = resolve_service_brand(rec.get("cli", ""), rec.get("message", ""), rec.get("platformName", ""))
    icon_html = format_service_icon_html(bkey, bicon)
    opt_name = re.sub(r"[\r\n]+", " ", str(rec.get("platformName") or "")).strip()
    lines = [
        f"{rec['flag']} {icon_html} <b>{esc(bname)}</b>",
        f"<code>{esc(num)}</code>",
    ]
    if opt_name and not re.search(r"region:|total count:", opt_name, re.IGNORECASE):
        lines.append(f"📂 <b>Option:</b> {esc(opt_name)}")
    lines.extend([
        f"🔑 <b>OTP:</b> <code>{esc(rec['otp'])}</code>",
        f"💰 <b>{format_compact_rate(credited_poisha)} এড হয়েছে!</b>",
        f"💼 <b>বর্তমান ব্যালেন্স:</b> {format_taka_poisha(current_bal)}",
    ])
    return "\n".join(lines)

def otp_group_markup(otp: str) -> Dict[str, Any]:
    rows: List[List[Dict[str, Any]]] = []
    if otp and otp != "—":
        rows.append([{"text": f"🔒 {otp}", "copy_text": {"text": otp}}])
    bot_url = (STORE["settings"].get("botLink") or DEFAULT_BOT_LINK).strip()
    rows.append([{"text": "📱 Get Number", "url": bot_url}])
    return {"reply_markup": {"inline_keyboard": rows}}

def otp_copy_markup(otp: str) -> Dict[str, Any]:
    if otp and otp != "—":
        return {"reply_markup": {"inline_keyboard": [[{"text": f"🔒 {otp}", "copy_text": {"text": otp}}]]}}
    return {}

def poll_panel_once(deliver_old: bool = False) -> Tuple[int, int]:
    token = get_effective_panel_token()
    if not token:
        return 0, 0
    url = f"{PANEL_API_BASE_URL}?token={urllib.parse.quote(token)}&records={PANEL_RECORDS_LIMIT}"
    r = requests.get(url, timeout=20)
    data = r.json()
    raw_rows = data if isinstance(data, list) else data.get("aaData") or data.get("data") or []
    seen = {rec["id"] for rec in STORE["records"]}
    # Per-service OTP guard: 1 Facebook + 1 Instagram allowed on the SAME number,
    # but 2+ Instagram or 2+ Facebook (or 2+ of any same service) on 1 number are BLOCKED!
    delivered_num_brands = build_otp_used_brand_set()
    is_initial = len(STORE["records"]) == 0
    added = 0

    for row in reversed(raw_rows):
        if isinstance(row, list) and len(row) >= 4:
            dt, num, cli, msg = str(row[0]), normalize_phone(str(row[1])), str(row[2]), str(row[3])
        elif isinstance(row, dict):
            dt = str(row.get("dt") or row.get("date") or "")
            num = normalize_phone(str(row.get("num") or row.get("number") or ""))
            cli = str(row.get("cli") or row.get("service") or "")
            msg = str(row.get("message") or row.get("sms") or "")
        else:
            continue
        if not num or not msg:
            continue
        rid = make_record_id(dt, num, cli, msg)
        if rid in seen:
            continue
        seen.add(rid)

        # Detect SMS service brand FIRST from cli + actual SMS message text (fixes Instagram missed codes!)
        bkey_raw, _, _ = resolve_service_brand(cli, msg, "")
        candidates = [n for n in STORE["numbers"] if normalize_phone(n["number"]) == num]
        plat_by_id = {p["id"]: p for p in STORE["platforms"]}

        def _entry_matches_brand(entry: Dict[str, Any]) -> bool:
            pl = plat_by_id.get(entry.get("platformId"))
            if not pl:
                return False
            pb, _, _ = resolve_service_brand("", "", pl.get("name", ""))
            if pb == bkey_raw and bkey_raw != "other":
                return True
            return any(kw and kw.lower() == bkey_raw for kw in (pl.get("cliKeywords") or []))

        def _sort_recent(entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
            return sorted(entries, key=lambda x: str(x.get("assignedAt") or ""), reverse=True)

        assigned_cands = _sort_recent([n for n in candidates if n.get("status") == "assigned"])
        last_assigned_cands = _sort_recent([n for n in candidates if n.get("lastAssignedTo")])

        matched_num = next((n for n in assigned_cands if _entry_matches_brand(n)), None)
        if not matched_num and assigned_cands:
            matched_num = assigned_cands[0]
        if not matched_num:
            matched_num = next((n for n in last_assigned_cands if _entry_matches_brand(n)), None)
        if not matched_num and last_assigned_cands:
            matched_num = last_assigned_cands[0]

        target_uid = str((matched_num.get("assignedTo") or matched_num.get("lastAssignedTo") or "")) if matched_num else ""
        matched_plat = plat_by_id.get(matched_num.get("platformId")) if matched_num else None
        if not matched_plat:
            matched_plat = find_platform_for_cli(cli) or find_platform_for_cli(msg)

        # Resolve final service brand (Instagram beats generic Meta/Facebook option name)
        bkey, bname, _ = resolve_service_brand(cli, msg, matched_plat["name"] if matched_plat else "")
        if (num, bkey) in delivered_num_brands:
            # Already delivered 1 OTP for this (number, service) pair — block 2nd+ of the same service
            continue
        delivered_num_brands.add((num, bkey))

        otp = extract_otp(msg)
        _, cname, flag = detect_country(num)
        option_label = matched_plat["name"] if matched_plat else (cli if cli and not re.search(r"region:|total count:", cli, re.IGNORECASE) else "")

        rec = {
            "id": rid,
            "dt": dt,
            "num": num,
            "cli": cli,
            "message": msg,
            "brand": bkey,
            "brandName": bname,
            "otp": otp,
            "flag": flag,
            "countryName": cname,
            "platformName": option_label,
            "assignedTo": target_uid or None,
        }
        credited = 0
        new_bal = 0
        if matched_num and target_uid:
            matched_num["otpCount"] = matched_num.get("otpCount", 0) + 1
            ob = matched_num.setdefault("otpBrands", [])
            if bkey not in ob:
                ob.append(bkey)
            if target_uid in STORE["members"]:
                plat_id_for_rate = matched_plat["id"] if matched_plat else matched_num.get("platformId")
                credited = get_effective_otp_rate(plat_id_for_rate)
                m = STORE["members"][target_uid]
                m["otpCount"] = m.get("otpCount", 0) + 1
                m["balancePoisha"] = m.get("balancePoisha", 0) + credited
                new_bal = m["balancePoisha"]

        with DATA_LOCK:
            STORE["records"].insert(0, {
                "id": rid,
                "dt": dt,
                "num": num,
                "cli": cli,
                "message": msg[:400],
                "brand": bkey,
                "platformName": option_label,
                "otp": otp,
            })
            if len(STORE["records"]) > 1000:
                STORE["records"] = STORE["records"][:1000]
            seen_list = STORE.setdefault("otpSeenNumbers", [])
            if num not in seen_list:
                seen_list.append(num)
                if len(seen_list) > 50000:
                    STORE["otpSeenNumbers"] = seen_list[-50000:]
            seen_bk_list = STORE.setdefault("otpSeenBrandKeys", [])
            bk_key = f"{num}:{bkey}"
            if bk_key not in seen_bk_list:
                seen_bk_list.append(bk_key)
                if len(seen_bk_list) > 100000:
                    STORE["otpSeenBrandKeys"] = seen_bk_list[-100000:]
            save_store(STORE)
        added += 1

        if (not is_initial or deliver_old) and TELEGRAM_BOT_TOKEN:
            gid = STORE["settings"].get("groupId", "").strip()
            if gid and (rec["assignedTo"] or STORE["settings"].get("sendUnmatchedToGroup", True)):
                try:
                    send_msg(gid, format_group_otp(rec), otp_group_markup(otp))
                except Exception:
                    pass
            if rec["assignedTo"]:
                try:
                    send_msg(rec["assignedTo"], format_inbox_otp(rec, credited, new_bal), otp_copy_markup(otp))
                except Exception:
                    pass
    return len(raw_rows), added

def panel_poller_loop() -> None:
    while True:
        try:
            poll_panel_once(False)
        except Exception:
            pass
        time.sleep(POLL_INTERVAL_SEC)

# ===================== MENUS =====================
def show_platform_menu(chat_id: int, user_id: str) -> None:
    # Hide options that have 0 available numbers from member menu
    active = []
    for p in STORE["platforms"]:
        if not p.get("active", True):
            continue
        avail = sum(1 for n in STORE["numbers"] if n.get("platformId") == p["id"] and n.get("status") == "available")
        if avail > 0:
            active.append((p, avail))
    if not active:
        send_msg(chat_id, "⚠️ বর্তমানে কোনো নাম্বার নেই। নতুন নাম্বার অ্যাড হলে এখানে অপশন দেখা যাবে।")
        return
    global_rate = int(round(STORE["settings"].get("otpRatePoisha", 0) or 0))
    items: List[Dict[str, Any]] = []
    for p, avail in active:
        c_list = get_platform_countries(p["id"])
        top_country: Optional[Tuple[str, str, str]] = None
        if c_list:
            c_list_sorted = sorted(c_list, key=lambda x: x.get("count", 0), reverse=True)
            top = c_list_sorted[0]
            top_country = ("TOP", top.get("name", "Global"), top.get("flag", "🌐"))
        c_flag = top_country[2] if top_country else "📱"
        disp_name = p["name"].strip()
        disp_flag = c_list[0]["flag"] if len(c_list) == 1 else (p.get("flag") if p.get("flag") and p.get("flag") != "📱" else c_flag)
        p_rate = get_effective_otp_rate(p["id"])
        items.append({
            "id": p["id"],
            "flag": disp_flag,
            "name": disp_name,
            "avail": avail,
            "rate": p_rate,
        })

    items.sort(key=lambda x: natural_sort_key(x["name"]))

    # Single-column vertical serial list matching screenshot: 🇮🇹 Italy Fb Fire - R (9,402)
    kb: List[List[Dict[str, str]]] = [
        [{"text": f"{it['flag']} {it['name']} ({it['avail']:,})", "callback_data": f"get_num:{it['id']}"}]
        for it in items
    ]
    list_cnt = get_effective_numbers_per_list()
    custom_lines = [
        f"• {it['flag']} {esc(it['name'])}: <b>{format_compact_rate(it['rate'])}</b>"
        for it in items
        if it["rate"] != global_rate
    ][:8]
    meta = (
        f"📱 <b>Platform select করুন:</b>\n"
        f"💰 প্রতি OTP রেট: <b>{format_compact_rate(global_rate)}</b>\n"
        f"📋 প্রতিবারে পাবেন: <b>{list_cnt} টি নাম্বার</b>"
    )
    if custom_lines:
        meta += "\n\n" + "\n".join(custom_lines)
    send_msg(chat_id, meta, {"reply_markup": {"inline_keyboard": kb}})

def show_balance(chat_id: int, user_id: str) -> None:
    m = STORE["members"].get(str(user_id), {})
    bal = int(m.get("balancePoisha", 0))
    ref_earn = int(m.get("referEarnedPoisha", 0))
    min_w = int(STORE["settings"].get("minWithdrawPoisha", 5000))
    wd_sch = get_withdraw_schedule_text() or "নির্ধারিত হয়নি (এডমিন শীঘ্রই জানাবে)"
    text = (
        "💰 <b>আপনার ব্যালেন্স বিবরণ</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>ব্যালেন্স:</b> {format_taka_poisha(bal)}\n"
        f"💵 <b>USD মান:</b> {format_usd(bal, STORE['settings'].get('usdRateBdt', 120))}\n"
        f"📩 <b>মোট কোড:</b> {m.get('otpCount', 0)} টি\n"
        f"👥 <b>মোট রেফার:</b> {m.get('referCount', 0)} জন\n"
        f"🎁 <b>রেফার আয়:</b> {format_taka_poisha(ref_earn)}\n"
        f"💸 <b>মিনিমাম Withdraw:</b> {format_compact_rate(min_w)}\n"
        f"📅 <b>টাকা উত্তোলনের সময়:</b> {esc(wd_sch)}"
    )
    send_msg(chat_id, text, {"reply_markup": {"inline_keyboard": [[{"text": "🔙 ফিরে যান", "callback_data": "back_home"}]]}})

def show_withdraw(chat_id: int, user_id: str) -> None:
    m = STORE["members"].get(str(user_id), {})
    bal = int(m.get("balancePoisha", 0))
    min_w = int(STORE["settings"].get("minWithdrawPoisha", 5000))
    wd_sch = get_withdraw_schedule_text() or "নির্ধারিত হয়নি (এডমিন শীঘ্রই জানাবে)"
    text = (
        "💸 <b>উইথড্র মেথড সিলেক্ট করুন</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"💰 <b>ব্যালেন্স:</b> {format_taka_poisha(bal)}\n"
        f"💵 <b>USD মান:</b> {format_usd(bal, STORE['settings'].get('usdRateBdt', 120))}\n"
        f"📌 <b>সর্বনিম্ন উইথড্র:</b> {format_compact_rate(min_w)}\n"
        f"📅 <b>টাকা উত্তোলনের সময়:</b> {esc(wd_sch)}"
    )
    send_msg(chat_id, text, {
        "reply_markup": {
            "inline_keyboard": [
                [{"text": "বিকাশ (bKash)", "callback_data": "wd_method:bKash"}, {"text": "রকেট (Rocket)", "callback_data": "wd_method:Rocket"}],
                [{"text": "নগদ (Nagad)", "callback_data": "wd_method:Nagad"}, {"text": "বাইনান্স (Binance)", "callback_data": "wd_method:Binance"}],
                [{"text": "🔙 ফিরে যান", "callback_data": "back_home"}],
            ]
        }
    })

def show_refer(chat_id: int, user_id: str) -> None:
    m = STORE["members"].get(str(user_id), {})
    buser = BOT_USERNAME or "new_1_otp_bot"
    ref_link = f"https://t.me/{buser}?start=ref_{user_id}"
    share_url = f"https://t.me/share/url?url={urllib.parse.quote(ref_link)}&text={urllib.parse.quote('ফ্রি নাম্বার ও OTP দিয়ে আয় করতে জয়েন করুন!')}"
    text = (
        "👥 <b>রেফার প্রোগ্রাম</b>\n"
        "━━━━━━━━━━━━━━━━━━━━\n"
        f"🎁 <b>প্রতি রেফার বোনাস:</b> {format_taka_poisha(STORE['settings'].get('referBonusPoisha', 200))}\n"
        f"👥 <b>মোট রেফার:</b> {m.get('referCount', 0)} জন\n"
        f"💰 <b>রেফার আয়:</b> {format_taka_poisha(m.get('referEarnedPoisha', 0))}\n\n"
        f"🔗 <b>আপনার রেফার লিঙ্ক:</b>\n<code>{esc(ref_link)}</code>"
    )
    send_msg(chat_id, text, {
        "reply_markup": {
            "inline_keyboard": [
                [{"text": "📋 কপি (রেফার লিঙ্ক)", "copy_text": {"text": ref_link}}],
                [{"text": "👥 রেফার লিস্ট দেখুন", "callback_data": "refer_list"}],
                [{"text": "📤 শেয়ার করুন", "url": share_url}],
                [{"text": "🔙 ফিরে যান", "callback_data": "back_home"}],
            ]
        }
    })

def get_leaderboard_top(limit: int = 10) -> List[Dict[str, Any]]:
    hidden = {str(x) for x in (STORE["settings"].get("leaderboardHiddenIds") or [])}
    members = [
        m for m in STORE["members"].values()
        if not m.get("banned")
        and str(m.get("id", "")) not in hidden
        and int(m.get("otpCount", 0) or 0) > 0
    ]
    members.sort(key=lambda x: (x.get("otpCount", 0), x.get("balancePoisha", 0)), reverse=True)
    return members[:limit]

def show_leaderboard(chat_id: int) -> None:
    top = get_leaderboard_top(10)
    if not top:
        send_msg(chat_id, "🏆 <b>Leaderboard</b>\n\nএখনো কোনো OTP রেকর্ড হয়নি।")
        return
    medals = ["🥇", "🥈", "🥉"]
    lines = ["🏆 <b>Top Members Leaderboard</b>", ""]
    for idx, m in enumerate(top):
        rank = medals[idx] if idx < 3 else f"{idx + 1}."
        lines.append(f"{rank} ID: <code>{esc(m['id'])}</code> — {m.get('otpCount', 0)} OTP ({format_taka_poisha(m.get('balancePoisha', 0))})")
    send_msg(chat_id, "\n".join(lines))

def show_admin_panel(chat_id: int) -> None:
    s = STORE["settings"]
    avail = sum(1 for n in STORE["numbers"] if n.get("status") == "available")
    pending_wd = sum(1 for w in STORE["withdrawRequests"] if w.get("status") == "pending")
    list_cnt = get_effective_numbers_per_list()
    min_chg_val = int(s.get("maxChangesPerMinute", 0) or 0)
    min_chg_lim = f"{min_chg_val} বার/মিনিট" if min_chg_val > 0 else "বন্ধ"
    chg_cool = f"{s.get('changeCooldownSec', 0)}s" if s.get("changeCooldownSec", 0) > 0 else "Off"
    fj_count = len(s.get("forceJoinLinks") or [])
    wd_sch = get_withdraw_schedule_text() or "সেট করা হয়নি"
    lb_count = len(get_leaderboard_top(10))
    blocked_cnt = sum(1 for m in STORE["members"].values() if m.get("banned"))
    anti_ad_on = bool(STORE["settings"].get("antiAdGuardEnabled", True))
    summary = (
        "⚙️ <b>Admin Control Panel</b>\n\n"
        f"📱 Numbers: <b>{avail}</b> / {len(STORE['numbers'])}\n"
        f"📋 নাম্বার লিস্ট: <b>{list_cnt} টি করে</b>\n"
        f"⏱ মিনিট চেঞ্জ লিমিট: <b>{min_chg_lim}</b> · ⏳ Cooldown: <b>{chg_cool}</b>\n"
        f"🚫 Blocked Users: <b>{blocked_cnt}</b> জন\n"
        f"🔐 Force Join: <b>{fj_count}</b> group/channel\n"
        f"💰 Global OTP রেট: <b>{format_taka_poisha(s.get('otpRatePoisha', 0))}</b>\n"
        f"🎁 রেফার বোনাস: <b>{format_taka_poisha(s.get('referBonusPoisha', 0))}</b>\n"
        f"💸 মিনিমাম উইথড্র: <b>{format_taka_poisha(s.get('minWithdrawPoisha', 0))}</b>\n"
        f"📅 উইথড্র তারিখ/সময়: <b>{esc(wd_sch)}</b>\n"
        f"🏆 লিডারবোর্ডে: <b>{lb_count}</b> জন\n"
        f"📚 Method: <b>{esc(get_method_status_label())}</b>\n"
        f"👑 Admins: <b>{len(s.get('adminIds', []))}</b> জন\n"
        f"👥 Members: <b>{len(STORE['members'])}</b>"
    )
    send_msg(chat_id, summary, {
        "reply_markup": {
            "inline_keyboard": [
                [{"text": "📄 Upload .txt / Add", "callback_data": "adm:add_nums"}, {"text": "📤 Export .txt", "callback_data": "adm:export_menu"}],
                [{"text": "🗂 Platforms (রেট/লিমিট)", "callback_data": "adm:platforms"}, {"text": "🗑 অপশন ডিলিট", "callback_data": "adm:del_plat_menu"}],
                [{"text": "💰 OTP রেট", "callback_data": "adm:unit:otp"}, {"text": "🎁 রেফার বোনাস", "callback_data": "adm:unit:refer"}],
                [{"text": "💸 মিনিমাম উইথড্র", "callback_data": "adm:unit:min_withdraw"}, {"text": "💵 USD রেট", "callback_data": "adm:set_usd_rate"}],
                [{"text": "➕ ব্যালেন্স এড", "callback_data": "adm:unit:bal_add"}, {"text": "➖ ব্যালেন্স কাটুন", "callback_data": "adm:unit:bal_sub"}],
                [{"text": f"📋 নাম্বার লিস্ট ({list_cnt} টি)", "callback_data": "adm:num_list_cfg"}, {"text": f"📋 উইথড্র ({pending_wd})", "callback_data": "adm:withdraws"}],
                [{"text": f"⏱ মিনিট চেঞ্জ লিমিট ({min_chg_val if min_chg_val > 0 else '∞'})", "callback_data": "adm:set_min_chg_limit"}, {"text": f"⏳ চেঞ্জ কুলডাউন ({chg_cool})", "callback_data": "adm:set_chg_cool"}],
                [{"text": f"🚫 ব্লক ({blocked_cnt})", "callback_data": "adm:block_user"}, {"text": "✅ আনব্লক", "callback_data": "adm:unblock_user"}],
                [{"text": f"✅ ALL আনব্লক ({blocked_cnt})" if blocked_cnt > 0 else "✅ ALL আনব্লক", "callback_data": "adm:unblock_all"}, {"text": f"🛡 Anti-Ad ({'ON' if anti_ad_on else 'OFF'})", "callback_data": "adm:toggle_anti_ad"}],
                [{"text": f"🔐 Force Join ({fj_count})", "callback_data": "adm:fj_menu"}, {"text": "🎭 Custom Emoji", "callback_data": "adm:emoji_menu"}],
                [{"text": "💾 ব্যালেন্স ডাউনলোড", "callback_data": "adm:bal_export"}, {"text": "📤 ব্যালেন্স আপলোড", "callback_data": "adm:bal_import"}],
                [{"text": "📚 এড মেথড", "callback_data": "adm:method_menu"}, {"text": "📢 Broadcast", "callback_data": "adm:broadcast_menu"}],
                [{"text": "📅 উইথড্র তারিখ সেট", "callback_data": "adm:wd_schedule_menu"}, {"text": "🏆 লিডারবোর্ড ডিলিট", "callback_data": "adm:lb_menu"}],
                [{"text": "👑 এডমিন ম্যানেজ", "callback_data": "adm:admins_menu"}, {"text": "🔄 Sync Panel", "callback_data": "adm:sync_panel"}],
            ]
        }
    })

def show_admins_admin_menu(chat_id: int, requester_uid: str = "") -> None:
    admin_ids = [str(x).strip() for x in (STORE["settings"].get("adminIds") or []) if str(x).strip()]
    env_set = {str(x).strip() for x in ENV_ADMIN_IDS}
    req_id = str(requester_uid or "").strip()
    lines = ["👑 <b>এডমিন ম্যানেজমেন্ট</b>", "", f"মোট এডমিন: <b>{len(admin_ids)}</b> জন", ""]
    rows: List[List[Dict[str, str]]] = []
    for aid in admin_ids:
        tags = []
        if aid in env_set:
            tags.append("Main")
        if req_id and aid == req_id:
            tags.append("আপনি")
        tag_txt = f" ({', '.join(tags)})" if tags else ""
        lines.append(f"• <code>{esc(aid)}</code>{tag_txt}")
        if aid not in env_set and aid != req_id and len(admin_ids) > 1:
            rows.append([{"text": f"🗑 রিমুভ: {aid}", "callback_data": f"adm:admin_del:{aid}"}])
    lines.append("")
    lines.append("নতুন কাউকে এডমিন দিতে নিচের বাটনে টাচ করে তার Telegram User ID দিন:")
    rows.append([{"text": "➕ নতুন এডমিন এড করুন", "callback_data": "adm:admin_add"}])
    rows.append([{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}])
    send_msg(chat_id, "\n".join(lines), {"reply_markup": {"inline_keyboard": rows}})

def show_method_admin_menu(chat_id: int) -> None:
    cur = get_method_status_label()
    send_msg(
        chat_id,
        (
            "📚 <b>এড মেথড (Method ম্যানেজমেন্ট)</b>\n\n"
            f"বর্তমানে সেভ আছে: <b>{esc(cur)}</b>\n\n"
            "এখানে যা লিখবেন অথবা যে <b>ভিডিও / ছবি / APK / ফাইল</b> দিবেন, তা সেভ হয়ে যাবে।\n"
            "যেকোনো মেম্বার <b>📚 Method</b> অপশনে টাচ করলেই বট থেকে সেটি সরাসরি যাবে:"
        ),
        {
            "reply_markup": {
                "inline_keyboard": [
                    [{"text": "✏️ মেথড সেট / আপডেট করুন", "callback_data": "adm:method_set"}],
                    [{"text": "👁 প্রিভিউ দেখুন", "callback_data": "adm:method_preview"}, {"text": "🗑 রিসেট", "callback_data": "adm:method_clear"}],
                    [{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}],
                ]
            }
        },
    )

def show_broadcast_menu(chat_id: int) -> None:
    member_cnt = sum(1 for m in STORE["members"].values() if not m.get("banned"))
    send_msg(
        chat_id,
        (
            "📢 <b>Broadcast মেসেজ / APK পাঠান</b>\n\n"
            "যেকোনো <b>লেখা, APK/ফাইল, ভিডিও বা ছবি</b> (অন্য কারো কাছ থেকে ফরওয়ার্ড করলেও) বট নিজের মেসেজ হিসেবেই পাঠাবে — কোনো <i>Forwarded from</i> ট্যাগ থাকবে না!\n\n"
            f"👥 মোট Active মেম্বার: <b>{member_cnt}</b> জন\n"
            "কোথায় পাঠাতে চান সিলেক্ট করুন:"
        ),
        {
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {"text": "👥 All (সব মেম্বার)", "callback_data": "adm:bc_start:all"},
                        {"text": "💬 গ্রুপ (Group)", "callback_data": "adm:bc_start:group"},
                    ],
                    [{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}],
                ]
            }
        },
    )

def show_leaderboard_admin(chat_id: int) -> None:
    top = get_leaderboard_top(10)
    hidden = list(STORE["settings"].get("leaderboardHiddenIds") or [])
    lines = ["🏆 <b>লিডারবোর্ড ম্যানেজ / ডিলিট</b>", ""]
    rows: List[List[Dict[str, str]]] = []
    if top:
        medals = ["🥇", "🥈", "🥉"]
        lines.append("যে আইডি লিডারবোর্ড থেকে ডিলিট করতে চান তার বাটনে টাচ করুন:")
        for idx, m in enumerate(top):
            rank = medals[idx] if idx < 3 else f"{idx + 1}."
            lines.append(f"{rank} ID: <code>{esc(m['id'])}</code> — {m.get('otpCount', 0)} OTP")
            rows.append([{"text": f"🗑 ডিলিট: {m['id']} ({m.get('otpCount', 0)} OTP)", "callback_data": f"adm:lb_rm:{m['id']}"}])
    else:
        lines.append("বর্তমানে লিডারবোর্ড খালি আছে।")
    if hidden:
        lines.append(f"\n🙈 বাদ দেওয়া আইডি: <b>{len(hidden)}</b> টি")
    rows.append([{"text": "🧹 পুরো লিডারবোর্ড ডিলিট (রিসেট)", "callback_data": "adm:lb_clear_confirm"}])
    if hidden:
        rows.append([{"text": f"♻️ বাদ দেওয়া {len(hidden)} টি আইডি ফিরিয়ে আনুন", "callback_data": "adm:lb_restore_hidden"}])
    rows.append([{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}])
    send_msg(chat_id, "\n".join(lines), {"reply_markup": {"inline_keyboard": rows}})

def show_withdraw_schedule_menu(chat_id: int) -> None:
    cur = get_withdraw_schedule_text() or "সেট করা হয়নি"
    send_msg(
        chat_id,
        (
            "📅 <b>টাকা উত্তোলনের তারিখ / সময় সেট করুন</b>\n\n"
            f"বর্তমান সময়: <b>{esc(cur)}</b>\n\n"
            "মেম্বাররা <b>💰 Balance</b> ও <b>💸 Withdraw</b> এ টাচ করলে এই সময়টি দেখতে পারবে:"
        ),
        {
            "reply_markup": {
                "inline_keyboard": [
                    [
                        {"text": "প্রতি শুক্রবার", "callback_data": "adm:wd_sch_set:friday"},
                        {"text": "প্রতি রবিবার", "callback_data": "adm:wd_sch_set:sunday"},
                    ],
                    [{"text": "প্রতিদিন রাত ৯টা", "callback_data": "adm:wd_sch_set:daily"}],
                    [{"text": "✏️ কাস্টম তারিখ/সময় লিখুন", "callback_data": "adm:wd_sch_custom"}],
                    [{"text": "🗑 মুছে ফেলুন", "callback_data": "adm:wd_sch_clear"}],
                    [{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}],
                ]
            }
        },
    )

def show_delete_options_menu(chat_id: int) -> None:
    rows = []
    for p in STORE["platforms"]:
        avail = sum(1 for n in STORE["numbers"] if n.get("platformId") == p["id"] and n.get("status") == "available")
        total = sum(1 for n in STORE["numbers"] if n.get("platformId") == p["id"])
        rows.append([{"text": f"🗑 {p.get('flag', '📱')} {p['name']} ({avail}/{total})", "callback_data": f"adm:del_plat_do:{p['id']}"}])
    rows.append([{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}])
    send_msg(
        chat_id,
        "🗑 <b>যেকোনো অপশন ডিলিট করুন</b>\nযে অপশনটি ডিলিট করতে চান তার ওপর টাচ করুন:" if STORE["platforms"] else "কোনো অপশন নেই।",
        {"reply_markup": {"inline_keyboard": rows}},
    )

def show_platforms_admin(chat_id: int) -> None:
    rows = []
    for p in STORE["platforms"]:
        avail = sum(1 for n in STORE["numbers"] if n.get("platformId") == p["id"] and n.get("status") == "available")
        total = sum(1 for n in STORE["numbers"] if n.get("platformId") == p["id"])
        r_lbl = format_compact_rate(get_effective_otp_rate(p["id"]))
        l_val = get_effective_number_limit(p["id"])
        l_lbl = f"{l_val}টি" if l_val > 0 else "∞"
        rows.append([
            {"text": f"{'✅' if p.get('active', True) else '⏸'} {p['name']} ({avail}/{total})", "callback_data": f"adm:plat_toggle:{p['id']}"},
            {"text": f"⚙️ {r_lbl} | {l_lbl}", "callback_data": f"adm:plat_cfg:{p['id']}"},
            {"text": "🗑", "callback_data": f"adm:plat_del:{p['id']}"},
        ])
    rows.append([{"text": "➕ New Platform", "callback_data": "adm:plat_add"}])
    rows.append([{"text": "🔙 Back", "callback_data": "adm:home"}])
    send_msg(
        chat_id,
        "🗂 <b>Manage Platforms</b>\nনামে টাচ করলে Active/Pause, <b>⚙️</b> তে টাচ করলে ওই অপশনের আলাদা <b>রেট</b> সেট করতে পারবেন:",
        {"reply_markup": {"inline_keyboard": rows}},
    )

def show_platform_config(chat_id: int, pid: str) -> None:
    p = next((x for x in STORE["platforms"] if x["id"] == pid), None)
    if not p:
        send_msg(chat_id, "❌ Platform পাওয়া যায়নি।")
        return
    eff_rate = get_effective_otp_rate(pid)
    eff_lim = get_effective_number_limit(pid)
    r_src = "Custom" if isinstance(p.get("otpRatePoisha"), (int, float)) else "Global"
    l_src = "Custom" if isinstance(p.get("maxNumbersPerMember"), (int, float)) else "Global"
    send_msg(
        chat_id,
        (
            f"⚙️ <b>{p.get('flag', '📱')} {esc(p['name'])} সেটিংস</b>\n\n"
            f"💰 <b>OTP রেট:</b> {format_taka_poisha(eff_rate)} ({r_src})\n"
            f"🔢 <b>নাম্বার লিমিট:</b> {f'{eff_lim} টি' if eff_lim > 0 else 'Unlimited'} ({l_src})\n\n"
            "নিচের বাটন থেকে এই অপশনের আলাদা ব্যালেন্স রেট বা নাম্বার লিমিট (১/২/৩/৫) সেট করুন:"
        ),
        {
            "reply_markup": {
                "inline_keyboard": [
                    [{"text": "💰 OTP রেট পরিবর্তন (টাকা/পয়সা)", "callback_data": f"adm:plat_rate_u:{pid}"}],
                    [
                        {"text": "1 টি", "callback_data": f"adm:plat_lim_set:{pid}:1"},
                        {"text": "2 টি", "callback_data": f"adm:plat_lim_set:{pid}:2"},
                        {"text": "3 টি", "callback_data": f"adm:plat_lim_set:{pid}:3"},
                        {"text": "5 টি", "callback_data": f"adm:plat_lim_set:{pid}:5"},
                    ],
                    [
                        {"text": "∞ Unlimited", "callback_data": f"adm:plat_lim_set:{pid}:0"},
                        {"text": "✏️ Custom লিমিট", "callback_data": f"adm:plat_lim_custom:{pid}"},
                    ],
                    [{"text": "🔙 Platforms", "callback_data": "adm:platforms"}],
                ]
            }
        },
    )

def show_flag_picker(chat_id: int, platform_id: str, mode: str, file_name: str = "") -> None:
    prefix = f"adm:f_flag:{platform_id}:" if mode == "file" else f"adm:t_flag:{platform_id}:"
    rows = []
    for i in range(0, len(PRESET_FLAGS), 3):
        rows.append([{"text": f"{flag} {name}", "callback_data": f"{prefix}{code}"} for code, name, flag in PRESET_FLAGS[i:i + 3]])
    rows.append([{"text": "🔙 Back", "callback_data": "adm:home"}])
    title = f"📄 File: <code>{esc(file_name)}</code>\nকোন দেশের পতাকা সহ সেট করবেন?" if file_name else "কোন দেশের পতাকা সহ নাম্বার যুক্ত করবেন?"
    send_msg(chat_id, title, {"reply_markup": {"inline_keyboard": rows}})

# ===================== UPDATE HANDLERS =====================
def handle_document(msg: Dict[str, Any]) -> None:
    if msg["chat"]["type"] != "private":
        return
    uid = str(msg["from"]["id"])
    chat_id = msg["chat"]["id"]
    if not is_admin(uid):
        send_msg(chat_id, "⛔ ফাইল আপলোড শুধুমাত্র এডমিনদের জন্য।")
        return
    doc = msg["document"]
    fname = doc.get("file_name", "numbers.txt")
    caption = (msg.get("caption") or "").strip()
    step = ADMIN_STEPS.get(uid)
    if step and step.get("type") == "set_method":
        ADMIN_STEPS.pop(uid, None)
        media = extract_method_media(msg)
        if not media:
            send_msg(chat_id, "❌ ফাইলটি পড়া যায়নি।")
            return
        STORE["settings"]["methodMedia"] = media
        if media.get("caption"):
            STORE["settings"]["methodText"] = media["caption"]
        save_store(STORE)
        send_msg(chat_id, f"✅ <b>মেথড সফলভাবে সেভ হয়েছে!</b>\nধরন: <b>{esc(get_method_status_label())}</b>\n\nএখন যেকোনো মেম্বার <b>📚 Method</b> এ টাচ করলে এটি দেখতে পাবে।")
        return
    if step and step.get("type") == "broadcast":
        ADMIN_STEPS.pop(uid, None)
        start_broadcast_job(chat_id, step.get("target", "all"), msg)
        return
    if fname.lower().endswith(".apk"):
        send_msg(chat_id, "ℹ️ এটি একটি <b>.apk</b> ফাইল!\nAPK পাঠাতে <b>Admin Panel → 📢 Broadcast</b> (অথবা <b>📚 এড মেথড</b>) ব্যবহার করুন — বট নিজের ফাইল হিসেবেই পাঠাবে।")
        return
    if step and step.get("type") == "upload_balances":
        ADMIN_STEPS.pop(uid, None)
        try:
            raw = download_tg_file_text(doc["file_id"])
            upd, cre = import_balances_backup(raw)
            send_msg(chat_id, f"✅ <b>ব্যালেন্স ব্যাকআপ আপলোড সফল!</b>\n🔄 আপডেট: {upd}\n➕ নতুন: {cre}")
        except Exception as exc:
            send_msg(chat_id, f"❌ {esc(exc)}")
        return
    if step and step.get("type") == "add_numbers":
        ADMIN_STEPS.pop(uid, None)
        try:
            raw = download_tg_file_text(doc["file_id"])
            res = bulk_add_numbers(step["platformId"], raw, step.get("country"))
            plat = next((p for p in STORE["platforms"] if p["id"] == step["platformId"]), None)
            send_msg(chat_id, format_import_summary(plat["name"] if plat else step["platformId"], res, fname))
        except Exception as exc:
            send_msg(chat_id, f"❌ {esc(exc)}")
        return

    # Auto-check the uploaded .txt file IMMEDIATELY (counts only — never list skipped numbers!)
    try:
        raw_text = download_tg_file_text(doc["file_id"])
        pre = preview_numbers_check(raw_text)
    except Exception as exc:
        send_msg(chat_id, f"❌ {esc(exc)}")
        return

    if pre["validCount"] == 0:
        z_lines = [
            f"📥 <b>{esc(fname)}</b> গ্রহণ করা হয়েছে।",
            "",
            "📊 <b>ফিল্টারিং সামারি:</b>",
            f"├ 📄 ফাইলে মোট নম্বর ছিল: <b>{pre['total']}</b> টি",
        ]
        if pre["duplicates"] > 0:
            z_lines.append(f"├ ♻️ ফাইলের ভেতর ডুপ্লিকেট বাদ: <b>{pre['duplicates']}</b> টি")
        if pre["invalid"] > 0:
            z_lines.append(f"├ ⚠️ ভুল নম্বর বাদ: <b>{pre['invalid']}</b> টি")
        z_lines.append("└ ✅ যোগ হবে: <b>0</b> টি")
        z_lines.append("")
        z_lines.append("⚠️ কোনো সঠিক নম্বর নেই।")
        send_msg(chat_id, "\n".join(z_lines))
        return

    # Always show summary and ask for Platform name (same file can be re-added under another option!)
    pending = {"fileId": doc["file_id"], "fileName": fname, "preCheck": pre}
    PENDING_TXT_FILES[uid] = pending
    s_lines = [
        f"📥 <b>{esc(fname)}</b> গ্রহণ করা হয়েছে।",
        "",
        "📊 <b>ফিল্টারিং সামারি:</b>",
        f"├ 📄 ফাইলে মোট নম্বর ছিল: <b>{pre['total']}</b> টি",
    ]
    if pre.get("existingOther", 0) > 0:
        s_lines.append(f"├ ℹ️ অন্য অপশনে আগে থেকে আছে: <b>{pre['existingOther']}</b> টি (নতুন অপশনেও অ্যাড হবে)")
    if pre.get("skippedOtpUsed", 0) > 0:
        s_lines.append(f"├ ℹ️ আগে অন্য OTP এসেছে: <b>{pre['skippedOtpUsed']}</b> টি (নতুন সার্ভিসের কোড আসবে)")
    if pre["duplicates"] > 0:
        s_lines.append(f"├ ♻️ ফাইলের ভেতর ডুপ্লিকেট বাদ: <b>{pre['duplicates']}</b> টি")
    if pre["invalid"] > 0:
        s_lines.append(f"├ ⚠️ ভুল নম্বর বাদ: <b>{pre['invalid']}</b> টি")
    s_lines.append(f"└ ✅ নতুন অপশনে যোগ হবে: <b>{pre['validCount']}</b> টি")
    s_lines.append("")
    s_lines.append("📱 এখন Platform name লিখুন (যেমন: Instagram, Facebook, WhatsApp):")
    send_msg(
        chat_id,
        "\n".join(s_lines),
        {"reply_markup": {"inline_keyboard": [[{"text": "🔄 Reset", "callback_data": "adm:file_cancel"}]]}},
    )

_AD_LINK_RE = re.compile(
    r"(?:https?://|www\.|t\.me/|telegram\.me/|telegram\.dog/|wa\.me/|bit\.ly/|tinyurl\.com/|@[a-zA-Z0-9_]{4,})",
    re.IGNORECASE,
)

def is_ad_or_spam_message(msg: Dict[str, Any]) -> bool:
    """Detect unsolicited ads, promo links, or forwarded messages from non-admins."""
    if any(k in msg for k in ("forward_origin", "forward_date", "forward_from", "forward_from_chat")):
        return True
    txt = f"{msg.get('text') or ''}\n{msg.get('caption') or ''}".strip()
    if txt and _AD_LINK_RE.search(txt):
        return True
    for ent in (msg.get("entities") or []) + (msg.get("caption_entities") or []):
        if ent.get("type") in ("url", "text_link", "mention"):
            return True
    return False

def handle_silent_ad_guard(msg: Dict[str, Any], uid: str) -> bool:
    """Quietly drop ad/spam messages from non-admins (auto-ban after 3 strikes) without alerting spammers."""
    if not STORE["settings"].get("antiAdGuardEnabled", True):
        return False
    if is_admin(uid):
        return False
    if not is_ad_or_spam_message(msg):
        return False
    with DATA_LOCK:
        m = STORE["members"].get(uid)
        if m:
            strikes = int(m.get("spamStrikes", 0) or 0) + 1
            m["spamStrikes"] = strikes
            if strikes >= 3:
                m["banned"] = True
            save_store(STORE)
    return True

def handle_media_message(msg: Dict[str, Any]) -> None:
    if msg["chat"]["type"] != "private":
        gid = str(STORE["settings"].get("groupId") or "").strip()
        uid = str((msg.get("from") or {}).get("id") or "")
        if gid and str(msg["chat"]["id"]) == gid and uid and STORE["settings"].get("antiAdGuardEnabled", True) and not is_admin(uid):
            if is_ad_or_spam_message(msg):
                try:
                    tg_call("deleteMessage", {"chat_id": msg["chat"]["id"], "message_id": msg["message_id"]}, timeout=6)
                except Exception:
                    pass
        return
    uid = str(msg["from"]["id"])
    chat_id = msg["chat"]["id"]
    if not is_admin(uid):
        handle_silent_ad_guard(msg, uid)
        return
    step = ADMIN_STEPS.get(uid)
    if not step:
        return
    if step.get("type") == "set_method":
        ADMIN_STEPS.pop(uid, None)
        media = extract_method_media(msg)
        if not media:
            send_msg(chat_id, "❌ এই মিডিয়াটি সেভ করা যায়নি।")
            return
        STORE["settings"]["methodMedia"] = media
        if media.get("caption"):
            STORE["settings"]["methodText"] = media["caption"]
        save_store(STORE)
        send_msg(chat_id, f"✅ <b>মেথড সফলভাবে সেভ হয়েছে!</b>\nধরন: <b>{esc(get_method_status_label())}</b>\n\nএখন যেকোনো মেম্বার <b>📚 Method</b> এ টাচ করলে এটি দেখতে পাবে।")
        return
    if step.get("type") == "broadcast":
        ADMIN_STEPS.pop(uid, None)
        start_broadcast_job(chat_id, step.get("target", "all"), msg)
        return

def handle_message(msg: Dict[str, Any]) -> None:
    chat_id = msg["chat"]["id"]
    text = (msg.get("text") or "").strip()
    if msg["chat"]["type"] != "private":
        if text in ("/chatid", "/id"):
            send_msg(chat_id, f"🆔 Group Chat ID: <code>{chat_id}</code>")
            return
        gid = str(STORE["settings"].get("groupId") or "").strip()
        sender_id = str((msg.get("from") or {}).get("id") or "")
        if gid and str(chat_id) == gid and sender_id and STORE["settings"].get("antiAdGuardEnabled", True) and not is_admin(sender_id):
            if is_ad_or_spam_message(msg):
                try:
                    tg_call("deleteMessage", {"chat_id": chat_id, "message_id": msg["message_id"]}, timeout=6)
                except Exception:
                    pass
        return
    user = msg["from"]
    uid = str(user["id"])
    member, is_new = upsert_member(user)
    if member.get("banned") and not is_admin(uid):
        send_msg(chat_id, "⛔ আপনার অ্যাকাউন্টটি ব্লক করা হয়েছে। সাপোর্টে যোগাযোগ করুন।")
        return

    if is_admin(uid) and uid in ADMIN_STEPS:
        if text in ("/cancel", "🔙 Cancel"):
            ADMIN_STEPS.pop(uid, None)
            send_msg(chat_id, "✅ বাতিল করা হয়েছে।", {"reply_markup": member_keyboard(uid)})
            return
        step = ADMIN_STEPS.pop(uid)
        try:
            t = step["type"]
            if t == "add_numbers":
                res = bulk_add_numbers(step["platformId"], text, step.get("country"))
                plat = next((p for p in STORE["platforms"] if p["id"] == step["platformId"]), None)
                send_msg(chat_id, format_import_summary(plat["name"] if plat else step["platformId"], res))
            elif t == "file_new_platform":
                pending = PENDING_TXT_FILES.get(uid)
                if not pending:
                    raise ValueError("ফাইল পাওয়া যায়নি। আবার .txt ফাইল পাঠান।")
                commit_pending_file_to_option(chat_id, uid, pending, text, False)
            elif t == "add_platform":
                parts = [p.strip() for p in text.split(",") if p.strip()]
                if not parts:
                    raise ValueError("সঠিক নাম লিখুন।")
                p = get_or_create_platform_by_name(parts[0])
                if len(parts) > 1:
                    p["cliKeywords"] = list(dict.fromkeys([k.lower() for k in parts]))
                    save_store(STORE)
                send_msg(chat_id, f"✅ Platform <b>{esc(p['name'])}</b> তৈরি হয়েছে!")
            elif t == "set_plat_rate_amount":
                poisha = amount_to_poisha(text, step["unit"])
                p = next((x for x in STORE["platforms"] if x["id"] == step["platformId"]), None)
                if not p:
                    raise ValueError("Platform পাওয়া যায়নি।")
                p["otpRatePoisha"] = poisha
                save_store(STORE)
                send_msg(chat_id, f"✅ <b>{p['flag']} {esc(p['name'])}</b> OTP রেট: <b>{format_taka_poisha(poisha)}</b>")
            elif t == "set_plat_limit":
                val = max(0, int(float(text)))
                p = next((x for x in STORE["platforms"] if x["id"] == step["platformId"]), None)
                if not p:
                    raise ValueError("Platform পাওয়া যায়নি।")
                p["maxNumbersPerMember"] = val
                save_store(STORE)
                send_msg(chat_id, f"✅ <b>{p['flag']} {esc(p['name'])}</b> নাম্বার লিমিট: <b>{f'{val} টি' if val > 0 else 'Unlimited'}</b>")
            elif t in ("set_num_limit", "set_num_list_custom"):
                val = min(20, max(1, int(float(text))))
                STORE["settings"]["numbersPerList"] = val
                save_store(STORE)
                send_msg(chat_id, f"✅ নাম্বার লিস্ট আপডেট হয়েছে: এখন প্রতিবারে <b>{val} টি</b> নাম্বার দিবে!")
            elif t == "set_custom_emoji":
                s_key = step.get("serviceKey", "facebook")
                emojis = dict(STORE["settings"].get("customEmojiIds") or {})
                low = text.strip().lower()
                if low in ("off", "0", "default"):
                    emojis.pop(s_key, None)
                    STORE["settings"]["customEmojiIds"] = emojis
                    save_store(STORE)
                    send_msg(chat_id, f"✅ <b>{esc(s_key)}</b> custom emoji রিসেট করা হয়েছে।")
                else:
                    clean_id = re.sub(r"\D", "", text).strip()
                    if len(clean_id) < 6:
                        raise ValueError("সঠিক Telegram custom emoji ID (শুধু সংখ্যা) দিন অথবা off লিখুন।")
                    emojis[s_key] = clean_id
                    STORE["settings"]["customEmojiIds"] = emojis
                    save_store(STORE)
                    send_msg(chat_id, f'✅ <b>{esc(s_key)}</b> custom emoji ID সেট হয়েছে: <tg-emoji emoji-id="{clean_id}">📘</tg-emoji> (<code>{clean_id}</code>)')
            elif t in ("set_min_chg_limit", "set_chg_limit"):
                val = max(0, int(float(text)))
                STORE["settings"]["maxChangesPerMinute"] = val
                save_store(STORE)
                send_msg(chat_id, f"✅ মিনিট চেঞ্জ লিমিট সেট হয়েছে: <b>{f'১ মিনিটে {val} বার করলে ব্লক' if val > 0 else 'বন্ধ'}</b>")
            elif t == "block_user":
                target_id = re.sub(r"\D", "", text).strip()
                if len(target_id) < 5 or len(target_id) > 15:
                    raise ValueError("সঠিক numeric Telegram User ID দিন (যেমন: 123456789)।")
                if is_admin(target_id):
                    raise ValueError("এডমিনকে ব্লক করা যাবে না।")
                with DATA_LOCK:
                    tm = STORE["members"].get(target_id)
                    if not tm:
                        tm = {
                            "id": target_id,
                            "balancePoisha": 0,
                            "otpCount": 0,
                            "numbersClaimed": 0,
                            "referCount": 0,
                            "referEarnedPoisha": 0,
                            "referredBy": None,
                            "changeCount": 0,
                            "changeTimestamps": [],
                            "lastChangeAt": None,
                            "banned": True,
                            "joinedAt": now_iso(),
                            "lastActiveAt": now_iso(),
                        }
                        STORE["members"][target_id] = tm
                    else:
                        tm["banned"] = True
                    save_store(STORE)
                send_msg(chat_id, f"🚫 <b>ব্লক সফল হয়েছে!</b>\n🆔 User ID: <code>{target_id}</code> এখন আর বট ব্যবহার করতে পারবে না।")
                try:
                    send_msg(target_id, "⛔ আপনার অ্যাকাউন্টটি ব্লক করা হয়েছে। সাপোর্টে যোগাযোগ করুন।")
                except Exception:
                    pass
            elif t == "unblock_user":
                target_id = re.sub(r"\D", "", text).strip()
                if len(target_id) < 5 or len(target_id) > 15:
                    raise ValueError("সঠিক numeric Telegram User ID দিন (যেমন: 123456789)।")
                with DATA_LOCK:
                    tm = STORE["members"].get(target_id)
                    if not tm:
                        raise ValueError(f"ID {target_id} ডাটাবেজে পাওয়া যায়নি।")
                    tm["banned"] = False
                    tm["changeTimestamps"] = []
                    tm["changeCount"] = 0
                    tm["spamStrikes"] = 0
                    save_store(STORE)
                send_msg(chat_id, f"✅ <b>আনব্লক সফল হয়েছে!</b>\n🆔 User ID: <code>{target_id}</code> এখন আবার বট ব্যবহার করতে পারবে।")
                try:
                    send_msg(target_id, "✅ আপনার অ্যাকাউন্টটি আনব্লক করা হয়েছে! এখন থেকে আবার বট ব্যবহার করতে পারবেন।", {"reply_markup": member_keyboard(target_id)})
                except Exception:
                    pass
            elif t == "set_chg_cool":
                val = max(0, int(float(text)))
                STORE["settings"]["changeCooldownSec"] = val
                save_store(STORE)
                send_msg(chat_id, f"✅ চেঞ্জ কুলডাউন: <b>{f'{val} সেকেন্ড' if val > 0 else 'বন্ধ'}</b>")
            elif t == "add_admin":
                new_aid = re.sub(r"\D", "", text).strip()
                if len(new_aid) < 5 or len(new_aid) > 15:
                    raise ValueError("সঠিক numeric Telegram User ID দিন (যেমন: 123456789)। ID জানতে ওই ব্যক্তিকে বটে /id লিখতে বলুন।")
                with DATA_LOCK:
                    cur_admins = [str(x).strip() for x in (STORE["settings"].get("adminIds") or []) if str(x).strip()]
                    if new_aid in cur_admins:
                        send_msg(chat_id, f"ℹ️ ID <code>{new_aid}</code> আগে থেকেই এডমিন আছে।")
                    else:
                        cur_admins.append(new_aid)
                        STORE["settings"]["adminIds"] = cur_admins
                        save_store(STORE)
                        send_msg(chat_id, f"✅ <b>নতুন এডমিন এড হয়েছে!</b>\n🆔 <code>{new_aid}</code> এখন Admin Panel ব্যবহার করতে পারবে।")
                        try:
                            send_msg(
                                new_aid,
                                "👑 <b>অভিনন্দন!</b> আপনাকে এই বটের এডমিন করা হয়েছে।\nAdmin Panel খুলতে <b>/admin</b> লিখুন অথবা নিচের বাটনে টাচ করুন।",
                                {"reply_markup": member_keyboard(new_aid)},
                            )
                        except Exception:
                            pass
                show_admins_admin_menu(chat_id, uid)
            elif t == "set_method":
                media = extract_method_media(msg)
                if not media:
                    raise ValueError("সঠিক লেখা, ভিডিও, ছবি বা ফাইল দিন।")
                STORE["settings"]["methodMedia"] = media
                if media.get("type") == "text":
                    STORE["settings"]["methodText"] = text
                save_store(STORE)
                send_msg(chat_id, f"✅ <b>মেথড সফলভাবে সেভ হয়েছে!</b>\nধরন: <b>{esc(get_method_status_label())}</b>\n\nএখন যেকোনো মেম্বার <b>📚 Method</b> এ টাচ করলে এটি দেখতে পাবে।")
            elif t == "broadcast":
                start_broadcast_job(chat_id, step.get("target", "all"), msg)
            elif t == "set_wd_schedule":
                low = text.strip().lower()
                if low in ("off", "clear", "0", "none"):
                    STORE["settings"]["withdrawScheduleText"] = ""
                    save_store(STORE)
                    send_msg(chat_id, "✅ টাকা উত্তোলনের সময় মুছে ফেলা হয়েছে।")
                else:
                    STORE["settings"]["withdrawScheduleText"] = text.strip()[:200]
                    save_store(STORE)
                    send_msg(chat_id, f"✅ টাকা উত্তোলনের সময় সেট হয়েছে:\n📅 <b>{esc(STORE['settings']['withdrawScheduleText'])}</b>\n\nএখন মেম্বাররা <b>💰 Balance</b> এ টাচ করলে এটা দেখতে পারবে।")
            elif t == "set_usd_rate":
                val = float(text)
                if val <= 0:
                    raise ValueError("সঠিক USD রেট দিন।")
                STORE["settings"]["usdRateBdt"] = round(val, 2)
                save_store(STORE)
                send_msg(chat_id, f"✅ USD রেট: <b>1$ = {val} টাকা</b>")
            elif t == "add_fj":
                parsed = parse_force_join_input(text)
                links = STORE["settings"].setdefault("forceJoinLinks", [])
                links.append({"id": f"fj_{int(time.time() * 1000) % 100000}", **parsed})
                save_store(STORE)
                send_msg(chat_id, f"✅ Force Join যুক্ত হয়েছে: <b>{esc(parsed['label'])}</b>")
            elif t == "bal_uid":
                target_id = re.sub(r"\D", "", text)
                if target_id not in STORE["members"]:
                    raise ValueError("মেম্বার পাওয়া যায়নি।")
                ADMIN_STEPS[uid] = {"type": "set_val", "target": step["target"], "unit": step["unit"], "targetUid": target_id}
                send_msg(chat_id, f"ID <code>{target_id}</code> এর জন্য <b>{'টাকা (৳)' if step['unit'] == 'taka' else 'পয়সা'}</b> পরিমাণ লিখুন:")
            elif t == "set_val":
                poisha = amount_to_poisha(text, step["unit"])
                tgt = step["target"]
                if tgt == "otp":
                    STORE["settings"]["otpRatePoisha"] = poisha
                    send_msg(chat_id, f"✅ গ্লোবাল OTP রেট: <b>{format_taka_poisha(poisha)}</b>")
                elif tgt == "refer":
                    STORE["settings"]["referBonusPoisha"] = poisha
                    send_msg(chat_id, f"✅ রেফার বোনাস: <b>{format_taka_poisha(poisha)}</b>")
                elif tgt == "min_withdraw":
                    STORE["settings"]["minWithdrawPoisha"] = poisha
                    send_msg(chat_id, f"✅ মিনিমাম উইথড্র: <b>{format_taka_poisha(poisha)}</b>")
                elif tgt in ("bal_add", "bal_sub"):
                    tm = STORE["members"][step["targetUid"]]
                    delta = poisha if tgt == "bal_add" else -poisha
                    tm["balancePoisha"] = max(0, tm.get("balancePoisha", 0) + delta)
                    send_msg(chat_id, f"✅ ID <code>{step['targetUid']}</code> ব্যালেন্স: <b>{format_taka_poisha(tm['balancePoisha'])}</b>")
                save_store(STORE)
            elif t == "upload_balances":
                upd, cre = import_balances_backup(text)
                send_msg(chat_id, f"✅ ব্যালেন্স আপডেট সফল! আপডেট: {upd} · নতুন: {cre}")
        except Exception as exc:
            send_msg(chat_id, f"❌ {esc(exc)}")
        return

    # Direct option name text while a .txt file is waiting -> auto-import with auto country flags!
    if is_admin(uid) and uid in PENDING_TXT_FILES and text and not text.startswith("/") and text not in (
        "📱 Get Number", "💰 Balance", "💸 Withdraw", "👥 রেফার", "🏆 Leaderboard", "📚 Method", "🆘 Support", "⚙️ Admin Panel"
    ):
        pending = PENDING_TXT_FILES[uid]
        try:
            commit_pending_file_to_option(chat_id, uid, pending, text, False)
        except Exception as exc:
            send_msg(chat_id, f"❌ {esc(exc)}")
        return

    if uid in MEMBER_STEPS:
        if text in ("/cancel", "🔙 Cancel", "🔙 ফিরে যান"):
            MEMBER_STEPS.pop(uid, None)
            send_msg(chat_id, "✅ বাতিল করা হয়েছে।", {"reply_markup": member_keyboard(uid)})
            return
        mstep = MEMBER_STEPS[uid]
        if mstep["type"] == "wd_account":
            if len(text) < 5:
                send_msg(chat_id, "❌ সঠিক একাউন্ট নাম্বার বা ID লিখুন।")
                return
            MEMBER_STEPS[uid] = {"type": "wd_amount", "method": mstep["method"], "account": text, "unit": "taka"}
            send_msg(
                chat_id,
                f"🏦 মেথড: <b>{mstep['method']}</b>\n📱 একাউন্ট: <code>{esc(text)}</code>\n\nকোন ইউনিটে পরিমাণ লিখবেন?",
                {"reply_markup": {"inline_keyboard": [[{"text": "💰 টাকা (৳)", "callback_data": "wd_unit:taka"}, {"text": "🪙 পয়সা", "callback_data": "wd_unit:poisha"}], [{"text": "🔙 ফিরে যান", "callback_data": "back_home"}]]}},
            )
            return
        if mstep["type"] == "wd_amount":
            try:
                poisha = amount_to_poisha(text, mstep["unit"])
                min_w = int(STORE["settings"].get("minWithdrawPoisha", 5000))
                if poisha < min_w:
                    raise ValueError(f"সর্বনিম্ন উইথড্র {format_compact_rate(min_w)}।")
                if member["balancePoisha"] < poisha:
                    raise ValueError("আপনার পর্যাপ্ত ব্যালেন্স নেই।")
                member["balancePoisha"] -= poisha
                req_id = f"wd_{int(time.time()) % 1000000}"
                req = {"id": req_id, "userId": uid, "method": mstep["method"], "account": mstep["account"], "amountPoisha": poisha, "status": "pending", "createdAt": now_iso()}
                STORE["withdrawRequests"].insert(0, req)
                save_store(STORE)
                MEMBER_STEPS.pop(uid, None)
                send_msg(chat_id, f"✅ <b>উইথড্র রিকোয়েস্ট জমা হয়েছে!</b>\n🆔 <code>{req_id}</code>\n💰 {format_taka_poisha(poisha)}", {"reply_markup": member_keyboard(uid)})
                for aid in STORE["settings"].get("adminIds", []):
                    try:
                        send_msg(
                            aid,
                            f"💸 <b>নতুন উইথড্র #{req_id}</b>\nID: <code>{uid}</code>\n{mstep['method']}: <code>{esc(mstep['account'])}</code>\n💰 {format_taka_poisha(poisha)}",
                            {"reply_markup": {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"adm:wd_ok:{req_id}"}, {"text": "❌ Reject", "callback_data": f"adm:wd_no:{req_id}"}]]}},
                        )
                    except Exception:
                        pass
            except Exception as exc:
                send_msg(chat_id, f"❌ {esc(exc)}")
            return

    if text.startswith("/start"):
        parts = text.split(maxsplit=1)
        if is_new and len(parts) > 1 and parts[1].startswith("ref_"):
            ref_id = parts[1][4:].strip()
            if ref_id.isdigit() and ref_id != uid and ref_id in STORE["members"]:
                bonus = int(STORE["settings"].get("referBonusPoisha", 200))
                member["referredBy"] = ref_id
                rm = STORE["members"][ref_id]
                rm["referCount"] = rm.get("referCount", 0) + 1
                rm["referEarnedPoisha"] = rm.get("referEarnedPoisha", 0) + bonus
                rm["balancePoisha"] = rm.get("balancePoisha", 0) + bonus
                save_store(STORE)
                try:
                    send_msg(ref_id, f"🎉 নতুন রেফার বোনাস যুক্ত হয়েছে: <b>{format_taka_poisha(bonus)}</b>")
                except Exception:
                    pass
        send_msg(chat_id, STORE["settings"].get("welcomeText", "স্বাগতম!"), {"reply_markup": member_keyboard(uid)})
        return

    if text == "/id":
        send_msg(chat_id, f"🆔 Your Telegram ID: <code>{uid}</code>")
        return
    if text == "/admin" or text == "⚙️ Admin Panel":
        if is_admin(uid):
            show_admin_panel(chat_id)
        return
    if text == "📱 Get Number":
        missing = get_missing_force_join(user["id"])
        if missing:
            send_force_join_prompt(chat_id, missing)
            return
        show_platform_menu(chat_id, uid)
    elif text == "💰 Balance":
        show_balance(chat_id, uid)
    elif text == "💸 Withdraw":
        show_withdraw(chat_id, uid)
    elif text == "👥 রেফার":
        show_refer(chat_id, uid)
    elif text == "🏆 Leaderboard":
        show_leaderboard(chat_id)
    elif text == "📚 Method":
        try:
            send_saved_method(chat_id)
        except Exception as exc:
            send_msg(chat_id, f"❌ মেথড লোড করা যায়নি: {esc(exc)}")
    elif text == "🆘 Support":
        rows = [[{"text": f"🆘 {c['label']}", "url": build_tg_url(c['handle'])}] for c in STORE["settings"].get("supportContacts", [])]
        send_msg(chat_id, "🆘 <b>Support</b>\n\nনিচের Support ID-তে যোগাযোগ করুন:", {"reply_markup": {"inline_keyboard": rows}})
    else:
        if handle_silent_ad_guard(msg, uid):
            return
        send_msg(chat_id, "মেনু থেকে একটি অপশন সিলেক্ট করুন।", {"reply_markup": member_keyboard(uid)})

def handle_callback(cb: Dict[str, Any]) -> None:
    cb_id = cb["id"]
    msg = cb.get("message") or {}
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")
    user = cb["from"]
    uid = str(user["id"])
    data = cb.get("data") or ""
    if not chat_id:
        return

    if data == "back_home":
        MEMBER_STEPS.pop(uid, None)
        answer_cb(cb_id)
        send_msg(chat_id, "মেনু থেকে অপশন সিলেক্ট করুন।", {"reply_markup": member_keyboard(uid)})
        return

    if data == "check_join":
        missing = get_missing_force_join(user["id"])
        if missing:
            answer_cb(cb_id, "⚠️ এখনো সব গ্রুপ/চ্যানেলে জয়েন করেননি!", True)
            return
        answer_cb(cb_id, "✅ ভেরিফিকেশন সফল!")
        show_platform_menu(chat_id, uid)
        return

    if data == "show_platforms":
        missing = get_missing_force_join(user["id"])
        if missing:
            answer_cb(cb_id, "⚠️ প্রথমে সব গ্রুপে জয়েন করুন!", True)
            send_force_join_prompt(chat_id, missing)
            return
        answer_cb(cb_id)
        show_platform_menu(chat_id, uid)
        return

    if data == "refer_list":
        answer_cb(cb_id)
        refs = [m for m in STORE["members"].values() if m.get("referredBy") == uid]
        if not refs:
            send_msg(chat_id, "👥 আপনার এখনো কোনো রেফার নেই।")
            return
        lines = ["👥 <b>আপনার রেফার লিস্ট (Anonymous)</b>", ""]
        for m in refs[:30]:
            lines.append(f"• সদস্য #{anon_code(m['id'])} — {m.get('otpCount', 0)} OTP")
        send_msg(chat_id, "\n".join(lines))
        return

    if data.startswith("wd_method:"):
        method = data.split(":", 1)[1]
        MEMBER_STEPS[uid] = {"type": "wd_account", "method": method}
        answer_cb(cb_id)
        send_msg(chat_id, f"🏦 মেথড: <b>{esc(method)}</b>\nআপনার একাউন্ট নাম্বার বা Binance ID লিখুন (/cancel):")
        return

    if data.startswith("wd_unit:"):
        unit = data.split(":", 1)[1]
        mstep = MEMBER_STEPS.get(uid)
        if not mstep or mstep.get("type") != "wd_amount":
            answer_cb(cb_id, "আবার Withdraw শুরু করুন।", True)
            return
        mstep["unit"] = unit
        answer_cb(cb_id)
        send_msg(chat_id, f"কত <b>{'টাকা (৳)' if unit == 'taka' else 'পয়সা'}</b> উইথড্র করবেন তা লিখুন (/cancel):")
        return

    if data.startswith("get_num:"):
        missing = get_missing_force_join(user["id"])
        if missing:
            answer_cb(cb_id, "⚠️ প্রথমে সব গ্রুপে জয়েন করুন!", True)
            send_force_join_prompt(chat_id, missing)
            return
        pid = data.split(":", 1)[1]
        list_cnt = get_effective_numbers_per_list()
        entries = assign_numbers_batch(pid, uid, list_cnt)
        if not entries:
            answer_cb(cb_id, "এই Platform-এ কোনো খালি নাম্বার নেই।", True)
            return
        plat = next((p for p in STORE["platforms"] if p["id"] == pid), None)
        text, markup = number_batch_card_payload(entries, plat["name"] if plat else pid, pid)
        answer_cb(cb_id, f"{len(entries)} টি নাম্বার দেওয়া হয়েছে!")
        send_msg(chat_id, text, markup)
        return

    if data.startswith("change_num:") or data.startswith("batch_chg:"):
        m = STORE["members"].get(uid)
        adm = is_admin(uid)
        if m and m.get("banned") and not adm:
            answer_cb(cb_id, "⛔ আপনার অ্যাকাউন্টটি ব্লক করা হয়েছে।", True)
            return
        if not adm and m:
            cooldown = max(0, int(STORE["settings"].get("changeCooldownSec", 0) or 0))
            if cooldown > 0 and m.get("lastChangeAt"):
                try:
                    last_dt = datetime.fromisoformat(m["lastChangeAt"])
                    elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds()
                    if elapsed < cooldown:
                        wait_s = max(1, int(cooldown - elapsed) + 1)
                        answer_cb(cb_id, f"⏳ অনুগ্রহ করে {wait_s} সেকেন্ড পর আবার নাম্বার চেঞ্জ করুন।", True)
                        return
                except Exception:
                    pass
            max_per_min = max(0, int(STORE["settings"].get("maxChangesPerMinute", 0) or 0))
            now_ts = time.time()
            recent_ts = [
                float(ts) for ts in (m.get("changeTimestamps") or [])
                if isinstance(ts, (int, float)) and (now_ts - float(ts)) < 60.0
            ]
            if max_per_min > 0 and len(recent_ts) >= max_per_min:
                m["changeTimestamps"] = recent_ts
                m["banned"] = True
                save_store(STORE)
                answer_cb(cb_id, f"⛔ আপনি ১ মিনিটে {max_per_min} বার চেঞ্জ করায় ব্লক হয়েছেন!", True)
                return

        flag_filter: Optional[str] = None
        if data.startswith("batch_chg:"):
            bkey = data.split(":", 1)[1]
            batch = ACTIVE_BATCHES.pop(bkey, None)
            if not batch:
                answer_cb(cb_id, "নতুন করে Get Number থেকে নাম্বার নিন।", True)
                return
            pid = batch["platformId"]
            flag_filter = batch.get("flagFilter")
            release_numbers_batch(batch["numberIds"], True)
        else:
            _, old_id, pid = data.split(":", 2)
            release_number(old_id, True)

        list_cnt = get_effective_numbers_per_list()
        nxt_entries = assign_numbers_batch(pid, uid, list_cnt, flag_filter)
        if not nxt_entries:
            answer_cb(cb_id, "এই Platform-এ নতুন নাম্বার খালি নেই।", True)
            return
        just_banned = False
        max_per_min = max(0, int(STORE["settings"].get("maxChangesPerMinute", 0) or 0))
        if m:
            now_ts = time.time()
            recent_ts = [
                float(ts) for ts in (m.get("changeTimestamps") or [])
                if isinstance(ts, (int, float)) and (now_ts - float(ts)) < 60.0
            ]
            recent_ts.append(now_ts)
            m["changeTimestamps"] = recent_ts
            m["changeCount"] = m.get("changeCount", 0) + 1
            m["lastChangeAt"] = now_iso()
            if not adm and max_per_min > 0 and len(recent_ts) >= max_per_min:
                m["banned"] = True
                just_banned = True
            save_store(STORE)
        plat = next((p for p in STORE["platforms"] if p["id"] == pid), None)
        new_text, new_markup = number_batch_card_payload(nxt_entries, plat["name"] if plat else pid, pid, flag_filter)
        if just_banned:
            answer_cb(cb_id, f"⛔ আপনি ১ মিনিটে {max_per_min} বার চেঞ্জ করায় ব্লক হয়েছেন!", True)
        else:
            answer_cb(cb_id, "🔄 নাম্বার পরিবর্তন হয়েছে!")
        # Edit IN PLACE so no new message appears below!
        try:
            edit_msg(chat_id, message_id, new_text, new_markup)
        except Exception:
            send_msg(chat_id, new_text, new_markup)
        return

    # ========== ADMIN CALLBACKS ==========
    if data.startswith("adm:"):
        if not is_admin(uid):
            answer_cb(cb_id, "⛔ Admin only.", True)
            return
        if data == "adm:home":
            answer_cb(cb_id)
            show_admin_panel(chat_id)
        elif data == "adm:platforms":
            answer_cb(cb_id)
            show_platforms_admin(chat_id)
        elif data == "adm:plat_add":
            ADMIN_STEPS[uid] = {"type": "add_platform"}
            answer_cb(cb_id)
            send_msg(chat_id, "নতুন Platform এর নাম ও CLI keyword কমা দিয়ে পাঠান (যেমন: <code>WhatsApp, whatsapp, wa</code>):")
        elif data.startswith("adm:plat_toggle:"):
            pid = data.split(":", 2)[2]
            p = next((x for x in STORE["platforms"] if x["id"] == pid), None)
            if p:
                p["active"] = not p.get("active", True)
                save_store(STORE)
            answer_cb(cb_id, "আপডেট হয়েছে।")
            show_platforms_admin(chat_id)
        elif data.startswith("adm:plat_del:"):
            pid = data.split(":", 2)[2]
            STORE["platforms"] = [p for p in STORE["platforms"] if p["id"] != pid]
            STORE["numbers"] = [n for n in STORE["numbers"] if n.get("platformId") != pid]
            save_store(STORE)
            answer_cb(cb_id, "ডিলিট হয়েছে।")
            show_platforms_admin(chat_id)
        elif data == "adm:del_plat_menu":
            answer_cb(cb_id)
            show_delete_options_menu(chat_id)
        elif data.startswith("adm:del_plat_do:"):
            pid = data.split(":", 2)[2]
            STORE["platforms"] = [p for p in STORE["platforms"] if p["id"] != pid]
            STORE["numbers"] = [n for n in STORE["numbers"] if n.get("platformId") != pid]
            save_store(STORE)
            answer_cb(cb_id, "অপশন ডিলিট হয়েছে!")
            show_delete_options_menu(chat_id)
        elif data.startswith("adm:plat_cfg:"):
            pid = data.split(":", 2)[2]
            answer_cb(cb_id)
            show_platform_config(chat_id, pid)
        elif data.startswith("adm:plat_rate_u:"):
            pid = data.split(":", 2)[2]
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "💰 এই অপশনের OTP রেট কোন ইউনিটে সেট করবেন?",
                {"reply_markup": {"inline_keyboard": [[{"text": "💰 টাকা (৳)", "callback_data": f"adm:plat_rate_v:{pid}:taka"}, {"text": "🪙 পয়সা", "callback_data": f"adm:plat_rate_v:{pid}:poisha"}], [{"text": "🔙 ফিরে যান", "callback_data": f"adm:plat_cfg:{pid}"}]]}},
            )
        elif data.startswith("adm:plat_rate_v:"):
            _, _, pid, unit = data.split(":", 3)
            ADMIN_STEPS[uid] = {"type": "set_plat_rate_amount", "platformId": pid, "unit": unit}
            answer_cb(cb_id)
            send_msg(chat_id, f"কত <b>{'টাকা (৳)' if unit == 'taka' else 'পয়সা'}</b> দিবেন? (/cancel):")
        elif data.startswith("adm:plat_lim_set:"):
            _, _, pid, lim_s = data.split(":", 3)
            lim = max(0, int(lim_s))
            p = next((x for x in STORE["platforms"] if x["id"] == pid), None)
            if p:
                p["maxNumbersPerMember"] = lim
                save_store(STORE)
            answer_cb(cb_id, f"লিমিট: {f'{lim} টি' if lim > 0 else 'Unlimited'}")
            show_platform_config(chat_id, pid)
        elif data.startswith("adm:plat_lim_custom:"):
            pid = data.split(":", 2)[2]
            ADMIN_STEPS[uid] = {"type": "set_plat_limit", "platformId": pid}
            answer_cb(cb_id)
            send_msg(chat_id, "প্রতি মেম্বার কয়টা নাম্বার নিতে পারবে? (যেমন: 1, 2, 3, 5 বা 0 = Unlimited):")
        elif data == "adm:add_nums":
            answer_cb(cb_id)
            rows = [[{"text": f"➕ {p['flag']} {p['name']}", "callback_data": f"adm:add_nums_plat:{p['id']}"}] for p in STORE["platforms"]]
            rows.append([{"text": "🔙 Back", "callback_data": "adm:home"}])
            send_msg(chat_id, "কোন Platform-এ <code>.txt</code> ফাইল বা নাম্বার যুক্ত করবেন?", {"reply_markup": {"inline_keyboard": rows}})
        elif data.startswith("adm:add_nums_plat:"):
            pid = data.split(":", 2)[2]
            answer_cb(cb_id)
            show_flag_picker(chat_id, pid, "text")
        elif data.startswith("adm:file_plat:"):
            pid = data.split(":", 2)[2]
            pending = PENDING_TXT_FILES.get(uid)
            if not pending:
                answer_cb(cb_id, "ফাইল পাওয়া যায়নি।", True)
                return
            answer_cb(cb_id, "অটো পতাকা সহ অ্যাড হচ্ছে...")
            try:
                commit_pending_file_to_option(chat_id, uid, pending, pid, True)
            except Exception as exc:
                send_msg(chat_id, f"❌ {esc(exc)}")
        elif data == "adm:file_new_plat":
            if uid not in PENDING_TXT_FILES:
                answer_cb(cb_id, "ফাইল পাওয়া যায়নি।", True)
                return
            ADMIN_STEPS[uid] = {"type": "file_new_platform"}
            answer_cb(cb_id)
            send_msg(chat_id, "✏️ <b>নতুন অপশন নাম লিখুন</b> (যেমন: <code>Facebook UK</code> বা <code>WhatsApp IT</code>):")
        elif data == "adm:file_cancel":
            PENDING_TXT_FILES.pop(uid, None)
            answer_cb(cb_id, "বাতিল।")
            show_admin_panel(chat_id)
        elif data.startswith("adm:f_flag:") or data.startswith("adm:t_flag:"):
            is_file = data.startswith("adm:f_flag:")
            _, _, pid, fcode = data.split(":", 3)
            override = None
            if fcode != "AUTO":
                for c, n, f in PRESET_FLAGS:
                    if c == fcode:
                        override = {"code": c, "name": n, "flag": f}
                        break
            if is_file:
                pending = PENDING_TXT_FILES.pop(uid, None)
                if not pending:
                    answer_cb(cb_id, "ফাইল পাওয়া যায়নি।", True)
                    return
                answer_cb(cb_id, "ইমপোর্ট হচ্ছে...")
                try:
                    raw = download_tg_file_text(pending["fileId"])
                    res = bulk_add_numbers(pid, raw, override)
                    plat = next((p for p in STORE["platforms"] if p["id"] == pid), None)
                    send_msg(chat_id, format_import_summary(plat["name"] if plat else pid, res, pending["fileName"]))
                except Exception as exc:
                    send_msg(chat_id, f"❌ {esc(exc)}")
            else:
                ADMIN_STEPS[uid] = {"type": "add_numbers", "platformId": pid, "country": override}
                answer_cb(cb_id)
                send_msg(chat_id, "এখন <code>.txt</code> ফাইল পাঠান অথবা নাম্বার পেস্ট করুন (/cancel):")
        elif data == "adm:export_menu":
            answer_cb(cb_id)
            rows = [[{"text": f"{p['flag']} {p['name']} (পতাকা সহ)", "callback_data": f"adm:exp:{p['id']}:1"}, {"text": "Plain", "callback_data": f"adm:exp:{p['id']}:0"}] for p in STORE["platforms"]]
            rows.append([{"text": "🔙 Back", "callback_data": "adm:home"}])
            send_msg(chat_id, "📤 কোন Platform এর available নাম্বার ডাউনলোড করবেন?", {"reply_markup": {"inline_keyboard": rows}})
        elif data.startswith("adm:exp:"):
            _, _, pid, wflag = data.split(":", 3)
            nums = [n for n in STORE["numbers"] if n.get("platformId") == pid and n.get("status") == "available"]
            if not nums:
                answer_cb(cb_id, "কোনো available নাম্বার নেই।", True)
                return
            answer_cb(cb_id, "ফাইল তৈরি হচ্ছে...")
            content = "\n".join(f"{n['flag']} +{n['number']}" if wflag == "1" else f"+{n['number']}" for n in nums)
            send_document_text(chat_id, f"{pid}.txt", content, f"📄 {len(nums)} available numbers")
        elif data == "adm:sync_panel":
            answer_cb(cb_id, "Sync হচ্ছে...")
            try:
                fetched, added = poll_panel_once(False)
                send_msg(chat_id, f"✅ <b>Panel Sync Done</b>\nFetched: {fetched} · New: {added}")
            except Exception as exc:
                send_msg(chat_id, f"❌ {esc(exc)}")
        elif data == "adm:set_usd_rate":
            ADMIN_STEPS[uid] = {"type": "set_usd_rate"}
            answer_cb(cb_id)
            send_msg(chat_id, "1 USD সমান কত টাকা (BDT)? (যেমন: 120):")
        elif data in ("adm:num_list_cfg", "adm:set_num_limit"):
            answer_cb(cb_id)
            cur = get_effective_numbers_per_list()
            send_msg(
                chat_id,
                f"📋 <b>নাম্বার লিস্ট সেট করুন</b>\n\nবর্তমানে প্রতিবার টাচ করলে <b>{cur} টি</b> নাম্বার একসাথে দেয়।\nনিচের বাটন থেকে সেট করুন:",
                {
                    "reply_markup": {
                        "inline_keyboard": [
                            [
                                {"text": "✅ 1 টি" if cur == 1 else "1 টি", "callback_data": "adm:num_list_set:1"},
                                {"text": "✅ 2 টি" if cur == 2 else "2 টি", "callback_data": "adm:num_list_set:2"},
                                {"text": "✅ 3 টি" if cur == 3 else "3 টি", "callback_data": "adm:num_list_set:3"},
                                {"text": "✅ 5 টি" if cur == 5 else "5 টি", "callback_data": "adm:num_list_set:5"},
                            ],
                            [
                                {"text": "✏️ Custom সংখ্যা", "callback_data": "adm:num_list_custom"},
                                {"text": "🔙 Back", "callback_data": "adm:home"},
                            ],
                        ]
                    }
                },
            )
        elif data.startswith("adm:num_list_set:"):
            cnt = min(20, max(1, int(data.split(":", 2)[2])))
            STORE["settings"]["numbersPerList"] = cnt
            save_store(STORE)
            answer_cb(cb_id, f"এখন প্রতিবারে {cnt} টি নাম্বার দিবে!")
            show_admin_panel(chat_id)
        elif data == "adm:num_list_custom":
            ADMIN_STEPS[uid] = {"type": "set_num_list_custom"}
            answer_cb(cb_id)
            send_msg(chat_id, "প্রতিবার টাচ করলে একসাথে কয়টি নাম্বার দিবে? (1–20):")
        elif data == "adm:emoji_menu":
            answer_cb(cb_id)
            emojis = STORE["settings"].get("customEmojiIds") or {}
            send_msg(
                chat_id,
                "🎭 <b>Custom Premium Emoji IDs</b>\n\n"
                f"📘 Facebook: <code>{esc(emojis.get('facebook') or 'Default')}</code>\n"
                f"💬 WhatsApp: <code>{esc(emojis.get('whatsapp') or 'Default')}</code>\n"
                f"📸 Instagram: <code>{esc(emojis.get('instagram') or 'Default')}</code>\n"
                f"✈️ Telegram: <code>{esc(emojis.get('telegram') or 'Default')}</code>\n\n"
                "Telegram Premium custom emoji ID সেট করলে গ্রুপ ওটিপিতে ওই লোগো দেখাবে (রিসেট করতে <code>off</code>):",
                {
                    "reply_markup": {
                        "inline_keyboard": [
                            [{"text": "📘 Facebook ID", "callback_data": "adm:emoji_set:facebook"}, {"text": "💬 WhatsApp ID", "callback_data": "adm:emoji_set:whatsapp"}],
                            [{"text": "📸 Instagram ID", "callback_data": "adm:emoji_set:instagram"}, {"text": "✈️ Telegram ID", "callback_data": "adm:emoji_set:telegram"}],
                            [{"text": "🔙 Back", "callback_data": "adm:home"}],
                        ]
                    }
                },
            )
        elif data.startswith("adm:emoji_set:"):
            s_key = data.split(":", 2)[2].lower()
            ADMIN_STEPS[uid] = {"type": "set_custom_emoji", "serviceKey": s_key}
            answer_cb(cb_id)
            send_msg(chat_id, f"🎭 <b>{esc(s_key.upper())}</b>-এর Telegram Premium custom emoji ID পাঠান (শুধু সংখ্যা, বন্ধ করতে <code>off</code>):")
        elif data in ("adm:set_min_chg_limit", "adm:set_chg_limit"):
            ADMIN_STEPS[uid] = {"type": "set_min_chg_limit"}
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "⏱ <b>১ মিনিটে কতবার নাম্বার চেঞ্জ করলে ব্লক হয়ে যাবে তা লিখুন:</b>\n\nযেমন: <code>10</code> বা <code>12</code>\n<i>বন্ধ করতে <code>0</code> লিখুন · বাতিল করতে <code>/cancel</code>।</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data == "adm:block_user":
            ADMIN_STEPS[uid] = {"type": "block_user"}
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "🚫 <b>যে মেম্বারকে ব্লক করবেন তার Telegram User ID দিন:</b>\n\nযেমন: <code>123456789</code>\n<i>বাতিল করতে <code>/cancel</code> লিখুন।</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data == "adm:unblock_user":
            ADMIN_STEPS[uid] = {"type": "unblock_user"}
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "✅ <b>যে মেম্বারকে আনব্লক করবেন তার Telegram User ID দিন:</b>\n\nযেমন: <code>123456789</code>\n<i>বাতিল করতে <code>/cancel</code> লিখুন।</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data == "adm:unblock_all":
            unblocked_ids: List[str] = []
            with DATA_LOCK:
                for mid, mobj in STORE["members"].items():
                    if mobj.get("banned"):
                        mobj["banned"] = False
                        mobj["changeTimestamps"] = []
                        mobj["changeCount"] = 0
                        mobj["spamStrikes"] = 0
                        unblocked_ids.append(str(mobj.get("id", mid)))
                if unblocked_ids:
                    save_store(STORE)
            if not unblocked_ids:
                answer_cb(cb_id, "কোনো ব্লক করা মেম্বার নেই।", True)
            else:
                answer_cb(cb_id, f"✅ {len(unblocked_ids)} জনকে আনব্লক করা হয়েছে!")
                send_msg(
                    chat_id,
                    f"✅ <b>ALL আনব্লক সফল হয়েছে!</b>\nমোট <b>{len(unblocked_ids)}</b> জন মেম্বারকে একসাথে আনব্লক করা হয়েছে।",
                )
                def _notify_unblocked(ids: List[str]) -> None:
                    for rid in ids:
                        try:
                            send_msg(rid, "✅ আপনার অ্যাকাউন্টটি আনব্লক করা হয়েছে! এখন থেকে আবার বট ব্যবহার করতে পারবেন।", {"reply_markup": member_keyboard(rid)})
                        except Exception:
                            pass
                        time.sleep(0.05)
                threading.Thread(target=_notify_unblocked, args=(unblocked_ids,), daemon=True).start()
            show_admin_panel(chat_id)
        elif data == "adm:toggle_anti_ad":
            cur = bool(STORE["settings"].get("antiAdGuardEnabled", True))
            STORE["settings"]["antiAdGuardEnabled"] = not cur
            save_store(STORE)
            state_lbl = "ON" if not cur else "OFF"
            answer_cb(cb_id, f"🛡 Anti-Ad এখন {state_lbl}")
            show_admin_panel(chat_id)
        elif data == "adm:set_chg_cool":
            ADMIN_STEPS[uid] = {"type": "set_chg_cool"}
            answer_cb(cb_id)
            send_msg(chat_id, "কত সেকেন্ড পর আবার নাম্বার চেঞ্জ দিতে পারবে? (0 = বন্ধ):")
        elif data == "adm:fj_menu":
            answer_cb(cb_id)
            links = STORE["settings"].get("forceJoinLinks") or []
            rows = [[{"text": f"📢 {x.get('label') or x['chatId']}", "url": x["url"]}, {"text": "🗑 Delete", "callback_data": f"adm:fj_del:{x['id']}"}] for x in links]
            rows.append([{"text": "➕ নতুন গ্রুপ/চ্যানেল যোগ করুন", "callback_data": "adm:fj_add"}])
            rows.append([{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}])
            send_msg(chat_id, f"🔐 <b>Force Join ম্যানেজমেন্ট ({len(links)})</b>", {"reply_markup": {"inline_keyboard": rows}})
        elif data == "adm:fj_add":
            ADMIN_STEPS[uid] = {"type": "add_fj"}
            answer_cb(cb_id)
            send_msg(chat_id, "গ্রুপ/চ্যানেলের লিঙ্ক পাঠান:\n• <code>@username</code>\n• <code>https://t.me/channel</code>\n• প্রাইভেট: <code>-100xxxx | https://t.me/+inviteLink</code>")
        elif data.startswith("adm:fj_del:"):
            fj_id = data.split(":", 2)[2]
            STORE["settings"]["forceJoinLinks"] = [x for x in STORE["settings"].get("forceJoinLinks", []) if x.get("id") != fj_id]
            save_store(STORE)
            answer_cb(cb_id, "ডিলিট হয়েছে।")
            handle_callback({"id": cb_id, "message": msg, "from": user, "data": "adm:fj_menu"})
        elif data.startswith("adm:unit:"):
            target = data.split(":", 2)[2]
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "কোন ইউনিটে মান সেট করবেন তা সিলেক্ট করুন:",
                {"reply_markup": {"inline_keyboard": [[{"text": "💰 টাকা (৳)", "callback_data": f"adm:val:{target}:taka"}, {"text": "🪙 পয়সা", "callback_data": f"adm:val:{target}:poisha"}], [{"text": "🔙 ফিরে যান", "callback_data": "adm:home"}]]}},
            )
        elif data.startswith("adm:val:"):
            _, _, target, unit = data.split(":", 3)
            answer_cb(cb_id)
            if target in ("bal_add", "bal_sub"):
                ADMIN_STEPS[uid] = {"type": "bal_uid", "target": target, "unit": unit}
                send_msg(chat_id, "মেম্বারের numeric Telegram User ID দিন:")
            else:
                ADMIN_STEPS[uid] = {"type": "set_val", "target": target, "unit": unit}
                send_msg(chat_id, f"কত <b>{'টাকা (৳)' if unit == 'taka' else 'পয়সা'}</b> সেট করবেন তা লিখুন:")
        elif data == "adm:withdraws":
            answer_cb(cb_id)
            pending = [w for w in STORE["withdrawRequests"] if w.get("status") == "pending"][:10]
            if not pending:
                send_msg(chat_id, "কোনো পেন্ডিং উইথড্র রিকোয়েস্ট নেই।")
                return
            for w in pending:
                send_msg(
                    chat_id,
                    f"💸 <b>#{w['id']}</b>\nID: <code>{w['userId']}</code>\n{w['method']}: <code>{esc(w['account'])}</code>\n💰 {format_taka_poisha(w['amountPoisha'])}",
                    {"reply_markup": {"inline_keyboard": [[{"text": "✅ Approve", "callback_data": f"adm:wd_ok:{w['id']}"}, {"text": "❌ Reject", "callback_data": f"adm:wd_no:{w['id']}"}]]}},
                )
        elif data.startswith("adm:wd_ok:") or data.startswith("adm:wd_no:"):
            ok = data.startswith("adm:wd_ok:")
            req_id = data.split(":", 2)[2]
            req = next((w for w in STORE["withdrawRequests"] if w["id"] == req_id and w["status"] == "pending"), None)
            if not req:
                answer_cb(cb_id, "পাওয়া যায়নি।", True)
                return
            req["status"] = "approved" if ok else "rejected"
            if not ok and req["userId"] in STORE["members"]:
                STORE["members"][req["userId"]]["balancePoisha"] += req["amountPoisha"]
            save_store(STORE)
            answer_cb(cb_id, "Approved!" if ok else "Rejected & Refunded!")
            try:
                note = f"✅ উইথড্র সফল: {format_taka_poisha(req['amountPoisha'])}" if ok else f"❌ উইথড্র বাতিল, রিফান্ড হয়েছে: {format_taka_poisha(req['amountPoisha'])}"
                send_msg(req["userId"], note)
            except Exception:
                pass
        elif data == "adm:bal_export":
            answer_cb(cb_id, "ব্যালেন্স ফাইল তৈরি হচ্ছে...")
            backup = export_balances_backup()
            send_document_text(
                chat_id,
                "balances_backup.json",
                json.dumps(backup, ensure_ascii=False, indent=2),
                f"💾 <b>ব্যালেন্স ব্যাকআপ</b>\nমোট মেম্বার: {len(backup['members'])}",
                mime="application/json",
            )
        elif data == "adm:admins_menu":
            answer_cb(cb_id)
            show_admins_admin_menu(chat_id, uid)
        elif data == "adm:admin_add":
            ADMIN_STEPS[uid] = {"type": "add_admin"}
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "👑 <b>নতুন এডমিনের Telegram User ID লিখুন:</b>\n\nযেমন: <code>123456789</code>\n<i>ID জানতে ওই ব্যক্তিকে এই বটে <code>/id</code> লিখতে বলুন। বাতিল করতে <code>/cancel</code>।</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data.startswith("adm:admin_del:"):
            rem_id = data.split(":", 2)[2].strip()
            env_set = {str(x).strip() for x in ENV_ADMIN_IDS}
            cur_admins = [str(x).strip() for x in (STORE["settings"].get("adminIds") or []) if str(x).strip()]
            if rem_id in env_set:
                answer_cb(cb_id, "⚠️ Main এডমিন রিমুভ করা যাবে না!", True)
                return
            if rem_id == uid:
                answer_cb(cb_id, "⚠️ নিজেকে রিমুভ করা যাবে না!", True)
                return
            if len(cur_admins) <= 1:
                answer_cb(cb_id, "⚠️ অন্তত ১ জন এডমিন থাকতে হবে!", True)
                return
            if rem_id in cur_admins:
                with DATA_LOCK:
                    STORE["settings"]["adminIds"] = [x for x in cur_admins if x != rem_id]
                    save_store(STORE)
                answer_cb(cb_id, f"এডমিন {rem_id} রিমুভ হয়েছে!")
                try:
                    send_msg(rem_id, "ℹ️ আপনাকে এই বটের এডমিন তালিকা থেকে সরানো হয়েছে।", {"reply_markup": member_keyboard(rem_id)})
                except Exception:
                    pass
            else:
                answer_cb(cb_id, "ID পাওয়া যায়নি।", True)
            show_admins_admin_menu(chat_id, uid)
        elif data == "adm:method_menu":
            answer_cb(cb_id)
            show_method_admin_menu(chat_id)
        elif data == "adm:method_set":
            ADMIN_STEPS[uid] = {"type": "set_method"}
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "📚 <b>নতুন মেথড পাঠান:</b>\n\nযেকোনো <b>লেখা, ভিডিও, ছবি অথবা ফাইল/APK</b> পাঠান — সেটি সরাসরি সেভ হয়ে যাবে।\n<i>বাতিল করতে <code>/cancel</code> লিখুন।</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data == "adm:method_preview":
            answer_cb(cb_id)
            try:
                send_saved_method(chat_id)
            except Exception as exc:
                send_msg(chat_id, f"❌ প্রিভিউ ব্যর্থ: {esc(exc)}")
        elif data == "adm:method_clear":
            STORE["settings"]["methodMedia"] = None
            STORE["settings"]["methodText"] = default_store()["settings"]["methodText"]
            save_store(STORE)
            answer_cb(cb_id, "মেথড রিসেট হয়েছে!")
            show_method_admin_menu(chat_id)
        elif data == "adm:broadcast_menu":
            answer_cb(cb_id)
            show_broadcast_menu(chat_id)
        elif data.startswith("adm:bc_start:"):
            target = data.split(":", 2)[2]
            target = "group" if target == "group" else "all"
            ADMIN_STEPS[uid] = {"type": "broadcast", "target": target}
            answer_cb(cb_id)
            tgt_label = "গ্রুপে (Group)" if target == "group" else "সব মেম্বারের কাছে (All)"
            send_msg(
                chat_id,
                f"📢 <b>{tgt_label} Broadcast পাঠাতে এখন মেসেজ দিন:</b>\n\nযেকোনো লেখা, <b>APK/ফাইল</b>, ভিডিও বা ছবি (অন্য কারো কাছ থেকে ফরওয়ার্ড করলেও) পাঠান।\n<i>বট নিজে শেয়ার করছে এমনভাবে যাবে — কোনো Forward ট্যাগ থাকবে না!</i>",
                {"reply_markup": {"inline_keyboard": [[{"text": "❌ বাতিল", "callback_data": "adm:step_cancel"}]]}},
            )
        elif data == "adm:step_cancel":
            ADMIN_STEPS.pop(uid, None)
            answer_cb(cb_id, "বাতিল হয়েছে।")
            show_admin_panel(chat_id)
        elif data == "adm:lb_menu":
            answer_cb(cb_id)
            show_leaderboard_admin(chat_id)
        elif data.startswith("adm:lb_rm:"):
            target_uid = data.split(":", 2)[2].strip()
            with DATA_LOCK:
                hidden = list(STORE["settings"].get("leaderboardHiddenIds") or [])
                if target_uid and target_uid not in hidden:
                    hidden.append(target_uid)
                STORE["settings"]["leaderboardHiddenIds"] = hidden
                save_store(STORE)
            answer_cb(cb_id, f"ID {target_uid} লিডারবোর্ড থেকে ডিলিট হয়েছে!")
            show_leaderboard_admin(chat_id)
        elif data == "adm:lb_clear_confirm":
            answer_cb(cb_id)
            send_msg(
                chat_id,
                "⚠️ <b>পুরো লিডারবোর্ড ডিলিট (রিসেট) করবেন?</b>\n\nএতে সবার লিডারবোর্ড OTP কাউন্ট <b>0</b> হয়ে যাবে।\n<i>চিন্তা করবেন না — কারও টাকা/ব্যালেন্স কাটবে না।</i>",
                {
                    "reply_markup": {
                        "inline_keyboard": [
                            [
                                {"text": "✅ হ্যাঁ, ডিলিট করুন", "callback_data": "adm:lb_clear_do"},
                                {"text": "❌ না, ফিরে যান", "callback_data": "adm:lb_menu"},
                            ]
                        ]
                    }
                },
            )
        elif data == "adm:lb_clear_do":
            with DATA_LOCK:
                for m in STORE["members"].values():
                    m["otpCount"] = 0
                STORE["settings"]["leaderboardHiddenIds"] = []
                save_store(STORE)
            answer_cb(cb_id, "পুরো লিডারবোর্ড ডিলিট (রিসেট) হয়েছে!")
            show_leaderboard_admin(chat_id)
        elif data == "adm:lb_restore_hidden":
            with DATA_LOCK:
                STORE["settings"]["leaderboardHiddenIds"] = []
                save_store(STORE)
            answer_cb(cb_id, "বাদ দেওয়া আইডিগুলো ফিরিয়ে আনা হয়েছে!")
            show_leaderboard_admin(chat_id)
        elif data == "adm:wd_schedule_menu":
            answer_cb(cb_id)
            show_withdraw_schedule_menu(chat_id)
        elif data.startswith("adm:wd_sch_set:"):
            key = data.split(":", 2)[2]
            presets = {
                "friday": "প্রতি শুক্রবার",
                "sunday": "প্রতি রবিবার",
                "daily": "প্রতিদিন রাত ৯টা",
            }
            val = presets.get(key, "")
            STORE["settings"]["withdrawScheduleText"] = val
            save_store(STORE)
            answer_cb(cb_id, f"সেট হয়েছে: {val}")
            show_withdraw_schedule_menu(chat_id)
        elif data == "adm:wd_sch_custom":
            ADMIN_STEPS[uid] = {"type": "set_wd_schedule"}
            answer_cb(cb_id)
            send_msg(chat_id, "📅 <b>টাকা কবে উত্তোলন দিবেন তা লিখুন</b> (যেমন: <code>প্রতি শুক্রবার রাত ৮টা</code> বা <code>৩০ ডিসেম্বর টাকা দেওয়া হবে</code>):\n<i>মুছে ফেলতে <code>off</code> লিখুন, বাতিল করতে <code>/cancel</code>।</i>")
        elif data == "adm:wd_sch_clear":
            STORE["settings"]["withdrawScheduleText"] = ""
            save_store(STORE)
            answer_cb(cb_id, "উইথড্র সময় মুছে ফেলা হয়েছে!")
            show_withdraw_schedule_menu(chat_id)
        elif data == "adm:bal_import":
            ADMIN_STEPS[uid] = {"type": "upload_balances"}
            answer_cb(cb_id)
            send_msg(chat_id, "📤 আগের ডাউনলোড করা <code>balances_backup.json</code> ফাইলটি এখানে পাঠান (অথবা <code>userId,poisha</code> ফরম্যাটের <code>.txt</code> ফাইল):")

def main() -> None:
    global BOT_USERNAME
    if not TELEGRAM_BOT_TOKEN:
        print("ERROR: TELEGRAM_BOT_TOKEN is missing. Set it in environment / .env.")
        return
    try:
        me = tg_call("getMe", timeout=15)
        BOT_USERNAME = me.get("username")
        print(f"Bot started as @{BOT_USERNAME}")
    except Exception as exc:
        print(f"Failed getMe: {exc}")

    threading.Thread(target=panel_poller_loop, daemon=True).start()
    offset = 0
    while True:
        try:
            updates = tg_call("getUpdates", {"timeout": 25, "offset": offset, "allowed_updates": ["message", "callback_query"]}, timeout=35)
            for upd in updates or []:
                offset = max(offset, int(upd["update_id"]) + 1)
                if "message" in upd:
                    m = upd["message"]
                    if "document" in m:
                        handle_document(m)
                    elif any(k in m for k in ("video", "photo", "animation", "audio", "voice")):
                        handle_media_message(m)
                    elif "text" in m:
                        handle_message(m)
                elif "callback_query" in upd:
                    handle_callback(upd["callback_query"])
        except KeyboardInterrupt:
            print("Stopping bot...")
            break
        except Exception as exc:
            print(f"Polling error: {exc}")
            time.sleep(3)

if __name__ == "__main__":
    main()
