import hashlib
import html
import io
import json
import os
import random
import re
import shutil
import sys
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse
from xml.sax.saxutils import escape as xml_escape
import requests
from requests.adapters import HTTPAdapter
from telebot import TeleBot, types

# ==================== [ কনফিগারেশন অপশন ] ====================
BOT_TOKEN = "8986239515:AAEy6bM2ghAaI_s3IilaTs05Mp2HLgAPsP0"      # আপনার বটের টোকেন
CHAT_ID   = "-1003977127592"                                        # গ্রুপ ইউজারনেম বা আইডি
ADMIN_IDS = [8275537899, 8997547839]                               # অ্যাডমিনদের Telegram User ID

# ── UniversalP (universalp.cc) ১০০% ডেলিভারি ও কপি সিস্টেম সেটিংস ──
UNIVERSALP_TOKEN                  = "9vxkdJg7DFifGY85XLPxE9vowztcjgZA4_CV_y7XE4M"
UNIVERSALP_URL                    = "https://universalp.cc/crapi/viewstats"
UNIVERSALP_RECORDS                = 50
UNIVERSALP_RECOVERY_RECORDS       = 100   # অন্য জায়গায় একই টোকেন চললে 429 রিকভারির সময় মিস না হতে ১০০ রেকর্ড নেবে
UNIVERSALP_MIN_INTERVAL           = 5.4   # API রেট-লিমিট 5s; 0.4s+ সেফটি গ্যাপ + অ্যান্টি-ফেজ জিটার
UNIVERSALP_429_MAX_RETRIES        = 2     # অন্য বট/স্ক্রিপ্ট একই টোকেন হিট করে 429 দিলে স্বয়ংক্রিয় স্মার্ট রিট্রাই
UNIVERSALP_SEND_TODAY_ON_START    = False # বট অফ থেকে অন করলে আগের পুরোনো কোনো OTP গ্রুপে বা বটে যাবে না (শুধু নতুন OTP যাবে)
UNIVERSALP_ADMIN_INBOX_COPY       = False # নাম্বার না নিয়ে কারো (এডমিন হলেও না) ইনবক্সে অটো OTP যাবে না
GET_NUMBER_BOT_URL                = "https://t.me/new_1_otp_bot"  # ওটিপি গ্রুপের Get Number বাটনের লিংক
OTP_TEST_PER_PANEL                = 15    # এডমিনের OTP Test বাটনে প্রতি প্যানেল থেকে ১০-২০ (১৫) টি OTP গ্রুপে যাবে

# ── প্যানেল প্রিসেট টেমপ্লেট (এডমিন প্যানেল থেকে শুধু API দিয়েই নতুন প্যানেল অ্যাড করার জন্য) ──
PANEL_PRESETS = {
    "nexor": {
        "label": "Nexor IPRN",
        "url": "https://nexor-iprn.com/api/sms/viewstats",
        "default_params": {"records": 30, "format": "json"},
        "dynamic_dates": False
    },
    "crapi": {
        "label": "CRAPI Server",
        "url": "http://169.58.161.181/crapi/viewstats",
        "default_params": {"records": 50},
        "dynamic_dates": False
    },
    "lamix": {
        "label": "LAMIX Panel",
        "url": "https://panel.lamix.org/api/v1/messages",
        "default_params": {"records": 10, "limit": 10},
        "dynamic_dates": False
    },
    "sharksms": {
        "label": "SharkSMS Panel",
        "url": "https://sharksms.org/api/v1/messages",
        "default_params": {"records": 10, "limit": 10},
        "dynamic_dates": False
    },
    "renosms": {
        "label": "RenoSMS Panel",
        "url": "https://renosms.com/api/v1/messages",
        "default_params": {"records": 50, "limit": 50},
        "dynamic_dates": False
    },
    "rezsms": {
        "label": "RezSMS Panel",
        "url": "https://rezsms.org/api/cdr.php",
        "default_params": {},
        "dynamic_dates": True
    },
    "pms": {
        "label": "PMS REST Panel",
        "url": "http://13.140.200.40:21100/api/rest/messages",
        "default_params": {"since_id": 0},
        "dynamic_dates": False,
        "date_mode": "from_to",
        "track_since_id": True
    },
    "ivasms": {
        "label": "iVAS SMS Panel",
        "url": "https://www.ivasms.com/api/v1/messages",
        "default_params": {"per_page": 200},
        "auth_mode": "bearer",
        "date_mode": "ivas_utc",
        "min_poll_interval": 6.5,
        "dynamic_dates": False
    },
    "thirdwave": {
        "label": "ThirdWave Panel",
        "url": "https://thirdwave.im/api/v1/traffic",
        "default_params": {"limit": 20},
        "token_param": "api_key",
        "min_poll_interval": 2.1,
        "dynamic_dates": False
    },
    "cniprn": {
        "label": "CNIPRN Panel",
        "url": "https://cniprn.cc/api/messages/cdr",
        "default_params": {"limit": 100},
        "min_poll_interval": 0.10,
        "max_in_flight": 3,
        "dynamic_dates": False
    },
    "imssms": {
        "label": "IMS SMS Panel",
        "url": "https://imssms.org/api/v1/messages",
        "default_params": {"records": 10, "limit": 10},
        "dynamic_dates": False
    },
    "rsayel": {
        "label": "Rsayel Panel",
        "url": "https://rsayel.org/api/v1/messages",
        "default_params": {"records": 10, "limit": 10},
        "dynamic_dates": False
    },
    "universalp": {
        "label": "UniversalP Panel",
        "url": UNIVERSALP_URL,
        "default_params": {"records": UNIVERSALP_RECORDS},
        "min_poll_interval": UNIVERSALP_MIN_INTERVAL,
        "dynamic_dates": False
    },
    "custom": {
        "label": "Custom Panel",
        "url": "",
        "default_params": {"records": 30},
        "dynamic_dates": False
    }
}

# ── ডিফল্ট মাল্টি-প্যানেল কনফিগারেশন (প্রথমবার চালু হলে panels.json-এ সেভ হয়) ──
DEFAULT_PANELS = [
    {
        "id": "crapi",
        "type": "crapi",
        "name": "CRAPI Server",
        "url": "http://169.58.161.181/crapi/viewstats",
        "params": {
            "token": "9vxkdJg7DFifGY85XLPxE9vowztcjgZA4_CV_y7XE4M",
            "records": 50
        },
        "min_poll_interval": 5.8,
        "enabled": False
    },
    {
        "id": "nexor",
        "type": "nexor",
        "name": "Nexor IPRN #1",
        "url": "https://nexor-iprn.com/api/sms/viewstats",
        "params": {
            "token": "BZZoY3nwiuAD8rffOAs8fLPCkA0WpcxwC47808cJ3ccNpTEr",
            "records": 30,
            "format": "json"
        },
        "enabled": True
    },
    {
        "id": "nexor_2",
        "type": "nexor",
        "name": "Nexor IPRN #2",
        "url": "https://nexor-iprn.com/api/sms/viewstats",
        "params": {
            "token": "ycJzwNLhIe5tjY47ApojODjwdZC9uIefhspuKikIbHpTr9cn",
            "records": 30,
            "format": "json"
        },
        "enabled": True
    },
    {
        "id": "lamix",
        "type": "lamix",
        "name": "LAMIX Panel",
        "url": "https://panel.lamix.org/api/v1/messages",
        "params": {
            "token": "vhkh04wO4CCgAE4dHUKhR-CSnohWtbMOR1NZY0gTbfY",
            "records": 10,
            "limit": 10
        },
        "enabled": True
    },
    {
        "id": "sharksms",
        "type": "sharksms",
        "name": "SharkSMS Panel",
        "url": "https://sharksms.org/api/v1/messages",
        "params": {
            "token": "y_2UO3GscWjzckpFfUAalSU4aIAuxsZFbFeuzc0wTq4",
            "records": 10,
            "limit": 10
        },
        "enabled": True
    },
    {
        "id": "rezsms",
        "type": "rezsms",
        "name": "RezSMS Panel",
        "url": "https://rezsms.org/api/cdr.php",
        "params": {
            "token": "f87634ee92441ec3d4050f5fec481a29b0abbc688b36de9af82baed91731a963"
        },
        "dynamic_dates": True,
        "enabled": True
    },
    {
        "id": "pms_rest",
        "type": "pms",
        "name": "PMS REST Panel",
        "url": "http://13.140.200.40:21100/api/rest/messages",
        "params": {
            "token": "pms_4911e5bd124493eaa96181db5123dc74aee893cb",
            "since_id": 0
        },
        "date_mode": "from_to",
        "track_since_id": True,
        "enabled": True
    },
    {
        "id": "renosms",
        "type": "renosms",
        "name": "RenoSMS Panel",
        "url": "https://renosms.com/api/v1/messages",
        "params": {
            "token": "reno-user-4lv1127itsdajzhwq5ex",
            "records": 50,
            "limit": 50
        },
        "enabled": True
    },
    {
        "id": "ivasms",
        "type": "ivasms",
        "name": "iVAS SMS Panel",
        "url": "https://www.ivasms.com/api/v1/messages",
        "params": {
            "token": "sk_live_JFYDmjsoJbcB71ZoRDMtf5sByt0KS9AlgRbRtoOj",
            "per_page": 200
        },
        "auth_mode": "bearer",
        "date_mode": "ivas_utc",
        "min_poll_interval": 6.5,
        "enabled": True
    },
    {
        "id": "thirdwave",
        "type": "thirdwave",
        "name": "ThirdWave Panel",
        "url": "https://thirdwave.im/api/v1/traffic",
        "params": {
            "api_key": "tw_2QEQ0HgYI4VL-dv90dCKDa2aMmYasjmsMuDEyc1-OEQ",
            "limit": 20
        },
        "token_param": "api_key",
        "min_poll_interval": 2.1,
        "enabled": True
    },
    {
        "id": "cniprn",
        "type": "cniprn",
        "name": "CNIPRN Panel",
        "url": "https://cniprn.cc/api/messages/cdr",
        "params": {
            "token": "CN-MH7SPBSG",
            "limit": 100
        },
        "min_poll_interval": 0.10,
        "max_in_flight": 3,
        "enabled": True
    },
    {
        "id": "imssms",
        "type": "imssms",
        "name": "IMS SMS Panel",
        "url": "https://imssms.org/api/v1/messages",
        "params": {
            "token": "wZlJdia-FEVLL9J3oy8q7IGQVmRfEoAVuyVvspi7tM4",
            "records": 10,
            "limit": 10
        },
        "enabled": True
    },
    {
        "id": "rsayel",
        "type": "rsayel",
        "name": "Rsayel Panel",
        "url": "https://rsayel.org/api/v1/messages",
        "params": {
            "token": "EPp0k_RZuEGqZ8dl7vJ0FvigC-13rXCUPshO8h23fdQ",
            "records": 10,
            "limit": 10
        },
        "enabled": True
    },
    {
        "id": "universalp",
        "type": "universalp",
        "name": "UniversalP Panel",
        "url": UNIVERSALP_URL,
        "params": {
            "token": UNIVERSALP_TOKEN,
            "records": UNIVERSALP_RECORDS
        },
        "min_poll_interval": UNIVERSALP_MIN_INTERVAL,
        "enabled": True
    }
]

PANELS_FILE        = "panels.json"
PANEL_CURSORS_FILE = "panel_cursors.json"
SEEN_FILE          = "seen.json"
ASSIGN_FILE        = "assignments.json"            # সিরিয়াল নাম্বারের অ্যাসাইনমেন্ট
FILE_ASSIGN_FILE   = "file_assignments.json"       # ফাইল নাম্বারের অ্যাসাইনমেন্ট (শুধু লাস্ট ফাইল)
FILE_REQUESTS_FILE = "file_requests.json"          # অটো ফাইল রিকোয়েস্ট ট্র্যাকিং
MIN_OTP_6_FILE     = "min_otp_6_users.json"        # যেসব ইউজার শুধু ৬+ সংখ্যার OTP পাবে
NO_IG_USERS_FILE   = "no_ig_users.json"            # যেসব ইউজারের ইনবক্সে Instagram OTP যাবে না
CONFIG_FILE        = "config.json"
BLOCKED_FILE       = "blocked_users.json"
USERS_FILE         = "users.json"
STATS_FILE         = "stats.json"
REPORTS_FILE       = "reports.json"
OTP_NUMS_FILE      = "otp_received_numbers.json"   # ওটিপি আসা নম্বর সেভ রাখার ডাটাবেজ
SENT_NUM_SERVICE_FILE = "sent_number_services.json" # এক নাম্বারে প্রতি সার্ভিসে সর্বোচ্চ ১টি OTP ট্র্যাকিং
PHONE_PLATFORM_FILE = "phone_platforms.json"       # নম্বর <-> অপশন/প্ল্যাটফর্ম ম্যাপিং
MY_OTP_FILE        = "my_otp_records.json"         # ইউজারভিত্তিক My OTP রেকর্ড
SUPPORT_FILE       = "support_ids.json"
BULK_ADMINS_FILE   = "bulk_admins.json"
HIDDEN_OPTIONS_FILE = "hidden_options.json"
VERIFY_CHATS_FILE  = "verify_chats.json"
BALANCES_FILE      = "balances.json"             # ইউজার ব্যালেন্স (পূর্ণসংখ্যা পয়সায়)
REFERRALS_FILE     = "referrals.json"            # রেফার ম্যাপিং ও পরিসংখ্যান
WITHDRAWS_FILE     = "withdraw_requests.json"    # বিকাশ/রকেট/নগদ/বাইনান্স উইথড্র রিকোয়েস্ট
OPTION_RATES_FILE  = "option_rates.json"         # প্রতিটি অপশন/সার্ভিসের পয়সা বা টাকা রেট
CUSTOM_EMOJIS_FILE = "custom_emojis.json"        # Telegram Premium Custom Emoji IDs (Facebook, WhatsApp, Instagram, Telegram)

DATA_BACKUP_FILES = [
    PANELS_FILE, PANEL_CURSORS_FILE, CONFIG_FILE, USERS_FILE, STATS_FILE,
    BLOCKED_FILE, ASSIGN_FILE, FILE_ASSIGN_FILE, FILE_REQUESTS_FILE,
    MIN_OTP_6_FILE, NO_IG_USERS_FILE, PHONE_PLATFORM_FILE, MY_OTP_FILE,
    REPORTS_FILE, OTP_NUMS_FILE, SENT_NUM_SERVICE_FILE, SUPPORT_FILE,
    BULK_ADMINS_FILE, HIDDEN_OPTIONS_FILE, VERIFY_CHATS_FILE, BALANCES_FILE,
    REFERRALS_FILE, WITHDRAWS_FILE, OPTION_RATES_FILE, CUSTOM_EMOJIS_FILE,
]

DATA_BACKUP_EXPECTED_TYPES = {
    PANELS_FILE: list,
    PANEL_CURSORS_FILE: dict,
    CONFIG_FILE: dict,
    USERS_FILE: dict,
    STATS_FILE: dict,
    BLOCKED_FILE: list,
    ASSIGN_FILE: dict,
    FILE_ASSIGN_FILE: dict,
    FILE_REQUESTS_FILE: dict,
    MIN_OTP_6_FILE: list,
    NO_IG_USERS_FILE: list,
    PHONE_PLATFORM_FILE: dict,
    MY_OTP_FILE: dict,
    REPORTS_FILE: dict,
    OTP_NUMS_FILE: (list, dict),
    SENT_NUM_SERVICE_FILE: dict,
    SUPPORT_FILE: list,
    BULK_ADMINS_FILE: list,
    HIDDEN_OPTIONS_FILE: list,
    VERIFY_CHATS_FILE: list,
    BALANCES_FILE: dict,
    REFERRALS_FILE: dict,
    WITHDRAWS_FILE: dict,
    OPTION_RATES_FILE: dict,
    CUSTOM_EMOJIS_FILE: dict,
}

NUMBERS_DIR        = "numbers"
POLL_INTERVAL      = 0.25  # আল্ট্রা-ফাস্ট পোলিং ইন্টারভ্যাল (সেকেন্ড) - রেট লিমিটেড প্যানেল নিজের min_poll_interval ব্যবহার করে
# ==============================================================

bot = TeleBot(BOT_TOKEN)

if not os.path.exists(NUMBERS_DIR):
    os.makedirs(NUMBERS_DIR)

PANELS_LOCK       = threading.RLock()
CURSORS_LOCK      = threading.RLock()
SEEN_LOCK         = threading.RLock()
BACKOFF_LOCK      = threading.RLock()
ASSIGN_LOCK       = threading.RLock()
FILE_ASSIGN_LOCK  = threading.RLock()
REQUESTS_LOCK     = threading.RLock()
MIN_OTP_6_LOCK    = threading.RLock()
NO_IG_LOCK        = threading.RLock()
CONFIG_LOCK       = threading.RLock()
PLATFORM_MAP_LOCK = threading.RLock()
MY_OTP_LOCK       = threading.RLock()
STATS_LOCK        = threading.RLock()
NUMBERS_POOL_LOCK = threading.RLock()
SENT_SERVICE_LOCK = threading.RLock()
OTP_NUMS_LOCK     = threading.RLock()
BULK_ADMINS_LOCK  = threading.RLock()
HIDDEN_OPTIONS_LOCK = threading.RLock()
BLOCKED_LOCK      = threading.RLock()
USERS_LOCK        = threading.RLock()
WALLET_LOCK       = threading.RLock()
REFERRAL_LOCK     = threading.RLock()
WITHDRAW_LOCK     = threading.RLock()
RATES_LOCK        = threading.RLock()
CUSTOM_EMOJI_LOCK = threading.RLock()
_custom_emojis_cache = None
_custom_emojis_mtime = None

admin_states = {}
user_states = {}          # {user_id: {"step": ..., ...}} (উইথড্র ফ্লোর জন্য)
_BOT_USERNAME_CACHE = None
admin_impersonation = {}  # {admin_user_id: target_user_id}
user_change_tracker = {}  # {user_id: [timestamp1, timestamp2, ...]}
panel_health = {}         # {panel_id: {"name": str, "ok": bool, "count": int, "error": str, "checked_at": str}}
panel_backoff = {}        # {panel_id: unix_timestamp_until}
token_backoff = {}        # {token_hash: unix_timestamp_until} — একই টোকেনের ডুপ্লিকেট প্যানেলে 429 সংঘর্ষ ঠেকাতে
token_reserved_by = {}    # {token_hash: panel_id} — প্রি-ফ্লাইট রিজার্ভেশন মালিক ট্র্যাক করতে
token_manual_priority = {} # {token_hash: expire_unix_ts} — Panel আজকের রেকর্ড/Test চলাকালে অটো-পোলিং থামিয়ে রাখতে
token_last_req_at = {}    # {token_hash: unix_ts} — শেষ রিকোয়েস্ট শুরুর সময়
token_next_allowed_at = {} # {token_hash: unix_ts} — অ্যাটমিক রেট-গেট (কোনো সেলফ-ব্লকিং ডেডলক ছাড়া)
token_reserved_at = {}    # {token_hash: unix_ts} — স্টেইল রিজার্ভেশন অটো-রিলিজের জন্য টাইমস্ট্যাম্প
universalp_429_streak = {} # {token_hash: int} — বাহ্যিক টোকেন শেয়ারিং 429 হলে রিকভারিতে records=100 বুস্ট
universalp_last_warn_at = {} # {token_hash: unix_ts} — লগ স্প্যাম রোধে থ্রটলিং
panel_recent_cache = {}   # {panel_id: {"ts": float, "msgs": list}} — 429 চলাকালে সাম্প্রতিক ক্যাশ ফলব্যাক
_sent_code_lock = threading.RLock()
_sent_num_svc_codes = set() # UniversalP/মাল্টি-কোড ডুপ্লিকেট রোধে: (norm_phone, svc_key, code_or_hash)
newly_synced_panel_ids = set()
seen_messages = {}        # অর্ডার-প্রিজার্ভড ইন-মেমরি ডুপ্লিকেট ক্যাশ
_panels_cache = None
_panels_mtime = None
_config_cache = None
_config_mtime = None
_blocked_cache = None
_blocked_mtime = None
_min6_cache = None
_min6_mtime = None
_noig_cache = None
_noig_mtime = None
_stats_cache = None
_stats_mtime = None
_my_otp_cache = None
_my_otp_mtime = None
_sent_service_cache = None
_sent_service_mtime = None
_otp_nums_cache = None
_otp_nums_suffix8_cache = None
_otp_nums_mtime = None
_index_build_lock = threading.Lock()
_platform_map_cache = None
_platform_map_mtime = None
_assignments_cache = None
_assignments_mtime = None
_assign_phone_index = None
_assign_index_ref = None
_file_assignments_cache = None
_file_assignments_mtime = None
_file_assign_phone_index = None
_file_assign_index_ref = None
_numbers_dir_index = None
_numbers_dir_index_at = 0.0
_panel_sessions = {}
_panel_sessions_lock = threading.Lock()
_seen_write_lock = threading.Lock()
_otp_write_lock = threading.Lock()
_sent_write_lock = threading.Lock()
_thread_local = threading.local()

SEND_EXECUTOR = ThreadPoolExecutor(max_workers=32)
PERSIST_EXECUTOR = ThreadPoolExecutor(max_workers=1)

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Cache-Control": "no-cache, no-store",
    "Pragma": "no-cache",
    "Connection": "keep-alive"
}

def get_http_session():
    sess = getattr(_thread_local, "http_session", None)
    if sess is None:
        sess = requests.Session()
        adapter = HTTPAdapter(pool_connections=32, pool_maxsize=32)
        sess.mount("https://", adapter)
        sess.mount("http://", adapter)
        _thread_local.http_session = sess
    return sess

def get_panel_session(panel_id):
    pid = str(panel_id or "default")
    with _panel_sessions_lock:
        sess = _panel_sessions.get(pid)
        if sess is None:
            sess = requests.Session()
            adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
            _panel_sessions[pid] = sess
        return sess

def get_telegram_session():
    sess = getattr(_thread_local, "tg_session", None)
    if sess is None:
        sess = requests.Session()
        adapter = HTTPAdapter(pool_connections=32, pool_maxsize=32)
        sess.mount("https://", adapter)
        _thread_local.tg_session = sess
    return sess

def _flush_json_snapshot(filepath, snapshot, write_lock):
    with write_lock:
        tmp_file = f"{filepath}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False)
        os.replace(tmp_file, filepath)

# ── সম্পূর্ণ বিশ্ব কান্ট্রি ও পতাকা ডিটেকশন লিস্ট (236টি আন্তর্জাতিক ডায়াল কোডসহ) ──
COUNTRY_LIST = [
    {"prefix": "1242", "flag": "🇧🇸", "name": "Bahamas"},
    {"prefix": "1246", "flag": "🇧🇧", "name": "Barbados"},
    {"prefix": "1264", "flag": "🇦🇮", "name": "Anguilla"},
    {"prefix": "1268", "flag": "🇦🇬", "name": "Antigua & Barbuda"},
    {"prefix": "1284", "flag": "🇻🇬", "name": "British Virgin Is."},
    {"prefix": "1340", "flag": "🇻🇮", "name": "US Virgin Islands"},
    {"prefix": "1345", "flag": "🇰🇾", "name": "Cayman Islands"},
    {"prefix": "1441", "flag": "🇧🇲", "name": "Bermuda"},
    {"prefix": "1473", "flag": "🇬🇩", "name": "Grenada"},
    {"prefix": "1649", "flag": "🇹🇨", "name": "Turks & Caicos"},
    {"prefix": "1658", "flag": "🇯🇲", "name": "Jamaica"},
    {"prefix": "1664", "flag": "🇲🇸", "name": "Montserrat"},
    {"prefix": "1670", "flag": "🇲🇵", "name": "Northern Mariana Is."},
    {"prefix": "1671", "flag": "🇬🇺", "name": "Guam"},
    {"prefix": "1684", "flag": "🇦🇸", "name": "American Samoa"},
    {"prefix": "1721", "flag": "🇸🇽", "name": "Sint Maarten"},
    {"prefix": "1758", "flag": "🇱🇨", "name": "Saint Lucia"},
    {"prefix": "1767", "flag": "🇩🇲", "name": "Dominica"},
    {"prefix": "1784", "flag": "🇻🇨", "name": "St. Vincent"},
    {"prefix": "1787", "flag": "🇵🇷", "name": "Puerto Rico"},
    {"prefix": "1809", "flag": "🇩🇴", "name": "Dominican Rep."},
    {"prefix": "1829", "flag": "🇩🇴", "name": "Dominican Rep."},
    {"prefix": "1849", "flag": "🇩🇴", "name": "Dominican Rep."},
    {"prefix": "1868", "flag": "🇹🇹", "name": "Trinidad & Tobago"},
    {"prefix": "1869", "flag": "🇰🇳", "name": "St. Kitts & Nevis"},
    {"prefix": "1876", "flag": "🇯🇲", "name": "Jamaica"},
    {"prefix": "1939", "flag": "🇵🇷", "name": "Puerto Rico"},
    {"prefix": "1", "flag": "🇺🇸", "name": "USA/Canada"},
    {"prefix": "20", "flag": "🇪🇬", "name": "Egypt"},
    {"prefix": "211", "flag": "🇸🇸", "name": "South Sudan"},
    {"prefix": "212", "flag": "🇲🇦", "name": "Morocco"},
    {"prefix": "213", "flag": "🇩🇿", "name": "Algeria"},
    {"prefix": "216", "flag": "🇹🇳", "name": "Tunisia"},
    {"prefix": "218", "flag": "🇱🇾", "name": "Libya"},
    {"prefix": "220", "flag": "🇬🇲", "name": "Gambia"},
    {"prefix": "221", "flag": "🇸🇳", "name": "Senegal"},
    {"prefix": "222", "flag": "🇲🇷", "name": "Mauritania"},
    {"prefix": "223", "flag": "🇲🇱", "name": "Mali"},
    {"prefix": "224", "flag": "🇬🇳", "name": "Guinea"},
    {"prefix": "225", "flag": "🇨🇮", "name": "Ivory Coast"},
    {"prefix": "226", "flag": "🇧🇫", "name": "Burkina Faso"},
    {"prefix": "227", "flag": "🇳🇪", "name": "Niger"},
    {"prefix": "228", "flag": "🇹🇬", "name": "Togo"},
    {"prefix": "229", "flag": "🇧🇯", "name": "Benin"},
    {"prefix": "230", "flag": "🇲🇺", "name": "Mauritius"},
    {"prefix": "231", "flag": "🇱🇷", "name": "Liberia"},
    {"prefix": "232", "flag": "🇸🇱", "name": "Sierra Leone"},
    {"prefix": "233", "flag": "🇬🇭", "name": "Ghana"},
    {"prefix": "234", "flag": "🇳🇬", "name": "Nigeria"},
    {"prefix": "235", "flag": "🇹🇩", "name": "Chad"},
    {"prefix": "236", "flag": "🇨🇫", "name": "Central African Rep."},
    {"prefix": "237", "flag": "🇨🇲", "name": "Cameroon"},
    {"prefix": "238", "flag": "🇨🇻", "name": "Cape Verde"},
    {"prefix": "239", "flag": "🇸🇹", "name": "Sao Tome & Principe"},
    {"prefix": "240", "flag": "🇬🇶", "name": "Equatorial Guinea"},
    {"prefix": "241", "flag": "🇬🇦", "name": "Gabon"},
    {"prefix": "242", "flag": "🇨🇬", "name": "Congo"},
    {"prefix": "243", "flag": "🇨🇩", "name": "DR Congo"},
    {"prefix": "244", "flag": "🇦🇴", "name": "Angola"},
    {"prefix": "245", "flag": "🇬🇼", "name": "Guinea-Bissau"},
    {"prefix": "246", "flag": "🇮🇴", "name": "Diego Garcia"},
    {"prefix": "247", "flag": "🇦🇨", "name": "Ascension Island"},
    {"prefix": "248", "flag": "🇸🇨", "name": "Seychelles"},
    {"prefix": "249", "flag": "🇸🇩", "name": "Sudan"},
    {"prefix": "250", "flag": "🇷🇼", "name": "Rwanda"},
    {"prefix": "251", "flag": "🇪🇹", "name": "Ethiopia"},
    {"prefix": "252", "flag": "🇸🇴", "name": "Somalia"},
    {"prefix": "253", "flag": "🇩🇯", "name": "Djibouti"},
    {"prefix": "254", "flag": "🇰🇪", "name": "Kenya"},
    {"prefix": "255", "flag": "🇹🇿", "name": "Tanzania"},
    {"prefix": "256", "flag": "🇺🇬", "name": "Uganda"},
    {"prefix": "257", "flag": "🇧🇮", "name": "Burundi"},
    {"prefix": "258", "flag": "🇲🇿", "name": "Mozambique"},
    {"prefix": "260", "flag": "🇿🇲", "name": "Zambia"},
    {"prefix": "261", "flag": "🇲🇬", "name": "Madagascar"},
    {"prefix": "262", "flag": "🇷🇪", "name": "Reunion"},
    {"prefix": "263", "flag": "🇿🇼", "name": "Zimbabwe"},
    {"prefix": "264", "flag": "🇳🇦", "name": "Namibia"},
    {"prefix": "265", "flag": "🇲🇼", "name": "Malawi"},
    {"prefix": "266", "flag": "🇱🇸", "name": "Lesotho"},
    {"prefix": "267", "flag": "🇧🇼", "name": "Botswana"},
    {"prefix": "268", "flag": "🇸🇿", "name": "Eswatini"},
    {"prefix": "269", "flag": "🇰🇲", "name": "Comoros"},
    {"prefix": "27", "flag": "🇿🇦", "name": "South Africa"},
    {"prefix": "290", "flag": "🇸🇭", "name": "Saint Helena"},
    {"prefix": "291", "flag": "🇪🇷", "name": "Eritrea"},
    {"prefix": "297", "flag": "🇦🇼", "name": "Aruba"},
    {"prefix": "298", "flag": "🇫🇴", "name": "Faroe Islands"},
    {"prefix": "299", "flag": "🇬🇱", "name": "Greenland"},
    {"prefix": "30", "flag": "🇬🇷", "name": "Greece"},
    {"prefix": "31", "flag": "🇳🇱", "name": "Netherlands"},
    {"prefix": "32", "flag": "🇧🇪", "name": "Belgium"},
    {"prefix": "33", "flag": "🇫🇷", "name": "France"},
    {"prefix": "34", "flag": "🇪🇸", "name": "Spain"},
    {"prefix": "350", "flag": "🇬🇮", "name": "Gibraltar"},
    {"prefix": "351", "flag": "🇵🇹", "name": "Portugal"},
    {"prefix": "352", "flag": "🇱🇺", "name": "Luxembourg"},
    {"prefix": "353", "flag": "🇮🇪", "name": "Ireland"},
    {"prefix": "354", "flag": "🇮🇸", "name": "Iceland"},
    {"prefix": "355", "flag": "🇦🇱", "name": "Albania"},
    {"prefix": "356", "flag": "🇲🇹", "name": "Malta"},
    {"prefix": "357", "flag": "🇨🇾", "name": "Cyprus"},
    {"prefix": "358", "flag": "🇫🇮", "name": "Finland"},
    {"prefix": "359", "flag": "🇧🇬", "name": "Bulgaria"},
    {"prefix": "36", "flag": "🇭🇺", "name": "Hungary"},
    {"prefix": "370", "flag": "🇱🇹", "name": "Lithuania"},
    {"prefix": "371", "flag": "🇱🇻", "name": "Latvia"},
    {"prefix": "372", "flag": "🇪🇪", "name": "Estonia"},
    {"prefix": "373", "flag": "🇲🇩", "name": "Moldova"},
    {"prefix": "374", "flag": "🇦🇲", "name": "Armenia"},
    {"prefix": "375", "flag": "🇧🇾", "name": "Belarus"},
    {"prefix": "376", "flag": "🇦🇩", "name": "Andorra"},
    {"prefix": "377", "flag": "🇲🇨", "name": "Monaco"},
    {"prefix": "378", "flag": "🇸🇲", "name": "San Marino"},
    {"prefix": "379", "flag": "🇻🇦", "name": "Vatican City"},
    {"prefix": "380", "flag": "🇺🇦", "name": "Ukraine"},
    {"prefix": "381", "flag": "🇷🇸", "name": "Serbia"},
    {"prefix": "382", "flag": "🇲🇪", "name": "Montenegro"},
    {"prefix": "383", "flag": "🇽🇰", "name": "Kosovo"},
    {"prefix": "385", "flag": "🇭🇷", "name": "Croatia"},
    {"prefix": "386", "flag": "🇸🇮", "name": "Slovenia"},
    {"prefix": "387", "flag": "🇧🇦", "name": "Bosnia"},
    {"prefix": "389", "flag": "🇲🇰", "name": "North Macedonia"},
    {"prefix": "39", "flag": "🇮🇹", "name": "Italy"},
    {"prefix": "40", "flag": "🇷🇴", "name": "Romania"},
    {"prefix": "41", "flag": "🇨🇭", "name": "Switzerland"},
    {"prefix": "420", "flag": "🇨🇿", "name": "Czech Republic"},
    {"prefix": "421", "flag": "🇸🇰", "name": "Slovakia"},
    {"prefix": "423", "flag": "🇱🇮", "name": "Liechtenstein"},
    {"prefix": "43", "flag": "🇦🇹", "name": "Austria"},
    {"prefix": "44", "flag": "🇬🇧", "name": "UK"},
    {"prefix": "45", "flag": "🇩🇰", "name": "Denmark"},
    {"prefix": "46", "flag": "🇸🇪", "name": "Sweden"},
    {"prefix": "47", "flag": "🇳🇴", "name": "Norway"},
    {"prefix": "48", "flag": "🇵🇱", "name": "Poland"},
    {"prefix": "49", "flag": "🇩🇪", "name": "Germany"},
    {"prefix": "500", "flag": "🇫🇰", "name": "Falkland Islands"},
    {"prefix": "501", "flag": "🇧🇿", "name": "Belize"},
    {"prefix": "502", "flag": "🇬🇹", "name": "Guatemala"},
    {"prefix": "503", "flag": "🇸🇻", "name": "El Salvador"},
    {"prefix": "504", "flag": "🇭🇳", "name": "Honduras"},
    {"prefix": "505", "flag": "🇳🇮", "name": "Nicaragua"},
    {"prefix": "506", "flag": "🇨🇷", "name": "Costa Rica"},
    {"prefix": "507", "flag": "🇵🇦", "name": "Panama"},
    {"prefix": "508", "flag": "🇵🇲", "name": "St. Pierre"},
    {"prefix": "509", "flag": "🇭🇹", "name": "Haiti"},
    {"prefix": "51", "flag": "🇵🇪", "name": "Peru"},
    {"prefix": "52", "flag": "🇲🇽", "name": "Mexico"},
    {"prefix": "53", "flag": "🇨🇺", "name": "Cuba"},
    {"prefix": "54", "flag": "🇦🇷", "name": "Argentina"},
    {"prefix": "55", "flag": "🇧🇷", "name": "Brazil"},
    {"prefix": "56", "flag": "🇨🇱", "name": "Chile"},
    {"prefix": "57", "flag": "🇨🇴", "name": "Colombia"},
    {"prefix": "58", "flag": "🇻🇪", "name": "Venezuela"},
    {"prefix": "590", "flag": "🇬🇵", "name": "Guadeloupe"},
    {"prefix": "591", "flag": "🇧🇴", "name": "Bolivia"},
    {"prefix": "592", "flag": "🇬🇾", "name": "Guyana"},
    {"prefix": "593", "flag": "🇪🇨", "name": "Ecuador"},
    {"prefix": "594", "flag": "🇬🇫", "name": "French Guiana"},
    {"prefix": "595", "flag": "🇵🇾", "name": "Paraguay"},
    {"prefix": "596", "flag": "🇲🇶", "name": "Martinique"},
    {"prefix": "597", "flag": "🇸🇷", "name": "Suriname"},
    {"prefix": "598", "flag": "🇺🇾", "name": "Uruguay"},
    {"prefix": "599", "flag": "🇨🇼", "name": "Curacao"},
    {"prefix": "60", "flag": "🇲🇾", "name": "Malaysia"},
    {"prefix": "61", "flag": "🇦🇺", "name": "Australia"},
    {"prefix": "62", "flag": "🇮🇩", "name": "Indonesia"},
    {"prefix": "63", "flag": "🇵🇭", "name": "Philippines"},
    {"prefix": "64", "flag": "🇳🇿", "name": "New Zealand"},
    {"prefix": "65", "flag": "🇸🇬", "name": "Singapore"},
    {"prefix": "66", "flag": "🇹🇭", "name": "Thailand"},
    {"prefix": "670", "flag": "🇹🇱", "name": "Timor-Leste"},
    {"prefix": "672", "flag": "🇳🇫", "name": "Norfolk Island"},
    {"prefix": "673", "flag": "🇧🇳", "name": "Brunei"},
    {"prefix": "674", "flag": "🇳🇷", "name": "Nauru"},
    {"prefix": "675", "flag": "🇵🇬", "name": "Papua New Guinea"},
    {"prefix": "676", "flag": "🇹🇴", "name": "Tonga"},
    {"prefix": "677", "flag": "🇸🇧", "name": "Solomon Islands"},
    {"prefix": "678", "flag": "🇻🇺", "name": "Vanuatu"},
    {"prefix": "679", "flag": "🇫🇯", "name": "Fiji"},
    {"prefix": "680", "flag": "🇵🇼", "name": "Palau"},
    {"prefix": "681", "flag": "🇼🇫", "name": "Wallis & Futuna"},
    {"prefix": "682", "flag": "🇨🇰", "name": "Cook Islands"},
    {"prefix": "683", "flag": "🇳🇺", "name": "Niue"},
    {"prefix": "685", "flag": "🇼🇸", "name": "Samoa"},
    {"prefix": "686", "flag": "🇰🇮", "name": "Kiribati"},
    {"prefix": "687", "flag": "🇳🇨", "name": "New Caledonia"},
    {"prefix": "688", "flag": "🇹🇻", "name": "Tuvalu"},
    {"prefix": "689", "flag": "🇵🇫", "name": "French Polynesia"},
    {"prefix": "690", "flag": "🇹🇰", "name": "Tokelau"},
    {"prefix": "691", "flag": "🇫🇲", "name": "Micronesia"},
    {"prefix": "692", "flag": "🇲🇭", "name": "Marshall Islands"},
    {"prefix": "76", "flag": "🇰🇿", "name": "Kazakhstan"},
    {"prefix": "77", "flag": "🇰🇿", "name": "Kazakhstan"},
    {"prefix": "7", "flag": "🇷🇺", "name": "Russia"},
    {"prefix": "81", "flag": "🇯🇵", "name": "Japan"},
    {"prefix": "82", "flag": "🇰🇷", "name": "South Korea"},
    {"prefix": "84", "flag": "🇻🇳", "name": "Vietnam"},
    {"prefix": "850", "flag": "🇰🇵", "name": "North Korea"},
    {"prefix": "852", "flag": "🇭🇰", "name": "Hong Kong"},
    {"prefix": "853", "flag": "🇲🇴", "name": "Macau"},
    {"prefix": "855", "flag": "🇰🇭", "name": "Cambodia"},
    {"prefix": "856", "flag": "🇱🇦", "name": "Laos"},
    {"prefix": "86", "flag": "🇨🇳", "name": "China"},
    {"prefix": "880", "flag": "🇧🇩", "name": "Bangladesh"},
    {"prefix": "886", "flag": "🇹🇼", "name": "Taiwan"},
    {"prefix": "90", "flag": "🇹🇷", "name": "Turkey"},
    {"prefix": "91", "flag": "🇮🇳", "name": "India"},
    {"prefix": "92", "flag": "🇵🇰", "name": "Pakistan"},
    {"prefix": "93", "flag": "🇦🇫", "name": "Afghanistan"},
    {"prefix": "94", "flag": "🇱🇰", "name": "Sri Lanka"},
    {"prefix": "95", "flag": "🇲🇲", "name": "Myanmar"},
    {"prefix": "960", "flag": "🇲🇻", "name": "Maldives"},
    {"prefix": "961", "flag": "🇱🇧", "name": "Lebanon"},
    {"prefix": "962", "flag": "🇯🇴", "name": "Jordan"},
    {"prefix": "963", "flag": "🇸🇾", "name": "Syria"},
    {"prefix": "964", "flag": "🇮🇶", "name": "Iraq"},
    {"prefix": "965", "flag": "🇰🇼", "name": "Kuwait"},
    {"prefix": "966", "flag": "🇸🇦", "name": "Saudi Arabia"},
    {"prefix": "967", "flag": "🇾🇪", "name": "Yemen"},
    {"prefix": "968", "flag": "🇴🇲", "name": "Oman"},
    {"prefix": "970", "flag": "🇵🇸", "name": "Palestine"},
    {"prefix": "971", "flag": "🇦🇪", "name": "UAE"},
    {"prefix": "972", "flag": "🇮🇱", "name": "Israel"},
    {"prefix": "973", "flag": "🇧🇭", "name": "Bahrain"},
    {"prefix": "974", "flag": "🇶🇦", "name": "Qatar"},
    {"prefix": "975", "flag": "🇧🇹", "name": "Bhutan"},
    {"prefix": "976", "flag": "🇲🇳", "name": "Mongolia"},
    {"prefix": "977", "flag": "🇳🇵", "name": "Nepal"},
    {"prefix": "98", "flag": "🇮🇷", "name": "Iran"},
    {"prefix": "992", "flag": "🇹🇯", "name": "Tajikistan"},
    {"prefix": "993", "flag": "🇹🇲", "name": "Turkmenistan"},
    {"prefix": "994", "flag": "🇦🇿", "name": "Azerbaijan"},
    {"prefix": "995", "flag": "🇬🇪", "name": "Georgia"},
    {"prefix": "996", "flag": "🇰🇬", "name": "Kyrgyzstan"},
    {"prefix": "998", "flag": "🇺🇿", "name": "Uzbekistan"}
]

COUNTRY_LIST_SORTED = sorted(COUNTRY_LIST, key=lambda x: len(x["prefix"]), reverse=True)
COUNTRY_PREFIX_MAP = {c["prefix"]: (c["flag"], c["name"]) for c in COUNTRY_LIST_SORTED}
MAX_COUNTRY_PREFIX_LEN = max(len(c["prefix"]) for c in COUNTRY_LIST_SORTED)

# ── সার্ভিস ডিটেকশন লিস্ট (Instagram আগে রাখা হয়েছে যাতে Meta/Facebook CLI হলেও Instagram দেখায়) ──
SERVICE_LIST = [
    {"match": r"instagram|\binsta\b|\big\b", "name": "Instagram", "emoji": "📸"},
    {"match": r"facebook|\bfb\b|fb[-\s]?\d+", "name": "Facebook", "emoji": "📘"},
    {"match": r"whatsapp", "name": "WhatsApp", "emoji": "💬"},
    {"match": r"telegram", "name": "Telegram", "emoji": "✈️"},
    {"match": r"tiktok", "name": "TikTok", "emoji": "🎵"},
    {"match": r"google|gmail", "name": "Google", "emoji": "🔍"},
    {"match": r"\bimo\b", "name": "IMO", "emoji": "💬"},
]

# ==================== [ Custom Premium Emoji সিস্টেম ] ====================
CUSTOM_EMOJI_DEFAULTS = {
    "facebook": {"label": "Facebook", "emoji_id": "5096304671836865121", "fallback": "📘"},
    "whatsapp": {"label": "WhatsApp", "emoji_id": "", "fallback": "💬"},
    "instagram": {"label": "Instagram", "emoji_id": "5319160079465857105", "fallback": "📸"},
    "telegram": {"label": "Telegram", "emoji_id": "", "fallback": "✈️"},
}

CUSTOM_EMOJI_ORDER = ("facebook", "whatsapp", "instagram", "telegram")

_CUSTOM_EMOJI_TEXT_PATTERNS = {
    "facebook": re.compile(r"(?<![A-Za-z])Facebook(?![A-Za-z])", re.IGNORECASE),
    "whatsapp": re.compile(r"(?<![A-Za-z])WhatsApp(?![A-Za-z])", re.IGNORECASE),
    "instagram": re.compile(r"(?<![A-Za-z])Instagram(?![A-Za-z])", re.IGNORECASE),
    "telegram": re.compile(r"(?<![A-Za-z])Telegram(?![A-Za-z])", re.IGNORECASE),
}

_CUSTOM_EMOJI_FALLBACK_GROUPS = {
    "facebook": r"(?:📘|🔵)",
    "instagram": r"(?:📸|📷)",
    "whatsapp": r"(?:💬|🟢)",
    "telegram": r"(?:✈️)",
}

def _clean_emoji_id(raw_val):
    s = str(raw_val or "").strip()
    if s.lower() in ("off", "default", "reset", "none", "0", "remove", "del", "clear"):
        return ""
    if re.fullmatch(r"\d{5,30}", s):
        return s
    return None

def load_custom_emojis():
    global _custom_emojis_cache, _custom_emojis_mtime
    with CUSTOM_EMOJI_LOCK:
        if os.path.exists(CUSTOM_EMOJIS_FILE):
            try:
                mtime = os.path.getmtime(CUSTOM_EMOJIS_FILE)
                if _custom_emojis_cache is not None and _custom_emojis_mtime == mtime:
                    return _custom_emojis_cache
                data, is_corrupt = _read_json_file_safe(CUSTOM_EMOJIS_FILE, expected_type=dict, backup_on_corrupt=False)
                if not is_corrupt and isinstance(data, dict):
                    merged = {}
                    for k, meta in CUSTOM_EMOJI_DEFAULTS.items():
                        raw_v = data.get(k, meta["emoji_id"])
                        if isinstance(raw_v, dict):
                            raw_v = raw_v.get("emoji_id", "")
                        cleaned = _clean_emoji_id(raw_v)
                        merged[k] = "" if cleaned is None else cleaned
                    _custom_emojis_cache = merged
                    _custom_emojis_mtime = mtime
                    return _custom_emojis_cache
            except Exception:
                if _custom_emojis_cache is not None:
                    return _custom_emojis_cache
        initial = {k: meta["emoji_id"] for k, meta in CUSTOM_EMOJI_DEFAULTS.items()}
        try:
            save_custom_emojis(initial)
        except Exception:
            _custom_emojis_cache = initial
        return initial

def save_custom_emojis(data):
    global _custom_emojis_cache, _custom_emojis_mtime
    with CUSTOM_EMOJI_LOCK:
        normalized = {}
        for k, meta in CUSTOM_EMOJI_DEFAULTS.items():
            cleaned = _clean_emoji_id(data.get(k, ""))
            normalized[k] = "" if cleaned is None else cleaned
        tmp_file = f"{CUSTOM_EMOJIS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(normalized, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, CUSTOM_EMOJIS_FILE)
        _custom_emojis_cache = normalized
        try:
            _custom_emojis_mtime = os.path.getmtime(CUSTOM_EMOJIS_FILE)
        except Exception:
            _custom_emojis_mtime = None

def get_custom_emoji_id(service_key):
    key = str(service_key or "").strip().lower()
    if key not in CUSTOM_EMOJI_DEFAULTS:
        return ""
    return str(load_custom_emojis().get(key, "") or "").strip()

def set_custom_emoji_id(service_key, raw_value):
    key = str(service_key or "").strip().lower()
    if key not in CUSTOM_EMOJI_DEFAULTS:
        return False, ""
    cleaned = _clean_emoji_id(raw_value)
    if cleaned is None:
        return False, "invalid"
    data = dict(load_custom_emojis())
    data[key] = cleaned
    save_custom_emojis(data)
    return True, cleaned

def get_custom_emoji_html(service_key, fallback_override=None):
    key = str(service_key or "").strip().lower()
    meta = CUSTOM_EMOJI_DEFAULTS.get(key)
    if not meta:
        return str(fallback_override or "")
    fb = str(fallback_override or meta["fallback"])
    eid = get_custom_emoji_id(key)
    if eid:
        return f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'
    return fb

def get_service_logo_html(service_name, default_emoji="🔑"):
    s = str(service_name or "").strip().lower()
    if re.search(r"instagram|\binsta\b|\big\b", s):
        return get_custom_emoji_html("instagram")
    if re.search(r"facebook|\bfb\b", s):
        return get_custom_emoji_html("facebook")
    if re.search(r"whatsapp|\bwa\b", s):
        return get_custom_emoji_html("whatsapp")
    if re.search(r"telegram|\btg\b", s):
        return get_custom_emoji_html("telegram")
    return str(default_emoji or "🔑")

def strip_tg_emoji_tags(html_text):
    if not html_text:
        return ""
    return re.sub(r'<tg-emoji\b[^>]*>(.*?)</tg-emoji>', r'\1', str(html_text), flags=re.IGNORECASE | re.DOTALL)

def apply_custom_emojis_html(text):
    """HTML টেক্সটে যেখানেই Facebook/Instagram/WhatsApp/Telegram লেখা থাকে তার আগে কাস্টম প্রিমিয়াম লোগো বসায় (Facebook1/Instagram2 সহ, ডুপ্লিকেট বা ট্যাগ নষ্ট না করে)।"""
    if not text or not isinstance(text, str):
        return text
    emojis = load_custom_emojis()
    active_keys = [k for k in CUSTOM_EMOJI_ORDER if emojis.get(k)]
    if not active_keys:
        return text

    result = text
    # ধাপ ১: পুরোনো ফলব্যাক ইমোজি (📘/🔵/📸/📷/💬/🟢/✈️) যেগুলো Facebook/Instagram/... এর ঠিক আগে আছে (<b> ট্যাগের আগে বা পরে) সেগুলোকে <tg-emoji> তে আপগ্রেড
    for k in active_keys:
        eid = emojis[k]
        fb = CUSTOM_EMOJI_DEFAULTS[k]["fallback"]
        tag_html = f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'
        fb_grp = _CUSTOM_EMOJI_FALLBACK_GROUPS[k]
        result = re.sub(
            rf'(?<!>){fb_grp}(\s*(?:</?(?:b|strong|i|em)>\s*)*)(?<![A-Za-z])({CUSTOM_EMOJI_DEFAULTS[k]["label"]})(?![A-Za-z])',
            lambda m, _t=tag_html: f"{_t}{m.group(1)}{m.group(2)}",
            result,
            flags=re.IGNORECASE
        )

    # ধাপ ২: HTML ট্যাগ ও <code>/<pre>/<tg-emoji> বাদ দিয়ে বাকি টেক্সটে Facebook/Instagram/WhatsApp/Telegram এর আগে লোগো বসানো
    parts = re.split(r'(<[^>]+>)', result)
    out = []
    in_tg_emoji = False
    in_code_or_pre = False
    prev_logo_key = None

    for part in parts:
        if not part:
            continue
        if part.startswith("<") and part.endswith(">"):
            low = part.lower()
            if low.startswith("<tg-emoji"):
                in_tg_emoji = True
                m_id = re.search(r'emoji-id=["\']?(\d+)', low)
                if m_id:
                    eid_val = m_id.group(1)
                    prev_logo_key = next((k for k in active_keys if emojis.get(k) == eid_val), None)
            elif low.startswith("</tg-emoji"):
                in_tg_emoji = False
            elif low.startswith("<code") or low.startswith("<pre"):
                in_code_or_pre = True
            elif low.startswith("</code") or low.startswith("</pre"):
                in_code_or_pre = False
            elif not re.match(r'^</?(?:b|strong|i|em)\b', low):
                prev_logo_key = None
            out.append(part)
            continue

        if in_tg_emoji or in_code_or_pre:
            out.append(part)
            continue

        seg = part
        for k in active_keys:
            eid = emojis[k]
            fb = CUSTOM_EMOJI_DEFAULTS[k]["fallback"]
            tag_html = f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'
            pat = _CUSTOM_EMOJI_TEXT_PATTERNS[k]

            def _repl(m, _k=k, _tag=tag_html, _prev=prev_logo_key):
                before = m.string[:m.start()]
                if _prev == _k and not before.strip():
                    return m.group(0)
                if before.rstrip().endswith("</tg-emoji>"):
                    return m.group(0)
                return f"{_tag} {m.group(0)}"

            seg = pat.sub(_repl, seg)

        if seg.strip():
            prev_logo_key = None
        out.append(seg)

    final = "".join(out)
    # ধাপ ৩: কোনো অবস্থাতেই যেন একই tg-emoji পাশাপাশি ডাবল না হয়
    for k in active_keys:
        eid = emojis[k]
        fb = CUSTOM_EMOJI_DEFAULTS[k]["fallback"]
        tag_html = f'<tg-emoji emoji-id="{eid}">{fb}</tg-emoji>'
        final = re.sub(rf'({re.escape(tag_html)})\s*{re.escape(tag_html)}', r'\1', final)
    return final


def build_custom_emoji_menu_view():
    emojis = load_custom_emojis()
    lines = ["🎭 <b>Custom Premium Emoji IDs</b>\n"]
    for k in CUSTOM_EMOJI_ORDER:
        meta = CUSTOM_EMOJI_DEFAULTS[k]
        eid = str(emojis.get(k, "") or "").strip()
        logo = f'<tg-emoji emoji-id="{eid}">{meta["fallback"]}</tg-emoji>' if eid else meta["fallback"]
        val_txt = f"<code>{eid}</code>" if eid else "Default"
        lines.append(f"{logo} {meta['label']}: {val_txt}")
    lines.append(
        "\nTelegram Premium custom emoji ID সেট করলে গ্রুপ ওটিপিতে ওই লোগো দেখাবে (রিসেট করতে off):"
    )
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("📘 Facebook ID", callback_data="admin_cemoji_set:facebook"),
        types.InlineKeyboardButton("💬 WhatsApp ID", callback_data="admin_cemoji_set:whatsapp"),
        types.InlineKeyboardButton("📸 Instagram ID", callback_data="admin_cemoji_set:instagram"),
        types.InlineKeyboardButton("✈️ Telegram ID", callback_data="admin_cemoji_set:telegram"),
    )
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return "\n".join(lines), kb

def _install_bot_custom_emoji_wrapper():
    _orig_send_message = bot.send_message
    _orig_edit_message_text = bot.edit_message_text

    def _safe_send_message(chat_id, text, *args, **kwargs):
        pm = kwargs.get("parse_mode")
        if pm and str(pm).upper() == "HTML" and isinstance(text, str):
            text_enh = apply_custom_emojis_html(text)
            try:
                return _orig_send_message(chat_id, text_enh, *args, **kwargs)
            except Exception as e:
                if "<tg-emoji" in text_enh and any(w in str(e).lower() for w in ("emoji", "entity", "bad request", "400")):
                    return _orig_send_message(chat_id, strip_tg_emoji_tags(text_enh), *args, **kwargs)
                raise
        return _orig_send_message(chat_id, text, *args, **kwargs)

    def _safe_edit_message_text(text, *args, **kwargs):
        pm = kwargs.get("parse_mode")
        if pm and str(pm).upper() == "HTML" and isinstance(text, str):
            text_enh = apply_custom_emojis_html(text)
            try:
                return _orig_edit_message_text(text_enh, *args, **kwargs)
            except Exception as e:
                if "<tg-emoji" in text_enh and any(w in str(e).lower() for w in ("emoji", "entity", "bad request", "400")):
                    return _orig_edit_message_text(strip_tg_emoji_tags(text_enh), *args, **kwargs)
                raise
        return _orig_edit_message_text(text, *args, **kwargs)

    bot.send_message = _safe_send_message
    bot.edit_message_text = _safe_edit_message_text

_install_bot_custom_emoji_wrapper()
# ==========================================================================

def is_admin(user_id):
    return int(user_id) in [int(a) for a in ADMIN_IDS]

def is_admin_impersonating(user_id):
    return is_admin(user_id) and (int(user_id) in admin_impersonation)

def get_effective_user_id(user_id):
    uid_int = int(user_id)
    if is_admin(uid_int) and uid_int in admin_impersonation:
        return int(admin_impersonation[uid_int])
    return uid_int

BTN_BALANCE = "💰 Balance"
BTN_WITHDRAW = "💸 Withdraw"
BTN_REFER = "👥 রেফার"

def build_main_reply_markup(telegram_user_id):
    markup = types.ReplyKeyboardMarkup(resize_keyboard=True)
    markup.row(types.KeyboardButton("📱 Get Number"), types.KeyboardButton("📩 My OTP"))
    markup.row(types.KeyboardButton("🏆 Leaderboard"), types.KeyboardButton("📚 Method"))
    markup.row(types.KeyboardButton("🆘 Support"))
    if is_wallet_menu_enabled():
        markup.row(types.KeyboardButton(BTN_BALANCE), types.KeyboardButton(BTN_WITHDRAW))
        markup.row(types.KeyboardButton(BTN_REFER))
    if is_admin_impersonating(telegram_user_id):
        markup.row(types.KeyboardButton("❌ Cancel User View"))
    elif is_admin(telegram_user_id):
        markup.row(types.KeyboardButton("👑 Admin Panel"))
    return markup

def normalize_phone(phone):
    if not phone:
        return ""
    clean = re.sub(r'\D', '', str(phone))
    if clean.startswith("00"):
        clean = clean[2:]
    return clean

def get_country_info(phone):
    p = normalize_phone(phone)
    if not p:
        return "🌐", "Unknown"
    max_len = min(len(p), MAX_COUNTRY_PREFIX_LEN)
    for l in range(max_len, 0, -1):
        hit = COUNTRY_PREFIX_MAP.get(p[:l])
        if hit is not None:
            return hit
    return "🌐", "Unknown"

def _safe_float(val, default=0.0):
    try:
        if val is None or isinstance(val, bool):
            return float(default)
        s = str(val).strip()
        if not s:
            return float(default)
        m = re.match(r"^-?\d+(?:\.\d+)?", s)
        return float(m.group(0)) if m else float(default)
    except (TypeError, ValueError):
        return float(default)

def _safe_int(val, default=0):
    try:
        if val is None or isinstance(val, bool):
            return int(default)
        s = str(val).strip()
        if not s:
            return int(default)
        m = re.match(r"^-?\d+", s)
        return int(m.group(0)) if m else int(default)
    except (TypeError, ValueError):
        return int(default)

def _read_json_file_safe(path, expected_type=None, backup_on_corrupt=False):
    if not path or not os.path.exists(path):
        return None, False
    raw = None
    try:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            raw = f.read()
        data = json.loads(raw)
        if expected_type is not None and not isinstance(data, expected_type):
            return None, True
        return data, False
    except Exception:
        # পুরোনো হাতে এডিট করা JSON-এ trailing comma থাকলে তা পরিষ্কার করে আবার পার্স করার চেষ্টা
        if raw is not None and raw.strip():
            try:
                repaired = re.sub(r",\s*([}\]])", r"\1", raw)
                data = json.loads(repaired)
                if expected_type is None or isinstance(data, expected_type):
                    return data, False
            except Exception:
                pass
        if backup_on_corrupt:
            try:
                bak_path = f"{path}.bak_{int(time.time())}"
                shutil.copy2(path, bak_path)
                print(f"🛟 [{path}] পার্স ত্রুটি পাওয়া গেছে — নিরাপদ ব্যাকআপ রাখা হয়েছে: {bak_path}")
            except Exception:
                pass
        return None, True

def _split_panel_url_and_query(raw_url):
    s = str(raw_url or "").strip()
    if not s:
        return "", {}
    try:
        parsed = urlparse(s)
        if parsed.scheme and parsed.netloc and parsed.query:
            clean_url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
            qs = parse_qs(parsed.query, keep_blank_values=False)
            extracted = {k: v[-1] for k, v in qs.items() if v}
            return clean_url, extracted
    except Exception:
        pass
    return s, {}

def get_panel_token(panel):
    if not isinstance(panel, dict):
        return ""
    params = panel.get("params")
    if isinstance(params, dict):
        tok = str(
            params.get("token")
            or params.get("api_key")
            or params.get("apikey")
            or ""
        ).strip()
        if tok:
            return tok
    top_tok = str(
        panel.get("token")
        or panel.get("api_key")
        or panel.get("apikey")
        or ""
    ).strip()
    if top_tok:
        return top_tok
    _, q_params = _split_panel_url_and_query(panel.get("url", ""))
    return str(
        q_params.get("token")
        or q_params.get("api_key")
        or q_params.get("apikey")
        or ""
    ).strip()

def _is_universalp_panel(panel):
    if not isinstance(panel, dict):
        return False
    pid = str(panel.get("id", "")).strip().lower()
    ptype = str(panel.get("type", "")).strip().lower()
    url_l = str(panel.get("url", "")).strip().lower()
    tok = get_panel_token(panel)
    return (
        pid == "universalp"
        or ptype == "universalp"
        or "universalp.cc" in url_l
        or "169.58.161.181" in url_l
        or (tok and tok == UNIVERSALP_TOKEN)
    )

def _try_acquire_universalp_slot(tok_key, pid, min_gap=UNIVERSALP_MIN_INTERVAL, allow_manual=False):
    """
    UniversalP-এর 5s রেট-লিমিটের জন্য অ্যাটমিক সিঙ্গেল-উইনার গেট।
    বাহ্যিক টোকেন শেয়ারিংয়ে 429 সংঘর্ষ এড়াতে অ্যান্টি-ফেজ জিটার ও স্টেইল লক রিলিজসহ।
    """
    if not tok_key:
        return True, 0.0
    now = time.time()
    gap = max(5.2, _safe_float(min_gap, UNIVERSALP_MIN_INTERVAL))
    with BACKOFF_LOCK:
        # কোনো রিজার্ভেশন ২০ সেকেন্ডের বেশি আটকে থাকলে স্টেইল ধরে রিলিজ
        res_ts = _safe_float(token_reserved_at.get(tok_key, 0.0), 0.0)
        if res_ts > 0 and (now - res_ts) > 20.0:
            token_reserved_by.pop(tok_key, None)
            token_reserved_at.pop(tok_key, None)
        if not allow_manual:
            prio_until = _safe_float(token_manual_priority.get(tok_key, 0.0), 0.0)
            if now < prio_until:
                return False, prio_until - now
        wait_until = max(
            _safe_float(panel_backoff.get(pid, 0.0), 0.0),
            _safe_float(token_backoff.get(tok_key, 0.0), 0.0),
            _safe_float(token_next_allowed_at.get(tok_key, 0.0), 0.0),
        )
        if now < wait_until:
            return False, wait_until - now
        token_last_req_at[tok_key] = now
        token_next_allowed_at[tok_key] = now + gap
        return True, 0.0

def _sanitize_copy_text(raw_text, fallback="+0"):
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", str(raw_text or "")).strip()
    if not cleaned:
        cleaned = str(fallback or "OTP").strip() or "OTP"
    return cleaned[:256]

def _is_record_from_today_or_recent(dt_raw, max_age_hours=24.0):
    try:
        today_bdt = datetime.now(_PANEL_TODAY_TZ).date()
        today_utc = datetime.now(timezone.utc).date()
        is_today, sort_ts = _parse_panel_record_date_info(dt_raw, today_bdt, today_utc, assume_utc=True)
        if is_today:
            return True
        if sort_ts > 0 and (time.time() - sort_ts) <= (max_age_hours * 3600.0):
            return True
    except Exception:
        pass
    return False

def is_universalp_admin_copy_enabled():
    # নাম্বার নেওয়া ছাড়া (এডমিন হলেও) কারো ইনবক্সে অটো OTP যাবে না
    return False

def set_universalp_admin_copy_enabled(enabled):
    cfg = dict(load_config())
    cfg["universalp_admin_copy"] = False
    save_config(cfg)

# ── ডায়নামিক মাল্টি-প্যানেল ডাটাবেজ ম্যানেজমেন্ট (panels.json) ──
def save_panels(panels_list):
    global _panels_cache, _panels_mtime
    with PANELS_LOCK:
        tmp_file = f"{PANELS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(panels_list, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, PANELS_FILE)
        _panels_cache = panels_list
        try:
            _panels_mtime = os.path.getmtime(PANELS_FILE)
        except Exception:
            _panels_mtime = None

def load_panel_cursors():
    with CURSORS_LOCK:
        if os.path.exists(PANEL_CURSORS_FILE):
            try:
                with open(PANEL_CURSORS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {}

def get_panel_cursor(panel_id):
    cursors = load_panel_cursors()
    return cursors.get(str(panel_id))

def save_panel_cursor(panel_id, last_id):
    if last_id is None:
        return
    with CURSORS_LOCK:
        cursors = load_panel_cursors()
        pid = str(panel_id)
        try:
            new_val = int(last_id)
            old_val = int(cursors.get(pid, -1)) if cursors.get(pid) is not None else -1
            if new_val <= old_val:
                return
            cursors[pid] = new_val
        except (ValueError, TypeError):
            if cursors.get(pid) == last_id:
                return
            cursors[pid] = last_id
        tmp_file = f"{PANEL_CURSORS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(cursors, f, indent=4)
        os.replace(tmp_file, PANEL_CURSORS_FILE)

def _sync_new_default_panels(panels):
    if not isinstance(panels, list):
        panels = []
    # পুরোনো panels.json-এ কোনো অপ্রত্যাশিত নন-ডিক্ট এন্ট্রি থাকলে নিরাপদে বাদ দেওয়া (বাকি সব প্যানেল অক্ষত থাকবে)
    clean_panels = [p for p in panels if isinstance(p, dict)]
    changed = (len(clean_panels) != len(panels))
    panels = clean_panels

    cfg = load_config()
    synced = cfg.get("synced_default_ids", [])
    if not isinstance(synced, list):
        synced = []

    target_ids = ("pms_rest", "sharksms", "renosms", "ivasms", "thirdwave", "cniprn", "imssms", "rsayel", "universalp")
    pending = [pid for pid in target_ids if pid not in synced]

    # আগে যুক্ত থাকা CNIPRN / UniversalP প্যানেলের সেটিংস স্বয়ংক্রিয়ভাবে নিরাপদ ফরম্যাটে আপগ্রেড
    for p in panels:
        url_raw = str(p.get("url", "")).strip()
        url_l = url_raw.lower()
        if p.get("id") == "cniprn" or p.get("type") == "cniprn" or "cniprn.cc" in url_l:
            p_params = p.get("params")
            if not isinstance(p_params, dict):
                p_params = {}
                p["params"] = p_params
                changed = True
            cur_limit = _safe_int(p_params.get("limit", 0), 0)
            if cur_limit < 100:
                p_params["limit"] = 100
                changed = True
            p_params.pop("records", None)
            cur_gap = _safe_float(p.get("min_poll_interval", 0), 0.0)
            if cur_gap <= 0 or cur_gap > 0.10:
                p["min_poll_interval"] = 0.10
                changed = True
            cur_mif = _safe_int(p.get("max_in_flight", 0), 0)
            if cur_mif < 3:
                p["max_in_flight"] = 3
                changed = True

        # আগে যুক্ত থাকা UniversalP প্যানেলের সেটিংস (5.4s রেট-লিমিট, URL query merge, পরিষ্কার params) আপগ্রেড
        if p.get("id") == "universalp" or p.get("type") == "universalp" or "universalp.cc" in url_l:
            clean_url, q_params = _split_panel_url_and_query(url_raw)
            p_params = p.get("params")
            if not isinstance(p_params, dict):
                p_params = {}
                p["params"] = p_params
                changed = True
            if clean_url and clean_url != url_raw:
                p["url"] = clean_url
                for qk, qv in q_params.items():
                    if qk in ("token", "records") and not str(p_params.get(qk, "")).strip():
                        p_params[qk] = qv
                changed = True
            for bad_key in ("limit", "format", "per_page", "dt1", "dt2", "from", "to", "start_date", "end_date", "since_id"):
                if bad_key in p_params:
                    p_params.pop(bad_key, None)
                    changed = True
            if not str(p_params.get("token", "")).strip():
                p_params["token"] = get_panel_token(p) or UNIVERSALP_TOKEN
                changed = True
            cur_rec = _safe_int(p_params.get("records", 0), 0)
            if cur_rec < 1:
                p_params["records"] = UNIVERSALP_RECORDS
                changed = True
            elif cur_rec > 200:
                p_params["records"] = 200
                changed = True
            elif p_params.get("records") != cur_rec:
                p_params["records"] = cur_rec
                changed = True
            cur_gap = _safe_float(p.get("min_poll_interval", 0), 0.0)
            if cur_gap < 5.2 or cur_gap > 6.5:
                p["min_poll_interval"] = UNIVERSALP_MIN_INTERVAL
                changed = True
            if p.get("dynamic_dates"):
                p["dynamic_dates"] = False
                changed = True
            if p.get("date_mode"):
                p.pop("date_mode", None)
                changed = True
            if p.get("track_since_id"):
                p.pop("track_since_id", None)
                changed = True
            if "universalp_v3_resilient" not in synced:
                p["url"] = UNIVERSALP_URL
                p["enabled"] = True
                p_params["token"] = str(p_params.get("token") or UNIVERSALP_TOKEN).strip()
                p_params["records"] = max(UNIVERSALP_RECORDS, _safe_int(p_params.get("records"), UNIVERSALP_RECORDS))
                newly_synced_panel_ids.add(str(p.get("id", "universalp")))
                changed = True

    if "universalp_v3_resilient" not in synced:
        has_exact_up = any(
            (p.get("id") == "universalp" or "universalp.cc" in str(p.get("url", "")).lower())
            and get_panel_token(p) == UNIVERSALP_TOKEN
            for p in panels
        )
        if not has_exact_up:
            panels.append({
                "id": "universalp",
                "type": "universalp",
                "name": "UniversalP Panel",
                "url": UNIVERSALP_URL,
                "params": {"token": UNIVERSALP_TOKEN, "records": UNIVERSALP_RECORDS},
                "min_poll_interval": UNIVERSALP_MIN_INTERVAL,
                "enabled": True
            })
            newly_synced_panel_ids.add("universalp")
            changed = True
        if "universalp_v2_fixed" not in synced:
            synced.append("universalp_v2_fixed")
        synced.append("universalp_v3_resilient")
        cfg = dict(cfg)
        cfg["synced_default_ids"] = synced
        save_config(cfg)

    # একই বটের ভেতরে একই টোকেনে CRAPI Server (169.58.161.181) ও UniversalP চালু থাকলে সেলফ-429 বন্ধ করতে ডুপ্লিকেট CRAPI অটো-পজ
    active_universalp_tokens = {
        get_panel_token(p)
        for p in panels
        if p.get("enabled", True)
        and (p.get("id") == "universalp" or p.get("type") == "universalp" or "universalp.cc" in str(p.get("url", "")).lower())
        and get_panel_token(p)
    }
    if active_universalp_tokens:
        for p in panels:
            url_l = str(p.get("url", "")).strip().lower()
            tok = get_panel_token(p)
            is_dup_crapi = (
                p.get("id") == "crapi"
                or p.get("type") == "crapi"
                or "169.58.161.181" in url_l
            ) and "universalp.cc" not in url_l
            if is_dup_crapi and tok in active_universalp_tokens:
                if p.get("enabled", True):
                    p["enabled"] = False
                    changed = True
                    print(f"⏸ [{p.get('name', 'CRAPI Server')}] UniversalP-এর সাথে একই টোকেন থাকায় সেলফ-429 বন্ধ করতে অটো-পজ করা হয়েছে।")
                if _safe_float(p.get("min_poll_interval", 0), 0.0) < 5.8:
                    p["min_poll_interval"] = 5.8
                    changed = True

    if not pending:
        if changed:
            save_panels(panels)
        return panels

    existing_sigs = {
        (_split_panel_url_and_query(p.get("url", ""))[0].strip().lower(), get_panel_token(p))
        for p in panels
    }
    existing_ids = {str(p.get("id", "")) for p in panels}

    for dp in DEFAULT_PANELS:
        dp_id = dp.get("id")
        if dp_id not in pending:
            continue
        sig = (_split_panel_url_and_query(dp.get("url", ""))[0].strip().lower(), get_panel_token(dp))
        if dp_id not in existing_ids and sig not in existing_sigs:
            panels.append(json.loads(json.dumps(dp)))
            existing_ids.add(dp_id)
            existing_sigs.add(sig)
            newly_synced_panel_ids.add(dp_id)
            changed = True
        synced.append(dp_id)

    if changed:
        save_panels(panels)
    cfg = dict(cfg)
    cfg["synced_default_ids"] = synced
    save_config(cfg)
    return panels

def load_panels():
    global _panels_cache, _panels_mtime
    with PANELS_LOCK:
        if os.path.exists(PANELS_FILE):
            try:
                mtime = os.path.getmtime(PANELS_FILE)
                if _panels_cache is not None and _panels_mtime == mtime:
                    return _panels_cache
                data, is_corrupt = _read_json_file_safe(PANELS_FILE, expected_type=list, backup_on_corrupt=True)
                if not is_corrupt and isinstance(data, list):
                    synced_data = _sync_new_default_panels(data)
                    _panels_cache = synced_data
                    try:
                        _panels_mtime = os.path.getmtime(PANELS_FILE)
                    except Exception:
                        _panels_mtime = mtime
                    return _panels_cache
                if is_corrupt:
                    print("⚠️ panels.json পড়া যায়নি (ব্যাকআপ সংরক্ষণ করা হয়েছে) — পুরোনো ফাইল অক্ষত রেখে মেমোরি থেকে চলছে।")
                    if _panels_cache is not None:
                        return _panels_cache
                    # পুরোনো ফাইল কখনোই নীরবে ওভাররাইট করা হবে না
                    return json.loads(json.dumps(DEFAULT_PANELS))
            except Exception as e:
                print(f"⚠️ panels.json read error: {e}")
                if _panels_cache is not None:
                    return _panels_cache
                return json.loads(json.dumps(DEFAULT_PANELS))
        initial = json.loads(json.dumps(DEFAULT_PANELS))
        save_panels(initial)
        cfg = dict(load_config())
        synced = list(cfg.get("synced_default_ids", [])) if isinstance(cfg.get("synced_default_ids"), list) else []
        for pid in ("pms_rest", "sharksms", "renosms", "ivasms", "thirdwave", "cniprn", "imssms", "rsayel", "universalp", "universalp_v2_fixed", "universalp_v3_resilient"):
            if pid not in synced:
                synced.append(pid)
        cfg["synced_default_ids"] = synced
        save_config(cfg)
        return initial

def mask_token(token):
    s = str(token or "")
    if len(s) <= 10:
        return s or "N/A"
    return f"{s[:5]}***{s[-5:]}"

def clean_api_token(raw):
    s = str(raw or "").strip()
    s = re.sub(r'^(?:api|token|key)\s*(?:👉|->|=>|:|=|-)?\s*', '', s, flags=re.IGNORECASE).strip()
    s = re.sub(r'^bearer\s+', '', s, flags=re.IGNORECASE).strip()
    s = s.strip('"' + "'" + "`")
    return s

def add_panels_from_input(preset_key, raw_text):
    preset = PANEL_PRESETS.get(preset_key, PANEL_PRESETS["custom"])
    lines = [line.strip() for line in str(raw_text or "").splitlines() if line.strip()]
    if not lines:
        return [], ["কোনো API পাওয়া যায়নি।"]

    with PANELS_LOCK:
        panels = list(load_panels())
        existing_sigs = {
            (str(p.get("url", "")).strip().lower(), get_panel_token(p))
            for p in panels
        }
        existing_ids = {str(p.get("id", "")) for p in panels}
        type_count = sum(1 for p in panels if p.get("type") == preset_key or str(p.get("id", "")).startswith(preset_key))

        added_panels = []
        skipped_reasons = []

        for line in lines:
            custom_name = ""
            url = preset.get("url", "")
            token = ""
            token_param = preset.get("token_param", "token")
            params = dict(preset.get("default_params", {}))
            dynamic_dates = bool(preset.get("dynamic_dates", False))
            date_mode = preset.get("date_mode", "")
            auth_mode = preset.get("auth_mode", "")
            min_poll_interval = float(preset.get("min_poll_interval", 0) or 0)
            max_in_flight = int(preset.get("max_in_flight", 1) or 1)
            track_since_id = bool(preset.get("track_since_id", False))

            if "|" in line:
                parts = [x.strip() for x in line.split("|")]
                if len(parts) >= 3 and re.match(r'^https?://', parts[1], re.IGNORECASE):
                    custom_name = parts[0]
                    url = parts[1]
                    token = clean_api_token(parts[2])
                elif len(parts) >= 2 and re.match(r'^https?://', parts[0], re.IGNORECASE):
                    url = parts[0]
                    token = clean_api_token(parts[1])
                elif len(parts) >= 2:
                    custom_name = parts[0]
                    token = clean_api_token(parts[1])
            elif re.match(r'^https?://', line, re.IGNORECASE):
                parsed = urlparse(line)
                url = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
                qs = parse_qs(parsed.query)
                for k, v_list in qs.items():
                    val = v_list[0] if v_list else ""
                    if k.lower() in ("token", "apikey", "api_key"):
                        token = val
                        if k.lower() in ("api_key", "apikey"):
                            token_param = k
                    elif k.lower() in ("from", "to", "dt1", "dt2", "start_date", "end_date"):
                        continue
                    else:
                        params[k] = val
                if "nexor-iprn.com" in url.lower():
                    params.setdefault("records", 30)
                    params.setdefault("format", "json")
                elif "sharksms.org" in url.lower() or "lamix.org" in url.lower() or "imssms.org" in url.lower() or "rsayel.org" in url.lower():
                    params.setdefault("records", 10)
                    params.setdefault("limit", 10)
                elif "universalp.cc" in url.lower():
                    min_poll_interval = UNIVERSALP_MIN_INTERVAL
                    params.pop("limit", None)
                    params.pop("format", None)
                    try:
                        rec_val = int(params.get("records", 50) or 50)
                    except (TypeError, ValueError):
                        rec_val = 50
                    params["records"] = max(1, min(200, rec_val))
                elif "renosms.com" in url.lower():
                    params.setdefault("records", 50)
                    params.setdefault("limit", 50)
                elif "rezsms.org" in url.lower():
                    dynamic_dates = True
                elif "thirdwave.im" in url.lower():
                    token_param = "api_key"
                    min_poll_interval = 2.1
                    params.pop("records", None)
                    params.setdefault("limit", 20)
                elif "cniprn.cc" in url.lower():
                    min_poll_interval = 0.10
                    max_in_flight = 3
                    params.pop("records", None)
                    params["limit"] = max(100, int(params.get("limit", 100) or 100))
                elif "ivasms.com" in url.lower():
                    if url.rstrip("/").lower().endswith("/api/v1"):
                        url = url.rstrip("/") + "/messages"
                    auth_mode = "bearer"
                    date_mode = "ivas_utc"
                    min_poll_interval = 6.5
                    params.pop("records", None)
                    params.setdefault("per_page", 200)
                elif "/api/rest/messages" in url.lower() or str(token).startswith("pms_"):
                    date_mode = "from_to"
                    track_since_id = True
                    params.pop("records", None)
                    params.setdefault("since_id", 0)
            else:
                token = clean_api_token(line)

            if "ivasms.com" in str(url).lower() or str(token).startswith("sk_live_"):
                if not url or url.rstrip("/").lower().endswith("/api/v1"):
                    url = "https://www.ivasms.com/api/v1/messages"
                auth_mode = "bearer"
                date_mode = "ivas_utc"
                min_poll_interval = min_poll_interval or 6.5
                params.pop("records", None)
                params.setdefault("per_page", 200)

            if "thirdwave.im" in str(url).lower() or str(token).startswith("tw_"):
                if not url:
                    url = "https://thirdwave.im/api/v1/traffic"
                token_param = "api_key"
                min_poll_interval = min_poll_interval or 2.1
                params.pop("records", None)
                params.setdefault("limit", 20)

            if "cniprn.cc" in str(url).lower() or str(token).upper().startswith("CN-"):
                if not url:
                    url = "https://cniprn.cc/api/messages/cdr"
                min_poll_interval = 0.10 if (not min_poll_interval or min_poll_interval > 0.10) else min_poll_interval
                max_in_flight = max(3, max_in_flight)
                params.pop("records", None)
                try:
                    params["limit"] = max(100, int(params.get("limit", 100) or 100))
                except (TypeError, ValueError):
                    params["limit"] = 100

            if "universalp.cc" in str(url).lower():
                min_poll_interval = max(5.5, float(min_poll_interval or 0))
                dynamic_dates = False
                date_mode = ""
                track_since_id = False
                for bad_key in ("limit", "format", "per_page", "dt1", "dt2", "from", "to", "start_date", "end_date", "since_id"):
                    params.pop(bad_key, None)
                try:
                    rec_val = int(params.get("records", 50) or 50)
                except (TypeError, ValueError):
                    rec_val = 50
                params["records"] = max(1, min(200, rec_val))

            if not url:
                skipped_reasons.append(f"URL নেই: {line[:30]}")
                continue
            if not token:
                skipped_reasons.append(f"Token নেই: {line[:30]}")
                continue

            sig = (url.strip().lower(), token.strip())
            if sig in existing_sigs:
                skipped_reasons.append(f"আগেই যুক্ত আছে: {mask_token(token)}")
                continue

            type_count += 1
            new_id = f"{preset_key}_{type_count}"
            while new_id in existing_ids:
                type_count += 1
                new_id = f"{preset_key}_{type_count}"

            params[token_param] = token
            panel_obj = {
                "id": new_id,
                "type": preset_key,
                "name": custom_name or f"{preset['label']} #{type_count}",
                "url": url.strip(),
                "params": params,
                "enabled": True
            }
            if token_param != "token":
                panel_obj["token_param"] = token_param
            if dynamic_dates:
                panel_obj["dynamic_dates"] = True
            if date_mode:
                panel_obj["date_mode"] = date_mode
            if auth_mode:
                panel_obj["auth_mode"] = auth_mode
            if min_poll_interval:
                panel_obj["min_poll_interval"] = min_poll_interval
            if max_in_flight > 1:
                panel_obj["max_in_flight"] = max_in_flight
            if track_since_id:
                panel_obj["track_since_id"] = True

            panels.append(panel_obj)
            existing_sigs.add(sig)
            existing_ids.add(new_id)
            added_panels.append(panel_obj)

        if added_panels:
            save_panels(panels)

    results = []
    for p in added_panels:
        msgs, last_id = fetch_panel_messages(p, use_cursor=True, return_meta=True)
        with SEEN_LOCK:
            for m in msgs:
                seen_messages[get_message_key(m)] = True
        if msgs:
            save_seen(seen_messages, async_write=False)
        if p.get("track_since_id") and last_id is not None:
            save_panel_cursor(p.get("id", ""), last_id)
        health = panel_health.get(p["id"], {})
        results.append((p, health))

    return results, skipped_reasons

def toggle_panel_by_id(panel_id):
    with PANELS_LOCK:
        panels = json.loads(json.dumps(load_panels()))
        for p in panels:
            if p.get("id") == panel_id:
                p["enabled"] = not p.get("enabled", True)
                save_panels(panels)
                return p
    return None

def delete_panel_by_id(panel_id):
    with PANELS_LOCK:
        panels = json.loads(json.dumps(load_panels()))
        target = None
        remaining = []
        for p in panels:
            if p.get("id") == panel_id:
                target = p
            else:
                remaining.append(p)
        if target is not None:
            save_panels(remaining)
            panel_health.pop(panel_id, None)
        return target

# ── কনফিগারেশন হেল্পার ──
def load_config():
    global _config_cache, _config_mtime
    with CONFIG_LOCK:
        if os.path.exists(CONFIG_FILE):
            try:
                mtime = os.path.getmtime(CONFIG_FILE)
                if _config_cache is not None and _config_mtime == mtime:
                    return _config_cache
                data, is_corrupt = _read_json_file_safe(CONFIG_FILE, expected_type=dict, backup_on_corrupt=False)
                if not is_corrupt and isinstance(data, dict):
                    _config_cache = data
                    _config_mtime = mtime
                    return _config_cache
            except Exception:
                if _config_cache is not None:
                    return _config_cache
        default_cfg = {
            "num_per_request": 1,
            "max_change_per_min": 20,
            "leaderboard_limit": 10,
            "method_text": "❌ বর্তমানে কোনো মেথড যুক্ত করা হয়নি।",
            "auto_file_mode": False
        }
        if _config_cache is None:
            _config_cache = default_cfg
        return _config_cache

def save_config(config_data):
    global _config_cache, _config_mtime
    with CONFIG_LOCK:
        tmp_file = f"{CONFIG_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(config_data, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, CONFIG_FILE)
        _config_cache = config_data
        try:
            _config_mtime = os.path.getmtime(CONFIG_FILE)
        except Exception:
            _config_mtime = None

def get_number_count_setting():
    return load_config().get("num_per_request", 1)

def set_number_count_setting(count):
    cfg = dict(load_config())
    cfg["num_per_request"] = count
    save_config(cfg)

def get_max_change_limit():
    return load_config().get("max_change_per_min", 20)

def set_max_change_limit(limit):
    cfg = dict(load_config())
    cfg["max_change_per_min"] = limit
    save_config(cfg)

def get_lb_limit():
    return load_config().get("leaderboard_limit", 10)

def set_lb_limit(limit):
    cfg = dict(load_config())
    cfg["leaderboard_limit"] = limit
    save_config(cfg)

def get_method_text():
    return load_config().get("method_text", "❌ বর্তমানে কোনো মেথড যুক্ত করা হয়নি।")

def set_method_text(text):
    cfg = dict(load_config())
    cfg["method_text"] = text
    save_config(cfg)

def is_auto_file_mode():
    return bool(load_config().get("auto_file_mode", False))

def set_auto_file_mode(enabled):
    cfg = dict(load_config())
    cfg["auto_file_mode"] = bool(enabled)
    save_config(cfg)

# ==================== [ Balance / Withdraw / Refer / USD / Rate সিস্টেম ] ====================
BN_DIGITS_MAP = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
EN_DIGITS_MAP = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")

def to_bn_num(val):
    return str(val).translate(BN_DIGITS_MAP)

def parse_number_input(raw_text):
    clean = str(raw_text or "").strip().translate(EN_DIGITS_MAP)
    clean = clean.replace(",", "")
    return float(clean)

def _natural_sort_key(text):
    """🇮🇹 Facebook1, Facebook2, ..., Facebook10, Facebook24 সিরিয়ালে সাজানোর জন্য"""
    s = re.sub(r'^[^A-Za-z0-9ঀ-৿]+', '', str(text or '')).strip().lower()
    return [int(tok) if tok.isdigit() else tok for tok in re.split(r'(\d+)', s)]

def _get_platform_service_group(plat_name):
    """সার্ভিস অনুযায়ী গ্রুপ করে: Facebook1..25 -> Facebook, Instagram* -> Instagram, WhatsApp* -> WhatsApp"""
    raw = str(plat_name or "").strip()
    if re.search(r"instagram|\binsta\b|\big\b", raw, re.IGNORECASE):
        return "Instagram", "📸"
    if re.search(r"facebook|\bfb\b", raw, re.IGNORECASE):
        return "Facebook", "📘"
    if re.search(r"whatsapp|\bwa\b", raw, re.IGNORECASE):
        return "WhatsApp", "💬"
    if re.search(r"telegram|\btg\b", raw, re.IGNORECASE):
        return "Telegram", "✈️"
    if re.search(r"tiktok", raw, re.IGNORECASE):
        return "TikTok", "🎵"
    if re.search(r"google|gmail", raw, re.IGNORECASE):
        return "Google", "🔍"
    if re.search(r"\bimo\b", raw, re.IGNORECASE):
        return "IMO", "💬"
    if re.search(r"twitter|\bx\b", raw, re.IGNORECASE):
        return "Twitter", "🐦"
    # কাস্টম সার্ভিস: শুরুতে থাকা ফ্ল্যাগ ও শেষের সংখ্যা বাদ দিয়ে নাম
    clean = re.sub(r'^[^A-Za-z0-9ঀ-৿]+', '', raw).strip()
    clean = re.sub(r'[-_\s]*\d+$', '', clean).strip()
    return (clean or raw or "Other"), "📱"

def fmt_rate_short_bn(paisa, unit="paisa"):
    paisa = int(round(paisa or 0))
    if paisa <= 0:
        return ""
    if unit == "paisa" or paisa < 100:
        return f"{to_bn_num(paisa)} পয়সা"
    taka_val = paisa // 100 if paisa % 100 == 0 else f"{paisa / 100:.2f}"
    return f"{to_bn_num(taka_val)} টাকা"

def fmt_amount_bn(paisa, unit="taka"):
    paisa = int(round(paisa or 0))
    sign = "-" if paisa < 0 else ""
    ap = abs(paisa)
    if unit == "paisa" and ap < 100:
        return f"{sign}{to_bn_num(ap)} পয়সা"
    if ap % 100 == 0:
        return f"{sign}{to_bn_num(ap // 100)} টাকা"
    if unit == "paisa":
        return f"{sign}{to_bn_num(ap)} পয়সা ({to_bn_num(f'{ap/100:.2f}')} ৳)"
    return f"{sign}{to_bn_num(ap // 100)} টাকা {to_bn_num(ap % 100)} পয়সা"

def fmt_amount_en(paisa, unit="taka"):
    paisa = int(round(paisa or 0))
    sign = "-" if paisa < 0 else ""
    ap = abs(paisa)
    if ap < 100:
        return f"{sign}{ap} পয়সা"
    if ap % 100 == 0:
        return f"{sign}{ap // 100} টাকা"
    if unit == "paisa":
        return f"{sign}{ap} পয়সা"
    return f"{sign}{ap // 100} টাকা {ap % 100} পয়সা"

def fmt_inbox_balance_str(paisa):
    paisa = int(round(paisa or 0))
    sign = "-" if paisa < 0 else ""
    ap = abs(paisa)
    return f"{sign}৳{ap / 100:.2f} ({sign}{ap // 100} টাকা {ap % 100} পয়সা)"

def fmt_balance_lines(paisa):
    paisa = int(round(paisa or 0))
    usd_rate = get_usd_rate()
    safe_rate = usd_rate if usd_rate > 0 else 122.0
    sign = "-" if paisa < 0 else ""
    ap = abs(paisa)
    bdt_str = f"{sign}৳{to_bn_num(f'{ap / 100:.2f}')}"
    breakdown = f"{sign}{to_bn_num(ap // 100)} টাকা {to_bn_num(ap % 100)} পয়সা"
    usd_val = (paisa / 100.0) / safe_rate
    return (
        f"💰 <b>ব্যালেন্স:</b> {bdt_str} ({breakdown})\n"
        f"💵 <b>USD মান:</b> <code>${usd_val:.4f}</code>"
    )

def get_bot_username_safe():
    global _BOT_USERNAME_CACHE
    if _BOT_USERNAME_CACHE:
        return _BOT_USERNAME_CACHE
    try:
        me = bot.get_me()
        if getattr(me, "username", None):
            _BOT_USERNAME_CACHE = me.username
            return _BOT_USERNAME_CACHE
    except Exception:
        pass
    return "new_1_otp_bot"

def is_wallet_menu_enabled():
    return bool(load_config().get("wallet_menu_enabled", False))

def set_wallet_menu_enabled(enabled):
    cfg = dict(load_config())
    cfg["wallet_menu_enabled"] = bool(enabled)
    save_config(cfg)

def get_usd_rate():
    try:
        val = float(load_config().get("usd_rate", 122.0))
        return val if val > 0 else 122.0
    except Exception:
        return 122.0

def set_usd_rate(rate):
    cfg = dict(load_config())
    cfg["usd_rate"] = round(float(rate), 4)
    save_config(cfg)

def get_min_withdraw_paisa():
    try:
        return max(0, int(load_config().get("min_withdraw_paisa", 2000)))
    except Exception:
        return 2000

def set_min_withdraw_paisa(paisa):
    cfg = dict(load_config())
    cfg["min_withdraw_paisa"] = max(0, int(round(paisa)))
    save_config(cfg)

def normalize_otp_group_link(raw_link):
    s = str(raw_link or "").strip()
    if not s:
        return ""
    if s.startswith("@") and len(s) > 1:
        return f"https://t.me/{s[1:]}"
    if s.startswith("t.me/") or s.startswith("telegram.me/"):
        return f"https://{s}"
    if s.startswith("http://") or s.startswith("https://"):
        return s
    return ""

DEFAULT_OTP_GROUP_LINK = "https://t.me/BD_NUMBERS_GROUP"

def get_otp_group_link():
    cfg = load_config()
    return normalize_otp_group_link(cfg.get("otp_group_link", "")) or DEFAULT_OTP_GROUP_LINK

def set_otp_group_link(link):
    cfg = dict(load_config())
    cfg["otp_group_link"] = normalize_otp_group_link(link)
    save_config(cfg)

def get_referral_join_bonus():
    cfg = load_config()
    paisa = int(cfg.get("referral_bonus_paisa", 100) or 0)
    unit = str(cfg.get("referral_bonus_unit", "taka"))
    return paisa, unit

def set_referral_join_bonus(paisa, unit):
    cfg = dict(load_config())
    cfg["referral_bonus_paisa"] = max(0, int(round(paisa)))
    cfg["referral_bonus_unit"] = "paisa" if unit == "paisa" else "taka"
    save_config(cfg)

def get_referral_work_bonus():
    cfg = load_config()
    paisa = int(cfg.get("referral_work_bonus_paisa", 10) or 0)
    unit = str(cfg.get("referral_work_bonus_unit", "paisa"))
    return paisa, unit

def set_referral_work_bonus(paisa, unit):
    cfg = dict(load_config())
    cfg["referral_work_bonus_paisa"] = max(0, int(round(paisa)))
    cfg["referral_work_bonus_unit"] = "paisa" if unit == "paisa" else "taka"
    save_config(cfg)

# ── JSON ফাইল হেল্পার (balances / referrals / withdraws / option_rates) ──
def _read_json_dict(path):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}

def _write_json_atomic(path, data):
    tmp_file = f"{path}.tmp"
    with open(tmp_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp_file, path)

def load_balances():
    with WALLET_LOCK:
        return _read_json_dict(BALANCES_FILE)

def get_user_balance_paisa(user_id):
    with WALLET_LOCK:
        data = _read_json_dict(BALANCES_FILE)
        try:
            return int(data.get(str(user_id), 0) or 0)
        except Exception:
            return 0

def add_user_balance_paisa(user_id, delta_paisa):
    with WALLET_LOCK:
        data = _read_json_dict(BALANCES_FILE)
        uid = str(user_id)
        cur = int(data.get(uid, 0) or 0)
        new_bal = max(0, cur + int(round(delta_paisa)))
        data[uid] = new_bal
        _write_json_atomic(BALANCES_FILE, data)
        return new_bal

def set_user_balance_paisa(user_id, value_paisa):
    with WALLET_LOCK:
        data = _read_json_dict(BALANCES_FILE)
        uid = str(user_id)
        new_bal = max(0, int(round(value_paisa)))
        data[uid] = new_bal
        _write_json_atomic(BALANCES_FILE, data)
        return new_bal

def get_all_balances_summary():
    with WALLET_LOCK:
        data = _read_json_dict(BALANCES_FILE)
        total_users = len(data)
        nonzero_users = 0
        total_paisa = 0
        for val in data.values():
            try:
                p = int(val or 0)
            except Exception:
                p = 0
            if p > 0:
                nonzero_users += 1
                total_paisa += p
        return total_users, nonzero_users, total_paisa

def reset_all_balances_to_zero():
    with WALLET_LOCK:
        data = _read_json_dict(BALANCES_FILE)
        nonzero_users = 0
        total_paisa = 0
        reset_data = {}
        for uid, val in data.items():
            try:
                p = int(val or 0)
            except Exception:
                p = 0
            if p > 0:
                nonzero_users += 1
                total_paisa += p
            reset_data[str(uid)] = 0
        _write_json_atomic(BALANCES_FILE, reset_data)
        return len(reset_data), nonzero_users, total_paisa

def load_option_rates():
    with RATES_LOCK:
        return _read_json_dict(OPTION_RATES_FILE)

def set_option_rate(option_name, paisa, unit="paisa"):
    clean = str(option_name or "").strip()
    if not clean:
        return None
    with RATES_LOCK:
        data = _read_json_dict(OPTION_RATES_FILE)
        key = clean.lower()
        data[key] = {
            "name": clean,
            "paisa": max(0, int(round(paisa))),
            "unit": "paisa" if unit == "paisa" else "taka"
        }
        _write_json_atomic(OPTION_RATES_FILE, data)
        return data[key]

def _norm_rate_exact(text):
    return " ".join(str(text or "").strip().lower().split())

def get_option_rate(option_name, fallback_service=""):
    with RATES_LOCK:
        data = _read_json_dict(OPTION_RATES_FILE)
    opt_raw = str(option_name or "").strip()
    fb_raw = str(fallback_service or "").strip()
    # অপশনের নাম থাকলে শুধু ওই অপশনের নিজস্ব হুবহু (exact) রেটই চেক হবে — কোনো সাবস্ট্রিং বা অন্য অপশনের fallback নেই
    target = opt_raw if opt_raw else fb_raw
    key = _norm_rate_exact(target)
    if not key:
        return 0, "paisa", ""
    for rk, rv in data.items():
        if isinstance(rv, dict) and _norm_rate_exact(rk) == key:
            paisa = int(rv.get("paisa", 0) or 0)
            if paisa <= 0:
                return 0, "paisa", str(rv.get("name", target))
            return paisa, str(rv.get("unit", "paisa")), str(rv.get("name", target))
    return 0, "paisa", target

def get_option_button_suffix(option_name):
    paisa, unit, _ = get_option_rate(option_name)
    if paisa <= 0:
        return ""
    return f"- {fmt_rate_short_bn(paisa, unit)}"

def get_all_rate_options():
    seen = {}
    for opt in get_all_option_names_for_admin():
        seen[opt.strip().lower()] = opt
    for s in SERVICE_LIST:
        nm = s.get("name", "").strip()
        if nm and nm.lower() not in seen:
            seen[nm.lower()] = nm
    for rv in load_option_rates().values():
        if isinstance(rv, dict) and rv.get("name"):
            nm = str(rv["name"]).strip()
            if nm.lower() not in seen:
                seen[nm.lower()] = nm
    return sorted(seen.values(), key=_natural_sort_key)

def load_referrals():
    with REFERRAL_LOCK:
        return _read_json_dict(REFERRALS_FILE)

def get_user_ref_info(user_id):
    with REFERRAL_LOCK:
        data = _read_json_dict(REFERRALS_FILE)
        return dict(data.get(str(user_id), {"referred_by": None, "count": 0, "earned_paisa": 0}))

def record_referral_if_new(new_user_id, ref_user_id, is_brand_new_user):
    """নতুন ইউজার রেফার লিঙ্ক দিয়ে /start করলে রেফারকারী সংরক্ষণ করে।"""
    if not is_brand_new_user:
        return None
    nuid = str(new_user_id)
    ruid = str(ref_user_id or "").strip()
    if not ruid or not re.fullmatch(r"\d+", ruid) or ruid == nuid:
        return None
    with REFERRAL_LOCK:
        data = _read_json_dict(REFERRALS_FILE)
        new_rec = data.get(nuid, {"referred_by": None, "count": 0, "earned_paisa": 0, "children": []})
        if new_rec.get("referred_by"):
            return None
        new_rec["referred_by"] = ruid
        new_rec["join_bonus_paid"] = False
        new_rec["joined_at"] = time.strftime("%Y-%m-%d %H:%M")
        data[nuid] = new_rec

        ref_rec = data.get(ruid, {"referred_by": None, "count": 0, "earned_paisa": 0, "children": []})
        children = list(ref_rec.get("children", []) or [])
        if nuid not in children:
            children.append(nuid)
        ref_rec["children"] = children
        ref_rec["count"] = len(children)
        data[ruid] = ref_rec
        _write_json_atomic(REFERRALS_FILE, data)
    return ruid

def try_pay_pending_join_bonus(member_user_id):
    """ইউজার ভেরিফিকেশন গ্রুপ/চ্যানেলে জয়েন করলে (বা কোনো গ্রুপ না থাকলে) রেফারকারীকে জয়েন বোনাস দেয়।"""
    nuid = str(member_user_id)
    # ভেরিফিকেশন গ্রুপ/চ্যানেল থাকলে আগে চেক করি জয়েন করেছে কিনা
    chats = load_verify_chats()
    if chats:
        ok, _ = is_user_verified(int(member_user_id))
        if not ok:
            return None
    with REFERRAL_LOCK:
        data = _read_json_dict(REFERRALS_FILE)
        new_rec = data.get(nuid)
        if not new_rec or not new_rec.get("referred_by") or new_rec.get("join_bonus_paid"):
            return None
        ruid = str(new_rec["referred_by"])
        join_paisa, join_unit = get_referral_join_bonus()
        new_rec["join_bonus_paid"] = True
        new_rec["verified_at"] = time.strftime("%Y-%m-%d %H:%M")
        data[nuid] = new_rec
        ref_rec = data.get(ruid, {"referred_by": None, "count": 0, "earned_paisa": 0, "children": []})
        ref_rec["earned_paisa"] = int(ref_rec.get("earned_paisa", 0) or 0) + join_paisa
        data[ruid] = ref_rec
        _write_json_atomic(REFERRALS_FILE, data)
    if join_paisa > 0:
        new_bal = add_user_balance_paisa(ruid, join_paisa)
        return ruid, join_paisa, join_unit, new_bal
    return ruid, 0, join_unit, get_user_balance_paisa(ruid)

def notify_referrer_join_bonus(member_user_id, member_name):
    res = try_pay_pending_join_bonus(member_user_id)
    if not res:
        return False
    ref_uid, bonus_paisa, join_unit, ref_new_bal = res
    safe_name = html.escape(str(member_name or "User"))
    try:
        if bonus_paisa > 0:
            msg_text = (
                f"🎉 <b>নতুন রেফার যুক্ত হয়েছে এবং বোনাস যোগ হয়েছে!</b>\n\n"
                f"👤 নতুন মেম্বার: <b>{safe_name}</b>\n"
                f"➕ আপনি পেয়েছেন: <b>{fmt_amount_bn(bonus_paisa, join_unit)}</b>\n"
                f"{fmt_balance_lines(ref_new_bal)}"
            )
        else:
            msg_text = (
                f"🎉 <b>নতুন রেফার যুক্ত হয়েছে!</b>\n\n"
                f"👤 নতুন মেম্বার: <b>{safe_name}</b>\n"
                f"📌 আপনার রেফার লিঙ্কে নতুন একজন মেম্বার যুক্ত হয়েছেন।"
            )
        bot.send_message(int(ref_uid), msg_text, parse_mode="HTML")
    except Exception:
        pass
    return True

def get_referral_children_list(user_id):
    with REFERRAL_LOCK:
        data = _read_json_dict(REFERRALS_FILE)
    rec = data.get(str(user_id), {})
    children = list(rec.get("children", []) or [])
    # পুরনো ডাটাতে children না থাকলে referred_by দেখে লিস্ট বানিয়ে নেওয়া
    seen = set(str(c) for c in children)
    for k, v in data.items():
        if isinstance(v, dict) and str(v.get("referred_by")) == str(user_id) and str(k) not in seen:
            children.append(str(k))
            seen.add(str(k))
    return children, data

def credit_referral_work_bonus(member_user_id, label_name):
    info = get_user_ref_info(member_user_id)
    ref_uid = info.get("referred_by")
    if not ref_uid or str(ref_uid) == str(member_user_id):
        return None
    bonus_paisa, bonus_unit = get_referral_work_bonus()
    if bonus_paisa <= 0:
        return None
    with REFERRAL_LOCK:
        data = _read_json_dict(REFERRALS_FILE)
        ref_rec = data.get(str(ref_uid), {"referred_by": None, "count": 0, "earned_paisa": 0})
        ref_rec["earned_paisa"] = int(ref_rec.get("earned_paisa", 0) or 0) + bonus_paisa
        data[str(ref_uid)] = ref_rec
        _write_json_atomic(REFERRALS_FILE, data)
    new_bal = add_user_balance_paisa(ref_uid, bonus_paisa)
    return str(ref_uid), bonus_paisa, bonus_unit, new_bal, label_name

def load_withdraws():
    with WITHDRAW_LOCK:
        return _read_json_dict(WITHDRAWS_FILE)

def create_withdraw_request(user_id, user_name, method, account, amount_paisa):
    usd_rate = get_usd_rate()
    usd_eq = round((amount_paisa / 100.0) / max(usd_rate, 1.0), 4)
    with WITHDRAW_LOCK:
        data = _read_json_dict(WITHDRAWS_FILE)
        req_id = f"WD{int(time.time() * 1000) % 1000000}"
        while req_id in data:
            req_id = f"WD{random.randint(100000, 999999)}"
        rec = {
            "id": req_id,
            "user_id": str(user_id),
            "user_name": str(user_name or "User"),
            "method": method,
            "account": str(account),
            "amount_paisa": int(amount_paisa),
            "usd_amount": usd_eq,
            "status": "pending",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S")
        }
        data[req_id] = rec
        _write_json_atomic(WITHDRAWS_FILE, data)
        return rec

def update_withdraw_status(req_id, status):
    with WITHDRAW_LOCK:
        data = _read_json_dict(WITHDRAWS_FILE)
        rec = data.get(str(req_id))
        if not rec or rec.get("status") != "pending":
            return None
        rec["status"] = status
        rec["resolved_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        data[str(req_id)] = rec
        _write_json_atomic(WITHDRAWS_FILE, data)
        return rec

WITHDRAW_METHODS_MAP = {
    "bKash": "বিকাশ (bKash)",
    "Rocket": "রকেট (Rocket)",
    "Nagad": "নগদ (Nagad)",
    "Binance": "বাইনান্স (Binance)",
}

def _build_option_rates_keyboard():
    opts = get_all_rate_options()
    kb = types.InlineKeyboardMarkup(row_width=1)
    for opt in opts:
        paisa, unit, _ = get_option_rate(opt)
        label = f"{opt}- {fmt_rate_short_bn(paisa, unit)}" if paisa > 0 else f"{opt}"
        kb.add(types.InlineKeyboardButton(
            label,
            callback_data=f"admin_rate_pick:{_option_hash(opt)}"
        ))
    kb.add(types.InlineKeyboardButton("✏️ নতুন অপশনের নাম লিখে রেট দিন", callback_data="admin_rate_custom"))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return kb

def _run_auto_start_all(notify_chat_id):
    users = load_users_data()
    total = len(users)
    if total == 0:
        bot.send_message(notify_chat_id, "ℹ️ এখনো কোনো মেম্বার রেজিস্টার করা নেই।")
        return
    status_msg = bot.send_message(
        notify_chat_id,
        f"🚀 <b>{total}</b> জন মেম্বারের ইনবক্সে অটো-স্টার্ট পাঠানো হচ্ছে...",
        parse_mode="HTML"
    )
    ok_count = 0
    fail_count = 0
    for uid in list(users.keys()):
        try:
            uinfo = users.get(str(uid), {})
            fname = html.escape(str(uinfo.get("first_name", "User") or "User"))
            markup = build_main_reply_markup(int(uid))
            bot.send_message(
                int(uid),
                f"👋 <b>Welcome {fname}</b>\n\n"
                f"✅ বটটি নতুন আপডেটসহ আপনার ইনবক্সে অটোমেটিক স্টার্ট করা হয়েছে!\n"
                f"নিচের বাটনগুলো থেকে আপনার কাজ, ব্যালেন্স, উইথড্র ও রেফার অপশন ব্যবহার করুন।",
                parse_mode="HTML",
                reply_markup=markup
            )
            ok_count += 1
            time.sleep(0.05)
        except Exception:
            fail_count += 1
    try:
        bot.edit_message_text(
            f"✅ <b>অটো-স্টার্ট সম্পন্ন হয়েছে!</b>\n\n"
            f"🟢 চালু হয়েছে: <b>{ok_count}</b> জন\n"
            f"🔴 ব্লক/ব্যর্থ: <b>{fail_count}</b> জন",
            chat_id=notify_chat_id,
            message_id=status_msg.message_id,
            parse_mode="HTML"
        )
    except Exception:
        bot.send_message(
            notify_chat_id,
            f"✅ অটো-স্টার্ট সম্পন্ন! সফল: {ok_count} জন | ব্যর্থ: {fail_count} জন"
        )
# =============================================================================================


# ── ৬+ সংখ্যার কোড ফিল্টার ম্যানেজমেন্ট (min_otp_6_users.json) ──
def load_min_otp_6_users():
    global _min6_cache, _min6_mtime
    with MIN_OTP_6_LOCK:
        if os.path.exists(MIN_OTP_6_FILE):
            try:
                mtime = os.path.getmtime(MIN_OTP_6_FILE)
                if _min6_cache is not None and _min6_mtime == mtime:
                    return _min6_cache
                with open(MIN_OTP_6_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        _min6_cache = [str(x) for x in data]
                        _min6_mtime = mtime
                        return _min6_cache
            except Exception:
                if _min6_cache is not None:
                    return _min6_cache
        if _min6_cache is None:
            _min6_cache = []
        return _min6_cache

def save_min_otp_6_users(users_list):
    global _min6_cache, _min6_mtime
    with MIN_OTP_6_LOCK:
        clean_list = [str(x) for x in users_list]
        tmp_file = f"{MIN_OTP_6_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(clean_list, f, indent=4)
        os.replace(tmp_file, MIN_OTP_6_FILE)
        _min6_cache = clean_list
        try:
            _min6_mtime = os.path.getmtime(MIN_OTP_6_FILE)
        except Exception:
            _min6_mtime = None

def is_user_min_otp_6(user_id):
    return str(user_id) in load_min_otp_6_users()

def add_min_otp_6_user(user_id):
    with MIN_OTP_6_LOCK:
        items = list(load_min_otp_6_users())
        uid = str(user_id).strip()
        if uid and uid not in items:
            items.append(uid)
            save_min_otp_6_users(items)
            return True
        return False

def remove_min_otp_6_user(user_id):
    with MIN_OTP_6_LOCK:
        items = list(load_min_otp_6_users())
        uid = str(user_id).strip()
        updated = [x for x in items if x != uid]
        removed = len(updated) != len(items)
        if removed:
            save_min_otp_6_users(updated)
        return removed

# ── ইনস্টাগ্রাম ব্লকড ইউজার ম্যানেজমেন্ট (no_ig_users.json) ──
def load_no_ig_users():
    global _noig_cache, _noig_mtime
    with NO_IG_LOCK:
        if os.path.exists(NO_IG_USERS_FILE):
            try:
                mtime = os.path.getmtime(NO_IG_USERS_FILE)
                if _noig_cache is not None and _noig_mtime == mtime:
                    return _noig_cache
                with open(NO_IG_USERS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        _noig_cache = [str(x) for x in data]
                        _noig_mtime = mtime
                        return _noig_cache
            except Exception:
                if _noig_cache is not None:
                    return _noig_cache
        if _noig_cache is None:
            _noig_cache = []
        return _noig_cache

def save_no_ig_users(users_list):
    global _noig_cache, _noig_mtime
    with NO_IG_LOCK:
        clean_list = [str(x) for x in users_list]
        tmp_file = f"{NO_IG_USERS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(clean_list, f, indent=4)
        os.replace(tmp_file, NO_IG_USERS_FILE)
        _noig_cache = clean_list
        try:
            _noig_mtime = os.path.getmtime(NO_IG_USERS_FILE)
        except Exception:
            _noig_mtime = None

def is_user_no_ig(user_id):
    return str(user_id) in load_no_ig_users()

def add_no_ig_user(user_id):
    with NO_IG_LOCK:
        items = list(load_no_ig_users())
        uid = str(user_id).strip()
        if uid and uid not in items:
            items.append(uid)
            save_no_ig_users(items)
            return True
        return False

def remove_no_ig_user(user_id):
    with NO_IG_LOCK:
        items = list(load_no_ig_users())
        uid = str(user_id).strip()
        updated = [x for x in items if x != uid]
        removed = len(updated) != len(items)
        if removed:
            save_no_ig_users(updated)
        return removed

# ── অটো ফাইল রিকোয়েস্ট ম্যানেজমেন্ট (file_requests.json) ──
def load_file_requests():
    with REQUESTS_LOCK:
        if os.path.exists(FILE_REQUESTS_FILE):
            try:
                with open(FILE_REQUESTS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        return data
            except Exception:
                pass
        return {}

def save_file_requests(data):
    with REQUESTS_LOCK:
        tmp_file = f"{FILE_REQUESTS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_file, FILE_REQUESTS_FILE)

def get_pending_request_for_user(user_id):
    with REQUESTS_LOCK:
        reqs = load_file_requests()
        uid = str(user_id)
        for req_id, r in reqs.items():
            if str(r.get("user_id")) == uid and r.get("status") == "pending":
                return req_id, r
        return None, None

def create_file_request(user_id):
    with REQUESTS_LOCK:
        reqs = load_file_requests()
        req_id = f"req_{user_id}_{int(time.time() * 1000)}"
        reqs[req_id] = {
            "user_id": str(user_id),
            "status": "pending",
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "admin_msgs": {}
        }
        save_file_requests(reqs)
        return req_id, reqs[req_id]

def update_file_request(req_id, **fields):
    with REQUESTS_LOCK:
        reqs = load_file_requests()
        if req_id in reqs:
            reqs[req_id].update(fields)
            save_file_requests(reqs)
            return reqs[req_id]
        return None

# ── Support ID Management ──
def load_support_ids():
    if os.path.exists(SUPPORT_FILE):
        try:
            with open(SUPPORT_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_support_ids(data):
    with open(SUPPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def add_support_id(username):
    username = str(username).strip()
    if username and not username.startswith("@"):
        username = "@" + username
    items = load_support_ids()
    if username and username not in items:
        items.append(username)
        save_support_ids(items)
    return username

def delete_support_id(username):
    username = str(username).strip()
    if username and not username.startswith("@"):
        username = "@" + username
    items = [x for x in load_support_ids() if str(x).lower() != username.lower()]
    save_support_ids(items)
    return len(items)

# ── Bulk Number Admin Management ──
def load_bulk_admins():
    with BULK_ADMINS_LOCK:
        if os.path.exists(BULK_ADMINS_FILE):
            try:
                with open(BULK_ADMINS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return data if isinstance(data, list) else []
            except Exception:
                return []
        return []

def save_bulk_admins(data):
    with BULK_ADMINS_LOCK:
        tmp_file = f"{BULK_ADMINS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, BULK_ADMINS_FILE)

def _normalize_bulk_admin_entry(raw):
    val = str(raw or "").strip()
    if not val:
        return ""
    if val.startswith("https://t.me/") or val.startswith("http://t.me/"):
        path = val.split("t.me/", 1)[1].strip("/").split("/", 1)[0]
        if not path or path.startswith("+"):
            return ""
        val = "@" + path.lstrip("@")
    if re.fullmatch(r"\d+", val):
        return val
    val = val.lstrip("@").strip()
    if not val or " " in val:
        return ""
    return f"@{val}"

def add_bulk_admins_from_input(raw_text):
    with BULK_ADMINS_LOCK:
        items = load_bulk_admins()
        existing_lower = {str(x).strip().lower() for x in items}
        added = []
        skipped = []
        for line in str(raw_text or "").splitlines():
            for part in line.split(","):
                raw_part = part.strip()
                if not raw_part:
                    continue
                norm = _normalize_bulk_admin_entry(raw_part)
                if not norm:
                    skipped.append(raw_part)
                    continue
                if norm.lower() in existing_lower:
                    skipped.append(norm)
                    continue
                items.append(norm)
                existing_lower.add(norm.lower())
                added.append(norm)
        if added:
            save_bulk_admins(items)
        return added, skipped

def delete_bulk_admin_by_index(idx):
    with BULK_ADMINS_LOCK:
        items = load_bulk_admins()
        if 0 <= idx < len(items):
            removed = items.pop(idx)
            save_bulk_admins(items)
            return removed
        return None

# ── Hidden Options (Platform) Management ──
def load_hidden_options():
    with HIDDEN_OPTIONS_LOCK:
        if os.path.exists(HIDDEN_OPTIONS_FILE):
            try:
                with open(HIDDEN_OPTIONS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return [str(x).strip() for x in data if str(x).strip()]
            except Exception:
                pass
        return []

def save_hidden_options(options_list):
    with HIDDEN_OPTIONS_LOCK:
        tmp_file = f"{HIDDEN_OPTIONS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(options_list, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, HIDDEN_OPTIONS_FILE)

def is_option_hidden(option_name):
    target = str(option_name or "").strip().lower()
    if not target:
        return False
    return any(str(x).strip().lower() == target for x in load_hidden_options())

def set_option_hidden(option_name, hidden=True):
    clean = str(option_name or "").strip()
    if not clean:
        return False
    with HIDDEN_OPTIONS_LOCK:
        items = load_hidden_options()
        filtered = [x for x in items if x.strip().lower() != clean.lower()]
        if hidden:
            filtered.append(clean)
        changed = (len(filtered) != len(items)) or hidden
        save_hidden_options(filtered)
        return changed

def toggle_hidden_option(option_name):
    clean = str(option_name or "").strip()
    if not clean:
        return False, ""
    with HIDDEN_OPTIONS_LOCK:
        items = load_hidden_options()
        target_lower = clean.lower()
        currently_hidden = any(x.strip().lower() == target_lower for x in items)
        if currently_hidden:
            updated = [x for x in items if x.strip().lower() != target_lower]
            save_hidden_options(updated)
            return False, clean
        items.append(clean)
        save_hidden_options(items)
        return True, clean

def clear_hidden_options():
    with HIDDEN_OPTIONS_LOCK:
        save_hidden_options([])

def _option_hash(option_name):
    return hashlib.md5(str(option_name or "").strip().lower().encode("utf-8")).hexdigest()[:12]

def get_all_option_names_for_admin():
    seen_lower = {}
    if os.path.exists(NUMBERS_DIR):
        for plat in sorted(os.listdir(NUMBERS_DIR), key=lambda s: s.lower()):
            if os.path.isdir(os.path.join(NUMBERS_DIR, plat)):
                seen_lower[plat.strip().lower()] = plat
    for h in load_hidden_options():
        hl = h.strip().lower()
        if hl and hl not in seen_lower:
            seen_lower[hl] = h
    return sorted(seen_lower.values(), key=_natural_sort_key)

def delete_option_data(option_name, delete_folder=True):
    """
    যেকোনো অপশনের (যেমন Facebook1, Facebook2, Instagram) সব নাম্বার ফাইল
    অথবা পুরো অপশন ফোল্ডার + সব নাম্বার নিরাপদে ডিলিট করে।
    Returns: (deleted_files, deleted_numbers, folder_deleted)
    """
    clean_opt = str(option_name or "").strip()
    if not clean_opt:
        return 0, 0, False

    deleted_files = 0
    deleted_numbers = 0
    folder_deleted = False

    with NUMBERS_POOL_LOCK:
        target_dir = None
        base_real = os.path.realpath(NUMBERS_DIR)
        if os.path.exists(NUMBERS_DIR):
            opt_lower = clean_opt.lower()
            for entry in os.listdir(NUMBERS_DIR):
                cand = os.path.join(NUMBERS_DIR, entry)
                if os.path.isdir(cand) and entry.strip().lower() == opt_lower:
                    cand_real = os.path.realpath(cand)
                    if os.path.commonpath([base_real, cand_real]) == base_real and cand_real != base_real:
                        target_dir = cand_real
                        break

        if target_dir and os.path.isdir(target_dir):
            for root, _, files in os.walk(target_dir):
                for fname in files:
                    fpath = os.path.join(root, fname)
                    if fname.lower().endswith(".txt"):
                        deleted_files += 1
                        try:
                            with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                                deleted_numbers += sum(1 for line in f if line.strip())
                        except Exception:
                            pass
                        if not delete_folder:
                            try:
                                os.remove(fpath)
                            except Exception:
                                pass
            if delete_folder:
                shutil.rmtree(target_dir)
                folder_deleted = True

    if delete_folder:
        try:
            set_option_hidden(clean_opt, False)
        except Exception:
            pass
    return deleted_files, deleted_numbers, folder_deleted

# ── Verification Group/Channel Management ──
def load_verify_chats():
    if os.path.exists(VERIFY_CHATS_FILE):
        try:
            with open(VERIFY_CHATS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def save_verify_chats(data):
    with open(VERIFY_CHATS_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

def resolve_chat_input(value):
    value = str(value).strip()
    if value.startswith("https://t.me/") or value.startswith("http://t.me/"):
        path = value.split("t.me/", 1)[1].strip("/")
        if path.startswith("+") or path.startswith("joinchat/"):
            return None, "❌ Private invite link দিয়ে Telegram Bot API থেকে চ্যাট শনাক্ত করা যায় না। Public @username/link দিন, অথবা বটকে আগে ওই চ্যাটে যোগ করে username/ID দিন।"
        path = path.split("/", 1)[0]
        value = "@" + path if not path.startswith("@") else path
    if value.startswith("@"):
        target = value
    elif re.fullmatch(r"-?\d+", value):
        target = int(value)
    else:
        target = "@" + value
    try:
        chat = bot.get_chat(target)
        return chat, None
    except Exception as e:
        return None, f"❌ চ্যাট পাওয়া যায়নি/বটের অ্যাক্সেস নেই।\n<code>{html.escape(str(e))}</code>"

def is_bot_admin_in_chat(chat_id):
    try:
        me = bot.get_me()
        member = bot.get_chat_member(chat_id, me.id)
        return member.status in ("administrator", "creator")
    except Exception:
        return False

def is_user_verified(user_id):
    chats = load_verify_chats()
    if not chats:
        return True, ""

    for item in chats:
        chat_id = item.get("chat_id")
        title = item.get("title", "Group/Channel")

        if not chat_id or not is_bot_admin_in_chat(chat_id):
            return False, f"⚠️ Verification chat <b>{html.escape(title)}</b>-এ বট এখন Admin নেই।"

        try:
            member = bot.get_chat_member(chat_id, int(user_id))
            status = getattr(member, "status", "")
            is_member = getattr(member, "is_member", False)

            joined = status in ("member", "administrator", "creator") or (
                status == "restricted" and is_member
            )

            if not joined:
                return False, (
                    f"❌ আগে <b>{html.escape(title)}</b>-এ Join করুন। "
                    f"সবগুলোতে Join করার পর 📱 <b>Get Number</b> চাপুন।"
                )
        except Exception:
            return False, f"❌ <b>{html.escape(title)}</b> থেকে আপনার membership যাচাই করা যায়নি।"

    return True, ""

def verification_markup():
    keyboard = types.InlineKeyboardMarkup()
    for item in load_verify_chats():
        link = item.get("link") or (f"https://t.me/{item.get('username').lstrip('@')}" if item.get("username") else None)
        if link:
            keyboard.add(types.InlineKeyboardButton(f"➕ {item.get('title','Group/Channel')}", url=link))
    return keyboard

def verification_message(reason=None):
    text = "📢 <b>জয়েন করুন👇</b>\n\n"
    if reason:
        text += f"{reason}\n\n"
    text += "সবগুলো Group/Channel-এ Join করার পর 📱 <b>Get Number</b> চাপুন।"
    return text

# ── ওটিপি প্রাপ্ত নম্বর ট্র্যাকিং ──
def _ensure_otp_nums_loaded():
    global _otp_nums_cache, _otp_nums_suffix8_cache, _otp_nums_mtime
    with OTP_NUMS_LOCK:
        if _otp_nums_cache is not None and _otp_nums_suffix8_cache is not None:
            return _otp_nums_cache, _otp_nums_suffix8_cache
        loaded_set = set()
        if os.path.exists(OTP_NUMS_FILE):
            try:
                mtime = os.path.getmtime(OTP_NUMS_FILE)
                with open(OTP_NUMS_FILE, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
                    if isinstance(raw_data, list):
                        for x in raw_data:
                            norm_x = normalize_phone(x)
                            if norm_x:
                                loaded_set.add(norm_x)
                _otp_nums_cache = loaded_set
                _otp_nums_suffix8_cache = {n[-8:] for n in loaded_set if len(n) >= 8}
                _otp_nums_mtime = mtime
                return _otp_nums_cache, _otp_nums_suffix8_cache
            except Exception:
                if _otp_nums_cache is not None and _otp_nums_suffix8_cache is not None:
                    return _otp_nums_cache, _otp_nums_suffix8_cache
        _otp_nums_cache = set()
        _otp_nums_suffix8_cache = set()
        return _otp_nums_cache, _otp_nums_suffix8_cache

def load_otp_received_numbers():
    with OTP_NUMS_LOCK:
        nums, _ = _ensure_otp_nums_loaded()
        return set(nums)

def get_otp_received_lookup():
    with OTP_NUMS_LOCK:
        nums, suf8 = _ensure_otp_nums_loaded()
        return frozenset(nums), frozenset(suf8)

def save_otp_received_number(phone, defer_write=False):
    clean_p = normalize_phone(phone)
    if not clean_p:
        return None
    with OTP_NUMS_LOCK:
        nums, suf8 = _ensure_otp_nums_loaded()
        if clean_p in nums:
            return None
        nums.add(clean_p)
        if len(clean_p) >= 8:
            suf8.add(clean_p[-8:])
        snapshot = list(nums)
    if defer_write:
        return snapshot
    PERSIST_EXECUTOR.submit(_flush_json_snapshot, OTP_NUMS_FILE, snapshot, _otp_write_lock)
    return None

# ── প্রতি নাম্বারে প্রতি সার্ভিসের জন্য সর্বোচ্চ ১টি OTP ট্র্যাকিং ──
def _normalize_service_key(service_name):
    return str(service_name or "OTP").strip().lower() or "otp"

def load_sent_number_services():
    global _sent_service_cache, _sent_service_mtime
    with SENT_SERVICE_LOCK:
        if _sent_service_cache is not None:
            return _sent_service_cache
        if os.path.exists(SENT_NUM_SERVICE_FILE):
            try:
                mtime = os.path.getmtime(SENT_NUM_SERVICE_FILE)
                with open(SENT_NUM_SERVICE_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _sent_service_cache = data
                        _sent_service_mtime = mtime
                        return _sent_service_cache
            except Exception:
                pass
        _sent_service_cache = {}
        return _sent_service_cache

def _save_sent_number_services(data):
    global _sent_service_cache, _sent_service_mtime
    with SENT_SERVICE_LOCK:
        _sent_service_cache = data
        snapshot = {k: list(v) if isinstance(v, list) else v for k, v in data.items()}
    PERSIST_EXECUTOR.submit(_flush_json_snapshot, SENT_NUM_SERVICE_FILE, snapshot, _sent_write_lock)

def _find_sent_service_key(data, norm_phone):
    if not norm_phone:
        return None
    if norm_phone in data:
        return norm_phone
    if len(norm_phone) >= 8:
        for k in data.keys():
            if len(k) >= 8 and (k.endswith(norm_phone) or norm_phone.endswith(k)):
                return k
    return None

def claim_number_service_otp(phone, service_name, defer_write=False):
    """
    একই নাম্বারে একই সার্ভিসের জন্য সর্বোচ্চ ১টি OTP অনুমোদন করে।
    ভিন্ন সার্ভিস হলে (যেমন Instagram ও Facebook) আলাদাভাবে অনুমোদন করবে।
    """
    norm_p = normalize_phone(phone)
    if not norm_p:
        return (True, None) if defer_write else True
    svc_key = _normalize_service_key(service_name)
    with SENT_SERVICE_LOCK:
        data = load_sent_number_services()
        matched_key = _find_sent_service_key(data, norm_p) or norm_p
        services = data.get(matched_key, [])
        if not isinstance(services, list):
            services = []
        norm_services = {_normalize_service_key(s) for s in services}
        if svc_key in norm_services:
            return (False, None) if defer_write else False
        services.append(svc_key)
        data[matched_key] = services
        snapshot = {k: list(v) if isinstance(v, list) else v for k, v in data.items()}
    if defer_write:
        return True, snapshot
    PERSIST_EXECUTOR.submit(_flush_json_snapshot, SENT_NUM_SERVICE_FILE, snapshot, _sent_write_lock)
    return True

# ── ইউজার ও স্ট্যাটস ট্র্যাক করা ──
def register_user(user):
    with USERS_LOCK:
        users = {}
        if os.path.exists(USERS_FILE):
            try:
                with open(USERS_FILE, "r", encoding="utf-8") as f:
                    users = json.load(f)
            except Exception:
                users = {}

        uid = str(user.id)
        is_new_user = uid not in users
        first_name = user.first_name if user.first_name else f"User_{uid[:4]}"

        users[uid] = {
            "id": user.id,
            "first_name": first_name,
            "username": user.username or "N/A",
            "joined_at": users.get(uid, {}).get("joined_at", time.time())
        }
        tmp_file = f"{USERS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(users, f, indent=4, ensure_ascii=False)
        os.replace(tmp_file, USERS_FILE)
        return is_new_user

def increment_user_otp(user_id):
    global _stats_cache, _stats_mtime
    with STATS_LOCK:
        stats = dict(get_user_stats())
        uid = str(user_id)
        stats[uid] = stats.get(uid, 0) + 1

        tmp_file = f"{STATS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(stats, f, indent=4)
        os.replace(tmp_file, STATS_FILE)
        _stats_cache = stats
        try:
            _stats_mtime = os.path.getmtime(STATS_FILE)
        except Exception:
            _stats_mtime = None

def clear_all_leaderboard_stats():
    global _stats_cache, _stats_mtime
    with STATS_LOCK:
        tmp_file = f"{STATS_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump({}, f, indent=4)
        os.replace(tmp_file, STATS_FILE)
        _stats_cache = {}
        try:
            _stats_mtime = os.path.getmtime(STATS_FILE)
        except Exception:
            _stats_mtime = None

def get_user_stats():
    global _stats_cache, _stats_mtime
    with STATS_LOCK:
        if os.path.exists(STATS_FILE):
            try:
                mtime = os.path.getmtime(STATS_FILE)
                if _stats_cache is not None and _stats_mtime == mtime:
                    return _stats_cache
                with open(STATS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _stats_cache = data
                        _stats_mtime = mtime
                        return _stats_cache
            except Exception:
                if _stats_cache is not None:
                    return _stats_cache
        if _stats_cache is None:
            _stats_cache = {}
        return _stats_cache

def load_users_data():
    with USERS_LOCK:
        if os.path.exists(USERS_FILE):
            try:
                with open(USERS_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

# ── রিপোর্ট ফাইল ট্র্যাকিং ──
def save_report_event(user_id, count, is_blocked=False):
    reports = {}
    if os.path.exists(REPORTS_FILE):
        try:
            with open(REPORTS_FILE, "r", encoding="utf-8") as f:
                reports = json.load(f)
        except Exception:
            reports = {}

    users = load_users_data()
    uinfo = users.get(str(user_id), {})

    reports[str(user_id)] = {
        "user_id": user_id,
        "username": uinfo.get("username", "N/A"),
        "first_name": uinfo.get("first_name", "Unknown"),
        "count": count,
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
        "blocked": is_blocked
    }

    with open(REPORTS_FILE, "w", encoding="utf-8") as f:
        json.dump(reports, f, indent=4, ensure_ascii=False)

def load_reports():
    if os.path.exists(REPORTS_FILE):
        try:
            with open(REPORTS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

# ── ব্লকড ইউজার ম্যানেজমেন্ট ──
def load_blocked_users():
    global _blocked_cache, _blocked_mtime
    with BLOCKED_LOCK:
        if os.path.exists(BLOCKED_FILE):
            try:
                mtime = os.path.getmtime(BLOCKED_FILE)
                if _blocked_cache is not None and _blocked_mtime == mtime:
                    return frozenset(_blocked_cache)
                with open(BLOCKED_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        _blocked_cache = {str(x) for x in data}
                        _blocked_mtime = mtime
                        return frozenset(_blocked_cache)
            except Exception:
                if _blocked_cache is not None:
                    return frozenset(_blocked_cache)
        if _blocked_cache is None:
            _blocked_cache = set()
        return frozenset(_blocked_cache)

def is_user_blocked(user_id):
    if is_admin(user_id):
        return False
    return str(user_id) in load_blocked_users()

def block_user(user_id):
    global _blocked_cache, _blocked_mtime
    with BLOCKED_LOCK:
        blocked = set(load_blocked_users())
        uid_str = str(user_id)
        if uid_str not in blocked:
            blocked.add(uid_str)
            tmp_file = f"{BLOCKED_FILE}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(sorted(blocked), f, indent=4)
            os.replace(tmp_file, BLOCKED_FILE)
            _blocked_cache = blocked
            try:
                _blocked_mtime = os.path.getmtime(BLOCKED_FILE)
            except Exception:
                _blocked_mtime = None

def unblock_user(user_id):
    global _blocked_cache, _blocked_mtime
    with BLOCKED_LOCK:
        blocked = set(load_blocked_users())
        blocked.discard(str(user_id))
        tmp_file = f"{BLOCKED_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(sorted(blocked), f, indent=4)
        os.replace(tmp_file, BLOCKED_FILE)
        _blocked_cache = blocked
        try:
            _blocked_mtime = os.path.getmtime(BLOCKED_FILE)
        except Exception:
            _blocked_mtime = None

# ── স্প্যাম ট্র্যাকিং লজিক ──
def check_and_track_change(user_id):
    if is_admin(user_id):
        return True

    now = time.time()
    if user_id not in user_change_tracker:
        user_change_tracker[user_id] = []

    user_change_tracker[user_id] = [t for t in user_change_tracker[user_id] if now - t <= 60]
    user_change_tracker[user_id].append(now)

    click_count = len(user_change_tracker[user_id])
    max_limit = get_max_change_limit()
    half_limit = max(1, max_limit // 2)

    users = load_users_data()
    uinfo = users.get(str(user_id), {})
    username = uinfo.get("username", "N/A")
    first_name = uinfo.get("first_name", "User")
    uname_str = f"@{username}" if username != "N/A" else "নাই"

    if click_count >= half_limit and click_count < max_limit:
        save_report_event(user_id, click_count, is_blocked=False)
        alert_text = (
            f"🚨 <b>[Spam Half-Limit Report]</b>\n\n"
            f"👤 <b>Name:</b> {html.escape(first_name)}\n"
            f"🆔 <b>User ID:</b> <code>{user_id}</code>\n"
            f"🏷️ <b>Username:</b> {uname_str}\n"
            f"⏱ <b>Status:</b> ১ মিনিটে <b>{click_count}</b> বার চেঞ্জ করেছে।"
        )
        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(admin_id, alert_text, parse_mode="HTML")
            except Exception:
                pass

    if click_count >= max_limit:
        block_user(user_id)
        save_report_event(user_id, click_count, is_blocked=True)
        block_alert = (
            f"🚫 <b>[Auto Block Report]</b>\n\n"
            f"👤 <b>Name:</b> {html.escape(first_name)}\n"
            f"🆔 <b>User ID:</b> <code>{user_id}</code>\n"
            f"🏷️ <b>Username:</b> {uname_str}\n"
            f"❌ সর্বোচ্চ লিমিট ({max_limit} বার) অতিক্রম করায় ইউজারকে অটো ব্লক করা হয়েছে।"
        )
        for admin_id in ADMIN_IDS:
            try:
                bot.send_message(admin_id, block_alert, parse_mode="HTML")
            except Exception:
                pass
        return False

    return True

def load_phone_platforms():
    global _platform_map_cache, _platform_map_mtime
    with PLATFORM_MAP_LOCK:
        if os.path.exists(PHONE_PLATFORM_FILE):
            try:
                mtime = os.path.getmtime(PHONE_PLATFORM_FILE)
                if _platform_map_cache is not None and _platform_map_mtime == mtime:
                    return _platform_map_cache
                with open(PHONE_PLATFORM_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _platform_map_cache = data
                        _platform_map_mtime = mtime
                        return _platform_map_cache
            except Exception:
                pass
        if _platform_map_cache is None:
            _platform_map_cache = {}
        return _platform_map_cache

def save_phone_platform_pairs(pairs):
    global _platform_map_cache, _platform_map_mtime
    with PLATFORM_MAP_LOCK:
        data = dict(load_phone_platforms())
        changed = False
        for phone, plat in pairs:
            norm_p = normalize_phone(phone)
            plat_clean = str(plat or "").strip()
            if norm_p and plat_clean and data.get(norm_p) != plat_clean:
                data[norm_p] = plat_clean
                changed = True
        if changed:
            tmp_file = f"{PHONE_PLATFORM_FILE}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            os.replace(tmp_file, PHONE_PLATFORM_FILE)
            _platform_map_cache = data
            try:
                _platform_map_mtime = os.path.getmtime(PHONE_PLATFORM_FILE)
            except Exception:
                _platform_map_mtime = None

def save_phone_platforms_bulk(phone_list, platform_name):
    save_phone_platform_pairs([(p, platform_name) for p in phone_list])

def _get_numbers_dir_index():
    global _numbers_dir_index, _numbers_dir_index_at
    now = time.time()
    if _numbers_dir_index is not None and (now - _numbers_dir_index_at) < 30.0:
        return _numbers_dir_index
    idx = {}
    if os.path.exists(NUMBERS_DIR):
        for plat in os.listdir(NUMBERS_DIR):
            plat_path = os.path.join(NUMBERS_DIR, plat)
            if not os.path.isdir(plat_path):
                continue
            for fname in os.listdir(plat_path):
                if not fname.endswith(".txt"):
                    continue
                fpath = os.path.join(plat_path, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            lp = normalize_phone(line)
                            if lp:
                                idx[lp] = plat
                except Exception:
                    pass
    _numbers_dir_index = idx
    _numbers_dir_index_at = now
    return _numbers_dir_index

def get_phone_platform(phone, fast_only=False):
    norm_p = normalize_phone(phone)
    if not norm_p:
        return None
    data = load_phone_platforms()
    if norm_p in data:
        return data[norm_p]
    if len(norm_p) >= 8:
        for k, v in data.items():
            if len(k) >= 8 and (k.endswith(norm_p) or norm_p.endswith(k)):
                return v
    if fast_only:
        idx = _numbers_dir_index or {}
    else:
        idx = _get_numbers_dir_index()
    if norm_p in idx:
        plat = idx[norm_p]
        save_phone_platform_pairs([(norm_p, plat)])
        return plat
    if len(norm_p) >= 8:
        for lp, plat in idx.items():
            if len(lp) >= 8 and (lp.endswith(norm_p) or norm_p.endswith(lp)):
                save_phone_platform_pairs([(norm_p, plat)])
                return plat
    return None

def _filter_conflicting_phones(data_dict, exclude_user_key, incoming_norms):
    if not incoming_norms:
        return
    for other_uid, assigned in list(data_dict.items()):
        if str(other_uid) == str(exclude_user_key):
            continue
        if isinstance(assigned, str):
            assigned = [assigned]
        if not isinstance(assigned, list):
            continue
        filtered = []
        for ap in assigned:
            ap_norm = normalize_phone(ap)
            conflict = ap_norm in incoming_norms
            if not conflict and len(ap_norm) >= 8:
                conflict = any(
                    len(inc) >= 8 and (ap_norm.endswith(inc) or inc.endswith(ap_norm))
                    for inc in incoming_norms
                )
            if not conflict:
                filtered.append(ap)
        data_dict[other_uid] = filtered

PHONE_LAST_OWNER_FILE = "phone_last_owner.json"  # {norm_phone: {"uid": str, "ts": int}} — সর্বশেষ মালিক ট্র্যাকিং
_phone_last_owner_cache = None
_phone_last_owner_mtime = None

def _load_phone_last_owner():
    global _phone_last_owner_cache, _phone_last_owner_mtime
    if os.path.exists(PHONE_LAST_OWNER_FILE):
        try:
            mtime = os.path.getmtime(PHONE_LAST_OWNER_FILE)
            if _phone_last_owner_cache is not None and _phone_last_owner_mtime == mtime:
                return _phone_last_owner_cache
            with open(PHONE_LAST_OWNER_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    _phone_last_owner_cache = data
                    _phone_last_owner_mtime = mtime
                    return _phone_last_owner_cache
        except Exception:
            return _phone_last_owner_cache if _phone_last_owner_cache is not None else {}
    return _phone_last_owner_cache if _phone_last_owner_cache is not None else {}

def _record_phone_last_owner(phone_list, user_key):
    """একই নাম্বার বারবার অ্যাসাইন হলে সর্বশেষ যে ইউজার নিয়েছে তাকেই একক মালিক হিসেবে সেভ করে।"""
    global _phone_last_owner_cache, _phone_last_owner_mtime
    if not phone_list:
        return
    data = dict(_load_phone_last_owner())
    now_ns = time.time_ns()
    uid_str = str(user_key)
    changed = False
    for p in phone_list:
        pn = normalize_phone(p)
        if not pn:
            continue
        entry = {"uid": uid_str, "ts": now_ns}
        data[pn] = entry
        if len(pn) >= 8:
            data[f"s8:{pn[-8:]}"] = entry
        changed = True
    if not changed:
        return
    try:
        tmp_f = f"{PHONE_LAST_OWNER_FILE}.tmp"
        with open(tmp_f, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_f, PHONE_LAST_OWNER_FILE)
        _phone_last_owner_cache = data
        try:
            _phone_last_owner_mtime = os.path.getmtime(PHONE_LAST_OWNER_FILE)
        except Exception:
            _phone_last_owner_mtime = None
    except Exception:
        _phone_last_owner_cache = data

def resolve_latest_owner(serial_owners, file_owners, norm_phone):
    """
    একই নাম্বার ২ বা তার বেশি ইউজারের ইনবক্সে থাকলেও শুধুমাত্র ১ জনকে —
    যে সবার শেষে বট থেকে ওই নাম্বার নিয়েছে — রিটার্ন করে।
    ফলে একই নাম্বারের OTP কখনো ২ জনের ইনবক্সে যাবে না বা ডাবল ব্যালেন্স এড হবে না।
    """
    candidates = []
    seen = set()
    for uid in list(serial_owners or []) + list(file_owners or []):
        uid_str = str(uid)
        if uid_str not in seen:
            candidates.append(uid_str)
            seen.add(uid_str)
    if len(candidates) <= 1:
        return candidates

    # ১. সর্বশেষ অ্যাসাইনমেন্ট রেকর্ড (exact অথবা শেষ ৮ ডিজিট) থেকে শেষ মালিক নেওয়া
    owner_map = _load_phone_last_owner()
    best_entry = None
    exact_entry = owner_map.get(norm_phone) if norm_phone else None
    suf_entry = owner_map.get(f"s8:{norm_phone[-8:]}") if norm_phone and len(norm_phone) >= 8 else None
    for cand_entry in (exact_entry, suf_entry):
        if isinstance(cand_entry, dict):
            c_uid = str(cand_entry.get("uid", ""))
            try:
                c_ts = int(cand_entry.get("ts", 0) or 0)
            except Exception:
                c_ts = 0
            if c_uid in seen:
                if best_entry is None or c_ts > best_entry[0]:
                    best_entry = (c_ts, c_uid)
    if best_entry is not None:
        return [best_entry[1]]

    # ২. ফলব্যাক: পুরোনো/আপলোড করা ফাইলে টাইমস্ট্যাম্প না থাকলে সর্বশেষ আপডেট হওয়া ফাইলের শেষ ইউজার নেওয়া
    serial_set = {str(u) for u in (serial_owners or [])}
    file_set = {str(u) for u in (file_owners or [])}
    in_both_files = bool(serial_set) and bool(file_set) and serial_set != file_set
    if in_both_files:
        try:
            s_mtime = os.path.getmtime(ASSIGN_FILE) if os.path.exists(ASSIGN_FILE) else 0
        except Exception:
            s_mtime = 0
        try:
            f_mtime = os.path.getmtime(FILE_ASSIGN_FILE) if os.path.exists(FILE_ASSIGN_FILE) else 0
        except Exception:
            f_mtime = 0
        if f_mtime >= s_mtime and file_owners:
            return [str(file_owners[-1])]
        if serial_owners:
            return [str(serial_owners[-1])]

    return [candidates[-1]]

def load_assignments():
    global _assignments_cache, _assignments_mtime
    with ASSIGN_LOCK:
        if os.path.exists(ASSIGN_FILE):
            try:
                mtime = os.path.getmtime(ASSIGN_FILE)
                if _assignments_cache is not None and _assignments_mtime == mtime:
                    return _assignments_cache
                with open(ASSIGN_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _assignments_cache = data
                        _assignments_mtime = mtime
                        return _assignments_cache
            except Exception:
                return _assignments_cache if _assignments_cache is not None else {}
        return {}

def save_assignments_bulk(user_id, phone_list, exclusive=True):
    """সিরিয়াল নম্বরের জন্য অ্যাসাইনমেন্ট সেভ (আগের সিরিয়াল নম্বর মুছবে না)।"""
    global _assignments_cache, _assignments_mtime
    with ASSIGN_LOCK:
        with FILE_ASSIGN_LOCK:
            data = json.loads(json.dumps(load_assignments()))
            user_key = str(user_id)
            if user_key not in data or not isinstance(data[user_key], list):
                data[user_key] = []

            incoming_norms = {normalize_phone(p) for p in phone_list if normalize_phone(p)}

            if exclusive and incoming_norms:
                _filter_conflicting_phones(data, user_key, incoming_norms)
                # অন্য ইউজারের ফাইল অ্যাসাইনমেন্টে থাকলে সেখান থেকেও কনফ্লিক্টিং নম্বর সরানো হয়
                file_data = json.loads(json.dumps(load_file_assignments()))
                _filter_conflicting_phones(file_data, user_key, incoming_norms)
                save_file_assignments_dict(file_data)

            existing_list = data.pop(user_key, [])
            if not isinstance(existing_list, list):
                existing_list = [existing_list] if isinstance(existing_list, str) else []
            existing_user_norms = {normalize_phone(x) for x in existing_list}
            for p in phone_list:
                p_norm = normalize_phone(p)
                if p not in existing_list and p_norm not in existing_user_norms:
                    existing_list.append(p)
                    existing_user_norms.add(p_norm)
            # সর্বশেষ নেওয়া ইউজারকে ডিক্টের একদম শেষে রাখা হয়
            data[user_key] = existing_list

            tmp_file = f"{ASSIGN_FILE}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp_file, ASSIGN_FILE)
            _assignments_cache = data
            try:
                _assignments_mtime = os.path.getmtime(ASSIGN_FILE)
            except Exception:
                _assignments_mtime = None
            _record_phone_last_owner(phone_list, user_key)

def load_file_assignments():
    global _file_assignments_cache, _file_assignments_mtime
    with FILE_ASSIGN_LOCK:
        if os.path.exists(FILE_ASSIGN_FILE):
            try:
                mtime = os.path.getmtime(FILE_ASSIGN_FILE)
                if _file_assignments_cache is not None and _file_assignments_mtime == mtime:
                    return _file_assignments_cache
                with open(FILE_ASSIGN_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _file_assignments_cache = data
                        _file_assignments_mtime = mtime
                        return _file_assignments_cache
            except Exception:
                return _file_assignments_cache if _file_assignments_cache is not None else {}
        return {}

def save_file_assignments_dict(data):
    global _file_assignments_cache, _file_assignments_mtime
    with FILE_ASSIGN_LOCK:
        tmp_file = f"{FILE_ASSIGN_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f)
        os.replace(tmp_file, FILE_ASSIGN_FILE)
        _file_assignments_cache = data
        try:
            _file_assignments_mtime = os.path.getmtime(FILE_ASSIGN_FILE)
        except Exception:
            _file_assignments_mtime = None

def save_file_assignments(user_id, phone_list, exclusive=True):
    """ফাইল নম্বরের জন্য অ্যাসাইনমেন্ট সেভ: শুধু ওই ইউজারের লাস্ট ফাইলের নম্বরই থাকবে, আগের ফাইলের নম্বর মুছে যাবে।"""
    global _assignments_cache, _assignments_mtime
    with ASSIGN_LOCK:
        with FILE_ASSIGN_LOCK:
            file_data = json.loads(json.dumps(load_file_assignments()))
            user_key = str(user_id)
            incoming_norms = {normalize_phone(p) for p in phone_list if normalize_phone(p)}

            if exclusive and incoming_norms:
                _filter_conflicting_phones(file_data, user_key, incoming_norms)
                serial_data = json.loads(json.dumps(load_assignments()))
                _filter_conflicting_phones(serial_data, user_key, incoming_norms)
                tmp_serial = f"{ASSIGN_FILE}.tmp"
                with open(tmp_serial, "w", encoding="utf-8") as f:
                    json.dump(serial_data, f)
                os.replace(tmp_serial, ASSIGN_FILE)
                _assignments_cache = serial_data
                try:
                    _assignments_mtime = os.path.getmtime(ASSIGN_FILE)
                except Exception:
                    _assignments_mtime = None

            # শুধু লাস্ট ফাইলের নম্বরই রাখা হয় এবং সর্বশেষ নেওয়া ইউজারকে ডিক্টের একদম শেষে রাখা হয়
            deduped = []
            seen_norms = set()
            for p in phone_list:
                pn = normalize_phone(p)
                if pn and pn not in seen_norms:
                    deduped.append(p)
                    seen_norms.add(pn)
            file_data.pop(user_key, None)
            file_data[user_key] = deduped
            save_file_assignments_dict(file_data)
            _record_phone_last_owner(phone_list, user_key)

def load_my_otp_data():
    global _my_otp_cache, _my_otp_mtime
    with MY_OTP_LOCK:
        if os.path.exists(MY_OTP_FILE):
            try:
                mtime = os.path.getmtime(MY_OTP_FILE)
                if _my_otp_cache is not None and _my_otp_mtime == mtime:
                    return _my_otp_cache
                with open(MY_OTP_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        _my_otp_cache = data
                        _my_otp_mtime = mtime
                        return _my_otp_cache
            except Exception:
                if _my_otp_cache is not None:
                    return _my_otp_cache
        if _my_otp_cache is None:
            _my_otp_cache = {}
        return _my_otp_cache

def save_my_otp_data(data):
    global _my_otp_cache, _my_otp_mtime
    with MY_OTP_LOCK:
        tmp_file = f"{MY_OTP_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp_file, MY_OTP_FILE)
        _my_otp_cache = data
        try:
            _my_otp_mtime = os.path.getmtime(MY_OTP_FILE)
        except Exception:
            _my_otp_mtime = None

def record_user_otp_history(user_id, phone, code, service_name, option_name, raw_msg):
    with MY_OTP_LOCK:
        data = load_my_otp_data()
        uid = str(user_id)
        if uid not in data or not isinstance(data[uid], list):
            data[uid] = []
        clean_p = normalize_phone(phone)
        data[uid].append({
            "number": f"+{clean_p}" if clean_p else str(phone),
            "otp": str(code) if code else str(raw_msg or "")[:100],
            "option": str(option_name or "-"),
            "service": str(service_name or "OTP"),
            "time": time.strftime("%Y-%m-%d %H:%M:%S")
        })
        save_my_otp_data(data)

def clear_all_my_otp_data():
    with MY_OTP_LOCK:
        save_my_otp_data({})

def clear_user_my_otp_data(user_id):
    with MY_OTP_LOCK:
        data = load_my_otp_data()
        uid = str(user_id)
        existed = uid in data and bool(data[uid])
        if uid in data:
            del data[uid]
            save_my_otp_data(data)
        return existed

def _xlsx_col_letter(idx):
    res = ""
    while idx > 0:
        idx, rem = divmod(idx - 1, 26)
        res = chr(65 + rem) + res
    return res

def build_xlsx_bytes(headers, rows):
    try:
        import openpyxl
        from openpyxl.styles import Font, Alignment, PatternFill
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "My OTP"
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
            cell.alignment = Alignment(horizontal="center")
        for row in rows:
            ws.append(row)
        for col in ws.columns:
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(45, max(10, max_len + 4))
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    except ImportError:
        pass

    all_rows = [headers] + rows
    sheet_rows_xml = []
    for r_idx, row in enumerate(all_rows, start=1):
        cells_xml = []
        style_attr = ' s="1"' if r_idx == 1 else ''
        for c_idx, val in enumerate(row, start=1):
            ref = f"{_xlsx_col_letter(c_idx)}{r_idx}"
            if isinstance(val, (int, float)) and not isinstance(val, bool) and r_idx > 1:
                cells_xml.append(f'<c r="{ref}"{style_attr}><v>{val}</v></c>')
            else:
                txt = xml_escape(str(val if val is not None else ""))
                cells_xml.append(f'<c r="{ref}" t="inlineStr"{style_attr}><is><t xml:space="preserve">{txt}</t></is></c>')
        sheet_rows_xml.append(f'<row r="{r_idx}">{"".join(cells_xml)}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<cols>'
        '<col min="1" max="1" width="8" customWidth="1"/>'
        '<col min="2" max="2" width="20" customWidth="1"/>'
        '<col min="3" max="3" width="16" customWidth="1"/>'
        '<col min="4" max="4" width="18" customWidth="1"/>'
        '<col min="5" max="5" width="16" customWidth="1"/>'
        '<col min="6" max="6" width="22" customWidth="1"/>'
        '</cols>'
        f'<sheetData>{"".join(sheet_rows_xml)}</sheetData>'
        '</worksheet>'
    )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        '</Types>'
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
        '</Relationships>'
    )

    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="My OTP" sheetId="1" r:id="rId1"/></sheets>'
        '</workbook>'
    )

    workbook_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FF1F4E78"/></patternFill></fill>'
        '</fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/>'
        '</cellXfs>'
        '</styleSheet>'
    )

    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml)
        zf.writestr("_rels/.rels", root_rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", workbook_rels_xml)
        zf.writestr("xl/styles.xml", styles_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return out.getvalue()

def get_service_info(message, cli=""):
    # মেসেজ এবং CLI/Sender উভয় জায়গায় সার্ভিস ম্যাচ করা হয় (Instagram আগে চেক করা হয়)
    combined = f"{cli or ''} {message or ''}"
    for s in SERVICE_LIST:
        if re.search(s["match"], combined, re.IGNORECASE):
            return s["emoji"], s["name"]
    clean_cli = str(cli or "").strip()
    if clean_cli and not clean_cli.isdigit() and len(clean_cli) <= 24:
        return "🔑", clean_cli
    return "🔑", "OTP"

# ── উন্নত ওটিপি কোড এক্সট্রাক্ট ফাংশন ──
def extract_code(text):
    if not text:
        return None
    s = str(text)
    m_prefixed = re.search(r"\b(?:FB|G)[-\s](\d{4,8})\b", s, re.IGNORECASE)
    if m_prefixed:
        return m_prefixed.group(1)
    m_kw = re.search(
        r"\b(?:otp|verification\s+code|security\s+code|login\s+code|auth\s+code|confirm(?:ation)?\s+code|passcode|code|pin)\b(?:\s+(?:is|are))?\s*[:=\-]?\s*(\d{3}[-\s]\d{3}|\d{4,8})\b",
        s,
        re.IGNORECASE,
    )
    if m_kw:
        return re.sub(r"[-\s]", "", m_kw.group(1))
    if re.search(r"\b(?:otp|code|verification|passcode|pin)\b", s, re.IGNORECASE):
        m_is = re.search(r"\bis\s*[:=\-]?\s*(\d{3}[-\s]\d{3}|\d{4,8})\b", s, re.IGNORECASE)
        if m_is:
            return re.sub(r"[-\s]", "", m_is.group(1))
    m_split = re.search(r"\b(\d{3})[-\s](\d{3})\b", s)
    if m_split:
        return f"{m_split.group(1)}{m_split.group(2)}"
    m = re.search(r"\b(\d{4,8})\b", s)
    if m:
        return m.group(1)
    m_long = re.search(r"\b(\d{4,10})\b(?=\s+is\s+your\b)", s, re.IGNORECASE)
    return m_long.group(1) if m_long else None

def mask_number(phone):
    p = normalize_phone(phone)
    if not p:
        return ""
    if len(p) <= 4:
        return p
    star_count = 6 if len(p) >= 10 else max(4, len(p) - 4)
    return f"{p[:4]}{'★' * star_count}"

def get_message_key(m):
    num = normalize_phone(m.get("number", ""))
    dt = str(m.get("date", "")).strip()
    msg = str(m.get("message", "")).strip()
    cli = str(m.get("cli", "")).strip()
    raw = f"{num}|{dt}|{msg}" if dt else f"{num}|{cli}|{msg}"
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()

def load_seen():
    if os.path.exists(SEEN_FILE):
        data, is_corrupt = _read_json_file_safe(SEEN_FILE, expected_type=None, backup_on_corrupt=False)
        if not is_corrupt:
            if isinstance(data, list):
                return {str(k): True for k in data if k is not None and str(k).strip()}
            if isinstance(data, dict):
                return {str(k): True for k in data.keys() if k is not None and str(k).strip()}
        return {}
    return None

def _flush_seen_keys(keys_snapshot):
    with _seen_write_lock:
        tmp_file = f"{SEEN_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(keys_snapshot, f)
        os.replace(tmp_file, SEEN_FILE)

def save_seen(seen, async_write=False):
    with SEEN_LOCK:
        keys = list(seen.keys()) if isinstance(seen, dict) else list(seen)
        keys_snapshot = keys[-8000:]
    if async_write:
        PERSIST_EXECUTOR.submit(_flush_seen_keys, keys_snapshot)
    else:
        _flush_seen_keys(keys_snapshot)

# ── প্যানেল অনুযায়ী মেসেজ ডেটা নরম্যালাইজ করা ──
def normalize_panel_item(item, panel_name, panel_id=""):
    if not isinstance(item, dict):
        return None

    # ফাস্ট ডাইরেক্ট লুকআপ (lowercase + CNIPRN UPPERCASE কি সহ)
    num_raw = (
        item.get("num")
        or item.get("number")
        or item.get("NUMBER")
        or item.get("phone")
        or item.get("PHONE")
        or item.get("destination")
        or item.get("to")
        or item.get("msisdn")
        or item.get("recipient")
    )
    dt_raw = (
        item.get("dt")
        or item.get("date")
        or item.get("DATE")
        or item.get("datetime")
        or item.get("time")
        or item.get("timestamp")
        or item.get("created_at")
        or item.get("received_at")
    )
    msg_raw = (
        item.get("message")
        or item.get("MESSAGE")
        or item.get("content")
        or item.get("CONTENT")
        or item.get("sms")
        or item.get("text")
        or item.get("TEXT")
        or item.get("body")
        or item.get("BODY")
        or item.get("msg")
    )
    cli_raw = (
        item.get("cli")
        or item.get("CLI")
        or item.get("cllr")
        or item.get("source")
        or item.get("sender")
        or item.get("sender_id")
        or item.get("service")
        or item.get("from")
        or item.get("originator")
        or item.get("app")
    )

    # যেকোনো মিক্সড-কেস কি-এর জন্য case-insensitive ফলব্যাক
    if not num_raw or not msg_raw or not dt_raw or not cli_raw:
        lower_map = {str(k).strip().lower(): v for k, v in item.items()}
        if not num_raw:
            for k in ("num", "number", "phone", "destination", "to", "msisdn", "recipient"):
                if lower_map.get(k):
                    num_raw = lower_map[k]
                    break
        if not dt_raw:
            for k in ("dt", "date", "datetime", "time", "timestamp", "created_at", "received_at"):
                if lower_map.get(k):
                    dt_raw = lower_map[k]
                    break
        if not msg_raw:
            for k in ("message", "content", "sms", "text", "body", "msg"):
                if lower_map.get(k):
                    msg_raw = lower_map[k]
                    break
        if not cli_raw:
            for k in ("cli", "cllr", "source", "sender", "sender_id", "service", "from", "originator", "app"):
                if lower_map.get(k):
                    cli_raw = lower_map[k]
                    break

    phone = str(num_raw or "").replace("\x00", "").replace("+", "").strip()
    if not phone:
        return None

    dt = str(dt_raw or "").replace("\x00", "").strip()

    msg = str(msg_raw or "").replace("\x00", "").strip()
    if not msg:
        return None

    cli = str(cli_raw or "").replace("\x00", "").strip()

    return {
        "panel_id": panel_id or panel_name,
        "panel": panel_name,
        "number": phone,
        "date": dt,
        "message": msg,
        "cli": cli,
        "raw": item
    }

def build_panel_params(panel, use_cursor=True):
    if not isinstance(panel, dict):
        return {}
    raw_params = panel.get("params")
    params = dict(raw_params) if isinstance(raw_params, dict) else {}
    _, q_params = _split_panel_url_and_query(panel.get("url", ""))
    for qk, qv in q_params.items():
        if qk not in params or params.get(qk) in (None, ""):
            params[qk] = qv
    now_utc = datetime.now(timezone.utc)
    if panel.get("dynamic_dates"):
        dt1 = (now_utc - timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        dt2 = (now_utc + timedelta(days=1)).strftime("%Y-%m-%d 23:59:59")
        params["dt1"] = dt1
        params["dt2"] = dt2

    if panel.get("date_mode") == "from_to":
        params["from"] = (now_utc - timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        params["to"] = (now_utc + timedelta(days=1)).strftime("%Y-%m-%d 23:59:59")

    if panel.get("date_mode") == "ivas_utc" or "ivasms.com" in str(panel.get("url", "")).lower():
        params["start_date"] = (now_utc - timedelta(days=1)).strftime("%Y-%m-%d")
        params["end_date"] = now_utc.strftime("%Y-%m-%d")
        params.setdefault("per_page", 200)

    if panel.get("track_since_id"):
        if use_cursor:
            saved_cid = get_panel_cursor(panel.get("id", ""))
            params["since_id"] = saved_cid if saved_cid is not None else params.get("since_id", 0)
        else:
            params["since_id"] = 0

    if _is_universalp_panel(panel):
        for bad_key in ("limit", "format", "per_page", "dt1", "dt2", "from", "to", "start_date", "end_date", "since_id"):
            params.pop(bad_key, None)
        tok_raw = str(params.get("token") or get_panel_token(panel) or UNIVERSALP_TOKEN).strip()
        if tok_raw:
            params["token"] = tok_raw
        rec_val = _safe_int(params.get("records", UNIVERSALP_RECORDS), UNIVERSALP_RECORDS)
        tok_key = hashlib.sha1(tok_raw.encode("utf-8")).hexdigest()[:16] if tok_raw else ""
        if tok_key and universalp_429_streak.get(tok_key, 0) > 0:
            # বাহ্যিক টোকেন শেয়ারিংয়ের কারণে 429 ডিলে হয়ে থাকলে রিকভারিতে ১০০ রেকর্ড নিয়ে মিস ঠেকানো
            rec_val = max(rec_val, UNIVERSALP_RECOVERY_RECORDS)
        params["records"] = max(1, min(200, rec_val))

    return params

def extract_raw_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("data", "records", "messages", "items", "result", "sms"):
            val = data.get(key)
            if isinstance(val, list):
                return val
            if isinstance(val, dict):
                for subkey in ("data", "records", "messages", "items"):
                    if isinstance(val.get(subkey), list):
                        return val[subkey]
    return []

def extract_last_id(data):
    if isinstance(data, dict):
        inner = data.get("data")
        if isinstance(inner, dict) and inner.get("last_id") is not None:
            return inner.get("last_id")
        if data.get("last_id") is not None:
            return data.get("last_id")
    return None

def _is_bearer_panel(panel, params):
    url = str(panel.get("url", "")).lower()
    tok = str(params.get("token") or panel.get("params", {}).get("token", ""))
    return panel.get("auth_mode") == "bearer" or "ivasms.com" in url or tok.startswith("sk_live_")

def _extract_retry_after_seconds(body=None, response=None, err_msg=""):
    if isinstance(body, dict):
        if body.get("retry_after") is not None:
            try:
                return float(body.get("retry_after"))
            except (TypeError, ValueError):
                pass
        err_obj = body.get("error")
        if isinstance(err_obj, dict) and err_obj.get("retry_after") is not None:
            try:
                return float(err_obj.get("retry_after"))
            except (TypeError, ValueError):
                pass
    if response is not None and response.headers.get("Retry-After"):
        try:
            return float(response.headers.get("Retry-After"))
        except (TypeError, ValueError):
            pass
    msg_pool = str(err_msg or "")
    if isinstance(body, dict) and body.get("message"):
        msg_pool = f"{msg_pool} {body.get('message')}"
    m_retry = re.search(r"retry\s+in\s+(\d+(?:\.\d+)?)\s*s", msg_pool, flags=re.IGNORECASE)
    if m_retry:
        try:
            return float(m_retry.group(1))
        except (TypeError, ValueError):
            pass
    return None

# ── মাল্টি-প্যানেল ফেচ ইঞ্জিন ──
def fetch_panel_messages(panel, use_cursor=True, return_meta=False, session_key=None):
    pid = panel.get("id", "unknown")
    pname = panel.get("name", "Unknown")
    raw_url = panel.get("url")
    url, _ = _split_panel_url_and_query(raw_url)
    url = url or raw_url
    params = build_panel_params(panel, use_cursor=use_cursor)
    req_headers = dict(HTTP_HEADERS)
    if _is_bearer_panel(panel, params):
        p_dict = panel.get("params") if isinstance(panel.get("params"), dict) else {}
        bearer_token = str(params.pop("token", "") or p_dict.get("token", "")).strip()
        if bearer_token:
            req_headers["Authorization"] = f"Bearer {bearer_token}"
        req_headers["Accept"] = "application/json"

    checked_at = time.strftime("%H:%M:%S")

    is_up = _is_universalp_panel(panel)
    tok_raw = str(get_panel_token(panel) or "").strip()
    tok_key = hashlib.sha1(tok_raw.encode("utf-8")).hexdigest()[:16] if tok_raw else ""

    if is_up:
        req_headers["Connection"] = "close"

    had_reservation = False
    if use_cursor:
        if is_up and tok_key:
            # যদি polling_loop থেকে ইতিমধ্যেই স্লট রিজার্ভ হয়ে থাকে, সেই স্লটকে যেতে দাও
            with BACKOFF_LOCK:
                reserved_by = token_reserved_by.get(tok_key)
                if reserved_by == pid:
                    token_reserved_by.pop(tok_key, None)
                    token_reserved_at.pop(tok_key, None)
                    had_reservation = True
                    slot_ok = True
                else:
                    slot_ok = False
            if not slot_ok:
                gap_val = _safe_float(panel.get("min_poll_interval"), UNIVERSALP_MIN_INTERVAL)
                slot_ok, _ = _try_acquire_universalp_slot(tok_key, pid, min_gap=gap_val, allow_manual=False)
                if not slot_ok:
                    return ([], None) if return_meta else []
        else:
            now_chk = time.time()
            with BACKOFF_LOCK:
                wait_until = max(panel_backoff.get(pid, 0), token_backoff.get(tok_key, 0) if tok_key else 0)
                prio_until = token_manual_priority.get(tok_key, 0) if tok_key else 0
            if now_chk < wait_until or now_chk < prio_until:
                return ([], None) if return_meta else []

    try:
        panel_min_gap = _safe_float(panel.get("min_poll_interval"), 0.0)
        fast_panel = panel_min_gap > 0 and panel_min_gap <= 0.25
        slow_panel = panel_min_gap >= 5.0 or is_up
        req_timeout = (1.5, 3.5) if fast_panel else ((4.0, 12.0) if slow_panel else (2.0, 4.5))
        if tok_key and not is_up:
            with BACKOFF_LOCK:
                token_last_req_at[tok_key] = time.time()

        max_attempts = (1 + UNIVERSALP_429_MAX_RETRIES) if (is_up and use_cursor) else 1
        response = None
        last_429_wait = 5.0

        for attempt in range(max_attempts):
            if attempt > 0 and is_up:
                # অন্য জায়গায় একই টোকেন চললে জিটারসহ অপেক্ষা করে পরের 5s স্লট ধরা (ডিসেক্রোনাইজ)
                if tok_key:
                    with BACKOFF_LOCK:
                        prio_until = _safe_float(token_manual_priority.get(tok_key, 0.0), 0.0)
                    if time.time() < prio_until:
                        return ([], None) if return_meta else []
                jitter_sleep = max(1.0, min(9.5, last_429_wait + random.uniform(0.35, 1.35)))
                time.sleep(jitter_sleep)
                # 429 রিকভারির সময় ১০০ রেকর্ড নিয়ে কোনো OTP মিস না হওয়া নিশ্চিত করা
                params["records"] = max(_safe_int(params.get("records"), UNIVERSALP_RECORDS), UNIVERSALP_RECOVERY_RECORDS)
                if tok_key:
                    with BACKOFF_LOCK:
                        now_r = time.time()
                        token_last_req_at[tok_key] = now_r
                        token_next_allowed_at[tok_key] = now_r + UNIVERSALP_MIN_INTERVAL

            if is_up:
                # universalp.cc nginx প্রতিটি রিকোয়েস্টে Connection: close পাঠায় — ক্লিন requests.get stale socket এড়ায়
                response = requests.get(url, params=params, headers=req_headers, timeout=req_timeout)
            else:
                sess = get_panel_session(session_key or pid)
                response = sess.get(url, params=params, headers=req_headers, timeout=req_timeout)

            if response.status_code == 429:
                body_429 = None
                detail_429 = ""
                try:
                    body_429 = response.json()
                    if isinstance(body_429, dict):
                        detail_429 = str(body_429.get("message") or "")
                except Exception:
                    pass
                retry_after = _extract_retry_after_seconds(body_429, response, detail_429)
                last_429_wait = retry_after if retry_after is not None else 5.0
                if is_up and tok_key:
                    with BACKOFF_LOCK:
                        universalp_429_streak[tok_key] = universalp_429_streak.get(tok_key, 0) + 1
                if attempt + 1 < max_attempts:
                    continue
                cooldown = max(5.4, min(45.0, last_429_wait + random.uniform(0.55, 1.85)))
                until_ts = time.time() + cooldown
                with BACKOFF_LOCK:
                    panel_backoff[pid] = until_ts
                    if tok_key:
                        token_backoff[tok_key] = max(token_backoff.get(tok_key, 0), until_ts)
                        token_next_allowed_at[tok_key] = max(token_next_allowed_at.get(tok_key, 0), until_ts)
                        streak = universalp_429_streak.get(tok_key, 1)
                        last_warn = universalp_last_warn_at.get(tok_key, 0.0)
                        should_warn = (not is_up) or ((time.time() - last_warn) >= 45.0)
                        if should_warn and is_up:
                            universalp_last_warn_at[tok_key] = time.time()
                    else:
                        streak = 1
                        should_warn = True
                err_msg = f"Rate limit (429), retry in {int(round(cooldown))}s"
                if is_up and streak >= 2:
                    err_msg = f"Rate limit (429 x{streak}, টোকেন অন্য জায়গায় শেয়ার হতে পারে) — অটো-রিকভারি চালু ({int(round(cooldown))}s)"
                panel_health[pid] = {"name": pname, "ok": False, "count": 0, "error": err_msg, "checked_at": checked_at}
                if should_warn:
                    print(f"⚠️ [{pname}] {err_msg}")
                return ([], None) if return_meta else []
            break

        if response is None:
            return ([], None) if return_meta else []

        if response.status_code != 200:
            err_msg = f"HTTP {response.status_code}"
            try:
                err_body = response.json()
                if isinstance(err_body, dict):
                    if isinstance(err_body.get("error"), dict):
                        detail = err_body["error"].get("message") or err_body["error"].get("code")
                    else:
                        detail = err_body.get("message") or err_body.get("error")
                    if detail:
                        detail_str = str(detail).strip()
                        if response.status_code == 403 and "may not be used from" in detail_str.lower():
                            err_msg = f"HTTP 403: {detail_str[:90]} (IP Allowlist খালি করুন বা এই IP যোগ করুন)"
                        else:
                            err_msg = f"HTTP {response.status_code}: {detail_str[:80]}"
            except Exception:
                pass
            panel_health[pid] = {"name": pname, "ok": False, "count": 0, "error": err_msg, "checked_at": checked_at}
            print(f"⚠️ [{pname}] {err_msg}")
            return ([], None) if return_meta else []

        try:
            data = response.json()
        except ValueError as je:
            err_msg = f"Invalid JSON ({str(je)[:60]})"
            panel_health[pid] = {"name": pname, "ok": False, "count": 0, "error": err_msg, "checked_at": checked_at}
            print(f"⚠️ [{pname}] {err_msg}")
            return ([], None) if return_meta else []

        if isinstance(data, dict) and (
            data.get("ok") is False
            or data.get("success") is False
            or str(data.get("status", "")).strip().lower() in ("error", "fail", "failed", "false")
        ):
            raw_err = data.get("error")
            if isinstance(raw_err, dict):
                err_msg = str(raw_err.get("message") or raw_err.get("code") or "API returned error")[:100]
            else:
                err_msg = str(raw_err or data.get("message") or data.get("status") or "API returned error")[:100]
            ra = _extract_retry_after_seconds(data, response, err_msg)
            err_lower = err_msg.lower()
            if ra is not None or "too many requests" in err_lower or "rate limit" in err_lower:
                base_wait = ra if ra is not None else 5.0
                cooldown = max(5.4, min(45.0, base_wait + random.uniform(0.55, 1.85)))
                until_ts = time.time() + cooldown
                with BACKOFF_LOCK:
                    panel_backoff[pid] = until_ts
                    if tok_key:
                        token_backoff[tok_key] = max(token_backoff.get(tok_key, 0), until_ts)
                        token_next_allowed_at[tok_key] = max(token_next_allowed_at.get(tok_key, 0), until_ts)
                        if is_up:
                            universalp_429_streak[tok_key] = universalp_429_streak.get(tok_key, 0) + 1
                err_msg = f"Rate limit, retry in {int(round(cooldown))}s"
            panel_health[pid] = {"name": pname, "ok": False, "count": 0, "error": err_msg, "checked_at": checked_at}
            print(f"⚠️ [{pname}] API Error: {err_msg}")
            return ([], None) if return_meta else []

        raw_list = extract_raw_list(data)
        last_id = extract_last_id(data)
        normalized = []
        for item in raw_list:
            norm = normalize_panel_item(item, pname, pid)
            if norm:
                normalized.append(norm)

        rem_hdr = response.headers.get("X-RateLimit-Remaining") or response.headers.get("RateLimit-Remaining")
        if rem_hdr is not None:
            try:
                if int(rem_hdr) <= 0:
                    reset_hdr = response.headers.get("RateLimit-Reset") or response.headers.get("Retry-After")
                    reset_wait = float(reset_hdr) if reset_hdr else 0.0
                    min_gap = _safe_float(panel.get("min_poll_interval"), 6.5)
                    with BACKOFF_LOCK:
                        panel_backoff[pid] = time.time() + max(min_gap, reset_wait if reset_wait > 0 else 6.5)
                else:
                    with BACKOFF_LOCK:
                        panel_backoff.pop(pid, None)
            except (TypeError, ValueError):
                with BACKOFF_LOCK:
                    panel_backoff.pop(pid, None)
        else:
            with BACKOFF_LOCK:
                panel_backoff.pop(pid, None)

        if is_up and tok_key:
            with BACKOFF_LOCK:
                # সামান্য অ্যান্টি-ফেজ জিটারসহ পরের রিকোয়েস্ট শিডিউল (অন্য বটের সাথে ফেজ-লক এড়ায়)
                next_ts = time.time() + UNIVERSALP_MIN_INTERVAL + random.uniform(0.05, 0.42)
                token_next_allowed_at[tok_key] = max(token_next_allowed_at.get(tok_key, 0), next_ts)
                token_backoff.pop(tok_key, None)
                universalp_429_streak.pop(tok_key, None)

        with BACKOFF_LOCK:
            panel_recent_cache[pid] = {"ts": time.time(), "msgs": list(normalized)}
        panel_health[pid] = {"name": pname, "ok": True, "count": len(normalized), "error": "", "checked_at": checked_at}
        return (normalized, last_id) if return_meta else normalized
    except Exception as e:
        err_msg = str(e)[:80]
        panel_health[pid] = {"name": pname, "ok": False, "count": 0, "error": err_msg, "checked_at": checked_at}
        print(f"⚠️ [{pname}] Fetch Error: {e}")
        return ([], None) if return_meta else []
    finally:
        if had_reservation and tok_key:
            with BACKOFF_LOCK:
                if token_reserved_by.get(tok_key) == pid:
                    token_reserved_by.pop(tok_key, None)
                    token_reserved_at.pop(tok_key, None)

def get_available_platforms(include_hidden=True):
    platforms = []
    if not os.path.exists(NUMBERS_DIR):
        return platforms

    for plat in os.listdir(NUMBERS_DIR):
        if not include_hidden and is_option_hidden(plat):
            continue
        plat_path = os.path.join(NUMBERS_DIR, plat)
        if os.path.isdir(plat_path):
            total_count = 0
            for file in os.listdir(plat_path):
                if file.endswith(".txt"):
                    file_path = os.path.join(plat_path, file)
                    try:
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                            total_count += len([line for line in f if line.strip()])
                    except Exception:
                        pass
            if total_count > 0:
                platforms.append({"name": plat, "count": total_count})
    return platforms

def get_available_countries_in_platform(platform_name):
    plat_dir = os.path.join(NUMBERS_DIR, platform_name)
    if not os.path.exists(plat_dir):
        return {}

    country_map = {}

    for file in os.listdir(plat_dir):
        if file.endswith(".txt"):
            file_path = os.path.join(plat_dir, file)
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        p = line.strip().replace("+", "")
                        if p:
                            flag, c_name = get_country_info(p)
                            if c_name not in country_map:
                                country_map[c_name] = {"flag": flag, "count": 0}
                            country_map[c_name]["count"] += 1
            except Exception:
                pass
    return country_map

def get_and_remove_multiple_numbers_by_country(platform_name, req_count, target_country_name=None):
    with NUMBERS_POOL_LOCK:
        plat_dir = os.path.join(NUMBERS_DIR, platform_name)
        if not os.path.exists(plat_dir):
            return []

        files = [f for f in os.listdir(plat_dir) if f.endswith(".txt")]
        if not files:
            return []

        selected_numbers = []
        random.shuffle(files)

        for file_name in files:
            if len(selected_numbers) >= req_count:
                break

            file_path = os.path.join(plat_dir, file_name)
            try:
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    lines = [line.strip() for line in f.readlines() if line.strip()]

                remaining_lines = []
                for num in lines:
                    clean_num = num.replace("+", "").strip()
                    _, c_name = get_country_info(clean_num)

                    if target_country_name and c_name != target_country_name:
                        remaining_lines.append(num)
                        continue

                    if len(selected_numbers) < req_count:
                        selected_numbers.append(clean_num)
                    else:
                        remaining_lines.append(num)

                tmp_path = f"{file_path}.tmp"
                with open(tmp_path, "w", encoding="utf-8") as f:
                    for line in remaining_lines:
                        f.write(f"{line}\n")
                os.replace(tmp_path, file_path)

            except Exception as e:
                print(f"File Read Error ({file_path}): {e}")

        return selected_numbers

def get_total_available_numbers(platform_name=None, include_hidden=True):
    if platform_name:
        if not include_hidden and is_option_hidden(platform_name):
            return 0
        c_map = get_available_countries_in_platform(platform_name)
        return sum(v["count"] for v in c_map.values())
    return sum(p["count"] for p in get_available_platforms(include_hidden=include_hidden))

def pull_numbers_for_user_file(req_count, platform_name=None, commit=False, include_hidden=False):
    with NUMBERS_POOL_LOCK:
        if not os.path.exists(NUMBERS_DIR):
            return [], {}

        if platform_name:
            plat_names = [platform_name] if os.path.isdir(os.path.join(NUMBERS_DIR, platform_name)) else []
        else:
            plat_names = [
                d for d in os.listdir(NUMBERS_DIR)
                if os.path.isdir(os.path.join(NUMBERS_DIR, d))
                and (include_hidden or not is_option_hidden(d))
            ]
            random.shuffle(plat_names)

        selected_pairs = []
        file_updates = {}

        for plat in plat_names:
            if len(selected_pairs) >= req_count:
                break
            plat_dir = os.path.join(NUMBERS_DIR, plat)
            files = [f for f in os.listdir(plat_dir) if f.endswith(".txt")]
            random.shuffle(files)

            for fname in files:
                if len(selected_pairs) >= req_count:
                    break
                fpath = os.path.join(plat_dir, fname)
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        lines = [line.strip() for line in f.readlines() if line.strip()]
                    remaining = []
                    for line in lines:
                        clean_num = line.replace("+", "").strip()
                        if clean_num and len(selected_pairs) < req_count:
                            selected_pairs.append((clean_num, plat))
                        else:
                            remaining.append(line)
                    file_updates[fpath] = remaining
                except Exception as e:
                    print(f"File Read Error ({fpath}): {e}")

        if commit and file_updates:
            commit_number_file_updates(file_updates)

        return selected_pairs, file_updates

def commit_number_file_updates(file_updates):
    with NUMBERS_POOL_LOCK:
        for fpath, remaining_lines in file_updates.items():
            tmp_path = f"{fpath}.tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                for line in remaining_lines:
                    f.write(f"{line}\n")
            os.replace(tmp_path, fpath)

def send_number_file_to_user(target_uid, req_count, selected_plat=None, notify_chat_id=None, include_hidden=False):
    """
    ইউজারের কাছে নম্বরের .txt ফাইল পাঠায় এবং ONLY লাস্ট ফাইলের নম্বরগুলো
    file_assignments.json-এ রাখে (আগের ফাইলের নম্বরের ওটিপি আর যাবে না)।
    """
    with NUMBERS_POOL_LOCK:
        selected_pairs, file_updates = pull_numbers_for_user_file(
            req_count,
            platform_name=selected_plat,
            commit=False,
            include_hidden=include_hidden or bool(selected_plat)
        )
        if not selected_pairs:
            return False, "❌ নম্বর সংগ্রহ করা যায়নি, আবার চেষ্টা করুন।", 0, ""

        txt_content = "\n".join(f"+{num}" for num, _ in selected_pairs)
        file_bio = io.BytesIO(txt_content.encode("utf-8"))
        file_bio.name = f"numbers_{target_uid}_{len(selected_pairs)}.txt"

        plat_counts = {}
        for _, plat in selected_pairs:
            plat_counts[plat] = plat_counts.get(plat, 0) + 1
        plat_summary = ", ".join(f"{plat} ({cnt})" for plat, cnt in plat_counts.items())

        caption_text = (
            f"📁 আপনার জন্য <b>{len(selected_pairs)}</b> টি নম্বরের ফাইল পাঠানো হয়েছে।\n"
            f"📂 Option: <b>{html.escape(plat_summary)}</b>\n\n"
            f"🔒 <i>এই লাস্ট ফাইলের নম্বরগুলোর ওটিপি সরাসরি আপনার এই বটের ইনবক্সেই আসবে।</i>"
        )

        try:
            bot.send_document(
                target_uid,
                file_bio,
                caption=caption_text,
                parse_mode="HTML"
            )
        except Exception as e:
            err_text = (
                f"❌ ইউজার <code>{target_uid}</code>-এর কাছে ফাইল পাঠানো যায়নি!\n"
                f"<i>(সম্ভবত ইউজার এখনো বট /start করেনি বা বট ব্লক করেছে। নম্বরগুলো পুলে সুরক্ষিত আছে।)</i>\n"
                f"<code>{html.escape(str(e))}</code>"
            )
            return False, err_text, 0, ""

        commit_number_file_updates(file_updates)
        save_phone_platform_pairs(selected_pairs)
        # শুধু লাস্ট ফাইলের নম্বরগুলোই রাখবে (আগের ফাইলের নম্বর মুছে যাবে; সিরিয়াল নম্বর অক্ষত থাকবে)
        save_file_assignments(target_uid, [num for num, _ in selected_pairs], exclusive=True)

        # যদি কোনো অ্যাডমিন বর্তমানে ওই ইউজারের View Mode-এ থাকে, তাকেও ফাইলের কপি পাঠানো হয়
        for view_admin_id, viewed_uid in list(admin_impersonation.items()):
            if str(viewed_uid) == str(target_uid) and str(view_admin_id) != str(target_uid):
                try:
                    copy_bio = io.BytesIO(txt_content.encode("utf-8"))
                    copy_bio.name = file_bio.name
                    bot.send_document(
                        view_admin_id,
                        copy_bio,
                        caption=f"🕵️ <b>[User {target_uid} Inbox]</b>\n{caption_text}",
                        parse_mode="HTML"
                    )
                except Exception:
                    pass

        return True, "", len(selected_pairs), plat_summary

def give_number_to_user(chat_id, platform_name, target_country_name=None, message_id=None, target_user_id=None):
    effective_uid = int(target_user_id) if target_user_id is not None else int(chat_id)

    verified, reason = is_user_verified(effective_uid)
    if not verified:
        text = verification_message(reason)
        if message_id:
            try:
                bot.edit_message_text(
                    text, chat_id=chat_id, message_id=message_id,
                    parse_mode="HTML", reply_markup=verification_markup()
                )
            except Exception:
                bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=verification_markup())
        else:
            bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=verification_markup())
        return

    if is_user_blocked(effective_uid):
        text = "🚫 <b>আপনি স্প্যামিং করার কারণে এই বটে স্থায়ীভাবে ব্লক হয়েছেন।</b>"
        if message_id:
            try:
                bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, parse_mode="HTML")
            except Exception:
                bot.send_message(chat_id, text, parse_mode="HTML")
        else:
            bot.send_message(chat_id, text, parse_mode="HTML")
        return

    req_count = get_number_count_setting()
    phones = get_and_remove_multiple_numbers_by_country(platform_name, req_count, target_country_name)

    if not phones:
        c_str = f" ({target_country_name})" if target_country_name else ""
        text = f"❌ <b>{html.escape(platform_name)}</b>{c_str} প্ল্যাটফর্মে বর্তমানে কোনো নম্বর খালি নেই!"
        if message_id:
            try:
                bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, parse_mode="HTML")
            except Exception:
                bot.send_message(chat_id, text, parse_mode="HTML")
        else:
            bot.send_message(chat_id, text, parse_mode="HTML")
        return

    save_assignments_bulk(effective_uid, phones, exclusive=True)
    save_phone_platforms_bulk(phones, platform_name)

    keyboard = types.InlineKeyboardMarkup()
    for p in phones:
        keyboard.add(types.InlineKeyboardButton(f"📋 +{p}", copy_text=types.CopyTextButton(text=f"+{p}")))

    change_cb = f"change_num:{platform_name}:{target_country_name}" if target_country_name else f"change_num:{platform_name}:all"
    keyboard.add(types.InlineKeyboardButton("🔄 Change Number", callback_data=change_cb[:64]))
    keyboard.add(types.InlineKeyboardButton("📢 OTP Group", url=get_otp_group_link()))
    keyboard.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data=f"plat:{platform_name}"[:64]))

    num_text_list = []
    for p in phones:
        flag, country_name = get_country_info(p)
        num_text_list.append(f"{flag} <b>{html.escape(country_name)}</b>: <code>+{p}</code>")

    all_nums_formatted = "\n".join(num_text_list)
    _opt_p, _opt_u, _ = get_option_rate(platform_name)
    _rate_line = f"💰 <b>প্রতি OTP রেট:</b> {fmt_amount_bn(_opt_p, _opt_u)}\n" if _opt_p > 0 else ""
    _plat_grp_name, _plat_logo = _get_platform_service_group(platform_name)
    text = (
        f"{_plat_logo} <b>Platform:</b> {html.escape(platform_name)}\n"
        f"{_rate_line}\n"
        f"আপনার প্রাপ্ত নম্বর সমূহ ({len(phones)} টি):\n"
        f"{all_nums_formatted}\n\n"
        f"<i>এই নম্বরগুলোতে কোড পাঠালে সরাসরি এই বটেই ওটিপি পেয়ে যাবেন।</i>"
    )

    if message_id:
        try:
            bot.edit_message_text(text, chat_id=chat_id, message_id=message_id, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=keyboard)
    else:
        bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=keyboard)

# ── Telegram Commands & Handlers ──
@bot.message_handler(commands=['start'])
def start_cmd(message):
    user = message.from_user
    if is_user_blocked(user.id):
        bot.send_message(message.chat.id, "🚫 <b>আপনি এই বটে ব্লক রয়েছেন!</b>", parse_mode="HTML")
        return

    if is_admin_impersonating(user.id):
        admin_impersonation.pop(user.id, None)

    is_new_user = register_user(user)

    # রেফার লিঙ্ক হ্যান্ডলিং: /start ref_<user_id>
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) > 1 and parts[1].strip().startswith("ref_"):
        ref_id_str = parts[1].strip().replace("ref_", "", 1).strip()
        record_referral_if_new(user.id, ref_id_str, is_new_user)

    # গ্রুপ/চ্যানেল ভেরিফিকেশন না থাকলে সাথে সাথে বোনাস; থাকলে জয়েন করে Verify করলে বোনাস যোগ হবে
    notify_referrer_join_bonus(user.id, user.first_name or "User")

    markup = build_main_reply_markup(user.id)

    bot.send_message(
        message.chat.id,
        f"👋 <b>Welcome {html.escape(user.first_name or 'User')}</b>\n\nনম্বর নিতে নিচের <b>📱 Get Number</b> বাটনে চাপুন।",
        parse_mode="HTML",
        reply_markup=markup
    )

def _get_data_file_lock(fpath):
    return {
        PANELS_FILE: PANELS_LOCK,
        PANEL_CURSORS_FILE: CURSORS_LOCK,
        CONFIG_FILE: CONFIG_LOCK,
        USERS_FILE: USERS_LOCK,
        STATS_FILE: STATS_LOCK,
        BLOCKED_FILE: BLOCKED_LOCK,
        ASSIGN_FILE: ASSIGN_LOCK,
        FILE_ASSIGN_FILE: FILE_ASSIGN_LOCK,
        FILE_REQUESTS_FILE: REQUESTS_LOCK,
        MIN_OTP_6_FILE: MIN_OTP_6_LOCK,
        NO_IG_USERS_FILE: NO_IG_LOCK,
        PHONE_PLATFORM_FILE: PLATFORM_MAP_LOCK,
        MY_OTP_FILE: MY_OTP_LOCK,
        OTP_NUMS_FILE: OTP_NUMS_LOCK,
        SENT_NUM_SERVICE_FILE: SENT_SERVICE_LOCK,
        BULK_ADMINS_FILE: BULK_ADMINS_LOCK,
        HIDDEN_OPTIONS_FILE: HIDDEN_OPTIONS_LOCK,
        BALANCES_FILE: WALLET_LOCK,
        REFERRALS_FILE: REFERRAL_LOCK,
        WITHDRAWS_FILE: WITHDRAW_LOCK,
        OPTION_RATES_FILE: RATES_LOCK,
        CUSTOM_EMOJIS_FILE: CUSTOM_EMOJI_LOCK,
    }.get(fpath)

def invalidate_data_file_cache(fpath):
    global _panels_cache, _panels_mtime, _config_cache, _config_mtime
    global _blocked_cache, _blocked_mtime, _min6_cache, _min6_mtime
    global _noig_cache, _noig_mtime, _stats_cache, _stats_mtime
    global _my_otp_cache, _my_otp_mtime, _sent_service_cache, _sent_service_mtime
    global _otp_nums_cache, _otp_nums_suffix8_cache, _otp_nums_mtime
    global _platform_map_cache, _platform_map_mtime
    global _assignments_cache, _assignments_mtime
    global _file_assignments_cache, _file_assignments_mtime
    global _custom_emojis_cache, _custom_emojis_mtime

    if fpath == OTP_NUMS_FILE:
        with OTP_NUMS_LOCK:
            _otp_nums_cache = None
            _otp_nums_suffix8_cache = None
            _otp_nums_mtime = None
    elif fpath == SENT_NUM_SERVICE_FILE:
        with SENT_SERVICE_LOCK:
            _sent_service_cache = None
            _sent_service_mtime = None
    elif fpath == PANELS_FILE:
        with PANELS_LOCK:
            _panels_cache = None
            _panels_mtime = None
    elif fpath == BLOCKED_FILE:
        with BLOCKED_LOCK:
            _blocked_cache = None
            _blocked_mtime = None
    elif fpath == CONFIG_FILE:
        with CONFIG_LOCK:
            _config_cache = None
            _config_mtime = None
    elif fpath == MIN_OTP_6_FILE:
        with MIN_OTP_6_LOCK:
            _min6_cache = None
            _min6_mtime = None
    elif fpath == NO_IG_USERS_FILE:
        with NO_IG_LOCK:
            _noig_cache = None
            _noig_mtime = None
    elif fpath == STATS_FILE:
        with STATS_LOCK:
            _stats_cache = None
            _stats_mtime = None
    elif fpath == MY_OTP_FILE:
        with MY_OTP_LOCK:
            _my_otp_cache = None
            _my_otp_mtime = None
    elif fpath == PHONE_PLATFORM_FILE:
        with PLATFORM_MAP_LOCK:
            _platform_map_cache = None
            _platform_map_mtime = None
    elif fpath == ASSIGN_FILE:
        with ASSIGN_LOCK:
            _assignments_cache = None
            _assignments_mtime = None
    elif fpath == FILE_ASSIGN_FILE:
        with FILE_ASSIGN_LOCK:
            _file_assignments_cache = None
            _file_assignments_mtime = None
    elif fpath == CUSTOM_EMOJIS_FILE:
        with CUSTOM_EMOJI_LOCK:
            _custom_emojis_cache = None
            _custom_emojis_mtime = None

def _replace_data_file_atomic(target_file, raw_bytes):
    if target_file not in DATA_BACKUP_FILES:
        return False, "এই ফাইলটি আপলোড তালিকায় নেই।"
    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except Exception:
        return False, "ফাইলটি সঠিক UTF-8 টেক্সট/JSON ফরম্যাটে নেই।"
    try:
        parsed = json.loads(decoded)
    except Exception as e:
        return False, f"JSON ফাইলটি সঠিক নয় ({e})। আগের ফাইল নিরাপদ আছে।"

    expected_type = DATA_BACKUP_EXPECTED_TYPES.get(target_file, (dict, list))
    if not isinstance(parsed, expected_type):
        if expected_type is dict:
            exp_txt = "JSON Object ({...})"
        elif expected_type is list:
            exp_txt = "JSON Array ([...])"
        else:
            exp_txt = "JSON Object বা Array"
        return False, f"<code>{html.escape(target_file)}</code> ফাইলের ফরম্যাট হতে হবে {exp_txt}। আগের ফাইল পরিবর্তন করা হয়নি।"

    old_count = None
    if os.path.exists(target_file):
        try:
            with open(target_file, "r", encoding="utf-8") as old_f:
                old_obj = json.load(old_f)
                if isinstance(old_obj, (dict, list)):
                    old_count = len(old_obj)
        except Exception:
            old_count = None

    lock = _get_data_file_lock(target_file)
    tmp_path = f"{target_file}.tmp"
    clean_bytes = json.dumps(parsed, indent=2, ensure_ascii=False).encode("utf-8")
    if lock is not None:
        with lock:
            with open(tmp_path, "wb") as f:
                f.write(clean_bytes)
            os.replace(tmp_path, target_file)
    else:
        with open(tmp_path, "wb") as f:
            f.write(clean_bytes)
        os.replace(tmp_path, target_file)

    invalidate_data_file_cache(target_file)
    new_count = len(parsed) if isinstance(parsed, (dict, list)) else 0
    return True, {"old_count": old_count, "new_count": new_count, "size_bytes": len(clean_bytes)}

def build_upload_data_menu_view():
    kb = types.InlineKeyboardMarkup(row_width=1)
    for idx, fpath in enumerate(DATA_BACKUP_FILES):
        status = "✅" if os.path.exists(fpath) else "⚪"
        kb.add(types.InlineKeyboardButton(f"{status} {fpath}", callback_data=f"admin_upfile:{idx}"))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    text = (
        "📤 <b>Upload Data (ফাইল রিপ্লেস করুন)</b>\n\n"
        "Download Data-তে যেসব ফাইল ডাউনলোড হয়, নিচে সেই সবগুলোর নাম দেওয়া আছে।\n"
        "যে ফাইলটি আপডেট করতে চান সেটিতে টাচ করে নতুন ফাইল পাঠান — "
        "<b>আগের ফাইলের সব ডাটা অটো মুছে গিয়ে নতুন ফাইলের ডাটা সেভ হবে।</b>\n\n"
        "<i>(✅ = বটে ফাইল আছে | ⚪ = এখনো তৈরি হয়নি)</i>"
    )
    return text, kb

def build_admin_panel_payload():
    auto_on = is_auto_file_mode()
    auto_label = "🤖 Auto File: ON 🟢" if auto_on else "🤖 Auto File: OFF 🔴"

    wallet_on = is_wallet_menu_enabled()
    wallet_label = "💰 Balance/Withdraw/রেফার: ON 🟢" if wallet_on else "💰 Balance/Withdraw/রেফার: OFF 🔴"
    pending_wd = sum(1 for r in load_withdraws().values() if r.get("status") == "pending")

    keyboard = types.InlineKeyboardMarkup(row_width=2)
    keyboard.add(
        types.InlineKeyboardButton(wallet_label, callback_data="admin_toggle_wallet_menu"),
        types.InlineKeyboardButton("💵 সব অপশন রেট (পয়সা/টাকা)", callback_data="admin_all_option_rates"),
        types.InlineKeyboardButton("🎁 রেফার জয়েন বোনাস", callback_data="admin_ref_bonus_menu"),
        types.InlineKeyboardButton("🔁 রেফার প্রতি OTP বোনাস", callback_data="admin_ref_otp_bonus_menu"),
        types.InlineKeyboardButton("💱 USD ডলার রেট", callback_data="admin_set_usd_rate"),
        types.InlineKeyboardButton("➕ Balance এড", callback_data="admin_bal_add"),
        types.InlineKeyboardButton("🗑 Balance ডিলিট/কর্তন", callback_data="admin_bal_sub"),
        types.InlineKeyboardButton("🧹 All Balance Delete (0)", callback_data="admin_reset_all_bal_confirm"),
        types.InlineKeyboardButton(f"💸 Withdraw রিকোয়েস্ট ({pending_wd})", callback_data="admin_withdraw_list"),
        types.InlineKeyboardButton("💳 মিনিমাম Withdraw", callback_data="admin_set_min_wd"),
        types.InlineKeyboardButton("🎭 Custom Emoji", callback_data="admin_custom_emoji"),
        types.InlineKeyboardButton("📢 OTP Group লিঙ্ক", callback_data="admin_otp_group_menu"),
        types.InlineKeyboardButton("🚀 সবার ইনবক্সে অটো স্টার্ট", callback_data="admin_auto_start_all"),
        types.InlineKeyboardButton(auto_label, callback_data="admin_toggle_auto_file"),
        types.InlineKeyboardButton("🕵️ User View Mode", callback_data="admin_user_view_prompt"),
        types.InlineKeyboardButton("🙈 Hide/Show Options", callback_data="admin_hide_options"),
        types.InlineKeyboardButton("🗑 Option Delete", callback_data="admin_delete_options"),
        types.InlineKeyboardButton("📤 Send Number File", callback_data="admin_send_file_prompt"),
        types.InlineKeyboardButton("🔒 6+ OTP Only (Add ID)", callback_data="admin_min6_add"),
        types.InlineKeyboardButton("🔓 6+ OTP Only (Remove ID)", callback_data="admin_min6_remove"),
        types.InlineKeyboardButton("📵 No Instagram (Add ID)", callback_data="admin_noig_add"),
        types.InlineKeyboardButton("📷 Allow Instagram (Remove ID)", callback_data="admin_noig_remove"),
        types.InlineKeyboardButton("📡 Panel Status", callback_data="admin_panel_status"),
        types.InlineKeyboardButton("🧪 OTP Test", callback_data="admin_otp_test"),
        types.InlineKeyboardButton("📤 Panel আজকের রেকর্ড", callback_data="admin_panel_today_menu"),
        types.InlineKeyboardButton("➕ Add Panel", callback_data="admin_add_panel"),
        types.InlineKeyboardButton("⚙️ Manage Panels", callback_data="admin_manage_panels"),
        types.InlineKeyboardButton("🔢 Set Number Count", callback_data="admin_set_count"),
        types.InlineKeyboardButton("⏱️ Change Limit", callback_data="admin_set_limit"),
        types.InlineKeyboardButton("🏆 Leaderboard Limit", callback_data="admin_set_lblimit"),
        types.InlineKeyboardButton("🗑 Clear Leaderboard", callback_data="admin_clear_lb_confirm"),
        types.InlineKeyboardButton("🧹 Clear All My OTP", callback_data="admin_clear_myotp_confirm"),
        types.InlineKeyboardButton("➕ Add Method", callback_data="admin_add_method"),
        types.InlineKeyboardButton("🚨 Spam Reports", callback_data="admin_view_reports"),
        types.InlineKeyboardButton("📋 Blocked List", callback_data="admin_blocked_list"),
        types.InlineKeyboardButton("🚫 Block User", callback_data="admin_block_user_prompt"),
        types.InlineKeyboardButton("🔓 Unblock User", callback_data="admin_unblock_prompt"),
        types.InlineKeyboardButton("🔓 Unblock ALL", callback_data="admin_unblock_all"),
        types.InlineKeyboardButton("🆘 Add Support ID", callback_data="admin_add_support"),
        types.InlineKeyboardButton("🗑 Delete Support ID", callback_data="admin_delete_support"),
        types.InlineKeyboardButton("🔗 Add Group/Channel", callback_data="admin_add_verify_chat"),
        types.InlineKeyboardButton("🗑 Delete Group/Channel", callback_data="admin_delete_verify_chat"),
        types.InlineKeyboardButton("📢 Broadcast", callback_data="admin_broadcast_prompt"),
        types.InlineKeyboardButton("📥 Download Data", callback_data="admin_download_data"),
        types.InlineKeyboardButton("📤 Upload Data", callback_data="admin_upload_data")
    )

    current_count = get_number_count_setting()
    current_limit = get_max_change_limit()
    lb_limit = get_lb_limit()
    blocked_total = len(load_blocked_users())
    min6_total = len(load_min_otp_6_users())
    noig_total = len(load_no_ig_users())
    hidden_opts = load_hidden_options()
    hidden_summary = ", ".join(html.escape(x) for x in hidden_opts) if hidden_opts else "নেই (সব Visible)"
    panels = load_panels()
    active_panel_count = len([p for p in panels if p.get("enabled", True)])

    join_p, join_u = get_referral_join_bonus()
    work_p, work_u = get_referral_work_bonus()
    otp_grp_link = get_otp_group_link()
    otp_grp_txt = html.escape(otp_grp_link) if otp_grp_link else "সেট করা নেই"
    _cemojis = load_custom_emojis()
    _cemoji_active = sum(1 for k in CUSTOM_EMOJI_ORDER if _cemojis.get(k))
    text = (
        f"👑 <b>Admin Settings Panel</b>\n\n"
        f"🔹 <b>Custom Emoji Logos:</b> {_cemoji_active} / {len(CUSTOM_EMOJI_ORDER)} টি সেট করা\n"
        f"🔹 <b>Wallet Menu (Balance/Withdraw/Refer):</b> {'🟢 ON' if wallet_on else '🔴 OFF'}\n"
        f"🔹 <b>USD ডলার রেট:</b> 1 USD = {to_bn_num(get_usd_rate())} ৳\n"
        f"🔹 <b>রেফার জয়েন বোনাস:</b> {fmt_amount_bn(join_p, join_u)}\n"
        f"🔹 <b>রেফার কাজের বোনাস:</b> {fmt_amount_bn(work_p, work_u)}\n"
        f"🔹 <b>মিনিমাম Withdraw:</b> {fmt_amount_bn(get_min_withdraw_paisa(), 'taka')}\n"
        f"🔹 <b>পেন্ডিং উইথড্র:</b> {pending_wd} টি\n"
        f"🔹 <b>OTP Group লিঙ্ক:</b> {otp_grp_txt}\n"
        f"🔹 <b>Auto File Mode:</b> {'🟢 ON (রিকোয়েস্ট + ফাইল)' if auto_on else '🔴 OFF (নরমাল মোড)'}\n"
        f"🔹 <b>Hidden Options:</b> {hidden_summary}\n"
        f"🔹 <b>6+ Digit OTP Filter:</b> {min6_total} জন\n"
        f"🔹 <b>No Instagram Filter:</b> {noig_total} জন\n"
        f"🔹 <b>Active Panels:</b> {active_panel_count} / {len(panels)} টি\n"
        f"🔹 <b>Countries Loaded:</b> {len(COUNTRY_LIST)} টি\n"
        f"🔹 <b>Per Request Count:</b> {current_count} টি\n"
        f"🔹 <b>Change Limit:</b> মিনিটে সর্বোচ্চ {current_limit} বার\n"
        f"🔹 <b>Leaderboard Display:</b> {lb_limit} জন\n"
        f"🔹 <b>Total Blocked Users:</b> {blocked_total} জন\n\n"
        f"<i>নতুন প্যানেল অ্যাড করতে ➕ Add Panel চাপুন — শুধু API দিলেই অটো যুক্ত হয়ে কাজ শুরু করবে।</i>"
    )
    return text, keyboard

def build_hide_options_view():
    all_opts = get_all_option_names_for_admin()
    hidden_count = sum(1 for opt in all_opts if is_option_hidden(opt))
    kb = types.InlineKeyboardMarkup(row_width=1)
    lines = [
        "🙈 <b>Hide / Show Options (Admin Only)</b>\n",
        "যে অপশনগুলো Hide করবেন, সেগুলো <b>এডমিন ছাড়া কেউ দেখতে পারবে না</b>। তবে আপনি চাইলে <b>📤 Send Number File</b> বা <b>Accept</b> থেকে যেকোনো মেম্বারকে কাজ করার জন্য ফাইল পাঠাতে পারবেন।\n"
    ]
    if not all_opts:
        lines.append("<i>বর্তমানে কোনো অপশন ফোল্ডার নেই। চাইলে নিচের বাটনে চাপ দিয়ে অপশনের নাম লিখেও Hide করতে পারেন।</i>")
    else:
        lines.append(f"📊 মোট অপশন: <b>{len(all_opts)}</b> টি | 🙈 লুকানো: <b>{hidden_count}</b> টি\n")
        for opt in all_opts:
            cnt = get_total_available_numbers(opt, include_hidden=True)
            hidden = is_option_hidden(opt)
            if hidden:
                btn_txt = f"🙈 {opt} ({cnt}) — লুকানো [Tap to Show]"
            else:
                btn_txt = f"👁 {opt} ({cnt}) — Visible [Tap to Hide]"
            kb.add(types.InlineKeyboardButton(btn_txt, callback_data=f"admin_hopt:{_option_hash(opt)}"))

    kb.add(types.InlineKeyboardButton("✏️ নাম লিখে অপশন Hide করুন", callback_data="admin_hide_opt_input"))
    if hidden_count > 0:
        kb.add(types.InlineKeyboardButton("👁 সব অপশন Show করুন", callback_data="admin_show_all_opts"))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return "\n".join(lines), kb

def build_delete_options_view(banner_text=""):
    all_opts = get_all_option_names_for_admin()
    kb = types.InlineKeyboardMarkup(row_width=1)
    lines = []
    if banner_text:
        lines.append(banner_text + "\n")
    lines.append("🗑 <b>Option Delete (অপশন ও নাম্বার ডিলিট)</b>\n")
    if not all_opts:
        lines.append("<i>বর্তমানে ডিলিট করার মতো কোনো অপশন ফোল্ডার নেই।</i>")
    else:
        lines.append(f"মোট অপশন: <b>{len(all_opts)}</b> টি\nযে অপশনটি বা তার নাম্বার ডিলিট করতে চান সেটিতে টাচ করুন:")
        for opt in all_opts:
            cnt = get_total_available_numbers(opt, include_hidden=True)
            hid_tag = " 🙈" if is_option_hidden(opt) else ""
            kb.add(types.InlineKeyboardButton(
                f"🗑 {opt}{hid_tag} ({cnt} নাম্বার)",
                callback_data=f"admin_dopt_ask:{_option_hash(opt)}"
            ))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return "\n".join(lines), kb

def send_admin_panel(chat_id):
    text, keyboard = build_admin_panel_payload()
    bot.send_message(chat_id, text, parse_mode="HTML", reply_markup=keyboard)

def build_manage_panels_view():
    panels = load_panels()
    kb = types.InlineKeyboardMarkup()
    lines = ["⚙️ <b>Manage Multi-Panel APIs</b>\n"]
    if not panels:
        lines.append("❌ কোনো প্যানেল যুক্ত নেই।")
    else:
        for idx, p in enumerate(panels, start=1):
            pid = p.get("id", "")
            pname = html.escape(p.get("name", "Panel"))
            enabled = p.get("enabled", True)
            token_masked = mask_token(get_panel_token(p))
            status_icon = "🟢" if enabled else "⏸"
            lines.append(f"{idx}. {status_icon} <b>{pname}</b>\n   🔑 <code>{html.escape(token_masked)}</code>")
            kb.row(
                types.InlineKeyboardButton(f"{'⏸ Pause' if enabled else '▶️ Enable'} #{idx}", callback_data=f"admin_ptoggle:{pid}"[:64]),
                types.InlineKeyboardButton(f"🔄 Test #{idx}", callback_data=f"admin_ptest:{pid}"[:64]),
                types.InlineKeyboardButton(f"🗑 Del #{idx}", callback_data=f"admin_pdel:{pid}"[:64])
            )
    kb.add(types.InlineKeyboardButton("➕ Add New Panel", callback_data="admin_add_panel"))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return "\n".join(lines), kb

_PANEL_TODAY_TZ = timezone(timedelta(hours=6))
_PANEL_TODAY_LOCK = threading.Lock()
_panel_today_running = set()

def _parse_panel_record_date_info(dt_raw, today_bdt, today_utc, assume_utc=False):
    s = str(dt_raw or "").strip()
    if not s:
        return False, 0.0
    if re.fullmatch(r"\d{10,13}", s):
        try:
            ts = int(s)
            if len(s) == 13:
                ts = ts / 1000.0
            dt_bdt = datetime.fromtimestamp(ts, tz=_PANEL_TODAY_TZ)
            return dt_bdt.date() == today_bdt, float(ts)
        except Exception:
            return False, 0.0

    iso_cand = s.replace("Z", "+00:00") if s.endswith("Z") else s
    if "T" in iso_cand or "+" in iso_cand[10:] or (len(iso_cand) > 19 and "-" in iso_cand[19:]):
        try:
            dt_obj = datetime.fromisoformat(iso_cand)
            if dt_obj.tzinfo is not None:
                dt_bdt = dt_obj.astimezone(_PANEL_TODAY_TZ)
                return dt_bdt.date() == today_bdt, dt_bdt.timestamp()
            if assume_utc:
                dt_bdt = dt_obj.replace(tzinfo=timezone.utc).astimezone(_PANEL_TODAY_TZ)
                return dt_bdt.date() == today_bdt, dt_bdt.timestamp()
            dt_date = dt_obj.date()
            return (dt_date == today_bdt or dt_date == today_utc), dt_obj.replace(tzinfo=_PANEL_TODAY_TZ).timestamp()
        except Exception:
            pass

    for fmt in (
        "%Y-%m-%d %H:%M:%S.%f",
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
        "%d-%m-%Y %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%d-%m-%Y",
        "%d/%m/%Y",
    ):
        try:
            dt_obj = datetime.strptime(s[:26].strip(), fmt)
            if assume_utc and ("%H" in fmt):
                dt_bdt = dt_obj.replace(tzinfo=timezone.utc).astimezone(_PANEL_TODAY_TZ)
                return dt_bdt.date() == today_bdt, dt_bdt.timestamp()
            dt_date = dt_obj.date()
            return (dt_date == today_bdt or dt_date == today_utc), dt_obj.replace(tzinfo=_PANEL_TODAY_TZ).timestamp()
        except Exception:
            continue

    m = re.search(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        try:
            dt_obj = datetime.strptime(m.group(1), "%Y-%m-%d")
            dt_date = dt_obj.date()
            return (dt_date == today_bdt or dt_date == today_utc), dt_obj.replace(tzinfo=_PANEL_TODAY_TZ).timestamp()
        except Exception:
            return False, 0.0
    return False, 0.0

def _fetch_panel_today_records(panel):
    pid = panel.get("id", "unknown")
    pname = panel.get("name", "Unknown")
    raw_url = panel.get("url", "")
    url, _ = _split_panel_url_and_query(raw_url)
    url = url or raw_url
    url_lower = str(url or "").lower()
    is_universalp = _is_universalp_panel(panel)
    tok_raw = str(get_panel_token(panel) or "").strip()
    tok_key = hashlib.sha1(tok_raw.encode("utf-8")).hexdigest()[:16] if tok_raw else ""
    if not url:
        return [], 0, "Panel URL missing"

    def _run_get(panel_cfg):
        params = build_panel_params(panel_cfg, use_cursor=False)
        req_headers = dict(HTTP_HEADERS)
        if _is_bearer_panel(panel_cfg, params):
            p_cfg_d = panel_cfg.get("params") if isinstance(panel_cfg.get("params"), dict) else {}
            bearer_token = str(params.pop("token", "") or p_cfg_d.get("token", "")).strip()
            if bearer_token:
                req_headers["Authorization"] = f"Bearer {bearer_token}"
            req_headers["Accept"] = "application/json"
        if is_universalp:
            req_headers["Connection"] = "close"
            resp = requests.get(url, params=params, headers=req_headers, timeout=(4.0, 12.0))
            next_ts = time.time() + UNIVERSALP_MIN_INTERVAL + random.uniform(0.05, 0.42)
            with BACKOFF_LOCK:
                token_next_allowed_at[tok_key] = max(token_next_allowed_at.get(tok_key, 0), next_ts)
                token_last_req_at[tok_key] = time.time()
        else:
            sess = get_panel_session(f"today_{pid}")
            resp = sess.get(url, params=params, headers=req_headers, timeout=(3.0, 10.0))
        if resp.status_code == 429:
            body_429 = None
            try:
                body_429 = resp.json()
            except Exception:
                pass
            ra = _extract_retry_after_seconds(body_429, resp, "")
            wait_s = max(5.5, min(12.0, (ra if ra is not None else 5.0) + 1.0))
            until_ts = time.time() + wait_s
            with BACKOFF_LOCK:
                panel_backoff[pid] = max(panel_backoff.get(pid, 0), until_ts)
                if tok_key:
                    token_backoff[tok_key] = max(token_backoff.get(tok_key, 0), until_ts)
            return None, f"Rate limit (429), retry in {int(round(wait_s))}s", wait_s
        if resp.status_code != 200:
            err_msg = f"HTTP {resp.status_code}"
            try:
                err_body = resp.json()
                if isinstance(err_body, dict):
                    if isinstance(err_body.get("error"), dict):
                        detail = err_body["error"].get("message") or err_body["error"].get("code")
                    else:
                        detail = err_body.get("message") or err_body.get("error")
                    if detail:
                        detail_str = str(detail).strip()
                        if resp.status_code == 403 and "may not be used from" in detail_str.lower():
                            err_msg = f"HTTP 403: {detail_str[:90]} (IP Allowlist খালি করুন বা এই IP যোগ করুন)"
                        else:
                            err_msg = f"HTTP {resp.status_code}: {detail_str[:80]}"
            except Exception:
                pass
            return None, err_msg, 0.0
        try:
            data = resp.json()
        except ValueError as je:
            return None, f"Invalid JSON ({str(je)[:60]})", 0.0
        if isinstance(data, dict) and (
            data.get("ok") is False
            or data.get("success") is False
            or str(data.get("status", "")).strip().lower() in ("error", "fail", "failed", "false")
        ):
            raw_err = data.get("error")
            if isinstance(raw_err, dict):
                err_txt = str(raw_err.get("message") or raw_err.get("code") or "API returned error")[:100]
            else:
                err_txt = str(raw_err or data.get("message") or data.get("status") or "API returned error")[:100]
            ra = _extract_retry_after_seconds(data, resp, err_txt)
            if ra is not None or "too many requests" in err_txt.lower() or "rate limit" in err_txt.lower():
                wait_s = max(5.5, min(12.0, (ra if ra is not None else 5.0) + 1.0))
                until_ts = time.time() + wait_s
                with BACKOFF_LOCK:
                    panel_backoff[pid] = max(panel_backoff.get(pid, 0), until_ts)
                    if tok_key:
                        token_backoff[tok_key] = max(token_backoff.get(tok_key, 0), until_ts)
                return None, f"Rate limit, retry in {int(round(wait_s))}s", wait_s
            return None, err_txt[:80], 0.0
        raw_list = extract_raw_list(data)
        normalized = []
        for item in raw_list:
            norm = normalize_panel_item(item, pname, pid)
            if norm:
                normalized.append(norm)
        with BACKOFF_LOCK:
            panel_recent_cache[pid] = {"ts": time.time(), "msgs": list(normalized)}
        return normalized, "", 0.0

    def _filter_today_msgs(msgs):
        today_bdt = datetime.now(_PANEL_TODAY_TZ).date()
        today_utc = datetime.now(timezone.utc).date()
        seen_keys = set()
        today_items = []
        for m in msgs:
            is_today, sort_ts = _parse_panel_record_date_info(
                m.get("date", ""),
                today_bdt,
                today_utc,
                assume_utc=is_universalp,
            )
            if not is_today:
                continue
            if is_universalp:
                norm_p = normalize_phone(m.get("number", ""))
                _, svc_n = get_service_info(m.get("message", ""), m.get("cli", ""))
                ext_c = str(extract_code(m.get("message", "")) or "").strip()
                mk = f"up|{norm_p}|{_normalize_service_key(svc_n)}|{ext_c}" if ext_c else get_message_key(m)
            else:
                mk = get_message_key(m)
            if mk in seen_keys:
                continue
            seen_keys.add(mk)
            today_items.append((sort_ts, m))
        today_items.sort(key=lambda pair: pair[0])
        return [m for _, m in today_items]

    boosted = json.loads(json.dumps(panel))
    b_params = boosted.get("params") if isinstance(boosted.get("params"), dict) else {}
    did_boost = False
    for key in ("records", "limit", "per_page"):
        if key in b_params:
            try:
                cur_val = int(b_params.get(key) or 0)
            except (TypeError, ValueError):
                cur_val = 0
            target_val = 200 if (key == "per_page" or (is_universalp and key == "records")) else 150
            if cur_val < target_val:
                b_params[key] = target_val
                did_boost = True
    boosted["params"] = b_params

    all_msgs = None
    err = ""
    used_cache = False
    try:
        # UniversalP-এর ক্ষেত্রে পোলিং লুপকে সাময়িকভাবে বিরতি দিয়ে একক স্লট রিজার্ভ করা (রেস কন্ডিশন/429 বন্ধ)
        if is_universalp and tok_key:
            with BACKOFF_LOCK:
                token_manual_priority[tok_key] = time.time() + 28.0
                wait_until = max(
                    panel_backoff.get(pid, 0),
                    token_backoff.get(tok_key, 0),
                    token_next_allowed_at.get(tok_key, 0),
                )
                wait_left = wait_until - time.time()
            if wait_left > 0:
                time.sleep(min(wait_left + 0.3, 8.0))
            with BACKOFF_LOCK:
                token_last_req_at[tok_key] = time.time()
                token_next_allowed_at[tok_key] = time.time() + UNIVERSALP_MIN_INTERVAL

        all_msgs, err, retry_wait = _run_get(boosted)
        if all_msgs is None and retry_wait > 0:
            time.sleep(min(retry_wait + 0.5, 8.5))
            if is_universalp and tok_key:
                with BACKOFF_LOCK:
                    token_last_req_at[tok_key] = time.time()
                    token_next_allowed_at[tok_key] = time.time() + UNIVERSALP_MIN_INTERVAL
            all_msgs, err, _ = _run_get(boosted)
        elif did_boost and not is_universalp and (all_msgs is None or err or len(all_msgs) == 0):
            fallback_msgs, fallback_err, _ = _run_get(panel)
            if fallback_msgs is not None and (all_msgs is None or len(fallback_msgs) > 0):
                all_msgs, err = fallback_msgs, fallback_err
    finally:
        if is_universalp and tok_key:
            with BACKOFF_LOCK:
                token_manual_priority.pop(tok_key, None)

    if all_msgs is None:
        # API এখনও 429 দিলে (যেমন একই IP-তে অন্য কোনো প্রসেস/ব্রাউজার হিট করলে) লাইভ ক্যাশ থেকে ফলব্যাক
        if "rate limit" in str(err or "").lower():
            with BACKOFF_LOCK:
                cached = panel_recent_cache.get(pid)
            if cached and cached.get("msgs"):
                all_msgs = list(cached["msgs"])
                err = ""
                used_cache = True
            else:
                return [], 0, f"{err} (অন্য কোথাও একই টোকেন চালু আছে কি না দেখুন)", False
        else:
            return [], 0, err or "Fetch failed", False

    return _filter_today_msgs(all_msgs), len(all_msgs), "", used_cache

def _push_panel_today_records_to_group(notify_chat_id, panel):
    pid = str(panel.get("id", ""))
    pname = panel.get("name", "Panel")
    today_str = datetime.now(_PANEL_TODAY_TZ).strftime("%Y-%m-%d")

    try:
        today_msgs, total_fetched, err, used_cache = _fetch_panel_today_records(panel)
        if err:
            bot.send_message(
                notify_chat_id,
                f"🔴 <b>{html.escape(pname)}</b> থেকে আজকের রেকর্ড আনা যায়নি!\n"
                f"⚠️ কারণ: <code>{html.escape(err)}</code>",
                parse_mode="HTML"
            )
            return

        cache_note = "\n<i>(API 429 থাকায় লাইভ ক্যাশ থেকে নেওয়া হয়েছে)</i>" if used_cache else ""
        if not today_msgs:
            bot.send_message(
                notify_chat_id,
                f"ℹ️ <b>{html.escape(pname)}</b> প্যানেলে আজকের ({today_str}) কোনো রেকর্ড পাওয়া যায়নি।\n"
                f"<i>(মোট যাচাই করা হয়েছে: {total_fetched} টি রেকর্ড)</i>{cache_note}",
                parse_mode="HTML"
            )
            return

        status_msg = bot.send_message(
            notify_chat_id,
            f"📤 <b>{html.escape(pname)}</b> — আজকের ({today_str}) <b>{len(today_msgs)}</b> টি রেকর্ড গ্রুপে পাঠানো হচ্ছে...",
            parse_mode="HTML"
        )

        sent_ok = 0
        sent_fail = 0
        bot_sent_ok = 0
        bot_uname = get_bot_username_safe()
        is_up = _is_universalp_panel(panel)

        for m in today_msgs:
            # Mark in seen_messages so polling loop won't double-send
            mk = get_message_key(m)
            with SEEN_LOCK:
                seen_messages[mk] = True

            phone = str(m.get("number", "")).replace("+", "").strip()
            msg_text = str(m.get("message", "") or "").strip()
            cli = str(m.get("cli", "") or "").strip()

            flag, _ = get_country_info(phone)
            emoji, service_name = get_service_info(msg_text, cli)
            code = extract_code(msg_text)
            masked_phone = mask_number(phone)
            platform_option = get_phone_platform(phone, fast_only=True)

            safe_copy_msg = _sanitize_copy_text(msg_text or code, fallback=f"+{phone}")
            safe_copy_code = _sanitize_copy_text(code, fallback=safe_copy_msg)
            safe_copy_num = _sanitize_copy_text(f"+{phone}", fallback=phone)
            esc_service = html.escape(service_name)
            esc_option = html.escape(platform_option) if platform_option else ""
            esc_masked = html.escape(masked_phone)
            esc_phone = html.escape(f"+{phone}")
            esc_code = html.escape(str(code)) if code else ""

            logo_html = get_service_logo_html(service_name, emoji)
            group_lines = [f"{flag} {logo_html} <b>{esc_service}</b>", f"{esc_masked}"]
            if esc_option:
                group_lines.append(f"📁 Option: <b>{esc_option}</b>")
            group_text = "\n".join(group_lines)

            if code:
                group_buttons = [
                    [{"text": f"🔒 {code}", "copy_text": {"text": safe_copy_code}}],
                    [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
                ]
            else:
                group_buttons = [
                    [{"text": "🔒 Copy Message", "copy_text": {"text": safe_copy_msg}}],
                    [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
                ]

            resp = _send_telegram_safe_with_copy_fallback(
                CHAT_ID, group_text, group_buttons, f"[Today:{pname}] Group"
            )
            if resp is not None and resp.status_code == 200:
                sent_ok += 1
            else:
                sent_fail += 1

            # বটের ইনবক্সেও পাঠানো (ম্যাচিং ইউজার + UniversalP হলে অ্যাডমিন ইনবক্স কপি — পতাকার আগে প্যানেলের নাম থাকবে না)
            dm_lines = [f"{flag} {logo_html} <b>{esc_service}</b>", f"<code>{html.escape(phone)}</code>"]
            if esc_option:
                dm_lines.append(f"📁 Option: <b>{esc_option}</b>")
            if esc_code:
                dm_lines.append(f"🔑 OTP: <code>{esc_code}</code>")
            _today_rate_paisa, _today_rate_unit, _ = get_option_rate(platform_option, service_name)
            if _today_rate_paisa > 0:
                dm_lines.append(f"💰 <b>{fmt_amount_en(_today_rate_paisa, _today_rate_unit)} এড</b>")
            dm_text = "\n".join(dm_lines)
            if code:
                dm_buttons = [[{"text": f"🔒 {code}", "copy_text": {"text": safe_copy_code}}]]
            else:
                dm_buttons = [[{"text": "🔒 Copy Message", "copy_text": {"text": safe_copy_msg}}]]

            norm_p = normalize_phone(phone)
            owners = resolve_latest_owner(
                _find_matching_owners(load_assignments(), norm_p, False),
                _find_matching_owners(load_file_assignments(), norm_p, True),
                norm_p
            )
            seen_o = set(owners)
            for uid in owners[:1]:
                dm_r = _send_telegram_safe_with_copy_fallback(uid, dm_text, dm_buttons, f"[Today:{pname}] DM({uid})")
                if dm_r is not None and dm_r.status_code == 200:
                    bot_sent_ok += 1
                    increment_user_otp(uid)
                    record_user_otp_history(uid, phone, code, service_name, platform_option, msg_text)
            time.sleep(0.35)

        save_seen(seen_messages, async_write=True)
        summary_text = (
            f"✅ <b>{html.escape(pname)} — আজকের রেকর্ড পাঠানো সম্পন্ন!</b>\n\n"
            f"📅 তারিখ: <b>{today_str}</b>\n"
            f"🟢 গ্রুপে সফল: <b>{sent_ok}</b> টি\n"
            f"🤖 বট ইনবক্সে সফল: <b>{bot_sent_ok}</b> টি\n"
            f"🔴 গ্রুপ ব্যর্থ: <b>{sent_fail}</b> টি\n"
            f"📊 ইউনিক আজকের রেকর্ড: <b>{len(today_msgs)}</b> টি (মোট ফেচড: {total_fetched} টি)"
        )
        try:
            bot.edit_message_text(
                summary_text,
                chat_id=notify_chat_id,
                message_id=status_msg.message_id,
                parse_mode="HTML"
            )
        except Exception:
            bot.send_message(notify_chat_id, summary_text, parse_mode="HTML")
    finally:
        with _PANEL_TODAY_LOCK:
            _panel_today_running.discard(pid)

_OTP_TEST_LOCK = threading.RLock()
_otp_test_running = False

def _run_admin_otp_test(notify_chat_id, per_panel_limit=OTP_TEST_PER_PANEL):
    global _otp_test_running
    try:
        enabled_panels = [p for p in load_panels() if p.get("enabled", True)]
        if not enabled_panels:
            bot.send_message(notify_chat_id, "ℹ️ কোনো সক্রিয় প্যানেল নেই।")
            return

        status_msg = bot.send_message(
            notify_chat_id,
            f"🧪 <b>OTP Test শুরু হয়েছে...</b>\n"
            f"সক্রিয় প্যানেল: <b>{len(enabled_panels)}</b> টি (প্রতি প্যানেল থেকে সর্বোচ্চ <b>{per_panel_limit}</b> টি OTP গ্রুপে যাবে)",
            parse_mode="HTML"
        )

        report_lines = []
        total_sent = 0
        total_fail = 0

        for panel in enabled_panels:
            pid = str(panel.get("id", "unknown"))
            pname = panel.get("name", "Panel")
            msgs = []
            try:
                res = fetch_panel_messages(panel, use_cursor=False, return_meta=True, session_key=f"{pid}__otptest")
                if isinstance(res, tuple):
                    msgs = res[0] or []
                elif isinstance(res, list):
                    msgs = res
            except Exception as e:
                print(f"⚠️ [OTP Test:{pname}] Fetch error: {e}")
                msgs = []

            # লাইভ ফেচ খালি হলে রিসেন্ট ক্যাশ থেকে ফলব্যাক নেওয়া
            if not msgs:
                with BACKOFF_LOCK:
                    cached = panel_recent_cache.get(pid, {})
                    msgs = list(cached.get("msgs") or [])

            if not msgs:
                report_lines.append(f"ℹ️ <b>{html.escape(pname)}</b>: কোনো রেকর্ড পাওয়া যায়নি")
                continue

            # ইউনিক মেসেজ থেকে সর্বশেষ per_panel_limit (15) টি নেওয়া
            unique_msgs = []
            seen_local = set()
            for m in msgs:
                mk = get_message_key(m)
                if mk in seen_local:
                    continue
                seen_local.add(mk)
                unique_msgs.append(m)
                if len(unique_msgs) >= per_panel_limit:
                    break

            p_ok = 0
            p_fail = 0
            for m in reversed(unique_msgs):
                mk = get_message_key(m)
                with SEEN_LOCK:
                    seen_messages[mk] = True

                phone = str(m.get("number", "")).replace("+", "").strip()
                msg_text = str(m.get("message", "") or "").strip()
                cli = str(m.get("cli", "") or "").strip()

                flag, _ = get_country_info(phone)
                emoji, service_name = get_service_info(msg_text, cli)
                code = extract_code(msg_text)
                masked_phone = mask_number(phone)
                platform_option = get_phone_platform(phone, fast_only=True)

                safe_copy_msg = _sanitize_copy_text(msg_text or code, fallback=f"+{phone}")
                safe_copy_code = _sanitize_copy_text(code, fallback=safe_copy_msg)
                esc_service = html.escape(service_name)
                esc_option = html.escape(platform_option) if platform_option else ""
                esc_masked = html.escape(masked_phone)

                logo_html = get_service_logo_html(service_name, emoji)
                group_lines = [f"{flag} {logo_html} <b>{esc_service}</b>", f"{esc_masked}"]
                if esc_option:
                    group_lines.append(f"📁 Option: <b>{esc_option}</b>")
                group_text = "\n".join(group_lines)

                if code:
                    group_buttons = [
                        [{"text": f"🔒 {code}", "copy_text": {"text": safe_copy_code}}],
                        [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
                    ]
                else:
                    group_buttons = [
                        [{"text": "🔒 Copy Message", "copy_text": {"text": safe_copy_msg}}],
                        [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
                    ]

                resp = _send_telegram_safe_with_copy_fallback(
                    CHAT_ID, group_text, group_buttons, f"[OTPTest:{pname}] Group"
                )
                if resp is not None and resp.status_code == 200:
                    p_ok += 1
                    total_sent += 1
                else:
                    p_fail += 1
                    total_fail += 1
                time.sleep(0.35)

            report_lines.append(
                f"🟢 <b>{html.escape(pname)}</b>: গ্রুপে গেছে <b>{p_ok}</b> টি"
                + (f" (ব্যর্থ: {p_fail})" if p_fail else "")
            )

        save_seen(seen_messages, async_write=True)
        summary = (
            f"✅ <b>OTP Test সম্পন্ন!</b>\n\n"
            + "\n".join(report_lines)
            + f"\n\n📊 মোট গ্রুপে পাঠানো হয়েছে: <b>{total_sent}</b> টি"
            + (f" | ব্যর্থ: <b>{total_fail}</b> টি" if total_fail else "")
        )
        try:
            bot.edit_message_text(summary, chat_id=notify_chat_id, message_id=status_msg.message_id, parse_mode="HTML")
        except Exception:
            bot.send_message(notify_chat_id, summary, parse_mode="HTML")
    finally:
        with _OTP_TEST_LOCK:
            _otp_test_running = False

def build_panel_today_menu_view():
    panels = load_panels()
    today_str = datetime.now(_PANEL_TODAY_TZ).strftime("%Y-%m-%d")
    kb = types.InlineKeyboardMarkup(row_width=1)
    lines = [
        f"📤 <b>Panel আজকের রেকর্ড গ্রুপে পাঠান</b>\n",
        f"📅 আজকের তারিখ: <b>{today_str}</b> (BD Time)\n",
        "যে প্যানেলে টাচ করবেন, ওই দিনের আসা সব রেকর্ড সরাসরি গ্রুপে পাঠানো হবে:"
    ]
    if not panels:
        lines.append("\n❌ বর্তমানে কোনো প্যানেল যুক্ত নেই।")
    else:
        for p in panels:
            pid = str(p.get("id", ""))
            pname = str(p.get("name", "Panel"))
            status_icon = "🟢" if p.get("enabled", True) else "⏸"
            kb.add(types.InlineKeyboardButton(
                f"{status_icon} {pname}",
                callback_data=f"admin_ptoday:{pid}"[:64]
            ))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
    return "\n".join(lines), kb

def enter_user_view_mode(admin_user_id, chat_id, target_uid):
    target_uid = int(target_uid)
    admin_impersonation[int(admin_user_id)] = target_uid

    users = load_users_data()
    uinfo = users.get(str(target_uid), {})
    fname = uinfo.get("first_name", "")
    uname = uinfo.get("username", "N/A")

    if not fname:
        try:
            chat_member = bot.get_chat(target_uid)
            fname = getattr(chat_member, "first_name", "") or f"User_{str(target_uid)[:4]}"
            uname = getattr(chat_member, "username", None) or "N/A"
        except Exception:
            fname = f"User_{str(target_uid)[:4]}"

    my_otp_data = load_my_otp_data()
    records = my_otp_data.get(str(target_uid), [])
    serial_nums = load_assignments().get(str(target_uid), [])
    file_nums = load_file_assignments().get(str(target_uid), [])
    lb_count = get_user_stats().get(str(target_uid), 0)

    uname_str = f"@{uname}" if uname and uname != "N/A" else "নাই"
    flags = []
    if is_user_blocked(target_uid):
        flags.append("🚫 Blocked")
    if is_user_min_otp_6(target_uid):
        flags.append("🔒 6+ OTP Only")
    if is_user_no_ig(target_uid):
        flags.append("📵 No Instagram")
    flag_line = " | ".join(flags) if flags else "✅ Normal"

    recent_lines = []
    for rec in records[-5:]:
        recent_lines.append(
            f"• <code>{html.escape(str(rec.get('number', '')))}</code> | "
            f"<b>{html.escape(str(rec.get('otp', '')))}</b> "
            f"({html.escape(str(rec.get('service', 'OTP')))})"
        )
    recent_block = "\n".join(recent_lines) if recent_lines else "<i>এখনো কোনো ইনবক্স ওটিপি নেই।</i>"

    markup = build_main_reply_markup(admin_user_id)
    inline_kb = types.InlineKeyboardMarkup()
    inline_kb.add(types.InlineKeyboardButton("❌ Exit User View", callback_data="admin_exit_user_view"))

    summary_text = (
        f"🕵️ <b>User View Mode চালু হয়েছে!</b>\n\n"
        f"👤 <b>Name:</b> {html.escape(fname)}\n"
        f"🆔 <b>User ID:</b> <code>{target_uid}</code>\n"
        f"🏷️ <b>Username:</b> {html.escape(uname_str)}\n"
        f"⚙️ <b>Status:</b> {flag_line}\n"
        f"📱 <b>Serial Numbers:</b> {len(serial_nums)} টি | 📁 <b>Last File Numbers:</b> {len(file_nums)} টি\n"
        f"🏆 <b>Leaderboard OTP:</b> {lb_count} টি | 📩 <b>My OTP Total:</b> {len(records)} টি\n\n"
        f"📬 <b>সর্বশেষ ইনবক্স ওটিপি (সর্বোচ্চ ৫টি):</b>\n{recent_block}\n\n"
        f"<i>এখন নিচের 📱 Get Number, 📩 My OTP, 🏆 Leaderboard, 📚 Method, 🆘 Support সব বাটন এই ইউজারের মতো কাজ করবে এবং নতুন ওটিপি আসলে সরাসরি এখানেও দেখা যাবে।\n"
        f"বের হতে নিচের <b>❌ Cancel User View</b> বাটনে চাপুন।</i>"
    )
    bot.send_message(chat_id, summary_text, parse_mode="HTML", reply_markup=markup)
    bot.send_message(chat_id, "🔘 দ্রুত বের হতে নিচের বাটনও ব্যবহার করতে পারেন:", reply_markup=inline_kb)

def exit_user_view_mode(admin_user_id, chat_id):
    admin_impersonation.pop(int(admin_user_id), None)
    markup = build_main_reply_markup(admin_user_id)
    bot.send_message(
        chat_id,
        "✅ <b>User View Mode বন্ধ করা হয়েছে।</b>\nআপনি এখন নিজের অ্যাডমিন প্যানেলে ফিরে এসেছেন।",
        parse_mode="HTML",
        reply_markup=markup
    )

@bot.message_handler(commands=['admin'])
def admin_cmd_handler(message):
    if is_admin(message.from_user.id):
        send_admin_panel(message.chat.id)

@bot.message_handler(func=lambda msg: msg.text == "👑 Admin Panel")
def admin_panel_button_handler(message):
    if is_admin(message.from_user.id):
        send_admin_panel(message.chat.id)

@bot.message_handler(func=lambda msg: msg.text == "❌ Cancel User View")
def cancel_user_view_button_handler(message):
    if is_admin(message.from_user.id):
        exit_user_view_mode(message.from_user.id, message.chat.id)

@bot.callback_query_handler(func=lambda call: call.data.startswith("admin_"))
def admin_callbacks(call):
    if not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ আপনি অ্যাডমিন নন!")
        return

    if call.data == "admin_back_panel":
        bot.answer_callback_query(call.id)
        if admin_states.get(call.from_user.id, {}).get("step") == "await_upload_data_file":
            admin_states.pop(call.from_user.id, None)
        text, keyboard = build_admin_panel_payload()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=keyboard)
        return

    elif call.data == "admin_custom_emoji":
        bot.answer_callback_query(call.id)
        ce_text, ce_kb = build_custom_emoji_menu_view()
        try:
            bot.edit_message_text(ce_text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=ce_kb)
        except Exception:
            bot.send_message(call.message.chat.id, ce_text, parse_mode="HTML", reply_markup=ce_kb)
        return

    elif call.data.startswith("admin_cemoji_set:"):
        svc_key = call.data.split(":", 1)[1].strip().lower()
        if svc_key not in CUSTOM_EMOJI_DEFAULTS:
            bot.answer_callback_query(call.id, "❌ সঠিক সার্ভিস নয়!", show_alert=True)
            return
        meta = CUSTOM_EMOJI_DEFAULTS[svc_key]
        cur_id = get_custom_emoji_id(svc_key)
        cur_disp = f"<code>{cur_id}</code>" if cur_id else "Default"
        admin_states[call.from_user.id] = {"step": "await_custom_emoji_id", "service_key": svc_key}
        bot.answer_callback_query(call.id)
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_custom_emoji"))
        bot.send_message(
            call.message.chat.id,
            f"{get_custom_emoji_html(svc_key)} <b>{meta['label']} Custom Emoji ID সেট করুন</b>\n\n"
            f"বর্তমান ID: {cur_disp}\n\n"
            f"নতুন Telegram Premium Custom Emoji ID পাঠান (শুধু সংখ্যা)।\n"
            f"ডিফল্টে রিসেট করতে লিখুন: <code>off</code>",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    elif call.data == "admin_otp_group_menu":
        bot.answer_callback_query(call.id)
        cur_link = get_otp_group_link()
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(types.InlineKeyboardButton("✏️ OTP Group লিঙ্ক সেট/পরিবর্তন করুন", callback_data="admin_otp_group_set"))
        if cur_link != DEFAULT_OTP_GROUP_LINK:
            kb.add(types.InlineKeyboardButton("🔄 ডিফল্ট লিঙ্কে রিসেট করুন", callback_data="admin_otp_group_clear"))
        kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        cur_display = f"<code>{html.escape(cur_link)}</code>" if cur_link else "<i>সেট করা নেই</i>"
        bot.send_message(
            call.message.chat.id,
            f"📢 <b>OTP Group লিঙ্ক সেটিংস</b>\n\n"
            f"বর্তমান লিঙ্ক: {cur_display}\n\n"
            f"<i>এই লিঙ্কটি মেম্বারদের নাম্বার নেওয়ার পর <b>Change Number</b> বাটনের নিচে <b>📢 OTP Group</b> বাটনে যুক্ত হবে।</i>",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_otp_group_set":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_otp_group_link"}
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        bot.send_message(
            call.message.chat.id,
            "📢 আপনার <b>OTP Group</b> এর লিঙ্ক অথবা @username পাঠান\n(যেমন: <code>https://t.me/your_otp_group</code> বা <code>@your_otp_group</code>):",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_otp_group_clear":
        set_otp_group_link("")
        bot.answer_callback_query(call.id, "✅ ডিফল্ট OTP Group লিঙ্ক চালু হয়েছে!")
        text, keyboard = build_admin_panel_payload()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=keyboard)

    elif call.data == "admin_toggle_auto_file":
        new_state = not is_auto_file_mode()
        set_auto_file_mode(new_state)
        bot.answer_callback_query(call.id, f"Auto File Mode: {'ON 🟢' if new_state else 'OFF 🔴'}")
        text, keyboard = build_admin_panel_payload()
        try:
            bot.edit_message_text(
                text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=keyboard
            )
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=keyboard)


    elif call.data == "admin_toggle_wallet_menu":
        new_val = not is_wallet_menu_enabled()
        set_wallet_menu_enabled(new_val)
        bot.answer_callback_query(call.id, f"Wallet Menu: {'চালু 🟢' if new_val else 'বন্ধ 🔴'}")
        text, keyboard = build_admin_panel_payload()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=keyboard)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=keyboard)

    elif call.data == "admin_all_option_rates":
        bot.answer_callback_query(call.id)
        bot.send_message(
            call.message.chat.id,
            "💵 <b>বটের সব অপশন রেট সেট</b>\n\n"
            "যে অপশনে টাকা বা পয়সা এড করতে চান তাতে টাচ করুন। তারপর <b>পয়সা</b> নাকি <b>টাকা</b> সিলেক্ট করে পরিমাণ লিখলেই সাথে সাথে যুক্ত হবে।",
            parse_mode="HTML",
            reply_markup=_build_option_rates_keyboard()
        )

    elif call.data.startswith("admin_rate_pick:"):
        opt_hash = call.data.split(":", 1)[1].strip()
        all_opts = get_all_rate_options()
        matched = next((o for o in all_opts if _option_hash(o) == opt_hash), None)
        if not matched:
            bot.answer_callback_query(call.id, "❌ অপশন পাওয়া যায়নি!", show_alert=True)
            return
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_rate_unit", "option_name": matched}
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("🪙 পয়সা", callback_data="admin_rate_unit:paisa"),
            types.InlineKeyboardButton("💵 টাকা", callback_data="admin_rate_unit:taka"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state")
        )
        bot.send_message(
            call.message.chat.id,
            f"📌 অপশন: <b>{html.escape(matched)}</b>\n\n"
            f"আপনি কি <b>পয়সা</b> নাকি <b>টাকা</b> এড করতে চান? সিলেক্ট করুন:",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_rate_custom":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_rate_custom_name"}
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "✏️ যে অপশনের নাম রেট করতে চান লিখুন (যেমন: <code>🇲🇦 Facebook20</code>):",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_rate_unit:"):
        unit = call.data.split(":", 1)[1].strip()
        st = admin_states.get(call.from_user.id)
        if not st or not st.get("option_name"):
            bot.answer_callback_query(call.id, "⚠️ সেশন শেষ, আবার চেষ্টা করুন।", show_alert=True)
            return
        opt_name = st["option_name"]
        admin_states[call.from_user.id] = {"step": "await_rate_amount", "option_name": opt_name, "unit": unit}
        bot.answer_callback_query(call.id)
        unit_bn = "পয়সা" if unit == "paisa" else "টাকা"
        bot.send_message(
            call.message.chat.id,
            f"📌 <b>{html.escape(opt_name)}</b> ({unit_bn})\n"
            f"কত <b>{unit_bn}</b> এড করবেন সংখ্যায় লিখুন (যেমন: <code>10</code>):",
            parse_mode="HTML"
        )

    elif call.data == "admin_ref_otp_bonus_menu":
        bot.answer_callback_query(call.id)
        work_p, work_u = get_referral_work_bonus()
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("🪙 পয়সা", callback_data="admin_ref_set:work:paisa"),
            types.InlineKeyboardButton("💵 টাকা", callback_data="admin_ref_set:work:taka"),
        )
        kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        bot.send_message(
            call.message.chat.id,
            f"🔁 <b>রেফার প্রতি OTP বোনাস সেট</b>\n\n"
            f"বর্তমান রেফার প্রতি OTP বোনাস: <b>{fmt_amount_bn(work_p, work_u)}</b>\n\n"
            f"<i>যার রেফার লিঙ্ক দিয়ে মেম্বার কাজ করবে, প্রতিবার OTP আসলে রেফারকারী এই বোনাস পাবে।</i>\n"
            f"একক সিলেক্ট করুন:",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_ref_bonus_menu":
        bot.answer_callback_query(call.id)
        join_p, join_u = get_referral_join_bonus()
        work_p, work_u = get_referral_work_bonus()
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("👤 জয়েন (পয়সা)", callback_data="admin_ref_set:join:paisa"),
            types.InlineKeyboardButton("👤 জয়েন (টাকা)", callback_data="admin_ref_set:join:taka"),
            types.InlineKeyboardButton("🔁 কাজের (পয়সা)", callback_data="admin_ref_set:work:paisa"),
            types.InlineKeyboardButton("🔁 কাজের (টাকা)", callback_data="admin_ref_set:work:taka"),
        )
        kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        bot.send_message(
            call.message.chat.id,
            f"🎁 <b>রেফার বোনাস সেট</b>\n\n"
            f"• জয়েন বোনাস: <b>{fmt_amount_bn(join_p, join_u)}</b>\n"
            f"• কাজের বোনাস (প্রতি OTP): <b>{fmt_amount_bn(work_p, work_u)}</b>\n\n"
            f"পয়সা নাকি টাকায় পরিবর্তন করবেন সিলেক্ট করুন:",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_ref_set:"):
        _, target, unit = call.data.split(":", 2)
        admin_states[call.from_user.id] = {"step": "await_ref_bonus_amount", "target": target, "unit": unit}
        bot.answer_callback_query(call.id)
        unit_bn = "পয়সা" if unit == "paisa" else "টাকা"
        kind_bn = "জয়েন" if target == "join" else "কাজের"
        bot.send_message(
            call.message.chat.id,
            f"🎁 রেফার <b>{kind_bn}</b> বোনাস কত <b>{unit_bn}</b> দিবেন লিখুন (যেমন: <code>10</code>):",
            parse_mode="HTML"
        )

    elif call.data == "admin_set_usd_rate":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_usd_rate"}
        bot.send_message(
            call.message.chat.id,
            f"💱 বর্তমান রেট: <b>1 USD = {to_bn_num(get_usd_rate())} ৳</b>\n"
            f"নতুন USD ডলার রেট লিখুন (যেমন: <code>122</code>):",
            parse_mode="HTML"
        )

    elif call.data == "admin_set_min_wd":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_min_wd"}
        bot.send_message(
            call.message.chat.id,
            f"💳 বর্তমান সর্বনিম্ন Withdraw: <b>{fmt_amount_bn(get_min_withdraw_paisa(), 'taka')}</b>\n"
            f"নতুন সীমা <b>টাকায়</b> লিখুন (যেমন: <code>20</code>):",
            parse_mode="HTML"
        )

    elif call.data in ("admin_bal_add", "admin_bal_sub"):
        mode = "add" if call.data == "admin_bal_add" else "sub"
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_bal_userid", "mode": mode}
        lbl = "এড" if mode == "add" else "ডিলিট/কর্তন"
        bot.send_message(
            call.message.chat.id,
            f"👤 যার ব্যালেন্স <b>{lbl}</b> করবেন তার <b>Telegram User ID</b> লিখুন:",
            parse_mode="HTML"
        )

    elif call.data.startswith("admin_bal_unit:"):
        unit = call.data.split(":", 1)[1].strip()
        st = admin_states.get(call.from_user.id)
        if not st or not st.get("target_uid"):
            bot.answer_callback_query(call.id, "⚠️ সেশন শেষ, আবার চেষ্টা করুন।", show_alert=True)
            return
        target_uid = st["target_uid"]
        mode = st.get("mode", "add")
        if unit == "zero":
            admin_states.pop(call.from_user.id, None)
            set_user_balance_paisa(target_uid, 0)
            bot.answer_callback_query(call.id, "Balance Zero!")
            bot.send_message(call.message.chat.id, f"🗑 User <code>{target_uid}</code>-এর ব্যালেন্স ডিলিট করে ০ করা হয়েছে।", parse_mode="HTML")
            try:
                bot.send_message(int(target_uid), "💳 এডমিন আপডেট: আপনার ব্যালেন্স ০.০০ ৳ করা হয়েছে।")
            except Exception:
                pass
            return
        admin_states[call.from_user.id] = {"step": "await_bal_amount", "target_uid": target_uid, "mode": mode, "unit": unit}
        bot.answer_callback_query(call.id)
        unit_bn = "পয়সা" if unit == "paisa" else "টাকা"
        lbl = "এড" if mode == "add" else "কর্তন"
        bot.send_message(
            call.message.chat.id,
            f"কত <b>{unit_bn}</b> {lbl} করবেন সংখ্যায় লিখুন:",
            parse_mode="HTML"
        )

    elif call.data == "admin_withdraw_list":
        bot.answer_callback_query(call.id)
        pending = [r for r in load_withdraws().values() if r.get("status") == "pending"]
        if not pending:
            _back_kb = types.InlineKeyboardMarkup()
            _back_kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
            bot.send_message(call.message.chat.id, "✅ কোনো পেন্ডিং উইথড্র রিকোয়েস্ট নেই।", reply_markup=_back_kb)
            return
        for r in pending[:15]:
            kb = types.InlineKeyboardMarkup(row_width=2)
            kb.add(
                types.InlineKeyboardButton("✅ Approve", callback_data=f"admin_wd_ok:{r['id']}"),
                types.InlineKeyboardButton("❌ Reject (Refund)", callback_data=f"admin_wd_no:{r['id']}")
            )
            bot.send_message(
                call.message.chat.id,
                f"📥 <b>Withdraw #{r['id']}</b>\n"
                f"👤 ইউজার: {html.escape(r.get('user_name', 'User'))} (<code>{r['user_id']}</code>)\n"
                f"💳 মেথড: {WITHDRAW_METHODS_MAP.get(r['method'], r['method'])}\n"
                f"📱 একাউন্ট/ID: <code>{html.escape(r['account'])}</code>\n"
                f"💰 পরিমাণ: <b>{fmt_amount_bn(r['amount_paisa'], 'taka')}</b> (<code>${r['usd_amount']:.4f}</code>)\n"
                f"🕒 সময়: {r.get('created_at', '')}",
                parse_mode="HTML",
                reply_markup=kb
            )

    elif call.data.startswith("admin_wd_ok:") or call.data.startswith("admin_wd_no:"):
        approve = call.data.startswith("admin_wd_ok:")
        req_id = call.data.split(":", 1)[1].strip()
        rec = update_withdraw_status(req_id, "approved" if approve else "rejected")
        if not rec:
            bot.answer_callback_query(call.id, "⚠️ আগেই প্রসেস হয়েছে!", show_alert=True)
            return
        if not approve:
            add_user_balance_paisa(rec["user_id"], rec["amount_paisa"])
        bot.answer_callback_query(call.id, "Approved ✅" if approve else "Rejected & Refunded ❌")
        status_txt = "অনুমোদিত ✅" if approve else "বাতিল ও রিফান্ড ❌"
        try:
            bot.edit_message_text(
                f"💸 <b>Withdraw #{req_id}</b> → <b>{status_txt}</b>\n"
                f"👤 ইউজার: <code>{rec['user_id']}</code> · {fmt_amount_bn(rec['amount_paisa'], 'taka')}",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            pass
        try:
            if approve:
                msg_u = (
                    f"✅ <b>আপনার উইথড্র অনুমোদিত হয়েছে!</b>\n"
                    f"আইডি: #{req_id}\n"
                    f"মেথড: {WITHDRAW_METHODS_MAP.get(rec['method'], rec['method'])}\n"
                    f"পরিমাণ: <b>{fmt_amount_bn(rec['amount_paisa'], 'taka')}</b> (${rec['usd_amount']:.4f})"
                )
            else:
                msg_u = (
                    f"❌ <b>আপনার উইথড্র বাতিল হয়েছে!</b>\n"
                    f"আইডি: #{req_id}\n"
                    f"{fmt_amount_bn(rec['amount_paisa'], 'taka')} আপনার ব্যালেন্সে ফেরত দেওয়া হয়েছে।"
                )
            bot.send_message(int(rec["user_id"]), msg_u, parse_mode="HTML")
        except Exception:
            pass

    elif call.data == "admin_auto_start_all":
        bot.answer_callback_query(call.id, "সবার ইনবক্সে বট স্টার্ট পাঠানো হচ্ছে...")
        threading.Thread(target=_run_auto_start_all, args=(call.message.chat.id,), daemon=True).start()

    elif call.data == "admin_user_view_prompt":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_user_view_id"}
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "🕵️ <b>User View Mode</b>\n\n"
            "যার ইনবক্স, My OTP ফাইল এবং সব অপশন দেখতে/চালাতে চান তার <b>Telegram User ID</b> দিন:\n"
            "উদাহরণ: <code>123456789</code>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data == "admin_exit_user_view":
        bot.answer_callback_query(call.id, "Exited User View")
        exit_user_view_mode(call.from_user.id, call.message.chat.id)

    elif call.data == "admin_min6_add":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_min6_add"}
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "🔒 <b>6+ Digit OTP Filter (Add User ID)</b>\n\n"
            "যে ইউজার আইডি দিবেন, তার ইনবক্সে ৫ সংখ্যা বা এর কমের কোনো কোড যাবে না—শুধু ৬ সংখ্যা বা তার বেশি সংখ্যার কোড যাবে।\n\n"
            "এখন <b>User ID</b> লিখুন:\nউদাহরণ: <code>123456789</code>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data == "admin_min6_remove":
        bot.answer_callback_query(call.id)
        items = load_min_otp_6_users()
        if not items:
            bot.send_message(call.message.chat.id, "ℹ️ বর্তমানে কোনো User ID ৬+ OTP ফিল্টারে যুক্ত নেই।")
            return
        admin_states[call.from_user.id] = {"step": "await_min6_remove"}
        kb = types.InlineKeyboardMarkup(row_width=2)
        btns = [types.InlineKeyboardButton(f"🗑 {uid}", callback_data=f"admin_min6_del:{uid}"[:64]) for uid in items]
        kb.add(*btns)
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        id_list = "\n".join(f"• <code>{html.escape(uid)}</code>" for uid in items)
        bot.send_message(
            call.message.chat.id,
            f"🔓 <b>6+ Digit OTP Filter থেকে আইডি সরান</b>\n\n"
            f"বর্তমানে ফিল্টারে আছে:\n{id_list}\n\n"
            f"নিচের বাটনে টাচ করুন অথবা User ID লিখে পাঠান (সরানো হলে সব সংখ্যার কোড তার ইনবক্সে যাবে):",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_min6_del:"):
        uid = call.data.split(":", 1)[1].strip()
        removed = remove_min_otp_6_user(uid)
        admin_states.pop(call.from_user.id, None)
        bot.answer_callback_query(call.id, "Removed" if removed else "Not found")
        if removed:
            bot.send_message(
                call.message.chat.id,
                f"✅ User ID <code>{html.escape(uid)}</code> সরানো হয়েছে!\nএখন থেকে সব সংখ্যার কোড তার ইনবক্সে যাবে।",
                parse_mode="HTML"
            )
        else:
            bot.send_message(call.message.chat.id, f"ℹ️ User ID <code>{html.escape(uid)}</code> লিস্টে ছিল না।", parse_mode="HTML")

    elif call.data == "admin_noig_add":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_noig_add"}
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "📵 <b>Instagram OTP Block (Add User ID)</b>\n\n"
            "যে ইউজার আইডি দিবেন, তার ইনবক্সে Instagram-এর কোনো ওটিপি যাবে না।\n\n"
            "এখন <b>User ID</b> লিখুন:\nউদাহরণ: <code>123456789</code>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data == "admin_noig_remove":
        bot.answer_callback_query(call.id)
        items = load_no_ig_users()
        if not items:
            bot.send_message(call.message.chat.id, "ℹ️ বর্তমানে কোনো User ID Instagram ব্লক লিস্টে নেই।")
            return
        admin_states[call.from_user.id] = {"step": "await_noig_remove"}
        kb = types.InlineKeyboardMarkup(row_width=2)
        btns = [types.InlineKeyboardButton(f"🗑 {uid}", callback_data=f"admin_noig_del:{uid}"[:64]) for uid in items]
        kb.add(*btns)
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        id_list = "\n".join(f"• <code>{html.escape(uid)}</code>" for uid in items)
        bot.send_message(
            call.message.chat.id,
            f"📷 <b>Instagram OTP ব্লক লিস্ট থেকে আইডি সরান</b>\n\n"
            f"বর্তমানে ব্লক লিস্টে আছে:\n{id_list}\n\n"
            f"নিচের বাটনে টাচ করুন অথবা User ID লিখে পাঠান:",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_noig_del:"):
        uid = call.data.split(":", 1)[1].strip()
        removed = remove_no_ig_user(uid)
        admin_states.pop(call.from_user.id, None)
        bot.answer_callback_query(call.id, "Removed" if removed else "Not found")
        if removed:
            bot.send_message(
                call.message.chat.id,
                f"✅ User ID <code>{html.escape(uid)}</code> সরানো হয়েছে!\nএখন থেকে তার ইনবক্সে Instagram OTP যাবে।",
                parse_mode="HTML"
            )
        else:
            bot.send_message(call.message.chat.id, f"ℹ️ User ID <code>{html.escape(uid)}</code> লিস্টে ছিল না।", parse_mode="HTML")

    elif call.data.startswith("admin_req_accept:"):
        req_id = call.data.split(":", 1)[1].strip()
        reqs = load_file_requests()
        req = reqs.get(req_id)
        if not req or req.get("status") != "pending":
            bot.answer_callback_query(call.id, "⚠️ এই রিকোয়েস্টটি ইতিমধ্যেই প্রসেস বা বাতিল হয়ে গেছে!", show_alert=True)
            return

        platforms = get_available_platforms(include_hidden=True)
        total_avail = sum(p["count"] for p in platforms)
        visible_avail = get_total_available_numbers(None, include_hidden=False)
        if total_avail <= 0:
            bot.answer_callback_query(call.id, "❌ বর্তমানে কোনো প্ল্যাটফর্মে নম্বর খালি নেই!", show_alert=True)
            return

        target_uid = int(req["user_id"])
        admin_states[call.from_user.id] = {
            "step": "await_req_file_count",
            "req_id": req_id,
            "target_user_id": target_uid,
            "platform": None
        }
        bot.answer_callback_query(call.id, "কত নাম্বার দিবেন লিখুন...")

        kb = types.InlineKeyboardMarkup(row_width=2)
        plat_btns = [
            types.InlineKeyboardButton(
                f"{'🙈 ' if is_option_hidden(p['name']) else ''}📱 {p['name']} ({p['count']})",
                callback_data=f"admin_rf_plat:{p['name']}"[:64]
            )
            for p in platforms
        ]
        if len(plat_btns) > 1:
            kb.add(types.InlineKeyboardButton(f"🌐 All Platforms ({total_avail})", callback_data="admin_rf_plat:__all__"))
        if plat_btns:
            kb.add(*plat_btns)
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))

        plat_summary = "\n".join([
            f"• <b>{html.escape(p['name'])}</b>{' 🙈 <i>(Hidden)</i>' if is_option_hidden(p['name']) else ''}: {p['count']} টি"
            for p in platforms
        ])
        bot.send_message(
            call.message.chat.id,
            f"✅ <b>রিকোয়েস্ট একসেপ্ট করা হয়েছে!</b>\n\n"
            f"👤 <b>Target User ID:</b> <code>{target_uid}</code>\n"
            f"📦 <b>মোট খালি নম্বর:</b> {total_avail} টি (Visible: {visible_avail} টি)\n{plat_summary}\n\n"
            f"🔢 <b>কয়টা নাম্বারের ফাইল পাঠাতে চান?</b> নিচের Option সিলেক্ট করুন অথবা সংখ্যা লিখুন (যেমন: <code>50</code>):",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_rf_plat:"):
        plat_choice = call.data.split(":", 1)[1]
        st = admin_states.get(call.from_user.id)
        if not st or st.get("step") != "await_req_file_count":
            bot.answer_callback_query(call.id, "⚠️ সেশন শেষ হয়ে গেছে, আবার Accept চাপুন।", show_alert=True)
            return
        st["platform"] = plat_choice
        selected_plat = None if plat_choice == "__all__" else plat_choice
        avail = get_total_available_numbers(selected_plat, include_hidden=True)
        bot.answer_callback_query(call.id, f"Selected: {selected_plat or 'All Platforms'}")
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            f"✅ Option: <b>{html.escape(selected_plat or 'All Platforms')}</b>\n"
            f"📦 খালি নম্বর: <b>{avail}</b> টি\n\n"
            f"🔢 এখন <b>কয়টা নাম্বার দিতে চান</b> সংখ্যা লিখুন:",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data.startswith("admin_req_reject:"):
        req_id = call.data.split(":", 1)[1].strip()
        reqs = load_file_requests()
        req = reqs.get(req_id)
        if not req or req.get("status") != "pending":
            bot.answer_callback_query(call.id, "⚠️ এই রিকোয়েস্টটি ইতিমধ্যেই প্রসেস বা বাতিল হয়ে গেছে!", show_alert=True)
            return

        update_file_request(req_id, status="rejected", rejected_by=call.from_user.id, resolved_at=time.strftime("%Y-%m-%d %H:%M:%S"))
        bot.answer_callback_query(call.id, "❌ রিকোয়েস্ট রিজেক্ট করা হয়েছে")

        admin_msgs = req.get("admin_msgs", {})
        for aid_str, mid in admin_msgs.items():
            try:
                bot.edit_message_text(
                    f"❌ <b>রিকোয়েস্ট রিজেক্ট করা হয়েছে</b>\n👤 User ID: <code>{html.escape(str(req.get('user_id')))}</code>",
                    chat_id=int(aid_str),
                    message_id=int(mid),
                    parse_mode="HTML"
                )
            except Exception:
                pass
        if str(call.message.chat.id) not in admin_msgs:
            try:
                bot.edit_message_text(
                    f"❌ <b>রিকোয়েস্ট রিজেক্ট করা হয়েছে</b>\n👤 User ID: <code>{html.escape(str(req.get('user_id')))}</code>",
                    chat_id=call.message.chat.id,
                    message_id=call.message.message_id,
                    parse_mode="HTML"
                )
            except Exception:
                pass

        try:
            bot.send_message(
                int(req["user_id"]),
                "❌ আপনার নাম্বার ফাইলের রিকোয়েস্টটি অ্যাডমিন বাতিল করেছেন।",
                parse_mode="HTML"
            )
        except Exception:
            pass

    elif call.data == "admin_panel_status":
        bot.answer_callback_query(call.id)
        panels = load_panels()
        lines = [f"📡 <b>Multi-Panel Live Status ({len(panels)} টি):</b>\n"]
        for p in panels:
            pid = p["id"]
            pname = html.escape(p["name"])
            tok = html.escape(mask_token(get_panel_token(p)))
            if not p.get("enabled", True):
                lines.append(f"⏸ <b>{pname}</b> (<code>{tok}</code>): Disabled")
                continue
            info = panel_health.get(pid)
            if not info:
                lines.append(f"⏳ <b>{pname}</b> (<code>{tok}</code>): পোলিং অপেক্ষায়...")
            elif info["ok"]:
                lines.append(f"🟢 <b>{pname}</b>: OK ({info['count']} records) · {info['checked_at']}\n   └ 🔑 <code>{tok}</code>")
            else:
                lines.append(f"🔴 <b>{pname}</b>: {html.escape(info['error'])} · {info['checked_at']}\n   └ 🔑 <code>{tok}</code>")
        bot.send_message(call.message.chat.id, "\n".join(lines), parse_mode="HTML")

    elif call.data == "admin_panel_today_menu":
        bot.answer_callback_query(call.id)
        text, kb = build_panel_today_menu_view()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_ptoday:"):
        pid = call.data.split(":", 1)[1].strip()
        target = next((p for p in load_panels() if str(p.get("id", "")) == pid), None)
        if not target:
            bot.answer_callback_query(call.id, "❌ প্যানেল পাওয়া যায়নি!", show_alert=True)
            return
        with _PANEL_TODAY_LOCK:
            if pid in _panel_today_running:
                bot.answer_callback_query(call.id, "⏳ এই প্যানেলের রেকর্ড এখনই পাঠানো হচ্ছে...", show_alert=True)
                return
            _panel_today_running.add(pid)
        bot.answer_callback_query(call.id, f"⏳ {target.get('name', 'Panel')} এর আজকের রেকর্ড আনা হচ্ছে...")
        threading.Thread(
            target=_push_panel_today_records_to_group,
            args=(call.message.chat.id, target),
            daemon=True
        ).start()

    elif call.data == "admin_add_panel":
        bot.answer_callback_query(call.id)
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("🟢 Nexor IPRN", callback_data="admin_padd_type:nexor"),
            types.InlineKeyboardButton("🔵 CRAPI Server", callback_data="admin_padd_type:crapi"),
            types.InlineKeyboardButton("🟣 LAMIX Panel", callback_data="admin_padd_type:lamix"),
            types.InlineKeyboardButton("🦈 SharkSMS Panel", callback_data="admin_padd_type:sharksms"),
            types.InlineKeyboardButton("⚡ RenoSMS Panel", callback_data="admin_padd_type:renosms"),
            types.InlineKeyboardButton("🟠 RezSMS Panel", callback_data="admin_padd_type:rezsms"),
            types.InlineKeyboardButton("🟠 PMS REST Panel", callback_data="admin_padd_type:pms"),
            types.InlineKeyboardButton("🟢 iVAS SMS Panel", callback_data="admin_padd_type:ivasms"),
            types.InlineKeyboardButton("🌊 ThirdWave Panel", callback_data="admin_padd_type:thirdwave"),
            types.InlineKeyboardButton("⚡ CNIPRN Panel", callback_data="admin_padd_type:cniprn"),
            types.InlineKeyboardButton("💬 IMS SMS Panel", callback_data="admin_padd_type:imssms"),
            types.InlineKeyboardButton("📨 Rsayel Panel", callback_data="admin_padd_type:rsayel"),
            types.InlineKeyboardButton("💠 UniversalP Panel", callback_data="admin_padd_type:universalp"),
            types.InlineKeyboardButton("🌐 Custom API URL", callback_data="admin_padd_type:custom"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state")
        )
        bot.send_message(
            call.message.chat.id,
            "➕ <b>কোন ধরনের প্যানেল অ্যাড করতে চান সিলেক্ট করুন:</b>\n\n"
            "<i>সিলেক্ট করার পর শুধু API Key পাঠালেই অটোমেটিক অ্যাড হয়ে যাবে। একসাথে ২–৩টা বা তার বেশি API আলাদা লাইনেও পাঠাতে পারবেন!</i>",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data.startswith("admin_padd_type:"):
        preset_key = call.data.split(":", 1)[1]
        preset = PANEL_PRESETS.get(preset_key, PANEL_PRESETS["custom"])
        admin_states[call.from_user.id] = {"step": "await_panel_api", "preset_key": preset_key}
        bot.answer_callback_query(call.id)
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        if preset_key == "custom":
            prompt_txt = (
                "🌐 <b>Custom API Panel যোগ করুন</b>\n\n"
                "নিচের যেকোনো ফরম্যাটে পাঠান (একসাথে একাধিক লাইনও দিতে পারবেন):\n"
                "• <code>https://example.com/api/sms?token=YOUR_API</code>\n"
                "• <code>Panel Name | https://example.com/api/sms | YOUR_API</code>"
            )
        else:
            prompt_txt = (
                f"🔑 <b>{html.escape(preset['label'])}</b> প্যানেল অ্যাড করুন\n"
                f"🌐 URL: <code>{html.escape(preset['url'])}</code>\n\n"
                "এখন শুধু <b>API Token</b> পাঠান।\n"
                "একসাথে ২–৩টা বা তার বেশি প্যানেল অ্যাড করতে চাইলে প্রতিটি API আলাদা লাইনে পাঠান:\n"
                "<code>API_KEY_1\nAPI_KEY_2\nAPI_KEY_3</code>\n\n"
                "<i>চাইলে নামসহও দিতে পারেন:</i> <code>Nexor VIP | API_KEY</code>"
            )
        bot.send_message(call.message.chat.id, prompt_txt, parse_mode="HTML", reply_markup=cancel_kb)

    elif call.data == "admin_manage_panels":
        bot.answer_callback_query(call.id)
        text, kb = build_manage_panels_view()
        bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_ptoggle:"):
        pid = call.data.split(":", 1)[1]
        updated = toggle_panel_by_id(pid)
        if not updated:
            bot.answer_callback_query(call.id, "❌ প্যানেল পাওয়া যায়নি", show_alert=True)
            return
        state_lbl = "Enabled" if updated.get("enabled") else "Paused"
        bot.answer_callback_query(call.id, f"{updated['name']}: {state_lbl}")
        text, kb = build_manage_panels_view()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_ptest:"):
        pid = call.data.split(":", 1)[1]
        panels = load_panels()
        target = next((p for p in panels if p.get("id") == pid), None)
        if not target:
            bot.answer_callback_query(call.id, "❌ প্যানেল পাওয়া যায়নি", show_alert=True)
            return
        bot.answer_callback_query(call.id, f"🔄 {target['name']} টেস্ট করা হচ্ছে...")
        t_url_l = str(target.get("url", "")).lower()
        t_is_up = "universalp.cc" in t_url_l or "169.58.161.181" in t_url_l
        t_tok = str(get_panel_token(target) or "").strip()
        t_tok_key = hashlib.sha1(t_tok.encode("utf-8")).hexdigest()[:16] if t_tok else ""
        try:
            if t_is_up and t_tok_key:
                with BACKOFF_LOCK:
                    token_manual_priority[t_tok_key] = time.time() + 20.0
                    wait_until = max(
                        panel_backoff.get(pid, 0),
                        token_backoff.get(t_tok_key, 0),
                        token_next_allowed_at.get(t_tok_key, 0),
                    )
                    wait_left = wait_until - time.time()
                if wait_left > 0:
                    time.sleep(min(wait_left + random.uniform(0.25, 0.75), 8.5))
            msgs = fetch_panel_messages(target, use_cursor=False)
            info = panel_health.get(pid, {})
            if not info.get("ok") and "rate limit" in str(info.get("error", "")).lower():
                with BACKOFF_LOCK:
                    wait_until = max(panel_backoff.get(pid, 0), token_backoff.get(t_tok_key, 0) if t_tok_key else 0)
                    wait_left = wait_until - time.time()
                sleep_for = max(1.2, min(8.0, wait_left + 0.5)) if wait_left > 0 else (6.2 if t_is_up else 1.2)
                time.sleep(sleep_for)
                msgs = fetch_panel_messages(target, use_cursor=False)
                info = panel_health.get(pid, {})
        finally:
            if t_is_up and t_tok_key:
                with BACKOFF_LOCK:
                    token_manual_priority.pop(t_tok_key, None)
        if info.get("ok"):
            bot.send_message(
                call.message.chat.id,
                f"🟢 <b>{html.escape(target['name'])}</b> লাইভ টেস্ট সফল!\n"
                f"📊 রেকর্ড পাওয়া গেছে: <b>{len(msgs)}</b> টি\n"
                f"🕒 সময়: {info.get('checked_at', '')}",
                parse_mode="HTML"
            )
        else:
            bot.send_message(
                call.message.chat.id,
                f"🔴 <b>{html.escape(target['name'])}</b> টেস্ট ব্যর্থ!\n"
                f"⚠️ কারণ: <code>{html.escape(info.get('error', 'Unknown error'))}</code>",
                parse_mode="HTML"
            )

    elif call.data.startswith("admin_pdel:"):
        pid = call.data.split(":", 1)[1]
        removed = delete_panel_by_id(pid)
        if not removed:
            bot.answer_callback_query(call.id, "❌ প্যানেল পাওয়া যায়নি", show_alert=True)
            return
        bot.answer_callback_query(call.id, f"🗑 {removed['name']} ডিলিট হয়েছে")
        text, kb = build_manage_panels_view()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data == "admin_set_count":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "🔢 প্রতি রিকোয়েস্টে কতটি নম্বর দিতে চান টাইপ করুন:\nউদাহরণ: <code>/setcount 3</code>", parse_mode="HTML")

    elif call.data == "admin_set_limit":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "⏱️ ১ মিনিটে সর্বোচ্চ কতবার চেঞ্জ নম্বর দেওয়া যাবে লিখুন:\nউদাহরণ: <code>/setlimit 20</code>", parse_mode="HTML")

    elif call.data == "admin_set_lblimit":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "🏆 লিডারবোর্ডে কতজন ইউজার দেখাবে তা সিলেক্ট করুন:\nউদাহরণ: <code>/setleaderboard 10</code>", parse_mode="HTML")

    elif call.data == "admin_add_method":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "➕ নতুন Method টেক্সট পাঠাতে টাইপ করুন:\nউদাহরণ: <code>/addmethod আপনার টেক্সট/লিঙ্ক এখানে লিখুন</code>", parse_mode="HTML")

    elif call.data == "admin_view_reports":
        bot.answer_callback_query(call.id)
        reports = load_reports()
        if not reports:
            bot.send_message(call.message.chat.id, "✅ এখনো কোনো স্প্যাম রিপোর্ট জমা পড়েনি।")
            return

        text = "🚨 <b>Spam & Abuse Reports:</b>\n\n"
        for uid, r in reports.items():
            status = "🔴 Blocked" if r.get("blocked") else "⚠ Warned"
            uname = f"@{r.get('username')}" if r.get('username') != "N/A" else "নাই"
            text += f"👤 <b>Name:</b> {html.escape(r.get('first_name'))}\n"
            text += f"🆔 <b>ID:</b> <code>{uid}</code>\n"
            text += f"🏷️ <b>Username:</b> {uname}\n"
            text += f"🔄 <b>Attempts:</b> {r.get('count')} বার | <b>Status:</b> {status}\n"
            text += f"🕒 <b>Time:</b> {r.get('time')}\n"
            text += "─────────────────\n"

        bot.send_message(call.message.chat.id, text, parse_mode="HTML")

    elif call.data == "admin_unblock_prompt":
        bot.answer_callback_query(call.id)
        bot.send_message(call.message.chat.id, "🔓 আনব্লক করতে আইডি লিখুন:\nউদাহরণ: <code>/unblock 12345678</code>", parse_mode="HTML")

    elif call.data == "admin_blocked_list":
        bot.answer_callback_query(call.id)
        blocked = load_blocked_users()
        if not blocked:
            bot.send_message(call.message.chat.id, "✅ বর্তমানে কোনো ইউজার ব্লক লিস্টে নেই।")
        else:
            b_list = "\n".join([f"• <code>{u}</code>" for u in blocked])
            bot.send_message(call.message.chat.id, f"📋 <b>Blocked Users List:</b>\n{b_list}", parse_mode="HTML")

    elif call.data == "admin_block_user_prompt":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_block_user"}
        bot.send_message(call.message.chat.id, "🚫 যে মেম্বারকে ব্লক করবেন তার User ID পাঠান:\nউদাহরণ: <code>123456789</code>", parse_mode="HTML")

    elif call.data == "admin_unblock_all":
        global _blocked_cache, _blocked_mtime
        bot.answer_callback_query(call.id)
        with BLOCKED_LOCK:
            tmp_file = f"{BLOCKED_FILE}.tmp"
            with open(tmp_file, "w", encoding="utf-8") as f:
                json.dump([], f, indent=4)
            os.replace(tmp_file, BLOCKED_FILE)
            _blocked_cache = set()
            try:
                _blocked_mtime = os.path.getmtime(BLOCKED_FILE)
            except Exception:
                _blocked_mtime = None
        bot.send_message(call.message.chat.id, "✅ সকল ব্লকড ইউজার একসাথে আনব্লক করা হয়েছে।")

    elif call.data == "admin_add_support":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_support_add"}
        bot.send_message(call.message.chat.id, "🆘 Support ID-এর username পাঠান।\nউদাহরণ: <code>@SupportUsername</code>", parse_mode="HTML")

    elif call.data == "admin_delete_support":
        bot.answer_callback_query(call.id)
        items = load_support_ids()
        if not items:
            bot.send_message(call.message.chat.id, "ℹ️ কোনো Support ID যোগ করা নেই।")
        else:
            kb = types.InlineKeyboardMarkup()
            for x in items:
                kb.add(types.InlineKeyboardButton(f"🗑 {x}", callback_data=f"admin_del_support:{x.lstrip('@')[:40]}"))
            bot.send_message(call.message.chat.id, "🗑 যে Support ID ডিলিট করবেন সেটি নির্বাচন করুন:", reply_markup=kb)

    elif call.data.startswith("admin_del_support:"):
        username = "@" + call.data.split(":", 1)[1]
        delete_support_id(username)
        bot.answer_callback_query(call.id, "Deleted")
        bot.send_message(call.message.chat.id, f"✅ {html.escape(username)} Support ID ডিলিট হয়েছে।")

    elif call.data == "admin_add_verify_chat":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_verify_chat_add"}
        bot.send_message(call.message.chat.id, "🔗 Group/Channel-এর public link বা @username পাঠান।\n\nউদাহরণ: <code>https://t.me/mygroup</code>\nবটকে ওই Group/Channel-এর Admin থাকতে হবে।", parse_mode="HTML")

    elif call.data == "admin_delete_verify_chat":
        bot.answer_callback_query(call.id)
        items = load_verify_chats()
        if not items:
            bot.send_message(call.message.chat.id, "ℹ️ কোনো Verification Group/Channel যোগ করা নেই।")
        else:
            kb = types.InlineKeyboardMarkup()
            for i, x in enumerate(items):
                kb.add(types.InlineKeyboardButton(f"🗑 {x.get('title','Chat')}", callback_data=f"admin_del_verify:{i}"))
            bot.send_message(call.message.chat.id, "🗑 যে Group/Channel ডিলিট করবেন সেটি নির্বাচন করুন:", reply_markup=kb)

    elif call.data.startswith("admin_del_verify:"):
        try:
            idx = int(call.data.split(":", 1)[1])
            items = load_verify_chats()
            removed = items.pop(idx)
            save_verify_chats(items)
            bot.answer_callback_query(call.id, "Deleted")
            bot.send_message(call.message.chat.id, f"✅ <b>{html.escape(removed.get('title','Chat'))}</b> Verification list থেকে ডিলিট হয়েছে।", parse_mode="HTML")
        except Exception:
            bot.answer_callback_query(call.id, "❌ ডিলিট করা যায়নি", show_alert=True)

    elif call.data == "admin_hide_options":
        bot.answer_callback_query(call.id)
        text, kb = build_hide_options_view()
        bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_hopt:"):
        target_hash = call.data.split(":", 1)[1].strip()
        all_opts = get_all_option_names_for_admin()
        matched = next((o for o in all_opts if _option_hash(o) == target_hash), None)
        if not matched:
            bot.answer_callback_query(call.id, "❌ অপশনটি পাওয়া যায়নি।", show_alert=True)
            return
        now_hidden, clean_name = toggle_hidden_option(matched)
        bot.answer_callback_query(
            call.id,
            f"{'🙈 Hidden' if now_hidden else '👁 Visible'}: {clean_name}"
        )
        text, kb = build_hide_options_view()
        try:
            bot.edit_message_text(
                text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data == "admin_delete_options":
        bot.answer_callback_query(call.id)
        text, kb = build_delete_options_view()
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_dopt_ask:"):
        target_hash = call.data.split(":", 1)[1].strip()
        all_opts = get_all_option_names_for_admin()
        matched = next((o for o in all_opts if _option_hash(o) == target_hash), None)
        if not matched:
            bot.answer_callback_query(call.id, "❌ অপশনটি পাওয়া যায়নি।", show_alert=True)
            return
        cnt = get_total_available_numbers(matched, include_hidden=True)
        bot.answer_callback_query(call.id)
        kb = types.InlineKeyboardMarkup(row_width=1)
        kb.add(
            types.InlineKeyboardButton("🔥 অপশন ও সব নাম্বার ডিলিট করুন", callback_data=f"admin_dopt_all:{target_hash}"),
            types.InlineKeyboardButton("🧹 শুধু নাম্বার ডিলিট করুন (অপশন থাকবে)", callback_data=f"admin_dopt_nums:{target_hash}"),
            types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_delete_options")
        )
        confirm_txt = (
            f"⚠️ <b>আপনি কি নিশ্চিত <code>{html.escape(matched)}</code> ডিলিট করতে চান?</b>\n\n"
            f"📦 এই অপশনে বর্তমানে নাম্বার আছে: <b>{cnt}</b> টি\n\n"
            f"• <b>অপশন ও সব নাম্বার ডিলিট</b> করলে ফোল্ডারসহ সব নাম্বার স্থায়ীভাবে মুছে যাবে।\n"
            f"• <b>শুধু নাম্বার ডিলিট</b> করলে সব নাম্বার মুছবে কিন্তু অপশনের নাম থাকবে।"
        )
        try:
            bot.edit_message_text(confirm_txt, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, confirm_txt, parse_mode="HTML", reply_markup=kb)

    elif call.data.startswith("admin_dopt_all:") or call.data.startswith("admin_dopt_nums:"):
        delete_folder = call.data.startswith("admin_dopt_all:")
        target_hash = call.data.split(":", 1)[1].strip()
        all_opts = get_all_option_names_for_admin()
        matched = next((o for o in all_opts if _option_hash(o) == target_hash), None)
        if not matched:
            bot.answer_callback_query(call.id, "❌ অপশনটি পাওয়া যায়নি।", show_alert=True)
            return
        d_files, d_nums, f_del = delete_option_data(matched, delete_folder=delete_folder)
        if delete_folder:
            bot.answer_callback_query(call.id, f"✅ {matched} ডিলিট হয়েছে!")
            banner = f"✅ <b>{html.escape(matched)}</b> অপশন ও এর সব নাম্বার ডিলিট হয়েছে! (ফাইল: <b>{d_files}</b> টি, নাম্বার: <b>{d_nums}</b> টি)"
        else:
            bot.answer_callback_query(call.id, f"✅ {matched}-এর নাম্বার ডিলিট হয়েছে!")
            banner = f"✅ <b>{html.escape(matched)}</b>-এর সব নাম্বার ডিলিট হয়েছে! (ফাইল: <b>{d_files}</b> টি, নাম্বার: <b>{d_nums}</b> টি)"
        text, kb = build_delete_options_view(banner_text=banner)
        try:
            bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=kb)
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data == "admin_hide_opt_input":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_hide_option_name"}
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "🙈 <b>যে অপশনটি লুকাতে চান তার নাম লিখুন:</b>\n"
            "উদাহরণ: <code>Facebook</code>\n\n"
            "<i>এটি দিলে এডমিন ছাড়া কোনো মেম্বার এই অপশন দেখতে পারবে না।</i>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data == "admin_show_all_opts":
        clear_hidden_options()
        bot.answer_callback_query(call.id, "👁 সব অপশন এখন Visible!")
        text, kb = build_hide_options_view()
        try:
            bot.edit_message_text(
                text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif call.data == "admin_otp_test":
        global _otp_test_running
        with _OTP_TEST_LOCK:
            if _otp_test_running:
                bot.answer_callback_query(call.id, "⏳ OTP Test এখনই চলছে...", show_alert=True)
                return
            _otp_test_running = True
        bot.answer_callback_query(call.id, "🧪 OTP Test শুরু হয়েছে!")
        threading.Thread(
            target=_run_admin_otp_test,
            args=(call.message.chat.id, OTP_TEST_PER_PANEL),
            daemon=True
        ).start()

    elif call.data == "admin_send_file_prompt":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_send_file_userid"}
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            "📤 <b>ইউজারকে নম্বরের ফাইল পাঠান</b>\n\n"
            "যার কাছে নম্বরের ফাইল পাঠাতে চান তার <b>Telegram User ID</b> দিন:\n"
            "উদাহরণ: <code>123456789</code>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data.startswith("admin_sf_plat:"):
        plat_choice = call.data.split(":", 1)[1]
        st = admin_states.get(call.from_user.id)
        if not st or st.get("step") != "await_send_file_count":
            bot.answer_callback_query(call.id, "⚠️ সেশন শেষ হয়ে গেছে, আবার চেষ্টা করুন।", show_alert=True)
            return
        st["platform"] = plat_choice
        selected_plat = None if plat_choice == "__all__" else plat_choice
        avail = get_total_available_numbers(selected_plat, include_hidden=True)
        bot.answer_callback_query(call.id, f"Selected: {selected_plat or 'All Platforms'}")
        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        bot.send_message(
            call.message.chat.id,
            f"✅ Option: <b>{html.escape(selected_plat or 'All Platforms')}</b>\n"
            f"📦 খালি নম্বর: <b>{avail}</b> টি\n\n"
            f"🔢 এখন <b>কয়টা নাম্বার দিতে চান</b> সংখ্যা লিখুন:",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )

    elif call.data == "admin_clear_lb_confirm":
        bot.answer_callback_query(call.id)
        kb = types.InlineKeyboardMarkup()
        kb.add(
            types.InlineKeyboardButton("✅ হ্যাঁ, সব Leaderboard ডিলিট করুন", callback_data="admin_clear_lb_execute"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="admin_cancel_action")
        )
        bot.send_message(
            call.message.chat.id,
            "⚠️ <b>আপনি কি নিশ্চিত সব মেম্বারের Leaderboard ডাটা ডিলিট করতে চান?</b>\n"
            "এটি করলে সবার OTP কাউন্ট 0 হয়ে যাবে।",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_clear_lb_execute":
        clear_all_leaderboard_stats()
        bot.answer_callback_query(call.id, "✅ Leaderboard ক্লিয়ার হয়েছে!")
        try:
            bot.edit_message_text(
                "✅ <b>সব মেম্বারের Leaderboard ডাটা সফলভাবে ডিলিট করা হয়েছে!</b>",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            bot.send_message(call.message.chat.id, "✅ <b>সব মেম্বারের Leaderboard ডাটা সফলভাবে ডিলিট করা হয়েছে!</b>", parse_mode="HTML")

    elif call.data == "admin_clear_myotp_confirm":
        bot.answer_callback_query(call.id)
        kb = types.InlineKeyboardMarkup()
        kb.add(
            types.InlineKeyboardButton("✅ হ্যাঁ, সবার My OTP ক্লিয়ার করুন", callback_data="admin_clear_myotp_execute"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="admin_cancel_action")
        )
        bot.send_message(
            call.message.chat.id,
            "⚠️ <b>আপনি কি নিশ্চিত সবার My OTP ফাইলের সব ডাটা ডিলিট করতে চান?</b>\n"
            "এটি করলে সকল মেম্বারের My OTP (xlsx) ডাটা স্থায়ীভাবে মুছে যাবে।",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_clear_myotp_execute":
        clear_all_my_otp_data()
        bot.answer_callback_query(call.id, "✅ সবার My OTP ক্লিয়ার হয়েছে!")
        try:
            bot.edit_message_text(
                "✅ <b>সবার My OTP ফাইলের সব ডাটা সফলভাবে ক্লিয়ার করা হয়েছে!</b>",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            bot.send_message(call.message.chat.id, "✅ <b>সবার My OTP ফাইলের সব ডাটা সফলভাবে ক্লিয়ার করা হয়েছে!</b>", parse_mode="HTML")

    elif call.data == "admin_reset_all_bal_confirm":
        bot.answer_callback_query(call.id)
        total_u, nonzero_u, total_p = get_all_balances_summary()
        kb = types.InlineKeyboardMarkup()
        kb.add(
            types.InlineKeyboardButton("✅ হ্যাঁ, সবার ব্যালেন্স 0 করুন", callback_data="admin_reset_all_bal_execute"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="admin_cancel_action")
        )
        bot.send_message(
            call.message.chat.id,
            f"⚠️ <b>আপনি কি নিশ্চিত সব ইউজারের ব্যালেন্স ডিলিট করে 0 করতে চান?</b>\n\n"
            f"👥 ব্যালেন্স থাকা ইউজার: <b>{nonzero_u}</b> জন (মোট রেকর্ড: {total_u})\n"
            f"💰 মোট ব্যালেন্স: <b>৳{total_p / 100:.2f}</b>\n\n"
            f"এটি করলে সবার ব্যালেন্স স্থায়ীভাবে <b>0.00 ৳</b> হয়ে যাবে।",
            parse_mode="HTML",
            reply_markup=kb
        )

    elif call.data == "admin_reset_all_bal_execute":
        total_reset, nonzero_u, total_p = reset_all_balances_to_zero()
        bot.answer_callback_query(call.id, "✅ সবার ব্যালেন্স 0 করা হয়েছে!")
        done_kb = types.InlineKeyboardMarkup()
        done_kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        done_txt = (
            f"✅ <b>সবার ব্যালেন্স সফলভাবে ডিলিট করে 0 করা হয়েছে!</b>\n\n"
            f"👥 ব্যালেন্স মুছেছে: <b>{nonzero_u}</b> জন (মোট {total_reset} টি রেকর্ড 0 করা হয়েছে)\n"
            f"💸 ক্লিয়ার হওয়া ব্যালেন্স: <b>৳{total_p / 100:.2f}</b>"
        )
        try:
            bot.edit_message_text(
                done_txt,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=done_kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, done_txt, parse_mode="HTML", reply_markup=done_kb)

    elif call.data == "admin_cancel_action":
        bot.answer_callback_query(call.id, "Cancelled")
        if admin_states.get(call.from_user.id, {}).get("step") == "await_upload_data_file":
            admin_states.pop(call.from_user.id, None)
        try:
            bot.edit_message_text(
                "❌ অপারেশন বাতিল করা হয়েছে।",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id
            )
        except Exception:
            pass

    elif call.data == "admin_broadcast_prompt":
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_broadcast"}
        bot.send_message(call.message.chat.id, "📢 <b>Broadcast Message:</b>\nসকলের কাছে যে মেসেজ, ভিডিও বা ভয়েস পাঠাতে চান তা এই চ্যাটে পাঠান।", parse_mode="HTML")

    elif call.data == "admin_download_data":
        bot.answer_callback_query(call.id)
        for fpath in DATA_BACKUP_FILES:
            if os.path.exists(fpath):
                with open(fpath, "rb") as f:
                    bot.send_document(call.message.chat.id, f)

    elif call.data == "admin_upload_data":
        bot.answer_callback_query(call.id)
        if admin_states.get(call.from_user.id, {}).get("step") == "await_upload_data_file":
            admin_states.pop(call.from_user.id, None)
        up_text, up_kb = build_upload_data_menu_view()
        try:
            bot.edit_message_text(
                up_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=up_kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, up_text, parse_mode="HTML", reply_markup=up_kb)

    elif call.data.startswith("admin_upfile:"):
        try:
            idx = int(call.data.split(":", 1)[1].strip())
            target_file = DATA_BACKUP_FILES[idx]
        except Exception:
            bot.answer_callback_query(call.id, "⚠️ সঠিক ফাইল পাওয়া যায়নি।", show_alert=True)
            return
        bot.answer_callback_query(call.id)
        admin_states[call.from_user.id] = {"step": "await_upload_data_file", "target_file": target_file}
        cur_info = "বর্তমানে বটে ফাইলটি নেই।"
        if os.path.exists(target_file):
            try:
                sz = os.path.getsize(target_file)
                cur_info = f"বর্তমান সাইজ: <b>{sz}</b> বাইট"
            except Exception:
                cur_info = "বর্তমানে ফাইলটি আছে।"
        kb = types.InlineKeyboardMarkup()
        kb.add(types.InlineKeyboardButton("❌ বাতিল করুন", callback_data="admin_upload_cancel"))
        prompt_txt = (
            f"📤 <b>{html.escape(target_file)} আপলোড করুন</b>\n\n"
            f"📄 {cur_info}\n\n"
            f"এখন এই চ্যাটে নতুন <code>{html.escape(target_file)}</code> ফাইলটি (Document হিসেবে) পাঠান।\n"
            f"⚠️ ফাইল পাঠালে আগের <code>{html.escape(target_file)}</code>-এর সব ডাটা অটো মুছে গিয়ে নতুন ফাইলের ডাটা সেভ হবে।"
        )
        try:
            bot.edit_message_text(
                prompt_txt,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, prompt_txt, parse_mode="HTML", reply_markup=kb)

    elif call.data == "admin_upload_cancel":
        bot.answer_callback_query(call.id, "বাতিল করা হয়েছে")
        if admin_states.get(call.from_user.id, {}).get("step") == "await_upload_data_file":
            admin_states.pop(call.from_user.id, None)
        up_text, up_kb = build_upload_data_menu_view()
        try:
            bot.edit_message_text(
                up_text,
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML",
                reply_markup=up_kb
            )
        except Exception:
            bot.send_message(call.message.chat.id, up_text, parse_mode="HTML", reply_markup=up_kb)

# ── Admin Command Handlers ──
@bot.message_handler(commands=['addpanel'])
def add_panel_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        bot.reply_to(
            message,
            "⚠️ সঠিক নিয়ম:\n<code>/addpanel nexor YOUR_API_TOKEN</code>\n"
            "সাপোর্টেড টাইপ: <code>nexor</code>, <code>crapi</code>, <code>lamix</code>, <code>sharksms</code>, <code>renosms</code>, <code>rezsms</code>, <code>pms</code>, <code>ivasms</code>, <code>thirdwave</code>, <code>cniprn</code>, <code>imssms</code>, <code>rsayel</code>, <code>universalp</code>, <code>custom</code>",
            parse_mode="HTML"
        )
        return
    preset_key = parts[1].strip().lower()
    if preset_key not in PANEL_PRESETS:
        bot.reply_to(message, "❌ টাইপ সঠিক নয়। ব্যবহার করুন: nexor / crapi / lamix / sharksms / renosms / rezsms / pms / ivasms / thirdwave / cniprn / imssms / rsayel / universalp / custom")
        return
    results, skipped = add_panels_from_input(preset_key, parts[2])
    lines = []
    for p, health in results:
        if health.get("ok"):
            lines.append(f"✅ <b>{html.escape(p['name'])}</b> যুক্ত হয়েছে · 🟢 Live OK ({health.get('count', 0)} records)")
        else:
            lines.append(f"✅ <b>{html.escape(p['name'])}</b> যুক্ত হয়েছে · ⚠️ {html.escape(health.get('error', 'Pending'))}")
    for s in skipped:
        lines.append(f"⏭ স্কিপড: {html.escape(s)}")
    bot.reply_to(message, "\n".join(lines) or "❌ কোনো প্যানেল যুক্ত হয়নি।", parse_mode="HTML")

@bot.message_handler(commands=['panelrecords'])
def panel_today_records_cmd(message):
    if not is_admin(message.from_user.id):
        return
    text, kb = build_panel_today_menu_view()
    bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=kb)

@bot.message_handler(commands=['senduniversalp'])
def send_universalp_cmd(message):
    if not is_admin(message.from_user.id):
        return
    target = next((p for p in load_panels() if _is_universalp_panel(p)), None)
    if not target:
        target = {
            "id": "universalp",
            "type": "universalp",
            "name": "UniversalP Panel",
            "url": UNIVERSALP_URL,
            "params": {"token": UNIVERSALP_TOKEN, "records": UNIVERSALP_RECORDS},
            "min_poll_interval": UNIVERSALP_MIN_INTERVAL,
            "enabled": True
        }
    pid = str(target.get("id", "universalp"))
    with _PANEL_TODAY_LOCK:
        if pid in _panel_today_running:
            bot.reply_to(message, "⏳ UniversalP-এর আজকের রেকর্ড এখনই পাঠানো হচ্ছে...")
            return
        _panel_today_running.add(pid)
    bot.reply_to(message, "📤 UniversalP-এর আজকের রেকর্ড গ্রুপ ও বট ইনবক্সে পাঠানো হচ্ছে...")
    threading.Thread(
        target=_push_panel_today_records_to_group,
        args=(message.chat.id, target),
        daemon=True
    ).start()

@bot.message_handler(commands=['setcount'])
def set_count_cmd(message):
    if not is_admin(message.from_user.id):
        return
    try:
        count = int(message.text.split()[1])
        set_number_count_setting(count)
        bot.reply_to(message, f"✅ সফল হয়েছে! এখন থেকে ইউজার প্রতিবারে <b>{count}</b> টি করে নম্বর পাবে।", parse_mode="HTML")
    except Exception:
        bot.reply_to(message, "⚠️ সঠিক নিয়ম: <code>/setcount 2</code>", parse_mode="HTML")

@bot.message_handler(commands=['setlimit'])
def set_limit_cmd(message):
    if not is_admin(message.from_user.id):
        return
    try:
        limit = int(message.text.split()[1])
        set_max_change_limit(limit)
        bot.reply_to(message, f"✅ সফল হয়েছে! ১ মিনিটে সর্বোচ্চ <b>{limit}</b> বার চেঞ্জ দেওয়া হয়েছে।", parse_mode="HTML")
    except Exception:
        bot.reply_to(message, "⚠️ সঠিক নিয়ম: <code>/setlimit 20</code>", parse_mode="HTML")

@bot.message_handler(commands=['setleaderboard'])
def set_lb_cmd(message):
    if not is_admin(message.from_user.id):
        return
    try:
        limit = int(message.text.split()[1])
        set_lb_limit(limit)
        bot.reply_to(message, f"✅ সফল হয়েছে! লিডারবোর্ডে এখন থেকে <b>Top {limit}</b> জন ইউজার দেখাবে।", parse_mode="HTML")
    except Exception:
        bot.reply_to(message, "⚠️ সঠিক নিয়ম: <code>/setleaderboard 10</code>", parse_mode="HTML")

@bot.message_handler(commands=['addmethod'])
def add_method_cmd(message):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        bot.reply_to(message, "⚠ লেখার নিয়ম: <code>/addmethod আপনার মেথড টেক্সট বা লিঙ্ক</code>", parse_mode="HTML")
        return
    set_method_text(parts[1])
    bot.reply_to(message, "✅ নতুন Method সফলভাবে পোস্ট করা হয়েছে!", parse_mode="HTML")

@bot.message_handler(commands=['unblock'])
def unblock_cmd(message):
    if not is_admin(message.from_user.id):
        return
    try:
        uid = message.text.split()[1].strip()
        unblock_user(uid)
        bot.reply_to(message, f"✅ ইউজার <code>{html.escape(uid)}</code> সফলভাবে আনব্লক হয়েছে!", parse_mode="HTML")
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {e}")

ADMIN_INPUT_STEPS = (
    "await_block_user",
    "await_support_add",
    "await_hide_option_name",
    "await_verify_chat_add",
    "await_panel_api",
    "await_send_file_userid",
    "await_send_file_count",
    "await_req_file_count",
    "await_min6_add",
    "await_min6_remove",
    "await_noig_add",
    "await_noig_remove",
    "await_user_view_id",
    "await_rate_custom_name",
    "await_rate_amount",
    "await_ref_bonus_amount",
    "await_usd_rate",
    "await_min_wd",
    "await_otp_group_link",
    "await_bal_userid",
    "await_bal_amount",
    "await_custom_emoji_id",
)

@bot.message_handler(func=lambda msg: msg.from_user.id in admin_states and msg.from_user.id in [int(a) for a in ADMIN_IDS] and admin_states[msg.from_user.id].get("step") in ADMIN_INPUT_STEPS)
def handle_admin_management_input(message):
    state = admin_states[message.from_user.id]
    step = state.get("step")
    value = (message.text or "").strip()
    if not value:
        bot.reply_to(message, "❌ ইনপুট খালি হতে পারবে না।")
        return

    if step == "await_custom_emoji_id":
        svc_key = state.get("service_key", "")
        meta = CUSTOM_EMOJI_DEFAULTS.get(svc_key)
        if not meta:
            del admin_states[message.from_user.id]
            bot.reply_to(message, "❌ সার্ভিস পাওয়া যায়নি।")
            return
        ok, res = set_custom_emoji_id(svc_key, value)
        if not ok:
            bot.reply_to(
                message,
                "❌ সঠিক Telegram Premium Custom Emoji ID দিন (শুধু সংখ্যা) অথবা রিসেট করতে লিখুন <code>off</code>।",
                parse_mode="HTML"
            )
            return
        del admin_states[message.from_user.id]
        ce_text, ce_kb = build_custom_emoji_menu_view()
        if res:
            notice = f"✅ {get_custom_emoji_html(svc_key)} <b>{meta['label']}</b> Custom Emoji ID সেট হয়েছে: <code>{res}</code>\n\n"
        else:
            notice = f"✅ {meta['fallback']} <b>{meta['label']}</b> রিসেট করে <b>Default</b> করা হয়েছে।\n\n"
        bot.send_message(message.chat.id, notice + ce_text, parse_mode="HTML", reply_markup=ce_kb)
        return

    if step == "await_rate_custom_name":
        admin_states[message.from_user.id] = {"step": "await_rate_unit", "option_name": value}
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("🪙 পয়সা", callback_data="admin_rate_unit:paisa"),
            types.InlineKeyboardButton("💵 টাকা", callback_data="admin_rate_unit:taka"),
            types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state")
        )
        bot.reply_to(
            message,
            f"📌 অপশন: <b>{html.escape(value)}</b>\nপয়সা নাকি টাকা এড করতে চান? সিলেক্ট করুন:",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    if step == "await_rate_amount":
        try:
            num = parse_number_input(value)
            assert num >= 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক সংখ্যা লিখুন (যেমন: <code>10</code>)।", parse_mode="HTML")
            return
        opt_name = state.get("option_name", "")
        unit = state.get("unit", "paisa")
        paisa = int(round(num)) if unit == "paisa" else int(round(num * 100))
        set_option_rate(opt_name, paisa, unit)
        del admin_states[message.from_user.id]
        bot.reply_to(
            message,
            f"✅ রেট আপডেট হয়েছে!\n"
            f"📌 <b>{html.escape(opt_name)} {fmt_rate_short_bn(paisa, unit)}</b> ({fmt_amount_bn(paisa, unit)})",
            parse_mode="HTML",
            reply_markup=_build_option_rates_keyboard()
        )
        return

    if step == "await_ref_bonus_amount":
        try:
            num = parse_number_input(value)
            assert num >= 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক সংখ্যা লিখুন।")
            return
        target = state.get("target", "join")
        unit = state.get("unit", "taka")
        paisa = int(round(num)) if unit == "paisa" else int(round(num * 100))
        if target == "join":
            set_referral_join_bonus(paisa, unit)
        else:
            set_referral_work_bonus(paisa, unit)
        del admin_states[message.from_user.id]
        bot.reply_to(
            message,
            f"✅ রেফার {'জয়েন' if target == 'join' else 'কাজের'} বোনাস সেট হয়েছে: <b>{fmt_amount_bn(paisa, unit)}</b>",
            parse_mode="HTML"
        )
        return

    if step == "await_usd_rate":
        try:
            rate = parse_number_input(value)
            assert rate > 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক USD ডলার রেট লিখুন (যেমন: <code>122</code>)।", parse_mode="HTML")
            return
        set_usd_rate(rate)
        del admin_states[message.from_user.id]
        bot.reply_to(message, f"✅ নতুন USD ডলার রেট: <b>1 USD = {to_bn_num(rate)} ৳</b>", parse_mode="HTML")
        return

    if step == "await_min_wd":
        try:
            num = parse_number_input(value)
            assert num >= 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক সংখ্যা লিখুন।")
            return
        set_min_withdraw_paisa(int(round(num * 100)))
        del admin_states[message.from_user.id]
        bot.reply_to(message, f"✅ মিনিমাম Withdraw: <b>{fmt_amount_bn(int(round(num * 100)), 'taka')}</b>", parse_mode="HTML")
        return

    if step == "await_otp_group_link":
        norm = normalize_otp_group_link(value)
        if not norm:
            bot.reply_to(message, "❌ সঠিক টেলিগ্রাম লিঙ্ক বা @username দিন (যেমন: <code>https://t.me/your_group</code> বা <code>@your_group</code>)।", parse_mode="HTML")
            return
        set_otp_group_link(norm)
        del admin_states[message.from_user.id]
        _kb = types.InlineKeyboardMarkup()
        _kb.add(types.InlineKeyboardButton("📢 OTP Group খুলে দেখুন", url=norm))
        _kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="admin_back_panel"))
        bot.reply_to(message, f"✅ OTP Group লিঙ্ক সেট হয়েছে:\n<code>{html.escape(norm)}</code>", parse_mode="HTML", reply_markup=_kb)
        return

    if step == "await_bal_userid":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        mode = state.get("mode", "add")
        admin_states[message.from_user.id] = {"step": "await_bal_unit", "target_uid": value, "mode": mode}
        kb = types.InlineKeyboardMarkup(row_width=2)
        kb.add(
            types.InlineKeyboardButton("🪙 পয়সা", callback_data="admin_bal_unit:paisa"),
            types.InlineKeyboardButton("💵 টাকা", callback_data="admin_bal_unit:taka"),
        )
        if mode == "sub":
            kb.add(types.InlineKeyboardButton("🗑 সম্পূর্ণ ব্যালেন্স জিরো (0) করুন", callback_data="admin_bal_unit:zero"))
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))
        cur_bal = get_user_balance_paisa(value)
        bot.reply_to(
            message,
            f"👤 User ID: <code>{value}</code>\n{fmt_balance_lines(cur_bal)}\n\nপয়সা নাকি টাকা সিলেক্ট করুন:",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    if step == "await_bal_amount":
        try:
            num = parse_number_input(value)
            assert num >= 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক সংখ্যা লিখুন।")
            return
        target_uid = state["target_uid"]
        mode = state.get("mode", "add")
        unit = state.get("unit", "taka")
        paisa = int(round(num)) if unit == "paisa" else int(round(num * 100))
        new_bal = add_user_balance_paisa(target_uid, paisa if mode == "add" else -paisa)
        del admin_states[message.from_user.id]
        lbl = "যোগ করা হয়েছে" if mode == "add" else "কর্তন করা হয়েছে"
        bot.reply_to(
            message,
            f"✅ User <code>{target_uid}</code>-এর ব্যালেন্সে <b>{fmt_amount_bn(paisa, unit)}</b> {lbl}!\n{fmt_balance_lines(new_bal)}",
            parse_mode="HTML"
        )
        try:
            bot.send_message(
                int(target_uid),
                f"💳 <b>এডমিন ব্যালেন্স আপডেট</b>\n"
                f"পরিমাণ: <b>{fmt_amount_bn(paisa, unit)}</b> {lbl}!\n"
                f"{fmt_balance_lines(new_bal)}",
                parse_mode="HTML"
            )
        except Exception:
            pass
        return

    if step == "await_user_view_id":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        del admin_states[message.from_user.id]
        enter_user_view_mode(message.from_user.id, message.chat.id, int(value))
        return

    if step == "await_min6_add":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        del admin_states[message.from_user.id]
        added = add_min_otp_6_user(value)
        if added:
            bot.reply_to(
                message,
                f"🔒 User ID <code>{html.escape(value)}</code> যুক্ত হয়েছে!\n"
                f"এখন থেকে তার ইনবক্সে ৫ সংখ্যা বা এর কমের কোনো কোড যাবে না—শুধু ৬ সংখ্যা বা তার বেশি সংখ্যার কোড যাবে।",
                parse_mode="HTML"
            )
        else:
            bot.reply_to(message, f"ℹ️ User ID <code>{html.escape(value)}</code> আগেই এই লিস্টে আছে।", parse_mode="HTML")
        return

    if step == "await_min6_remove":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        del admin_states[message.from_user.id]
        removed = remove_min_otp_6_user(value)
        if removed:
            bot.reply_to(
                message,
                f"✅ User ID <code>{html.escape(value)}</code> সরানো হয়েছে!\n"
                f"এখন থেকে সব সংখ্যার কোড তার ইনবক্সে যাবে।",
                parse_mode="HTML"
            )
        else:
            bot.reply_to(message, f"ℹ️ User ID <code>{html.escape(value)}</code> এই লিস্টে পাওয়া যায়নি।", parse_mode="HTML")
        return

    if step == "await_noig_add":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        del admin_states[message.from_user.id]
        added = add_no_ig_user(value)
        if added:
            bot.reply_to(
                message,
                f"📵 User ID <code>{html.escape(value)}</code> যুক্ত হয়েছে!\n"
                f"এখন থেকে তার ইনবক্সে Instagram-এর কোনো ওটিপি যাবে না।",
                parse_mode="HTML"
            )
        else:
            bot.reply_to(message, f"ℹ️ User ID <code>{html.escape(value)}</code> আগেই Instagram ব্লক লিস্টে আছে।", parse_mode="HTML")
        return

    if step == "await_noig_remove":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        del admin_states[message.from_user.id]
        removed = remove_no_ig_user(value)
        if removed:
            bot.reply_to(
                message,
                f"✅ User ID <code>{html.escape(value)}</code> সরানো হয়েছে!\n"
                f"এখন থেকে তার ইনবক্সে Instagram OTP যাবে।",
                parse_mode="HTML"
            )
        else:
            bot.reply_to(message, f"ℹ️ User ID <code>{html.escape(value)}</code> Instagram ব্লক লিস্টে পাওয়া যায়নি।", parse_mode="HTML")
        return

    if step == "await_send_file_userid":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন (শুধু সংখ্যা)।")
            return
        platforms = get_available_platforms(include_hidden=True)
        total_avail = sum(p["count"] for p in platforms)
        visible_avail = get_total_available_numbers(None, include_hidden=False)
        if total_avail <= 0:
            del admin_states[message.from_user.id]
            bot.reply_to(message, "❌ বর্তমানে কোনো প্ল্যাটফর্মে নম্বর খালি নেই!")
            return

        target_uid = int(value)
        admin_states[message.from_user.id] = {
            "step": "await_send_file_count",
            "target_user_id": target_uid,
            "platform": None
        }
        kb = types.InlineKeyboardMarkup(row_width=2)
        plat_btns = [
            types.InlineKeyboardButton(
                f"{'🙈 ' if is_option_hidden(p['name']) else ''}📱 {p['name']} ({p['count']})",
                callback_data=f"admin_sf_plat:{p['name']}"[:64]
            )
            for p in platforms
        ]
        if len(plat_btns) > 1:
            kb.add(types.InlineKeyboardButton(f"🌐 All Platforms ({total_avail})", callback_data="admin_sf_plat:__all__"))
        if plat_btns:
            kb.add(*plat_btns)
        kb.add(types.InlineKeyboardButton("❌ Cancel", callback_data="reset_state"))

        plat_summary = "\n".join([
            f"• <b>{html.escape(p['name'])}</b>{' 🙈 <i>(Hidden)</i>' if is_option_hidden(p['name']) else ''}: {p['count']} টি"
            for p in platforms
        ])
        bot.send_message(
            message.chat.id,
            f"👤 <b>Target User ID:</b> <code>{target_uid}</code>\n"
            f"📦 <b>মোট খালি নম্বর:</b> {total_avail} টি (Visible: {visible_avail} টি)\n{plat_summary}\n\n"
            f"🔢 <b>কয়টা নাম্বার দিতে চান?</b> নিচের Option সিলেক্ট করুন অথবা সংখ্যা লিখুন (যেমন: <code>50</code>):",
            parse_mode="HTML",
            reply_markup=kb
        )
        return

    if step in ("await_send_file_count", "await_req_file_count"):
        if not re.fullmatch(r"\d+", value) or int(value) <= 0:
            bot.reply_to(message, "❌ দয়া করে সঠিক সংখ্যা লিখুন (যেমন: 50)।")
            return
        req_count = int(value)
        target_uid = state["target_user_id"]
        plat_choice = state.get("platform")
        req_id = state.get("req_id")

        if plat_choice == "__all__":
            selected_plat = None
            allow_hidden = True
        elif plat_choice is None:
            selected_plat = None
            allow_hidden = False
        else:
            selected_plat = plat_choice
            allow_hidden = True

        if step == "await_req_file_count":
            reqs = load_file_requests()
            req_obj = reqs.get(req_id)
            if not req_obj or req_obj.get("status") != "pending":
                del admin_states[message.from_user.id]
                bot.send_message(message.chat.id, "⚠️ এই রিকোয়েস্টটি ইতিমধ্যেই প্রসেস বা বাতিল হয়ে গেছে।")
                return

        avail = get_total_available_numbers(selected_plat, include_hidden=allow_hidden)
        if req_count > avail:
            total_with_hidden = get_total_available_numbers(selected_plat, include_hidden=True)
            if not allow_hidden and total_with_hidden > avail:
                bot.reply_to(
                    message,
                    f"⚠️ Visible অপশনে খালি আছে <b>{avail}</b> টি (লুকানো অপশনসহ মোট <b>{total_with_hidden}</b> টি)।\n"
                    f"লুকানো অপশন (যেমন 🙈 Facebook) থেকে পাঠাতে উপরের বাটন থেকে সেই অপশন বা <b>🌐 All Platforms</b> সিলেক্ট করে তারপর সংখ্যা লিখুন।",
                    parse_mode="HTML"
                )
            else:
                bot.reply_to(
                    message,
                    f"❌ পর্যাপ্ত নম্বর খালি নেই! বর্তমানে খালি আছে <b>{avail}</b> টি।\n"
                    f"আবার সংখ্যা লিখুন (সর্বোচ্চ {avail}):",
                    parse_mode="HTML"
                )
            return

        del admin_states[message.from_user.id]

        ok, err_msg, sent_len, plat_summary = send_number_file_to_user(
            target_uid,
            req_count,
            selected_plat=selected_plat,
            notify_chat_id=message.chat.id,
            include_hidden=allow_hidden
        )
        if not ok:
            bot.send_message(message.chat.id, err_msg, parse_mode="HTML")
            return

        if step == "await_req_file_count" and req_id:
            req_obj = update_file_request(
                req_id,
                status="accepted",
                accepted_by=message.from_user.id,
                count=sent_len,
                resolved_at=time.strftime("%Y-%m-%d %H:%M:%S")
            )
            if req_obj:
                admin_msgs = req_obj.get("admin_msgs", {})
                for aid_str, mid in admin_msgs.items():
                    try:
                        bot.edit_message_text(
                            f"✅ <b>রিকোয়েস্ট একসেপ্ট সম্পন্ন হয়েছে!</b>\n"
                            f"👤 User ID: <code>{target_uid}</code>\n"
                            f"📄 মোট নম্বর: <b>{sent_len}</b> টি",
                            chat_id=int(aid_str),
                            message_id=int(mid),
                            parse_mode="HTML"
                        )
                    except Exception:
                        pass

        bot.send_message(
            message.chat.id,
            f"✅ <b>ফাইল পাঠানো সফল হয়েছে!</b>\n\n"
            f"👤 <b>User ID:</b> <code>{target_uid}</code>\n"
            f"📄 <b>মোট নম্বর:</b> {sent_len} টি\n"
            f"📂 <b>Option:</b> {html.escape(plat_summary)}\n"
            f"🔒 <i>এই লাস্ট ফাইলের নম্বরগুলোর ওটিপি শুধুমাত্র ওই ইউজারের ইনবক্সে রাউট করা হয়েছে (আগের ফাইলের ওটিপি যাবে না)।</i>",
            parse_mode="HTML"
        )
        return

    del admin_states[message.from_user.id]

    if step == "await_panel_api":
        preset_key = state.get("preset_key", "nexor")
        bot.send_message(message.chat.id, "⏳ প্যানেল অ্যাড ও লাইভ কানেকশন টেস্ট করা হচ্ছে...")
        results, skipped = add_panels_from_input(preset_key, value)
        lines = []
        if results:
            lines.append(f"🎉 <b>মোট {len(results)} টি নতুন প্যানেল যুক্ত হয়েছে!</b>\n")
            for p, health in results:
                tok = html.escape(mask_token(get_panel_token(p)))
                if health.get("ok"):
                    lines.append(f"🟢 <b>{html.escape(p['name'])}</b> (<code>{tok}</code>)\n   └ কানেক্ট সফল · {health.get('count', 0)} টি রেকর্ড পাওয়া গেছে")
                else:
                    lines.append(f"⚠️ <b>{html.escape(p['name'])}</b> (<code>{tok}</code>)\n   └ সেভ হয়েছে তবে টেস্টে এরর: <code>{html.escape(health.get('error', 'Error'))}</code>")
            total_active = len([x for x in load_panels() if x.get("enabled", True)])
            lines.append(f"\n📡 এখন মোট <b>{total_active}</b> টি প্যানেল একসাথে চালু আছে।")
        if skipped:
            lines.append("\n⏭ <b>স্কিপড:</b>")
            for s in skipped:
                lines.append(f"• {html.escape(s)}")
        bot.send_message(message.chat.id, "\n".join(lines) or "❌ কোনো প্যানেল অ্যাড করা যায়নি।", parse_mode="HTML")
        return

    if step == "await_block_user":
        if not re.fullmatch(r"\d+", value):
            bot.reply_to(message, "❌ সঠিক Telegram User ID দিন।")
            return
        block_user(value)
        bot.reply_to(message, f"🚫 User ID <code>{html.escape(value)}</code> সফলভাবে ব্লক করা হয়েছে।", parse_mode="HTML")

    elif step == "await_support_add":
        username = add_support_id(value)
        if not username:
            bot.reply_to(message, "❌ সঠিক Support username দিন।")
            return
        bot.reply_to(message, f"✅ Support ID <b>{html.escape(username)}</b> যোগ হয়েছে। এখন মেম্বারদের Support অপশনে এটি দেখা যাবে।", parse_mode="HTML")

    elif step == "await_hide_option_name":
        names = [x.strip() for x in re.split(r"[\n,]+", value) if x.strip()]
        if not names:
            bot.reply_to(message, "❌ সঠিক অপশনের নাম লিখুন।")
            return
        for opt in names:
            set_option_hidden(opt, True)
        bot.reply_to(
            message,
            f"🙈 <b>{html.escape(', '.join(names))}</b> অপশন লুকানো (Hide) করা হয়েছে!\n"
            f"এখন থেকে এডমিন ছাড়া কেউ এটি দেখতে পারবে না।",
            parse_mode="HTML"
        )
        text, kb = build_hide_options_view()
        bot.send_message(message.chat.id, text, parse_mode="HTML", reply_markup=kb)

    elif step == "await_verify_chat_add":
        chat, error = resolve_chat_input(value)
        if error:
            bot.reply_to(message, error, parse_mode="HTML")
            return
        if not is_bot_admin_in_chat(chat.id):
            bot.reply_to(message, "❌ এই Group/Channel-এ বট Admin নেই। আগে বটকে Admin করুন, তারপর আবার Add করুন।")
            return
        username = getattr(chat, "username", None)
        public_link = f"https://t.me/{username}" if username else value
        items = load_verify_chats()
        if any(str(x.get("chat_id")) == str(chat.id) for x in items):
            bot.reply_to(message, "ℹ️ এই Group/Channel আগেই Verification list-এ আছে।")
            return
        items.append({"chat_id": chat.id, "title": chat.title or getattr(chat, "first_name", "Chat"), "username": username, "link": public_link})
        save_verify_chats(items)
        bot.reply_to(message, f"✅ <b>{html.escape(chat.title or getattr(chat, 'first_name', 'Chat'))}</b> Verification Group/Channel হিসেবে যোগ হয়েছে।", parse_mode="HTML")

@bot.message_handler(func=lambda msg: msg.text and msg.text.strip().lower() in ("📩 my otp", "my otp"))
def my_otp_export_handler(message):
    user = message.from_user
    impersonating = is_admin_impersonating(user.id)
    effective_uid = get_effective_user_id(user.id)

    if not impersonating:
        if is_user_blocked(effective_uid):
            bot.send_message(message.chat.id, "🚫 আপনি এই বটে ব্লক রয়েছেন।")
            return
        register_user(user)

    data = load_my_otp_data()
    records = data.get(str(effective_uid), [])

    if not records:
        if impersonating:
            bot.send_message(message.chat.id, f"📭 User ID <code>{effective_uid}</code>-এর এখনো কোনো ওটিপি রেকর্ড নেই।", parse_mode="HTML")
        else:
            bot.send_message(message.chat.id, "📭 আপনার এখনো কোনো ওটিপি রেকর্ড নেই।", parse_mode="HTML")
        return

    headers = ["SL", "Number", "OTP", "Option", "Service", "Time"]
    rows = []
    for idx, rec in enumerate(records, start=1):
        rows.append([
            idx,
            rec.get("number", ""),
            rec.get("otp", ""),
            rec.get("option", "-"),
            rec.get("service", "OTP"),
            rec.get("time", "")
        ])

    xlsx_bytes = build_xlsx_bytes(headers, rows)
    bio = io.BytesIO(xlsx_bytes)
    bio.name = f"my_otp_{effective_uid}.xlsx"

    delete_kb = types.InlineKeyboardMarkup()
    delete_kb.add(types.InlineKeyboardButton("🗑 My OTP Delete", callback_data=f"my_otp_delete:{effective_uid}"))

    caption_prefix = f"🕵️ <b>[User ID: {effective_uid}]</b>\n" if impersonating else ""
    bot.send_document(
        message.chat.id,
        bio,
        caption=f"{caption_prefix}📊 <b>My OTP Report</b>\nমোট ওটিপি: <b>{len(records)}</b> টি (সিরিয়ালে সাজানো)",
        parse_mode="HTML",
        reply_markup=delete_kb
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("my_otp_delete:"))
def my_otp_delete_callback(call):
    target_uid = call.data.split(":", 1)[1].strip()
    effective_uid = str(get_effective_user_id(call.from_user.id))

    if target_uid != effective_uid and not is_admin(call.from_user.id):
        bot.answer_callback_query(call.id, "❌ আপনি অন্যের ওটিপি ডিলিট করতে পারবেন না!", show_alert=True)
        return

    if not is_admin_impersonating(call.from_user.id) and is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি ব্লক আছেন!", show_alert=True)
        return

    clear_user_my_otp_data(target_uid)
    bot.answer_callback_query(call.id, "✅ আপনার My OTP ফাইল ডিলিট হয়ে গেছে!")

    try:
        bot.delete_message(call.message.chat.id, call.message.message_id)
    except Exception:
        try:
            bot.edit_message_caption(
                caption="🗑 <b>My OTP ফাইল ডিলিট করা হয়েছে।</b>",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            pass

    bot.send_message(
        call.message.chat.id,
        "✅ <b>আপনার আগের সব My OTP ফাইল ডিলিট হয়ে গেছে!</b>\n"
        "এখন থেকে আবার কাজ করলে নতুন করে ১ নম্বর সিরিয়াল থেকে শুরু হবে।",
        parse_mode="HTML"
    )


# ==================== [ মেম্বার Balance / Withdraw / রেফার হ্যান্ডলার ] ====================
@bot.message_handler(func=lambda msg: msg.text and msg.text.strip() in (BTN_BALANCE, "Balance", "💰 Balance"))
def member_balance_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not is_wallet_menu_enabled() and not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, "⚠️ ব্যালেন্স অপশন বর্তমানে বন্ধ আছে।")
        return
    if not impersonating:
        if is_user_blocked(effective_uid):
            return
        register_user(message.from_user)

    bal_paisa = get_user_balance_paisa(effective_uid)
    ref_info = get_user_ref_info(effective_uid)
    otp_count = get_user_stats().get(str(effective_uid), 0)
    _bal_kb = types.InlineKeyboardMarkup()
    _bal_kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_menu"))
    bot.send_message(
        message.chat.id,
        f"💰 <b>আপনার ব্যালেন্স বিবরণ</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"{fmt_balance_lines(bal_paisa)}\n"
        f"📩 <b>মোট কোড:</b> {to_bn_num(otp_count)} টি\n"
        f"👥 <b>মোট রেফার:</b> {to_bn_num(ref_info.get('count', 0))} জন\n"
        f"🎁 <b>রেফার আয়:</b> {fmt_amount_bn(ref_info.get('earned_paisa', 0), 'taka')}\n"
        f"💸 <b>মিনিমাম Withdraw:</b> {fmt_amount_bn(get_min_withdraw_paisa(), 'taka')}",
        parse_mode="HTML",
        reply_markup=_bal_kb
    )

@bot.message_handler(func=lambda msg: msg.text and msg.text.strip() in (BTN_REFER, "রেফার", "Refer"))
def member_refer_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not is_wallet_menu_enabled() and not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, "⚠️ রেফার অপশন বর্তমানে বন্ধ আছে।")
        return
    if not impersonating:
        if is_user_blocked(effective_uid):
            return
        register_user(message.from_user)

    uname = get_bot_username_safe()
    ref_link = f"https://t.me/{uname}?start=ref_{effective_uid}"
    ref_info = get_user_ref_info(effective_uid)
    join_p, join_u = get_referral_join_bonus()
    work_p, work_u = get_referral_work_bonus()

    kb = types.InlineKeyboardMarkup(row_width=1)
    kb.add(
        types.InlineKeyboardButton("📋 কপি (রেফার লিঙ্ক)", copy_text=types.CopyTextButton(text=ref_link)),
        types.InlineKeyboardButton("👥 রেফার লিস্ট দেখুন", callback_data="my_ref_list"),
        types.InlineKeyboardButton("📤 শেয়ার করুন", url=f"https://t.me/share/url?url={ref_link}"),
        types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_menu")
    )
    bot.send_message(
        message.chat.id,
        f"👥 <b>আপনার রেফার লিঙ্ক</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"<code>{ref_link}</code>\n\n"
        f"🎁 প্রতি জয়েন বোনাস: <b>{fmt_amount_bn(join_p, join_u)}</b>\n"
        f"💸 রেফারের প্রতি কাজে বোনাস: <b>{fmt_amount_bn(work_p, work_u)}</b>\n"
        f"👤 মোট রেফার: <b>{to_bn_num(ref_info.get('count', 0))} জন</b>\n"
        f"💰 মোট রেফার আয়: <b>{fmt_amount_bn(ref_info.get('earned_paisa', 0), 'taka')}</b>\n\n"
        f"<i>নিচের <b>কপি</b> বাটনে টাচ করলে লিঙ্ক সরাসরি কপি হয়ে যাবে।</i>",
        parse_mode="HTML",
        reply_markup=kb
    )

@bot.callback_query_handler(func=lambda call: call.data == "my_ref_list")
def my_ref_list_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)
    children, ref_data = get_referral_children_list(effective_uid)
    users_data = load_users_data()
    stats = get_user_stats()
    bot.answer_callback_query(call.id)
    if not children:
        _r_back = types.InlineKeyboardMarkup()
        _r_back.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_refer"))
        bot.send_message(
            call.message.chat.id,
            "👥 <b>আপনার রেফার লিস্ট</b>\n\nএখনো কেউ আপনার রেফার লিঙ্কে জয়েন করেনি। লিঙ্ক শেয়ার করে আয় শুরু করুন!",
            parse_mode="HTML",
            reply_markup=_r_back
        )
        return
    lines = [f"👥 <b>আপনার রেফার লিস্ট (মোট {to_bn_num(len(children))} জন)</b>\n━━━━━━━━━━━━━━━━"]
    for idx, cid in enumerate(children[:40], start=1):
        uinfo = users_data.get(str(cid), {})
        fname = html.escape(str(uinfo.get("first_name", f"User_{str(cid)[:4]}")))
        uname = uinfo.get("username", "N/A")
        uname_part = f" (@{html.escape(uname)})" if uname and uname != "N/A" else ""
        crec = ref_data.get(str(cid), {})
        verified_txt = "✅ গ্রুপ জয়েন" if crec.get("join_bonus_paid") else "⏳ জয়েন বাকি"
        otp_cnt = stats.get(str(cid), 0)
        lines.append(
            f"{to_bn_num(idx)}. <b>{fname}</b>{uname_part}\n"
            f"   ├ ID: <code>{cid}</code> · {verified_txt}\n"
            f"   └ মোট OTP: <b>{to_bn_num(otp_cnt)}</b> টি"
        )
    if len(children) > 40:
        lines.append(f"\n<i>... এবং আরও {to_bn_num(len(children) - 40)} জন</i>")
    _r_back = types.InlineKeyboardMarkup()
    _r_back.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_refer"))
    bot.send_message(call.message.chat.id, "\n".join(lines), parse_mode="HTML", reply_markup=_r_back)

@bot.message_handler(func=lambda msg: msg.text and msg.text.strip() in (BTN_WITHDRAW, "Withdraw", "💸 Withdraw"))
def member_withdraw_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not is_wallet_menu_enabled() and not is_admin(message.from_user.id):
        bot.send_message(message.chat.id, "⚠️ উইথড্র অপশন বর্তমানে বন্ধ আছে।")
        return
    if not impersonating:
        if is_user_blocked(effective_uid):
            return
        register_user(message.from_user)

    bal_paisa = get_user_balance_paisa(effective_uid)
    min_wd = get_min_withdraw_paisa()
    kb = types.InlineKeyboardMarkup(row_width=2)
    kb.add(
        types.InlineKeyboardButton("বিকাশ (bKash)", callback_data="wd_method:bKash"),
        types.InlineKeyboardButton("রকেট (Rocket)", callback_data="wd_method:Rocket"),
        types.InlineKeyboardButton("নগদ (Nagad)", callback_data="wd_method:Nagad"),
        types.InlineKeyboardButton("বাইনান্স (Binance)", callback_data="wd_method:Binance"),
    )
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_menu"))
    bot.send_message(
        message.chat.id,
        f"💸 <b>উইথড্র মেথড সিলেক্ট করুন</b>\n"
        f"━━━━━━━━━━━━━━━━\n"
        f"{fmt_balance_lines(bal_paisa)}\n"
        f"📌 সর্বনিম্ন উইথড্র: <b>{fmt_amount_bn(min_wd, 'taka')}</b>",
        parse_mode="HTML",
        reply_markup=kb
    )

@bot.callback_query_handler(func=lambda call: call.data.startswith("wd_method:"))
def wd_method_callback(call):
    method = call.data.split(":", 1)[1].strip()
    if method not in WITHDRAW_METHODS_MAP:
        bot.answer_callback_query(call.id, "❌ সঠিক মেথড নয়।", show_alert=True)
        return
    effective_uid = get_effective_user_id(call.from_user.id)
    bal_paisa = get_user_balance_paisa(effective_uid)
    min_wd = get_min_withdraw_paisa()
    if min_wd > 0 and bal_paisa < min_wd:
        bot.answer_callback_query(
            call.id,
            f"❌ সর্বনিম্ন উইথড্র {fmt_amount_bn(min_wd, 'taka')}! আপনার ব্যালেন্স এখনো কম।",
            show_alert=True
        )
        return
    user_states[call.from_user.id] = {"step": "wd_account", "method": method}
    bot.answer_callback_query(call.id)
    kb = types.InlineKeyboardMarkup()
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="wd_back_methods"))
    kb.add(types.InlineKeyboardButton("❌ বাতিল করুন", callback_data="wd_cancel"))
    prompt = "আপনার <b>বাইনান্স Pay ID / UID</b> লিখুন:" if method == "Binance" else f"আপনার <b>{WITHDRAW_METHODS_MAP[method]}</b> নাম্বার লিখুন:"
    bot.send_message(call.message.chat.id, prompt, parse_mode="HTML", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data == "wd_cancel")
def wd_cancel_callback(call):
    user_states.pop(call.from_user.id, None)
    bot.answer_callback_query(call.id, "বাতিল করা হয়েছে")
    bot.send_message(call.message.chat.id, "❌ উইথড্র বাতিল করা হয়েছে।", reply_markup=build_main_reply_markup(call.from_user.id))

@bot.callback_query_handler(func=lambda call: call.data in ("mem_back_menu", "mem_back_refer", "wd_back_methods"))
def member_back_callbacks(call):
    bot.answer_callback_query(call.id)
    if call.data == "mem_back_menu":
        user_states.pop(call.from_user.id, None)
        bot.send_message(
            call.message.chat.id,
            "🏠 <b>মেইন মেনুতে ফিরে এসেছেন।</b> নিচের বাটন থেকে যেকোনো অপশন সিলেক্ট করুন।",
            parse_mode="HTML",
            reply_markup=build_main_reply_markup(call.from_user.id)
        )
    elif call.data == "mem_back_refer":
        fake_msg = call.message
        fake_msg.from_user = call.from_user
        member_refer_handler(fake_msg)
    elif call.data == "wd_back_methods":
        user_states.pop(call.from_user.id, None)
        fake_msg = call.message
        fake_msg.from_user = call.from_user
        member_withdraw_handler(fake_msg)

@bot.message_handler(func=lambda msg: msg.from_user.id in user_states and user_states[msg.from_user.id].get("step") in ("wd_account", "wd_amount"))
def handle_withdraw_steps(message):
    st = user_states.get(message.from_user.id)
    if not st:
        return
    raw = (message.text or "").strip()
    if raw.lower() == "/cancel":
        user_states.pop(message.from_user.id, None)
        bot.reply_to(message, "❌ উইথড্র বাতিল করা হয়েছে।")
        return

    if st["step"] == "wd_account":
        if len(raw) < 5:
            bot.reply_to(message, "❌ সঠিক নাম্বার বা বাইনান্স Pay ID লিখুন:")
            return
        user_states[message.from_user.id] = {"step": "wd_amount", "method": st["method"], "account": raw}
        min_wd = get_min_withdraw_paisa()
        bot.reply_to(
            message,
            f"💵 কত <b>টাকা</b> উইথড্র করবেন লিখুন (সর্বনিম্ন {fmt_amount_bn(min_wd, 'taka')}):",
            parse_mode="HTML"
        )
        return

    if st["step"] == "wd_amount":
        try:
            taka = parse_number_input(raw)
            assert taka > 0
        except Exception:
            bot.reply_to(message, "❌ সঠিক সংখ্যায় টাকার পরিমাণ লিখুন:")
            return
        amount_paisa = int(round(taka * 100))
        min_wd = get_min_withdraw_paisa()
        if min_wd > 0 and amount_paisa < min_wd:
            bot.reply_to(message, f"❌ সর্বনিম্ন উইথড্র {fmt_amount_bn(min_wd, 'taka')}। এর নিচে Withdraw দেওয়া যাবে না। আবার লিখুন:")
            return
        bal = get_user_balance_paisa(message.from_user.id)
        if amount_paisa > bal:
            user_states.pop(message.from_user.id, None)
            bot.reply_to(message, "❌ আপনার ব্যালেন্স পর্যাপ্ত নয়!")
            return

        user_states.pop(message.from_user.id, None)
        add_user_balance_paisa(message.from_user.id, -amount_paisa)
        rec = create_withdraw_request(
            message.from_user.id,
            message.from_user.first_name or "User",
            st["method"],
            st["account"],
            amount_paisa
        )
        bot.send_message(
            message.chat.id,
            f"✅ <b>উইথড্র রিকোয়েস্ট পাঠানো হয়েছে!</b>\n"
            f"আইডি: <code>#{rec['id']}</code>\n"
            f"মেথড: {WITHDRAW_METHODS_MAP.get(rec['method'], rec['method'])}\n"
            f"একাউন্ট/ID: <code>{html.escape(rec['account'])}</code>\n"
            f"পরিমাণ: <b>{fmt_amount_bn(amount_paisa, 'taka')}</b> (<code>${rec['usd_amount']:.4f}</code>)\n"
            f"এডমিন অনুমোদন করলে টাকা পেয়ে যাবেন।",
            parse_mode="HTML",
            reply_markup=build_main_reply_markup(message.from_user.id)
        )
        adm_kb = types.InlineKeyboardMarkup(row_width=2)
        adm_kb.add(
            types.InlineKeyboardButton("✅ Approve", callback_data=f"admin_wd_ok:{rec['id']}"),
            types.InlineKeyboardButton("❌ Reject (Refund)", callback_data=f"admin_wd_no:{rec['id']}")
        )
        for aid in ADMIN_IDS:
            try:
                bot.send_message(
                    int(aid),
                    f"📥 <b>নতুন উইথড্র রিকোয়েস্ট #{rec['id']}</b>\n"
                    f"👤 ইউজার: {html.escape(rec['user_name'])} (<code>{rec['user_id']}</code>)\n"
                    f"💳 মেথড: {WITHDRAW_METHODS_MAP.get(rec['method'], rec['method'])}\n"
                    f"📱 একাউন্ট/ID: <code>{html.escape(rec['account'])}</code>\n"
                    f"💰 পরিমাণ: <b>{fmt_amount_bn(amount_paisa, 'taka')}</b> (<code>${rec['usd_amount']:.4f}</code>)",
                    parse_mode="HTML",
                    reply_markup=adm_kb
                )
            except Exception:
                pass
# =============================================================================================

@bot.message_handler(func=lambda msg: msg.text == "🆘 Support")
def support_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not impersonating and is_user_blocked(effective_uid):
        bot.send_message(message.chat.id, "🚫 আপনি এই বটে ব্লক রয়েছেন।")
        return
    supports = load_support_ids()
    if not supports:
        bot.send_message(message.chat.id, "🆘 বর্তমানে কোনো Support ID যুক্ত করা হয়নি।")
        return
    kb = types.InlineKeyboardMarkup()
    for username in supports:
        kb.add(types.InlineKeyboardButton(f"🆘 {username}", url=f"https://t.me/{username.lstrip('@')}"))
    bot.send_message(message.chat.id, "🆘 <b>Support</b>\n\nনিচের Support ID-তে যোগাযোগ করুন:", parse_mode="HTML", reply_markup=kb)

@bot.message_handler(commands=['unblockall'])
def unblock_all_cmd(message):
    global _blocked_cache, _blocked_mtime
    if not is_admin(message.from_user.id):
        return
    with BLOCKED_LOCK:
        tmp_file = f"{BLOCKED_FILE}.tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump([], f, indent=4)
        os.replace(tmp_file, BLOCKED_FILE)
        _blocked_cache = set()
        try:
            _blocked_mtime = os.path.getmtime(BLOCKED_FILE)
        except Exception:
            _blocked_mtime = None
    bot.reply_to(message, "✅ সকল ব্লকড ইউজার আনব্লক করা হয়েছে।")

@bot.message_handler(func=lambda msg: msg.text == "🏆 Leaderboard")
def show_leaderboard_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not impersonating:
        if is_user_blocked(effective_uid):
            return
        register_user(message.from_user)

    stats = get_user_stats()
    users = load_users_data()
    lb_limit = get_lb_limit()

    if not stats:
        bot.send_message(message.chat.id, "🏆 <b>Leaderboard</b>\n\nএখনো কোনো ওটিপি ডেটা রেজিষ্টার হয়নি।", parse_mode="HTML")
        return

    sorted_stats = sorted(stats.items(), key=lambda x: x[1], reverse=True)[:lb_limit]

    lb_text = f"🏆 <b>Top {len(sorted_stats)} Worker Leaderboard</b> 🏆\n\n"
    medals = ["🥇", "🥈", "🥉"]
    now = time.time()

    for idx, (uid, otp_count) in enumerate(sorted_stats, start=1):
        uinfo = users.get(str(uid), {})
        raw_name = uinfo.get("first_name", "")

        if not raw_name or raw_name.startswith("User_"):
            try:
                chat_member = bot.get_chat(int(uid))
                if chat_member and chat_member.first_name:
                    raw_name = chat_member.first_name
                    users[str(uid)] = {
                        "id": int(uid),
                        "first_name": raw_name,
                        "username": chat_member.username or "N/A",
                        "joined_at": uinfo.get("joined_at", now)
                    }
                    with open(USERS_FILE, "w", encoding="utf-8") as f:
                        json.dump(users, f, indent=4, ensure_ascii=False)
            except Exception:
                pass

        if not raw_name:
            raw_name = f"User_{str(uid)[:4]}"

        clean_name = html.escape(raw_name)
        joined_at = uinfo.get("joined_at", now)
        hours_active = max(1, int((now - joined_at) / 3600))

        prefix = medals[idx-1] if idx <= 3 else "🏅"

        lb_text += f"{prefix}  <b>{clean_name}</b>\n"
        lb_text += f"├ 🆔  <b>ID:</b> <code>{uid}</code>\n"
        lb_text += f"├ 📩  <b>OTP Success:</b> <code>{otp_count}</code> টি\n"
        lb_text += f"└ ⏱  <b>Active Time:</b> <code>{hours_active}</code> Hours\n\n"

    bot.send_message(message.chat.id, lb_text, parse_mode="HTML")

@bot.message_handler(func=lambda msg: msg.text == "📚 Method")
def show_method_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)
    if not impersonating and is_user_blocked(effective_uid):
        return
    method_content = get_method_text()
    bot.send_message(message.chat.id, f"📚 <b>Latest Working Method:</b>\n\n{html.escape(method_content)}", parse_mode="HTML")

@bot.message_handler(func=lambda msg: msg.from_user.id in admin_states and admin_states[msg.from_user.id].get("step") == "await_broadcast", content_types=['text', 'photo', 'video', 'voice'])
def handle_broadcast_send(message):
    if not is_admin(message.from_user.id):
        return
    del admin_states[message.from_user.id]

    users = load_users_data()
    success = 0
    fail = 0

    bot.send_message(message.chat.id, f"⏳ <b>{len(users)}</b> জন ইউজারের কাছে Broadcast পাঠানো শুরু হয়েছে...", parse_mode="HTML")

    for uid in users.keys():
        try:
            bot.copy_message(chat_id=uid, from_chat_id=message.chat.id, message_id=message.message_id)
            success += 1
            time.sleep(0.05)
        except Exception:
            fail += 1

    bot.send_message(message.chat.id, f"✅ <b>Broadcast সম্পূর্ণ হয়েছে!</b>\n\n🟢 সফল: {success}\n🔴 ব্যর্থ: {fail}", parse_mode="HTML")

@bot.callback_query_handler(func=lambda call: call.data.startswith("user_cancel_req:"))
def user_cancel_req_callback(call):
    req_id = call.data.split(":", 1)[1].strip()
    effective_uid = get_effective_user_id(call.from_user.id)
    reqs = load_file_requests()
    req = reqs.get(req_id)
    if not req or str(req.get("user_id")) != str(effective_uid) or req.get("status") != "pending":
        bot.answer_callback_query(call.id, "⚠️ রিকোয়েস্টটি ইতিমধ্যেই প্রসেস হয়ে গেছে।", show_alert=True)
        return

    update_file_request(req_id, status="cancelled", resolved_at=time.strftime("%Y-%m-%d %H:%M:%S"))
    bot.answer_callback_query(call.id, "✅ রিকোয়েস্ট বাতিল হয়েছে")
    try:
        bot.edit_message_text(
            "❌ আপনার ফাইল রিকোয়েস্টটি বাতিল করা হয়েছে।",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id
        )
    except Exception:
        pass
    for aid_str, mid in req.get("admin_msgs", {}).items():
        try:
            bot.edit_message_text(
                f"🚫 ইউজার <code>{effective_uid}</code> নিজেই রিকোয়েস্ট বাতিল করেছেন।",
                chat_id=int(aid_str),
                message_id=int(mid),
                parse_mode="HTML"
            )
        except Exception:
            pass

@bot.message_handler(func=lambda msg: msg.text == "📱 Get Number")
def show_platforms_handler(message):
    impersonating = is_admin_impersonating(message.from_user.id)
    effective_uid = get_effective_user_id(message.from_user.id)

    if is_user_blocked(effective_uid):
        bot.send_message(message.chat.id, "🚫 <b>আপনি এই বটে ব্লক হয়েছেন। কাজ করতে পারবেন না।</b>", parse_mode="HTML")
        return

    verified, reason = is_user_verified(effective_uid)
    if not verified:
        bot.send_message(message.chat.id, verification_message(reason), parse_mode="HTML", reply_markup=verification_markup())
        return

    is_pure_admin = is_admin(message.from_user.id) and not impersonating
    auto_mode = is_auto_file_mode()
    platforms = get_available_platforms(include_hidden=(True if auto_mode else is_pure_admin))
    if not platforms:
        bot.send_message(message.chat.id, "❌ বর্তমানে কোনো প্ল্যাটফর্মে নম্বর খালি নেই।")
        return

    # ── Auto File Mode চালু থাকলে সরাসরি ফাইল রিকোয়েস্ট অ্যাডমিনদের কাছে যাবে ──
    if auto_mode:
        existing_req_id, _ = get_pending_request_for_user(effective_uid)
        if existing_req_id:
            cancel_kb = types.InlineKeyboardMarkup()
            cancel_kb.add(types.InlineKeyboardButton("❌ Cancel Request", callback_data=f"user_cancel_req:{existing_req_id}"[:64]))
            bot.send_message(
                message.chat.id,
                "⏳ আপনার একটি ফাইল রিকোয়েস্ট ইতিমধ্যেই অ্যাডমিনের কাছে পেন্ডিং আছে।\nঅ্যাডমিন একসেপ্ট করলে ফাইল পেয়ে যাবেন।",
                reply_markup=cancel_kb
            )
            return

        req_id, _ = create_file_request(effective_uid)
        users = load_users_data()
        uinfo = users.get(str(effective_uid), {})
        fname = uinfo.get("first_name", "")
        uname = uinfo.get("username", "N/A")
        if not fname:
            if not impersonating:
                register_user(message.from_user)
                fname = message.from_user.first_name or f"User_{str(effective_uid)[:4]}"
                uname = message.from_user.username or "N/A"
            else:
                try:
                    chat_member = bot.get_chat(effective_uid)
                    fname = getattr(chat_member, "first_name", "") or f"User_{str(effective_uid)[:4]}"
                    uname = getattr(chat_member, "username", None) or "N/A"
                except Exception:
                    fname = f"User_{str(effective_uid)[:4]}"

        uname_str = f"@{uname}" if uname and uname != "N/A" else "নাই"
        total_avail = sum(p["count"] for p in platforms)
        req_text = (
            f"📥 <b>নতুন নাম্বার ফাইল রিকোয়েস্ট!</b>\n\n"
            f"👤 <b>Name:</b> {html.escape(fname)}\n"
            f"🆔 <b>User ID:</b> <code>{effective_uid}</code>\n"
            f"🏷️ <b>Username:</b> {html.escape(uname_str)}\n"
            f"📦 <b>মোট খালি নম্বর:</b> {total_avail} টি\n"
            f"🕒 <b>সময়:</b> {time.strftime('%Y-%m-%d %H:%M:%S')}"
        )
        req_kb = types.InlineKeyboardMarkup()
        req_kb.row(
            types.InlineKeyboardButton("✅ Accept", callback_data=f"admin_req_accept:{req_id}"[:64]),
            types.InlineKeyboardButton("❌ Reject", callback_data=f"admin_req_reject:{req_id}"[:64])
        )
        admin_msgs = {}
        for aid in ADMIN_IDS:
            try:
                sent = bot.send_message(aid, req_text, parse_mode="HTML", reply_markup=req_kb)
                admin_msgs[str(aid)] = sent.message_id
            except Exception:
                pass
        update_file_request(req_id, admin_msgs=admin_msgs)

        cancel_kb = types.InlineKeyboardMarkup()
        cancel_kb.add(types.InlineKeyboardButton("❌ Cancel Request", callback_data=f"user_cancel_req:{req_id}"[:64]))
        bot.send_message(
            message.chat.id,
            "📩 <b>আপনার নাম্বার ফাইলের রিকোয়েস্ট অ্যাডমিনের কাছে পাঠানো হয়েছে!</b>\n\n"
            "⏳ <i>অ্যাডমিন একসেপ্ট করলে যতগুলো নম্বর দেওয়া হবে তার ফাইল সরাসরি আপনার ইনবক্সে চলে আসবে।</i>",
            parse_mode="HTML",
            reply_markup=cancel_kb
        )
        return

    # ── Auto File Mode বন্ধ থাকলে: প্রথমে সার্ভিস গ্রুপ (Facebook, Instagram, WhatsApp...) ──
    notify_referrer_join_bonus(effective_uid, message.from_user.first_name or "User")
    keyboard, svc_groups = _build_service_groups_keyboard(platforms)
    bot.send_message(
        message.chat.id,
        "📱 <b>Select a service below:</b>",
        parse_mode="HTML",
        reply_markup=keyboard
    )

def _build_service_groups_keyboard(platforms):
    """প্ল্যাটফর্মগুলোকে সার্ভিস অনুযায়ী গ্রুপ করে (Facebook1..25 -> 📘 Facebook (108,114))।"""
    groups = {}
    for plat in platforms:
        gname, gemoji = _get_platform_service_group(plat["name"])
        if gname not in groups:
            groups[gname] = {"emoji": gemoji, "count": 0, "items": []}
        groups[gname]["count"] += int(plat.get("count", 0) or 0)
        groups[gname]["items"].append(plat)

    kb = types.InlineKeyboardMarkup(row_width=1)
    for gname in sorted(groups.keys(), key=lambda k: (-groups[k]["count"], _natural_sort_key(k))):
        info = groups[gname]
        count_fmt = f"{info['count']:,}"
        kb.add(types.InlineKeyboardButton(
            f"{info['emoji']} {gname} ({count_fmt})",
            callback_data=f"svcgrp:{gname}"[:64]
        ))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="mem_back_menu"))
    return kb, groups

def _build_sub_options_keyboard(group_name, platforms):
    """একটি সার্ভিস গ্রুপের ভেতরের সব অপশন সিরিয়ালে দেখায় (🇮🇹 Facebook1- ১০ পয়সা, 🇮🇹 Facebook2, ...)"""
    items = [p for p in platforms if _get_platform_service_group(p["name"])[0] == group_name]
    items.sort(key=lambda p: _natural_sort_key(p["name"]))
    kb = types.InlineKeyboardMarkup(row_width=1)
    for plat in items:
        prefix = "🙈 " if is_option_hidden(plat["name"]) else ""
        rate_suffix = get_option_button_suffix(plat["name"])
        count_fmt = f"{int(plat.get('count', 0) or 0):,}"
        btn_text = f"{prefix}{plat['name']}{rate_suffix} ({count_fmt})"
        kb.add(types.InlineKeyboardButton(btn_text, callback_data=f"plat:{plat['name']}"[:64]))
    kb.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data="svcgrp_back"))
    return kb, items

@bot.callback_query_handler(func=lambda call: call.data == "svcgrp_back")
def service_group_back_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)
    is_pure_admin = is_admin(call.from_user.id) and not is_admin_impersonating(call.from_user.id)
    platforms = get_available_platforms(include_hidden=is_pure_admin)
    if not platforms:
        bot.answer_callback_query(call.id, "❌ কোনো নম্বর খালি নেই!", show_alert=True)
        return
    kb, _ = _build_service_groups_keyboard(platforms)
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text(
            "📱 <b>Select a service below:</b>",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            parse_mode="HTML",
            reply_markup=kb
        )
    except Exception:
        bot.send_message(call.message.chat.id, "📱 <b>Select a service below:</b>", parse_mode="HTML", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data.startswith("svcgrp:"))
def select_service_group_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)
    if is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি ব্লক আছেন!", show_alert=True)
        return
    verified, reason = is_user_verified(effective_uid)
    if not verified:
        bot.answer_callback_query(call.id, "❌ আগে সবগুলোতে Join করুন!", show_alert=True)
        try:
            bot.send_message(call.message.chat.id, verification_message(reason), parse_mode="HTML", reply_markup=verification_markup())
        except Exception:
            pass
        return
    notify_referrer_join_bonus(effective_uid, call.from_user.first_name or "User")
    group_name = call.data.split("svcgrp:", 1)[1].strip()
    is_pure_admin = is_admin(call.from_user.id) and not is_admin_impersonating(call.from_user.id)
    platforms = get_available_platforms(include_hidden=is_pure_admin)
    kb, items = _build_sub_options_keyboard(group_name, platforms)
    if not items:
        bot.answer_callback_query(call.id, f"❌ {group_name} অপশনে বর্তমানে কোনো নম্বর নেই!", show_alert=True)
        return
    emoji = _get_platform_service_group(group_name)[1]
    bot.answer_callback_query(call.id)
    try:
        bot.edit_message_text(
            f"{emoji} <b>{html.escape(group_name)}</b> — অপশন সিলেক্ট করুন:",
            chat_id=call.message.chat.id,
            message_id=call.message.message_id,
            parse_mode="HTML",
            reply_markup=kb
        )
    except Exception:
        bot.send_message(call.message.chat.id, f"{emoji} <b>{html.escape(group_name)}</b> — অপশন সিলেক্ট করুন:", parse_mode="HTML", reply_markup=kb)

@bot.callback_query_handler(func=lambda call: call.data.startswith("plat:"))
def select_platform_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)

    if is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি ব্লক আছেন!", show_alert=True)
        return

    verified, reason = is_user_verified(effective_uid)
    if not verified:
        bot.answer_callback_query(call.id, "❌ আগে সবগুলোতে Join করুন!", show_alert=True)
        try:
            bot.send_message(call.message.chat.id, verification_message(reason), parse_mode="HTML", reply_markup=verification_markup())
        except Exception:
            pass
        return

    platform_name = call.data.split("plat:")[1]
    is_pure_admin = is_admin(call.from_user.id) and not is_admin_impersonating(call.from_user.id)
    if is_option_hidden(platform_name) and not is_pure_admin:
        bot.answer_callback_query(call.id, "❌ এই অপশনটি বর্তমানে লুকানো আছে!", show_alert=True)
        return

    c_map = get_available_countries_in_platform(platform_name)

    if not c_map:
        bot.answer_callback_query(call.id, f"❌ {platform_name} প্ল্যাটফর্মে কোনো নম্বর নেই!", show_alert=True)
        return

    keyboard = types.InlineKeyboardMarkup()
    buttons = []

    for c_name, data in sorted(c_map.items(), key=lambda x: x[1]["count"], reverse=True):
        btn_txt = f"{data['flag']} {c_name} ({data['count']})"
        buttons.append(types.InlineKeyboardButton(btn_txt, callback_data=f"get_c_num:{platform_name}:{c_name}"[:64]))

    for i in range(0, len(buttons), 2):
        keyboard.row(*buttons[i:i+2])

    _grp_name, _grp_logo = _get_platform_service_group(platform_name)
    keyboard.add(types.InlineKeyboardButton("🔙 ফিরে যান", callback_data=f"svcgrp:{_grp_name}"[:64]))
    text = f"{_grp_logo} <b>{html.escape(platform_name)}</b> এর জন্য দেশ নির্বাচন করুন:"
    bot.edit_message_text(text, chat_id=call.message.chat.id, message_id=call.message.message_id, parse_mode="HTML", reply_markup=keyboard)

@bot.callback_query_handler(func=lambda call: call.data.startswith("get_c_num:"))
def get_country_number_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)

    if is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি ব্লক আছেন!", show_alert=True)
        return

    verified, reason = is_user_verified(effective_uid)
    if not verified:
        bot.answer_callback_query(call.id, "❌ আগে সবগুলোতে Join করুন!", show_alert=True)
        try:
            bot.send_message(call.message.chat.id, verification_message(reason), parse_mode="HTML", reply_markup=verification_markup())
        except Exception:
            pass
        return

    parts = call.data.split(":")
    platform_name = parts[1]
    country_name = parts[2]

    is_pure_admin = is_admin(call.from_user.id) and not is_admin_impersonating(call.from_user.id)
    if is_option_hidden(platform_name) and not is_pure_admin:
        bot.answer_callback_query(call.id, "❌ এই অপশনটি বর্তমানে লুকানো আছে!", show_alert=True)
        return

    bot.answer_callback_query(call.id, f"{country_name} এর নম্বর নেওয়া হচ্ছে...")
    give_number_to_user(call.message.chat.id, platform_name, country_name, call.message.message_id, target_user_id=effective_uid)

@bot.callback_query_handler(func=lambda call: call.data.startswith("change_num:"))
def change_number_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)

    if is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি স্প্যামিংয়ের জন্য ব্লক হয়েছেন!", show_alert=True)
        try:
            bot.edit_message_text(
                "🚫 <b>আপনি স্প্যামিং করার কারণে এই বটে ব্লক হয়েছেন।</b>",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            pass
        return

    verified, reason = is_user_verified(effective_uid)
    if not verified:
        bot.answer_callback_query(call.id, "❌ আগে Verify করুন!", show_alert=True)
        return

    parts = call.data.split(":")
    platform_name = parts[1]
    c_target = parts[2] if len(parts) > 2 and parts[2] != "all" else None

    is_pure_admin = is_admin(call.from_user.id) and not is_admin_impersonating(call.from_user.id)
    if is_option_hidden(platform_name) and not is_pure_admin:
        bot.answer_callback_query(call.id, "❌ এই অপশনটি বর্তমানে লুকানো আছে!", show_alert=True)
        return

    allowed = check_and_track_change(effective_uid)
    if not allowed:
        bot.answer_callback_query(call.id, "❌ লিমিটের বেশি চেঞ্জ করার কারণে আপনাকে ব্লক করা হয়েছে!", show_alert=True)
        try:
            bot.edit_message_text(
                "🚫 <b>আপনি মিনিটে অতিরিক্ত চেঞ্জ নম্বর চাপায় আপনাকে অটোমেটিক ব্লক করে দেওয়া হয়েছে।</b>",
                chat_id=call.message.chat.id,
                message_id=call.message.message_id,
                parse_mode="HTML"
            )
        except Exception:
            pass
        return

    bot.answer_callback_query(call.id, "নতুন নম্বর নেওয়া হচ্ছে...")
    give_number_to_user(call.message.chat.id, platform_name, c_target, call.message.message_id, target_user_id=effective_uid)

@bot.callback_query_handler(func=lambda call: call.data == "verify_access")
def verify_access_callback(call):
    effective_uid = get_effective_user_id(call.from_user.id)
    if is_user_blocked(effective_uid):
        bot.answer_callback_query(call.id, "🚫 আপনি ব্লক আছেন!", show_alert=True)
        return
    ok, reason = is_user_verified(effective_uid)
    if ok:
        notify_referrer_join_bonus(effective_uid, call.from_user.first_name or "User")
        bot.answer_callback_query(call.id, "✅ সবগুলো Join করা হয়েছে!", show_alert=True)
        bot.send_message(call.message.chat.id, "✅ সবগুলো Group/Channel-এ Join করা হয়েছে।\nএখন 📱 <b>Get Number</b> চাপুন।", parse_mode="HTML")
    else:
        bot.answer_callback_query(call.id, "❌ আগে সবগুলোতে Join করুন!", show_alert=True)
        bot.send_message(call.message.chat.id, verification_message(reason), parse_mode="HTML", reply_markup=verification_markup())

@bot.message_handler(content_types=['document'])
def handle_document(message):
    if not is_admin(message.from_user.id):
        return

    doc = message.document
    orig_filename = os.path.basename((doc.file_name or "").strip()) or f"numbers_{int(time.time())}.txt"

    # Upload Data মেনু থেকে নির্দিষ্ট ফাইল সিলেক্ট করা থাকলে:
    # আগের ওই ফাইলের সব ডাটা অটো মুছে নতুন ফাইলের ডাটা সেভ হবে।
    st = admin_states.get(message.from_user.id)
    if st and st.get("step") == "await_upload_data_file" and st.get("target_file"):
        target_file = st["target_file"]
        try:
            file_info = bot.get_file(doc.file_id)
            downloaded_file = bot.download_file(file_info.file_path)
            ok, result = _replace_data_file_atomic(target_file, downloaded_file)
            if not ok:
                retry_kb = types.InlineKeyboardMarkup()
                retry_kb.add(types.InlineKeyboardButton("❌ বাতিল করুন", callback_data="admin_upload_cancel"))
                bot.reply_to(
                    message,
                    f"❌ {result}\n\nসঠিক <code>{html.escape(target_file)}</code> ফাইল আবার পাঠান অথবা বাতিল করুন।",
                    parse_mode="HTML",
                    reply_markup=retry_kb
                )
                return
            admin_states.pop(message.from_user.id, None)
            old_cnt = result["old_count"]
            old_txt = f"{old_cnt} টি" if old_cnt is not None else "আগে ছিল না"
            done_kb = types.InlineKeyboardMarkup(row_width=2)
            done_kb.add(
                types.InlineKeyboardButton("📤 আরও ফাইল আপলোড", callback_data="admin_upload_data"),
                types.InlineKeyboardButton("🔙 Admin Panel", callback_data="admin_back_panel")
            )
            bot.reply_to(
                message,
                f"✅ <b>{html.escape(target_file)} সফলভাবে আপডেট হয়েছে!</b>\n\n"
                f"📥 আপলোডকৃত ফাইল: <code>{html.escape(orig_filename)}</code>\n"
                f"🗑 আগের ডাটা মুছেছে: <b>{old_txt}</b>\n"
                f"💾 নতুন ডাটা সেভ হয়েছে: <b>{result['new_count']} টি</b> ({result['size_bytes']} বাইট)",
                parse_mode="HTML",
                reply_markup=done_kb
            )
            return
        except Exception as e:
            bot.reply_to(message, f"❌ Data Upload Error: {html.escape(str(e))}", parse_mode="HTML")
            return

    if orig_filename.lower().endswith('.json'):
        if orig_filename not in DATA_BACKUP_FILES:
            bot.reply_to(
                message,
                "⚠️ এই JSON ফাইলটি সরাসরি আপলোড করার তালিকায় নেই।\n"
                "দয়া করে Admin Panel-এর <b>📤 Upload Data</b> অপশন ব্যবহার করে সঠিক ফাইলটি সিলেক্ট করুন।",
                parse_mode="HTML"
            )
            return
        try:
            file_info = bot.get_file(doc.file_id)
            downloaded_file = bot.download_file(file_info.file_path)
            ok, result = _replace_data_file_atomic(orig_filename, downloaded_file)
            if not ok:
                bot.reply_to(message, f"❌ {result}", parse_mode="HTML")
                return
            bot.reply_to(
                message,
                f"✅ <b>{html.escape(orig_filename)}</b> ডাটাবেজ ফাইল আপডেট হয়েছে!\n"
                f"💾 নতুন ডাটা সেভ হয়েছে: <b>{result['new_count']} টি</b> ({result['size_bytes']} বাইট)",
                parse_mode="HTML"
            )
            return
        except Exception as e:
            bot.reply_to(message, f"❌ Data Upload Error: {html.escape(str(e))}", parse_mode="HTML")
            return

    if not orig_filename.lower().endswith('.txt'):
        bot.reply_to(message, "❌ শুধু `.txt` বা `.json` ফাইল পাঠাতে হবে।")
        return

    try:
        file_info = bot.get_file(doc.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        content = downloaded_file.decode('utf-8-sig', errors='ignore')

        raw_lines = [line.strip() for line in content.splitlines() if line.strip()]
        if not raw_lines:
            bot.reply_to(message, "❌ ফাইলের মধ্যে কোনো নম্বর পাওয়া যায়নি।")
            return

        # Immutable snapshot + O(1) suffix lookup: ছোট বা বড় যেকোনো ফাইলে কখনোই Set changed size error আসবে না
        otp_exact, otp_suffix8 = get_otp_received_lookup()

        clean_numbers = []
        skipped_count = 0

        for line in raw_lines:
            norm_num = normalize_phone(line)

            is_otp_used = False
            if norm_num:
                if norm_num in otp_exact:
                    is_otp_used = True
                elif len(norm_num) >= 8 and norm_num[-8:] in otp_suffix8:
                    is_otp_used = True

            if is_otp_used:
                skipped_count += 1
            else:
                clean_numbers.append(line.replace("+", "").strip())

        if not clean_numbers:
            bot.reply_to(
                message,
                f"⚠️ <b>ফাইলের সবগুলো নম্বরেই আগে ওটিপি এসে গেছে!</b>\n\n"
                f"মোট নম্বর ছিল: {len(raw_lines)} টি\n"
                f"ওটিপি আসায় বাদ পড়েছে: {skipped_count} টি",
                parse_mode="HTML"
            )
            return

        clean_filename = re.sub(r'[^a-zA-Z0-9_.-]', '_', orig_filename)
        if not clean_filename.lower().endswith('.txt'):
            clean_filename += '.txt'
        admin_states[message.from_user.id] = {
            "step": "await_platform",
            "file_name": clean_filename,
            "numbers": clean_numbers
        }

        markup = types.InlineKeyboardMarkup()
        markup.add(types.InlineKeyboardButton("🔄 Reset", callback_data="reset_state"))

        bot.send_message(
            message.chat.id,
            f"📥 <b>{html.escape(clean_filename)}</b> গ্রহণ করা হয়েছে।\n\n"
            f"📊 <b>ফিল্টারিং সামারি:</b>\n"
            f"├ 📄 ফাইলে মোট নম্বর ছিল: <b>{len(raw_lines)}</b> টি\n"
            f"├ ❌ আগে ওটিপি আসায় বাদ পড়েছে: <b>{skipped_count}</b> টি\n"
            f"└ ✅ নতুন যোগ হবে: <b>{len(clean_numbers)}</b> টি\n\n"
            f"📱 এখন Platform name লিখুন (যেমন: WhatsApp, Facebook, Telegram):",
            parse_mode="HTML",
            reply_markup=markup
        )
    except Exception as e:
        bot.reply_to(message, f"❌ Error: {e}")

@bot.callback_query_handler(func=lambda call: call.data == "reset_state")
def reset_callback(call):
    admin_states.pop(call.from_user.id, None)
    bot.answer_callback_query(call.id, "Process Off করা হয়েছে")
    bot.send_message(call.message.chat.id, "🔄 <i>Process off হয়ে গেছে</i>", parse_mode="HTML")

@bot.message_handler(func=lambda msg: msg.from_user.id in admin_states and admin_states[msg.from_user.id].get("step") == "await_platform")
def handle_platform_input(message):
    global _numbers_dir_index, _numbers_dir_index_at
    raw_platform = (message.text or "").strip()
    platform = re.sub(r'[\\/:*?"<>|]+', '_', raw_platform).strip().strip(".")
    if not platform:
        bot.reply_to(message, "❌ সঠিক Platform name লিখুন (যেমন: WhatsApp, Facebook, Telegram)।")
        return

    state = admin_states.pop(message.from_user.id, None)
    if not state:
        return
    file_name = state["file_name"]
    numbers = state["numbers"]

    with NUMBERS_POOL_LOCK:
        plat_dir = os.path.join(NUMBERS_DIR, platform)
        os.makedirs(plat_dir, exist_ok=True)

        save_path = os.path.join(plat_dir, file_name)
        with open(save_path, "a", encoding="utf-8") as f:
            f.write("\n".join(numbers) + "\n")

    save_phone_platforms_bulk(numbers, platform)
    _numbers_dir_index = None
    _numbers_dir_index_at = 0.0

    country_counts = {}
    for num in numbers:
        flag, country_name = get_country_info(num)
        key = f"{flag} {country_name}"
        country_counts[key] = country_counts.get(key, 0) + 1

    sorted_countries = [f"{k}: {count}" for k, count in sorted(country_counts.items(), key=lambda x: x[1], reverse=True)]
    file_title = file_name.replace(".txt", "")

    header_text = (
        f"✅ <b>{html.escape(platform)}</b> ➔ <b>{html.escape(file_name)}</b> — <b>{len(numbers)}</b> টি add হয়েছে\n\n"
        f"📊 <b>{html.escape(platform)} pool ({html.escape(file_title)}):</b>\n{len(numbers)}\n\n"
        f"<b>Country breakdown:</b>\n"
    )

    if len(header_text) + sum(len(x) + 1 for x in sorted_countries) <= 3950:
        bot.send_message(message.chat.id, header_text + "\n".join(sorted_countries), parse_mode="HTML")
    else:
        chunk = header_text
        for line in sorted_countries:
            if len(chunk) + len(line) + 1 > 3950:
                bot.send_message(message.chat.id, chunk, parse_mode="HTML")
                chunk = line
            else:
                chunk = (chunk + "\n" + line) if chunk != header_text else (chunk + line)
        if chunk:
            bot.send_message(message.chat.id, chunk, parse_mode="HTML")

def _build_phone_owner_index(assignments_dict):
    exact_map = {}
    suffix_map = {}
    for user_id, assigned_phones in assignments_dict.items():
        uid_str = str(user_id)
        if isinstance(assigned_phones, str):
            assigned_phones = [assigned_phones]
        if not isinstance(assigned_phones, list):
            continue
        for assigned_phone in assigned_phones:
            clean_assigned = normalize_phone(assigned_phone)
            if not clean_assigned:
                continue
            owners = exact_map.setdefault(clean_assigned, [])
            if uid_str not in owners:
                owners.append(uid_str)
            if len(clean_assigned) >= 8:
                suf8 = clean_assigned[-8:]
                s_list = suffix_map.setdefault(suf8, [])
                s_list.append((clean_assigned, uid_str))
    return exact_map, suffix_map

def _get_indexed_owners(assignments_dict, is_file_assign=False):
    global _assign_phone_index, _assign_index_ref, _file_assign_phone_index, _file_assign_index_ref
    with _index_build_lock:
        if is_file_assign:
            if _file_assign_index_ref is assignments_dict and _file_assign_phone_index is not None:
                return _file_assign_phone_index
            built = _build_phone_owner_index(assignments_dict)
            _file_assign_phone_index = built
            _file_assign_index_ref = assignments_dict
            return built
        if _assign_index_ref is assignments_dict and _assign_phone_index is not None:
            return _assign_phone_index
        built = _build_phone_owner_index(assignments_dict)
        _assign_phone_index = built
        _assign_index_ref = assignments_dict
        return built

def _find_matching_owners(assignments_dict, norm_phone, is_file_assign=False):
    if not norm_phone:
        return []
    exact_map, suffix_map = _get_indexed_owners(assignments_dict, is_file_assign=is_file_assign)

    raw_exact = exact_map.get(norm_phone)
    if raw_exact:
        return [uid for uid in raw_exact if not is_user_blocked(uid)]

    if len(norm_phone) >= 8:
        candidates = suffix_map.get(norm_phone[-8:], ())
        if candidates:
            seen = set()
            result = []
            for clean_assigned, uid_str in candidates:
                if uid_str in seen:
                    continue
                if clean_assigned.endswith(norm_phone) or norm_phone.endswith(clean_assigned):
                    if not is_user_blocked(uid_str):
                        seen.add(uid_str)
                        result.append(uid_str)
            return result
    return []

# ── OTP Dispatch Logic (Zero-Delay Concurrent Group & User DM) ──
def _post_telegram_with_retry(url, payload, label):
    sess = get_telegram_session()
    for attempt in range(3):
        try:
            resp = sess.post(url, json=payload, timeout=(2.5, 7))
            if resp.status_code == 200:
                return resp
            if resp.status_code == 429:
                retry_after = 1.2
                try:
                    retry_after = float(resp.json().get("parameters", {}).get("retry_after", 1.2))
                except Exception:
                    pass
                time.sleep(min(8.0, max(0.3, retry_after)))
                continue
            return resp
        except Exception as e:
            if attempt < 2:
                time.sleep(0.2)
                continue
            print(f"❌ {label} Fail: {e}")
    return None

def _strip_copy_buttons(buttons):
    """Telegram HTTP 400 (copy_text unsupported/rejected) হলে শুধু URL বাটন রেখে মেসেজ ১০০% ডেলিভারি নিশ্চিত করে।"""
    safe_rows = []
    for row in (buttons or []):
        new_row = [btn for btn in row if isinstance(btn, dict) and "copy_text" not in btn]
        if new_row:
            safe_rows.append(new_row)
    return safe_rows

def _send_telegram_safe_with_copy_fallback(chat_id, text, buttons, label):
    enhanced_text = apply_custom_emojis_html(text)
    payload = {
        "chat_id": chat_id,
        "text": enhanced_text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True
    }
    if buttons:
        payload["reply_markup"] = {"inline_keyboard": buttons}
    resp = _post_telegram_with_retry(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", payload, label)
    if resp is not None and resp.status_code == 400:
        # প্রথমে custom <tg-emoji> বাদ দিয়ে copy_text বাটনসহ চেষ্টা
        if "<tg-emoji" in enhanced_text:
            no_ce_payload = {
                "chat_id": chat_id,
                "text": strip_tg_emoji_tags(enhanced_text),
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }
            if buttons:
                no_ce_payload["reply_markup"] = {"inline_keyboard": buttons}
            resp = _post_telegram_with_retry(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", no_ce_payload, f"{label} [NoCustomEmoji]")
        if resp is not None and resp.status_code == 400:
            fallback_rows = _strip_copy_buttons(buttons)
            fb_payload = {
                "chat_id": chat_id,
                "text": strip_tg_emoji_tags(enhanced_text),
                "parse_mode": "HTML",
                "disable_web_page_preview": True
            }
            if fallback_rows:
                fb_payload["reply_markup"] = {"inline_keyboard": fallback_rows}
            print(f"ℹ️ {label} HTTP 400 -> copy_text ছাড়া পুনরায় পাঠানো হচ্ছে...")
            resp = _post_telegram_with_retry(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", fb_payload, f"{label} [Fallback]")
            if resp is not None and resp.status_code == 400:
                plain_payload = {
                    "chat_id": chat_id,
                    "text": re.sub(r"<[^>]+>", "", strip_tg_emoji_tags(enhanced_text)),
                    "disable_web_page_preview": True
                }
                resp = _post_telegram_with_retry(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", plain_payload, f"{label} [PlainFallback]")
    return resp

def _send_admin_mirror_otp(panel_name, admin_id, mirror_text, dm_buttons):
    resp = _send_telegram_safe_with_copy_fallback(admin_id, mirror_text, dm_buttons, f"[{panel_name}] AdminInbox ({admin_id})")
    if resp is not None:
        if resp.status_code == 200:
            print(f"✅ [{panel_name}] অ্যাডমিন বট ইনবক্সে কপি সফল: {admin_id}")
        else:
            print(f"⚠️ [{panel_name}] অ্যাডমিন বট ইনবক্স স্ট্যাটাস {resp.status_code} ({admin_id}): {resp.text}")

def _send_group_otp(panel_name, group_text, group_buttons, masked_phone, service_name, platform_option, code):
    r = _send_telegram_safe_with_copy_fallback(CHAT_ID, group_text, group_buttons, f"[{panel_name}] Group")
    if r is not None:
        if r.status_code == 200:
            print(f"✅ [{panel_name}] গ্রুপে সফল: {masked_phone} ({service_name} | {platform_option or '-'}) - কোড: {code or 'N/A'}")
        else:
            print(f"⚠️ [{panel_name}] গ্রুপ সেন্ড স্ট্যাটাস {r.status_code}: {r.text}")

def _send_user_inbox_otp(panel_name, user_id, dm_text, dm_buttons, phone, code, service_name, platform_option, msg_text):
    resp = _send_telegram_safe_with_copy_fallback(user_id, dm_text, dm_buttons, f"[{panel_name}] DM ({user_id})")
    if resp is not None:
        if resp.status_code == 200:
            # শুধু ইনবক্সে সফলভাবে ওটিপি গেলেই লিডারবোর্ড, My OTP, ব্যালেন্স ও রেফার বোনাস যুক্ত হবে
            increment_user_otp(user_id)
            record_user_otp_history(user_id, phone, code, service_name, platform_option, msg_text)
            _r_paisa, _r_unit, _ = get_option_rate(platform_option, service_name)
            if _r_paisa > 0:
                add_user_balance_paisa(user_id, _r_paisa)
                # শুধু টাকা দেওয়া অপশনে কাজ করলেই রেফারকারীর কাছে প্রতি OTP বোনাস ও মেসেজ যাবে
                ref_work = credit_referral_work_bonus(user_id, platform_option or service_name)
                if ref_work:
                    _ref_uid, _b_paisa, _b_unit, _ref_bal, _lbl = ref_work
                    _u_name = html.escape(str(load_users_data().get(str(user_id), {}).get("first_name", "Member")))
                    SEND_EXECUTOR.submit(
                        _post_telegram_with_retry,
                        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                        {
                            "chat_id": _ref_uid,
                            "text": (
                                f"🎉 <b>রেফার বোনাস যুক্ত হয়েছে!</b>\n"
                                f"👤 মেম্বার: <b>{_u_name}</b>\n"
                                f"📌 অপশন: <b>{html.escape(str(_lbl))}</b>\n"
                                f"➕ আপনি পেয়েছেন: <b>{fmt_amount_bn(_b_paisa, _b_unit)}</b>\n"
                                f"{fmt_balance_lines(_ref_bal)}"
                            ),
                            "parse_mode": "HTML"
                        },
                        f"[{panel_name}] RefBonus ({_ref_uid})"
                    )
            print(f"✅ [{panel_name}] OTP সফলভাবে ইউজার {user_id} এর ইনবক্সে পাঠানো হয়েছে!")

            # যদি কোনো অ্যাডমিন বর্তমানে এই ইউজারের View Mode-এ থাকেন, তার কাছেও লাইভ কপি পাঠানো হয়
            for view_admin_id, viewed_uid in list(admin_impersonation.items()):
                if str(viewed_uid) == str(user_id) and str(view_admin_id) != str(user_id):
                    SEND_EXECUTOR.submit(
                        _post_telegram_with_retry,
                        f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                        {
                            "chat_id": view_admin_id,
                            "text": f"🕵️ <b>[User {html.escape(str(user_id))} Inbox]</b>\n{dm_text}",
                            "parse_mode": "HTML",
                            "reply_markup": {"inline_keyboard": dm_buttons},
                            "disable_web_page_preview": True
                        },
                        f"[{panel_name}] AdminView ({view_admin_id})"
                    )
        else:
            print(f"⚠️ [{panel_name}] DM স্ট্যাটাস {resp.status_code} (User {user_id}): {resp.text}")

def dispatch_otp(m):
    phone = str(m.get("number", "")).replace("+", "").strip()
    msg_text = str(m.get("message", "") or "").strip()
    cli = str(m.get("cli", "") or "").strip()
    panel_name = m.get("panel", "Unknown")
    panel_id = str(m.get("panel_id", "") or "").lower()
    is_up = (panel_id == "universalp") or ("universalp" in panel_name.lower())

    flag, _ = get_country_info(phone)
    emoji, service_name = get_service_info(msg_text, cli)
    code = extract_code(msg_text)
    code_digits = re.sub(r"\D", "", str(code or ""))
    masked_phone = mask_number(phone)

    if is_up:
        # UniversalP: একই (নাম্বার, সার্ভিস, কোড) ডুপ্লিকেট বাদ দেবে, কিন্তু নতুন ভিন্ন OTP কোড ১০০% পাঠাবে!
        norm_p = normalize_phone(phone)
        svc_k = _normalize_service_key(service_name)
        dedupe_token = code_digits or hashlib.sha1(msg_text.encode("utf-8")).hexdigest()[:12]
        dedupe_key = (norm_p, svc_k, dedupe_token)
        with _sent_code_lock:
            if dedupe_key in _sent_num_svc_codes:
                print(f"⏭ [{panel_name}] ডুপ্লিকেট OTP স্কিপড: {masked_phone} ({service_name} | {code or 'msg'})")
                return
            _sent_num_svc_codes.add(dedupe_key)
            if len(_sent_num_svc_codes) > 10000:
                _sent_num_svc_codes.clear()
                _sent_num_svc_codes.add(dedupe_key)
        sent_snapshot = None
    else:
        # ডুপ্লিকেট সার্ভিস ও ওটিপি নম্বর ইন-মেমরি আপডেট (ডিস্ক রাইট সেন্ড করার পরে ব্যাকগ্রাউন্ডে হবে, কোনো লেট হবে না)
        claimed, sent_snapshot = claim_number_service_otp(phone, service_name, defer_write=True)
        if not claimed:
            print(f"⏭ [{panel_name}] ডুপ্লিকেট সার্ভিস OTP স্কিপড: {masked_phone} ({service_name}) - এই নাম্বারে এই সার্ভিসের OTP আগেই পাঠানো হয়েছে।")
            return

    otp_nums_snapshot = save_otp_received_number(phone, defer_write=True) if phone else None
    platform_option = get_phone_platform(phone, fast_only=True)

    safe_copy_msg = _sanitize_copy_text(msg_text or code, fallback=f"+{phone}")
    safe_copy_code = _sanitize_copy_text(code, fallback=safe_copy_msg)
    safe_copy_num = _sanitize_copy_text(f"+{phone}", fallback=phone)
    bot_uname = get_bot_username_safe()
    esc_service = html.escape(service_name)
    esc_option = html.escape(platform_option) if platform_option else ""
    esc_masked = html.escape(masked_phone)
    esc_phone = html.escape(f"+{phone}")
    esc_code = html.escape(str(code)) if code else ""

    # ── ১. গ্রুপ মেসেজ (স্ক্রিনশট অনুযায়ী লোগো + মাস্কড নম্বর + Option + Tap-to-Copy OTP বাটন) ──
    logo_html = get_service_logo_html(service_name, emoji)
    group_lines = [f"{flag} {logo_html} <b>{esc_service}</b>", f"{esc_masked}"]
    if esc_option:
        group_lines.append(f"📁 Option: <b>{esc_option}</b>")
    group_text = "\n".join(group_lines)

    if code:
        group_buttons = [
            [{"text": f"🔒 {code}", "copy_text": {"text": safe_copy_code}}],
            [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
        ]
    else:
        group_buttons = [
            [{"text": "🔒 Copy Message", "copy_text": {"text": safe_copy_msg}}],
            [{"text": "📱 Get Number", "url": GET_NUMBER_BOT_URL}]
        ]

    # ── ২. এক্সক্লুসিভ ইউজার ম্যাচিং: সিরিয়াল (assignments.json) এবং লাস্ট ফাইল (file_assignments.json) ──
    serial_assignments = load_assignments()
    file_assignments = load_file_assignments()
    norm_phone = normalize_phone(phone)

    serial_owners = _find_matching_owners(serial_assignments, norm_phone, is_file_assign=False)
    file_owners = _find_matching_owners(file_assignments, norm_phone, is_file_assign=True)

    # একই নাম্বার একাধিক ইউজারের ইনবক্সে থাকলেও শুধুমাত্র সর্বশেষ যে ইউজার নিয়েছে সেই OTP ও ব্যালেন্স পাবে
    target_owners = resolve_latest_owner(serial_owners, file_owners, norm_phone)

    is_instagram_otp = (service_name.strip().lower() == "instagram")
    dm_tasks = []

    for user_id in target_owners:
        # ফিল্টার ১: যেসব ইউজার শুধু ৬+ সংখ্যার কোড পাবে (৫ সংখ্যা বা কমের কোড ইনবক্সে যাবে না)
        if is_user_min_otp_6(user_id):
            if len(code_digits) < 6:
                print(f"⏭ [{panel_name}] User {user_id} (6+ OTP Only): কোড '{code or 'N/A'}' ৬ সংখ্যার কম হওয়ায় ইনবক্স ও লিডারবোর্ড স্কিপ করা হয়েছে।")
                continue

        # ফিল্টার ২: যেসব ইউজারের ইনবক্সে Instagram OTP যাবে না
        if is_instagram_otp and is_user_no_ig(user_id):
            print(f"⏭ [{panel_name}] User {user_id} (No Instagram): Instagram OTP ইনবক্স ও লিডারবোর্ড স্কিপ করা হয়েছে।")
            continue

        rate_paisa, rate_unit, _ = get_option_rate(platform_option, service_name)
        dm_lines = [f"{flag} {logo_html} <b>{esc_service}</b>", f"<code>{html.escape(phone)}</code>"]
        if esc_option:
            dm_lines.append(f"📁 Option: <b>{esc_option}</b>")
        if esc_code:
            dm_lines.append(f"🔑 OTP: <code>{esc_code}</code>")
        if rate_paisa > 0:
            dm_lines.append(f"💰 <b>{fmt_amount_en(rate_paisa, rate_unit)} এড</b>")
        dm_text = "\n".join(dm_lines)

        if code:
            dm_buttons = [[{"text": f"🔒 {code}", "copy_text": {"text": safe_copy_code}}]]
        else:
            dm_buttons = [[{"text": "🔒 Copy Message", "copy_text": {"text": safe_copy_msg}}]]
        dm_tasks.append((user_id, dm_text, dm_buttons))

    # ১ ও ২ সাথে সাথেই প্যারালাল পারসিস্টেন্ট থ্রেডপুলে পাঠানো (গ্রুপ + শুধুমাত্র নম্বর নেওয়া সর্বশেষ ১ জন ইউজারের ইনবক্সে)
    # নাম্বার নেওয়া ছাড়া (এডমিন হলেও) কারো ইনবক্সে অটো OTP যাবে না, এবং এক OTP কখনো ২ জনের ইনবক্সে যাবে না।
    dm_tasks = dm_tasks[:1]
    SEND_EXECUTOR.submit(_send_group_otp, panel_name, group_text, group_buttons, masked_phone, service_name, platform_option, code)
    for user_id, dm_text, dm_buttons in dm_tasks:
        SEND_EXECUTOR.submit(_send_user_inbox_otp, panel_name, user_id, dm_text, dm_buttons, phone, code, service_name, platform_option, msg_text)

    # ডিস্ক পারসিস্টেন্স ব্যাকগ্রাউন্ডে (টেলিগ্রাম ডেলিভারি ব্লক না করে)
    if sent_snapshot is not None:
        PERSIST_EXECUTOR.submit(_flush_json_snapshot, SENT_NUM_SERVICE_FILE, sent_snapshot, _sent_write_lock)
    if otp_nums_snapshot is not None:
        PERSIST_EXECUTOR.submit(_flush_json_snapshot, OTP_NUMS_FILE, otp_nums_snapshot, _otp_write_lock)

def _warm_telegram_sessions():
    def _ping():
        try:
            get_telegram_session().get(f"https://api.telegram.org/bot{BOT_TOKEN}/getMe", timeout=(2.0, 4.0))
        except Exception:
            pass
    for _ in range(8):
        SEND_EXECUTOR.submit(_ping)

def _warm_panel_sessions(panels):
    def _warm_one(p, slot_key=None):
        try:
            parsed = urlparse(str(p.get("url", "")))
            if parsed.scheme and parsed.netloc:
                get_panel_session(slot_key or p.get("id", "")).head(
                    f"{parsed.scheme}://{parsed.netloc}/",
                    headers=HTTP_HEADERS,
                    timeout=(2.0, 3.0)
                )
        except Exception:
            pass
    for p in panels:
        pid = p.get("id", "")
        url_l = str(p.get("url", "")).lower()
        if "universalp.cc" in url_l or "169.58.161.181" in url_l:
            continue
        max_slots = int(p.get("max_in_flight", 1) or 1)
        if "cniprn.cc" in url_l:
            max_slots = max(3, max_slots)
        if max_slots > 1:
            for slot in range(max_slots):
                SEND_EXECUTOR.submit(_warm_one, p, f"{pid}__slot_{slot}")
        else:
            SEND_EXECUTOR.submit(_warm_one, p, pid)

# ── মাল্টি-প্যানেল জিরো-ডিলে নন-ব্লকিং প্যারালাল অটো-পোলিং থ্রেড ──
def polling_loop():
    global seen_messages
    loaded = load_seen()
    first_run = loaded is None
    with SEEN_LOCK:
        seen_messages = {} if first_run else loaded

    _warm_telegram_sessions()

    initial_panels = [p for p in load_panels() if p.get("enabled", True)]
    _warm_panel_sessions(initial_panels)
    active_names = [p["name"] for p in initial_panels]
    print(f"🚀 Multi-Panel Ultra-Fast Zero-Delay Engine চালু হয়েছে! সক্রিয় প্যানেল ({len(active_names)} টি): {', '.join(active_names)}")

    fetch_executor = ThreadPoolExecutor(max_workers=32)

    in_flight = {}       # {job_key: (panel_id, slot_idx, Future, panel_dict, is_seed_run)}
    next_poll_at = {}    # {panel_id: unix_timestamp}
    # বট অফ থেকে অন করলে প্রতিবারই প্রতিটি সক্রিয় প্যানেলের প্রথম পোল হবে সিড/বেসলাইন রান —
    # ফলে আগের পুরোনো কোনো OTP গ্রুপে বা বটের ইনবক্সে যাবে না; বট চালু হওয়ার পর আসা নতুন OTP শুধু যাবে।
    seeded_panels = set()

    dirty_seen = False
    last_seen_save = time.time()
    cached_enabled_map = {p.get("id", ""): p for p in initial_panels}
    last_panels_refresh = time.time()

    while True:
        try:
            now = time.time()
            if (now - last_panels_refresh) >= 1.0:
                enabled_panels = [p for p in load_panels() if p.get("enabled", True)]
                cached_enabled_map = {p.get("id", ""): p for p in enabled_panels}
                last_panels_refresh = now
            enabled_map = cached_enabled_map

            # ১. সম্পন্ন হওয়া প্যানেলগুলোর রেজাল্ট সাথে সাথেই প্রসেস করা (অন্য প্যানেলের জন্য অপেক্ষা না করে)
            completed_keys = [jk for jk, (_, _, fut, _, _) in list(in_flight.items()) if fut.done()]
            for jk in completed_keys:
                pid, slot_idx, fut, panel, is_seed_run = in_flight.pop(jk)
                try:
                    messages, last_id = fut.result()
                except Exception as e:
                    print(f"⚠️ [{panel.get('name')}] Worker Error: {e}")
                    continue

                done_is_up = _is_universalp_panel(panel)
                if messages:
                    for m in reversed(messages):
                        k = get_message_key(m)
                        with SEEN_LOCK:
                            if k in seen_messages:
                                continue
                            seen_messages[k] = True
                        dirty_seen = True
                        if not is_seed_run:
                            SEND_EXECUTOR.submit(dispatch_otp, m)

                if panel.get("track_since_id") and last_id is not None:
                    save_panel_cursor(pid, last_id)

                done_interval = _safe_float(panel.get("min_poll_interval"), 0.0)
                if done_is_up:
                    next_poll_at[pid] = max(next_poll_at.get(pid, 0), time.time() + max(UNIVERSALP_MIN_INTERVAL, done_interval) + random.uniform(0.05, 0.38))
                elif done_interval >= 5.0:
                    next_poll_at[pid] = max(next_poll_at.get(pid, 0), time.time() + done_interval)

                if is_seed_run and not messages:
                    _tok_done_raw = str(get_panel_token(panel) or "").strip()
                    _tok_done_key = hashlib.sha1(_tok_done_raw.encode("utf-8")).hexdigest()[:16] if _tok_done_raw else ""
                    _now_done = time.time()
                    with BACKOFF_LOCK:
                        _in_backoff = (panel_backoff.get(pid, 0) > _now_done) or (bool(_tok_done_key) and token_backoff.get(_tok_done_key, 0) > _now_done)
                    if _in_backoff:
                        continue

                seeded_panels.add(pid)
                newly_synced_panel_ids.discard(pid)

            # ২. যে প্যানেলগুলো/স্লটগুলো ফ্রি আছে এবং যাদের টাইমার হয়ে গেছে, সেগুলোকে সাথে সাথে ফায়ার করা
            active_slots_by_pid = {}
            for _, (job_pid, slot_idx, _, _, _) in in_flight.items():
                active_slots_by_pid.setdefault(job_pid, set()).add(slot_idx)

            for pid, panel in enabled_map.items():
                url_lower = str(panel.get("url", "")).lower()
                is_up_panel = _is_universalp_panel(panel)
                tok_raw = str(get_panel_token(panel) or "").strip()
                tok_key = hashlib.sha1(tok_raw.encode("utf-8")).hexdigest()[:16] if tok_raw else ""

                if now < next_poll_at.get(pid, 0):
                    continue
                if not is_up_panel:
                    with BACKOFF_LOCK:
                        wait_until = max(panel_backoff.get(pid, 0), token_backoff.get(tok_key, 0) if tok_key else 0)
                        prio_until = token_manual_priority.get(tok_key, 0) if tok_key else 0
                    if now < wait_until or now < prio_until:
                        continue

                is_seed_run = first_run or (pid not in seeded_panels) or (pid in newly_synced_panel_ids)

                max_slots = max(1, _safe_int(panel.get("max_in_flight", 1), 1))
                if "cniprn.cc" in url_lower:
                    max_slots = max(3, max_slots)
                if is_seed_run or is_up_panel:
                    max_slots = 1

                busy_slots = active_slots_by_pid.get(pid, set())
                if len(busy_slots) >= max_slots:
                    continue

                free_slot = next((s for s in range(max_slots) if s not in busy_slots), None)
                if free_slot is None:
                    continue

                panel_interval = _safe_float(panel.get("min_poll_interval"), 0.0)
                if panel_interval <= 0:
                    if "ivasms.com" in url_lower or panel.get("auth_mode") == "bearer":
                        panel_interval = 6.5
                    elif is_up_panel:
                        panel_interval = UNIVERSALP_MIN_INTERVAL
                    elif "thirdwave.im" in url_lower:
                        panel_interval = 2.1
                    elif "cniprn.cc" in url_lower:
                        panel_interval = 0.10
                    else:
                        panel_interval = float(POLL_INTERVAL)

                if is_up_panel and tok_key:
                    slot_ok, _ = _try_acquire_universalp_slot(tok_key, pid, min_gap=max(UNIVERSALP_MIN_INTERVAL, panel_interval), allow_manual=False)
                    if not slot_ok:
                        continue
                    with BACKOFF_LOCK:
                        token_reserved_by[tok_key] = pid
                        token_reserved_at[tok_key] = now

                sess_key = f"{pid}__slot_{free_slot}" if max_slots > 1 else pid
                job_key = f"{pid}::{free_slot}"
                next_poll_at[pid] = now + panel_interval + (random.uniform(0.05, 0.35) if is_up_panel else 0.0)
                fut = fetch_executor.submit(fetch_panel_messages, panel, (not is_seed_run), True, sess_key)
                in_flight[job_key] = (pid, free_slot, fut, panel, is_seed_run)

            if first_run and seeded_panels:
                dirty_seen = True
                first_run = False

            if dirty_seen and (now - last_seen_save >= 1.5 or not in_flight):
                save_seen(seen_messages, async_write=True)
                dirty_seen = False
                last_seen_save = now

        except Exception as e:
            print(f"⚠️ Global Loop Error: {e}")

        time.sleep(0.005)

if __name__ == "__main__":
    if BOT_TOKEN == "YOUR_TELEGRAM_BOT_TOKEN":
        print("❌ BOT_TOKEN সেট করা হয়নি!")
    else:
        load_panels()
        t = threading.Thread(target=polling_loop)
        t.daemon = True
        t.start()

        print("🤖 Telegram Bot চালু হয়েছে...")
        try:
            bot.infinity_polling(timeout=30, long_polling_timeout=25)
        except KeyboardInterrupt:
            sys.exit()