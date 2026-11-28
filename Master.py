# =============================================================================
# BLOXCY TITAN OS - VERSION 50 MASTER BUILD
# =============================================================================
import sys
import os

# Ensure local BLOXCY modules can be imported when running from the project root or directly from the script.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

# Disable GPU acceleration for environments without proper drivers (e.g., virtual machines/limited CI)
os.environ["QTWEBENGINE_DISABLE_GPU"] = "1"
os.environ["QT_ANGLE_PLATFORM"] = "warp"
os.environ["QT_QUICK_BACKEND"] = "software"
os.environ["PYTHONUNBUFFERED"] = "1"

import json
import re
import requests
import datetime
import math
import time
import random
import threading
import io
import contextlib
import hashlib
import hmac
import uuid
import tempfile
import wikipedia
from collections import Counter
from urllib.parse import urlparse
import speech_recognition as sr
import sounddevice as sd
import numpy as np

# OCR Engine (optional — graceful fallback)
try:
    from PIL import Image
    HAS_TESSERACT = True
except ImportError:
    HAS_TESSERACT = False

# Local AI & Titanium Modules
from core.ai_crimson import summarize_text, analyze_intel
from core.crimson_shell import CrimsonShell
from core.titan.forensics import BloxcyInterceptor, NetworkAuditor

# Crimson chat backend (potty9.py — Gemma / SmolLM / Qwen Coder)
import importlib.util
_POTTY9_PATH = os.path.join(
    os.path.expanduser("~"), ".antigravity", "Gravity", "SSb", "potty9.py"
)   
_potty_spec = importlib.util.spec_from_file_location("potty9_ai", _POTTY9_PATH)
potty9_ai = importlib.util.module_from_spec(_potty_spec)
try:
    _potty_spec.loader.exec_module(potty9_ai)
    check_ollama_status = potty9_ai.check_ollama_status
    get_crimson_reply = potty9_ai.get_crimson_reply
    wikipedia_summary = potty9_ai.wikipedia_summary
    HAS_POTTY9 = True
except Exception:
    HAS_POTTY9 = False
    from core.ai_crimson import check_ollama_status, get_crimson_answer as get_crimson_reply

    def wikipedia_summary(query, sentences=4):
        try:
            wikipedia.set_lang("en")
            return wikipedia.summary(query, sentences=sentences, auto_suggest=True)
        except Exception:
            try:
                hits = wikipedia.search(query, results=1)
                if hits:
                    return wikipedia.summary(hits[0], sentences=sentences)
            except Exception:
                pass
        return "I couldn't find that on Wikipedia. Try rephrasing your question."
from core.titan.security import FingerprintScrambler, GhostModeHandler

import psutil
import pyttsx3

# Web Scraping
from bs4 import BeautifulSoup

# PySide6 GUI Framework
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QTabWidget, QToolBar, QLineEdit, QTextEdit,
    QTextBrowser, QPushButton, QVBoxLayout, QHBoxLayout, QWidget, QDockWidget,
    QLabel, QListWidget, QMessageBox, QFileDialog, QCheckBox, QMenu,
    QStackedWidget, QToolTip, QColorDialog, QRubberBand, QProgressBar, QInputDialog
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import (
    QWebEngineProfile, QWebEnginePage, QWebEngineUrlRequestInterceptor,
    QWebEngineScript
)
from PySide6.QtCore import Qt, QTimer, QEvent, QThread, Signal, QUrl, QRect, QPoint, QSize, QBuffer, QIODevice, QByteArray, QObject
from PySide6.QtGui import (
    QIcon, QFont, QColor, QPalette, QKeySequence, QPixmap, QAction,
    QShortcut, QGuiApplication, QPainter, QCursor, QPen, QBrush
)


# =============================================================================
# 1. SYSTEM DIRECTIVES & CONSTANTS
# =============================================================================
VERSION = "20 PEAK-BLOXCY"
DATA_DIR = os.path.join(os.path.expanduser("~"), "BloxcyData")
USER_DB_PATH = os.path.join(DATA_DIR, "bloxcy_registry.json")
LOG_PATH = os.path.join(DATA_DIR, "system_runtime.log")
HISTORY_PATH = os.path.join(DATA_DIR, "encrypted_history.json")
CONFIG_PATH = os.path.join(DATA_DIR, "titan_config.json")
CHAT_HISTORY_PATH = os.path.join(DATA_DIR, "chat_history.json")
INTERESTS_PATH = os.path.join(DATA_DIR, "interests.json")
RECOVERY_PATH = os.path.join(DATA_DIR, "session_recovery.json")
BOOKMARKS_PATH = os.path.join(DATA_DIR, "bookmarks.json")
EXTENSIONS_PATH = os.path.join(DATA_DIR, "extensions.json")
BLOCKED_PATH = os.path.join(DATA_DIR, "blocked_pages.json")
VAULT_PATH = os.path.join(DATA_DIR, "vault.json")
PATTERNS_PATH = os.path.join(DATA_DIR, "learned_patterns.json")
FOLLOW_UP_PATH = os.path.join(DATA_DIR, "follow_up_threads.json")
BRAIN_STATE_PATH = os.path.join(DATA_DIR, "brain_state.json")
TEMPLATES_PATH = os.path.join(DATA_DIR, "templates.json")
INDEX1_PATH = os.path.join(SCRIPT_DIR, "Indexing", "index1.json")
CACHE_INDEXING_PATH = os.path.join(SCRIPT_DIR, "Indexing", "Cache_Indexing.json")
RESULT_LIMITS = {
    "websites": 10,
    "images": 20,
    "videos": 10,
    "news": 20,
    "music": 5,
}

if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

SECURITY_BLACKLIST = [
    "violence", "gambling", "drugs", "piracy",
    "hacking", "malware", "phishing", "scam", "extortion"
]

# =============================================================================
# IDENTITY & INTEGRITY CONSTANTS
# =============================================================================
LOCAL_SALT = "BLOXCY_TITAN_SECRET_SALT_83"
SIG_SECRET = "BLOXCY_CONFIG_INTEGRITY_KEY_v11"
# The developer's hardware-bound ID (this machine). Do not share or modify.
MASTER_ID = "072abbb1f32809bcd9edf9b08ccf466b82b95a40b99d9fab17bd8575f486b83b"


def generate_hardware_id() -> str:
    """Generates a deterministic 64-char hex ID bound to this machine's MAC address."""
    mac = uuid.getnode()
    raw = f"{mac}{LOCAL_SALT}"
    return hashlib.sha256(raw.encode()).hexdigest()


def _hash_password(password: str) -> str:
    """Hashes a password with the local salt using SHA-256."""
    return hashlib.sha256(f"{password}{LOCAL_SALT}".encode()).hexdigest()


def _sign_config(data: dict) -> str:
    """Creates an HMAC-SHA256 signature over sorted config keys (excluding __signature__)."""
    payload = json.dumps(
        {k: v for k, v in sorted(data.items()) if k != "__signature__"},
        separators=(",", ":")
    )
    return hmac.new(SIG_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()

YOUTUBE_ADBLOCK_JS = """
(function() {
    if (!window.location.hostname.includes('youtube.com')) return;

    let styleInjected = false;

    const killAds = () => {
        if (!styleInjected && document.head) {
            const style = document.createElement('style');
            style.innerHTML = `
                ytd-ad-slot-renderer,
                ytd-promoted-sparkles-web-renderer,
                .ytd-display-ad-renderer,
                #masthead-ad,
                .ytp-ad-overlay-container,
                .ytp-ad-message-container,
                ytd-action-companion-ad-renderer {
                    display: none !important;
                }
            `;
            document.head.appendChild(style);
            styleInjected = true;
        }

        const skipButtons = document.querySelectorAll(
            '.ytp-ad-skip-button, .ytp-ad-skip-button-modern, .ytp-ad-overlay-close-button'
        );
        if (skipButtons) skipButtons.forEach(btn => btn.click());

        const moviePlayer = document.getElementById('movie_player');
        if (moviePlayer && moviePlayer.classList.contains('ad-showing')) {
            document.querySelectorAll('video').forEach(v => {
                if (!isNaN(v.duration) && v.duration > 0) {
                    v.currentTime = v.duration;
                }
            });
        }
    };
    setInterval(killAds, 250);
})();
"""




# =============================================================================
# 2. DATA & CONFIGURATION MANAGER
# =============================================================================
class BloxcyDataManager:
    def __init__(self):
        self.registry = self.load_json(USER_DB_PATH)
        self.history = self.load_json(HISTORY_PATH, is_list=True)
        self.interests = self.load_json(INTERESTS_PATH, is_list=True)
        self.bookmarks = self.load_json(BOOKMARKS_PATH, is_list=True)
        self.extensions = self.load_json(EXTENSIONS_PATH, is_list=True)
        self.blocked_pages = self.load_json(BLOCKED_PATH, is_list=True)
        self.vault = self.load_json(VAULT_PATH, is_list=True)
        self.learned_patterns = self.load_json(PATTERNS_PATH)
        self.settings = self.load_settings()

    def generate_salt_key(self):
        import uuid
        mac = str(uuid.getnode())
        return hashlib.sha256((mac + SIG_SECRET).encode()).digest()

    def obscure_data(self, plaintext: str) -> str:
        """XOR cipher + Base64 using hardware salt."""
        import base64
        key = self.generate_salt_key()
        if not plaintext: return ""
        xor_bytes = bytearray(ord(c) ^ key[i % len(key)] for i, c in enumerate(plaintext))
        return base64.b64encode(xor_bytes).decode('utf-8')

    def decipher_data(self, b64_ciphertext: str) -> str:
        """Decrypt XOR cipher."""
        import base64
        if not b64_ciphertext: return ""
        try:
            key = self.generate_salt_key()
            xor_bytes = base64.b64decode(b64_ciphertext.encode('utf-8'))
            return "".join(chr(b ^ key[i % len(key)]) for i, b in enumerate(xor_bytes))
        except Exception:
            return ""

    def load_json(self, path, is_list=False):
        if os.path.exists(path):
            try:
                with open(path, "r") as f:
                    return json.load(f)
            except Exception:
                return [] if is_list else {}
        return [] if is_list else {}

    def load_settings(self):
        default_config = {
            "theme_hex": "#FF6600",
            "theme_name": "Titan Orange",
            "safe_search": True,
            "stealth_mode": False,
            "titan_glow": False,
            "background_img": "data:image/jpeg;base64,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",
        }
        self.config_verified = False
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r") as f:
                    loaded = json.load(f)
                stored_sig = loaded.get("__signature__", "")
                expected_sig = _sign_config(loaded)
                self.config_verified = hmac.compare_digest(stored_sig, expected_sig)
                return {**default_config, **loaded}
            except Exception:
                pass
        # First run — auto-sign and save default config
        default_config["__signature__"] = _sign_config(default_config)
        with open(CONFIG_PATH, "w") as f:
            json.dump(default_config, f, indent=4)
        self.config_verified = True
        return default_config

    def save_settings(self):
        # Attach integrity signature before writing to disk
        self.settings["__signature__"] = _sign_config(self.settings)
        with open(CONFIG_PATH, "w") as f:
            json.dump(self.settings, f, indent=4)
        self.config_verified = True

    def save_registry(self, data):
        with open(USER_DB_PATH, "w") as f:
            json.dump(data, f, indent=4)

    def save_history(self, history_list):
        if self.settings.get("stealth_mode"):
            return
        with open(HISTORY_PATH, "w") as f:
            json.dump(history_list[:1000], f, indent=4)

    def save_interests(self, query):
        if self.settings.get("stealth_mode") or not query:
            return
        self.interests.append(query)
        with open(INTERESTS_PATH, "w") as f:
            json.dump(self.interests[-100:], f, indent=4)

    def save_extensions(self):
        with open(EXTENSIONS_PATH, "w") as f:
            json.dump(self.extensions, f, indent=4)

    def save_blocked_pages(self):
        with open(BLOCKED_PATH, "w") as f:
            json.dump(self.blocked_pages, f, indent=4)

    def save_vault(self):
        with open(VAULT_PATH, "w") as f:
            json.dump(self.vault, f, indent=4)

    def save_learned_patterns(self):
        with open(PATTERNS_PATH, "w") as f:
            json.dump(self.learned_patterns, f, indent=4)

    def add_vault_credential(self, domain, user_id, password):
        obfuscated_pass = self.obscure_data(password)
        # update if domain & user_id match
        for cred in self.vault:
            if cred.get("domain") == domain and cred.get("userid") == user_id:
                cred["password"] = obfuscated_pass
                self.save_vault()
                return
        
        self.vault.append({"domain": domain, "userid": user_id, "password": obfuscated_pass})
        self.save_vault()

    def remove_vault_credential(self, domain, user_id):
        self.vault = [c for c in self.vault if not (c.get("domain") == domain and c.get("userid") == user_id)]
        self.save_vault()

    def save_bookmarks(self):
        with open(BOOKMARKS_PATH, "w") as f:
            json.dump(self.bookmarks, f, indent=4)

    def add_bookmark(self, title, url):
        entry = {"title": title, "url": url}
        if entry not in self.bookmarks:
            self.bookmarks.append(entry)
            self.save_bookmarks()

    def remove_bookmark(self, url):
        self.bookmarks = [b for b in self.bookmarks if b.get("url") != url]
        self.save_bookmarks()

    def save_recovery(self, urls):
        if not self.settings.get("stealth_mode"):
            with open(RECOVERY_PATH, "w") as f:
                json.dump(urls, f)

    def log_event(self, message):
        if self.settings.get("stealth_mode"):
            return
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write(f"[{timestamp}] {message}\n")
        except Exception:
            pass


# =============================================================================
# 3. THREADS: HARDWARE, FEED, & INTELLIGENCE
# =============================================================================
class ResourceMonitor(QThread):
    stats_ready = Signal(str)

    def run(self):
        while True:
            try:
                cpu = psutil.cpu_percent(interval=1)
                ram = psutil.virtual_memory().percent
                self.stats_ready.emit(
                    f" [ TITAN KERNEL ]  CPU: {cpu}%  |  RAM: {ram}%   |  SECURE GATE: ONLINE "
                )
            except Exception:
                pass
            time.sleep(5) # Decelerated for CPU-bound environments


class FeedHunter(QThread):
    feed_ready = Signal(list)

    def __init__(self, interests):
        super().__init__()
        self.interests = interests

    def run(self):
        if not self.interests:
            self.feed_ready.emit([])
            return

        freq = {}
        for i in self.interests[-30:]:
            freq[i] = freq.get(i, 0) + 1

        top_topics = sorted(freq, key=freq.get, reverse=True)[:3]
        all_results = []

        for topic in top_topics:
            try:
                r = requests.get(
                    f"https://news.google.com/rss/search?q={topic}&hl=en-US&gl=US&ceid=US:en",
                    timeout=10,
                )
                soup = BeautifulSoup(r.text, "xml")
                for item in soup.find_all("item")[:3]:
                    all_results.append({
                        "topic": topic.upper(),
                        "title": item.find("title").text,
                        "url": item.find("link").text,
                    })
            except Exception as e:
                print(f"Titan Error: FeedHunter failed on topic '{topic}' - {e}")
                continue

        self.feed_ready.emit(all_results)


class GlobalScraper(QThread):
    results_ready = Signal(list)

    def __init__(self, query, selected_engine=None):
        super().__init__()
        self.query = query or ""
        self.selected_engine = (selected_engine or "").strip().lower()

    def _load_search_catalog(self):
        try:
            with open(INDEX1_PATH, "r", encoding="utf-8") as handle:
                return json.load(handle)
        except Exception:
            return {}

    def _build_engine_map(self):
        catalog = self._load_search_catalog()
        sites = catalog.get("Search engines", {}).get("sites", [])
        engine_map = {}
        for entry in sites:
            if len(entry) >= 2:
                name = str(entry[0]).strip().lower()
                url = str(entry[1]).strip()
                if name and url.startswith("http"):
                    engine_map[name] = url
        if engine_map:
            return engine_map
        return {
            "duckduckgo": "https://duckduckgo.com/?q={q}",
            "google": "https://www.google.com/search?q={q}",
            "bing": "https://www.bing.com/search?q={q}",
            "yahoo": "https://search.yahoo.com/search?p={q}",
            "ecosia": "https://www.ecosia.org/search?q={q}",
            "qwant": "https://www.qwant.com/?q={q}",
            "startpage": "https://www.startpage.com/sp/search?query={q}",
            "yandex": "https://yandex.com/search/?text={q}",
            "baidu": "https://www.baidu.com/s?wd={q}",
            "swisscows": "https://swisscows.com/web?query={q}",
            "mojeek": "https://www.mojeek.com/search?q={q}",
            "searx": "https://searx.me/?q={q}",
            "metager": "https://metager.org/meta?eingabe={q}",
            "gigablast": "https://www.gigablast.com/search?q={q}",
            "yippy": "https://yippy.com/search?q={q}",
            "wiby": "https://wiby.me/?q={q}",
            "oscobo": "https://www.oscobo.com/search?q={q}",
            "infinitysearch": "https://infinitysearch.co/search?q={q}",
            "peekier": "https://peekier.com/search?q={q}",
            "metacrawler": "https://www.metacrawler.com/serp?q={q}",
            "brave": "https://search.brave.com/search?q={q}",
            "neeva": "https://neeva.com/search?q={q}",
            "kagi": "https://kagi.com/search?q={q}",
            "you": "https://you.com/search?q={q}",
        }

    def _safe_text(self, element):
        try:
            return " ".join(element.get_text(" ", strip=True).split())
        except Exception:
            return ""

    def _clean_href(self, href):
        href = (href or "").strip()
        if not href or href.startswith("javascript:") or href.startswith("#"):
            return ""
        return href

    def _candidate_list(self, html_text, engine_name):
        soup = BeautifulSoup(html_text, "html.parser")
        items = []
        seen_links = set()
        for link in soup.find_all("a", href=True):
            href = self._clean_href(link.get("href"))
            title = self._safe_text(link)
            if not href or not title:
                continue
            if href in seen_links:
                continue
            seen_links.add(href)
            desc = self._safe_text(link.parent) if link.parent else ""
            items.append({
                "title": title[:160],
                "url": href,
                "description": desc[:220],
                "engine": engine_name,
            })
        return items

    def run(self):
        query_text = self.query.strip()
        if not query_text:
            self.results_ready.emit([])
            return

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }

        engine_map = self._build_engine_map()
        if self.selected_engine and self.selected_engine in engine_map:
            selected_engines = [(self.selected_engine, engine_map[self.selected_engine])]
        else:
            selected_engines = list(engine_map.items())

        results = {
            "query": query_text,
            "websites": [],
            "images": [],
            "videos": [],
            "news": [],
            "music": [],
            "engines_used": [],
        }

        for engine_name, url_template in selected_engines:
            try:
                request_url = url_template.format(q=requests.utils.requote_uri(query_text))
                response = requests.get(request_url, headers=headers, timeout=10)
                response.raise_for_status()
                candidates = self._candidate_list(response.text, engine_name)
                if not candidates:
                    time.sleep(random.randint(2, 5))
                    continue

                for item in candidates:
                    url_low = item["url"].lower()
                    title_low = item["title"].lower()
                    desc_low = item["description"].lower()

                    if len(results["websites"]) < RESULT_LIMITS["websites"]:
                        results["websites"].append(item)

                    if any(ext in url_low for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg"]) or "image" in title_low:
                        if len(results["images"]) < RESULT_LIMITS["images"]:
                            results["images"].append(item)

                    if any(source in url_low for source in ["youtube.com", "youtu.be", "vimeo.com"]):
                        if len(results["videos"]) < RESULT_LIMITS["videos"]:
                            results["videos"].append(item)

                    if any(keyword in title_low or keyword in desc_low for keyword in ["news", "breaking", "latest", "headline"]):
                        if len(results["news"]) < RESULT_LIMITS["news"]:
                            results["news"].append(item)

                    if any(keyword in url_low or keyword in title_low for keyword in ["spotify", "soundcloud", "music", "song"]):
                        if len(results["music"]) < RESULT_LIMITS["music"]:
                            results["music"].append(item)

                results["engines_used"].append(engine_name)
            except Exception:
                continue
            time.sleep(random.randint(2, 5))

        try:
            os.makedirs(os.path.dirname(CACHE_INDEXING_PATH), exist_ok=True)
            with open(CACHE_INDEXING_PATH, "w", encoding="utf-8") as handle:
                json.dump(results, handle, indent=2)
        except Exception:
            pass

        self.results_ready.emit([results])


class IntelScraper(QThread):
    intel_ready = Signal(str, str, str)

    def __init__(self, query):
        super().__init__()
        self.query = query

    def run(self):
        title = f"INTEL REPORT: {self.query.upper()}"
        try:
            data_body = wikipedia.summary(self.query, sentences=4)
        except Exception:
            data_body = "Intel unavailable for this node. Ensure precise query mapping."
        self.intel_ready.emit(title, data_body, self.query)


class VisionCore(QThread):
    vision_ready = Signal(str)

    def __init__(self, image_path):
        super().__init__()
        self.image_path = image_path

    def run(self):
        try:
            import easyocr
            reader = easyocr.Reader(["en"], gpu=False)
            results = reader.readtext(self.image_path, detail=0)
            self.vision_ready.emit(
                " ".join(results) if results else "VISION_ERR: No textual data detected."
            )
        except Exception as e:
            self.vision_ready.emit(f"VISION_CRITICAL_FAIL: {str(e)}")


class AIHealthMonitor(QThread):
    """Asynchronous background monitor for AI availability."""
    status_changed = Signal(bool)
    diagnostic_info = Signal(str)

    def run(self):
        while True:
            # Performs a check and captures diagnostic info
            is_online = check_ollama_status()
            self.status_changed.emit(is_online)
            
            # Log the current active model or why it failed
            if is_online:
                self.diagnostic_info.emit("AI_DIAG: LLM Node Ready. (Titan Isolated Bridge Active)")
            else:
                self.diagnostic_info.emit("AI_DIAG: LLM Node Not Found. Search 'Ollama' in browser to install.")
            
            time.sleep(60) # Reduced frequency to save CPU cycles


class SourceIntelWorker(QThread):
    """Asynchronous worker for source code architectural analysis."""
    intel_ready = Signal(str)
    error_occurred = Signal(str)

    def __init__(self, filepath):
        super().__init__()
        self.filepath = filepath

    def run(self):
        try:
            lines = []
            with open(self.filepath, "r", encoding="utf-8") as f:
                for _ in range(1000):
                    line = f.readline()
                    if not line: break
                    lines.append(line)
            
            # Context compression for local models
            code_digest = "".join(lines)
            if len(code_digest) > 12000:
                code_digest = code_digest[:7000] + "\n\n[...] [TITAN_CORE_TRUNCATED] \n\n" + code_digest[-3000:]
            
            prompt = (
                "ARCHITECTURE_AUDIT: Explain the core logic of this Bloxcy Titan script. "
                "Highlight tab management and security features. Under 600 words.\n\n"
            ) + code_digest
            
            ans = get_crimson_reply(prompt, mode="coding")
            self.intel_ready.emit(ans)
        except Exception as e:
            self.error_occurred.emit(str(e))


class VoiceWorker(QThread):
    """Asynchronous worker for STT using sounddevice to bypass PyAudio."""
    result_ready = Signal(str)
    status_changed = Signal(str)
    error_occurred = Signal(str)

    def __init__(self):
        super().__init__()
        self.recognizer = sr.Recognizer()

    def run(self):
        try:
            device_info = sd.query_devices(kind='input')
            device_name = device_info.get('name', 'Unknown Device')
            fs = int(device_info.get('default_samplerate', 44100))
            duration = 5
            
            self.status_changed.emit(f"LISTENING (5sec) | {device_name[:20]}...")
            
            # Record as float32 (higher stability across backends)
            recording = sd.rec(int(duration * fs), samplerate=fs, channels=1, dtype='float32')
            sd.wait()
            
            self.status_changed.emit("PROCESSING...")
            
            # 1. Normalize and convert float32 to int16
            # This ensures the audio is at a good volume and compatible with sr.AudioData
            max_val = np.max(np.abs(recording))
            if max_val > 0:
                recording = recording / max_val # Normalize to 1.0
            
            recording_int16 = (recording * 32767).astype(np.int16)
            audio_bytes = recording_int16.tobytes()
            
            # 2. Transcribe
            audio_data = sr.AudioData(audio_bytes, fs, 2)
            text = self.recognizer.recognize_google(audio_data)
            self.result_ready.emit(text)
            
        except sr.UnknownValueError:
            self.error_occurred.emit("ERROR: No speech recognized. Check Mic volume.")
        except sr.RequestError as e:
            self.error_occurred.emit("ERROR: Google STT API Unreachable.")
        except Exception as e:
            self.error_occurred.emit(f"VOICE_ERR: {str(e)}")
            import traceback
            print(traceback.format_exc())


# =============================================================================
# 4. SECURE NETWORK INTERCEPTOR + DIGITAL FORENSICS
# =============================================================================

# =============================================================================
# 4. SYSTEM ANIMATIONS & MOTION ENGINE
# =============================================================================
from PySide6.QtCore import QPropertyAnimation, QEasingCurve, QSequentialAnimationGroup, QParallelAnimationGroup

class TitanAnimations:
    """Helper for premium UI transitions and micro-animations."""
    
    @staticmethod
    def fade_in(widget, duration=400):
        anim = QPropertyAnimation(widget, b"windowOpacity")
        anim.setDuration(duration)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.InOutQuad)
        anim.start()
        return anim

    @staticmethod
    def slide_up(widget, start_y, end_y, duration=500):
        anim = QPropertyAnimation(widget, b"pos")
        anim.setDuration(duration)
        pos = widget.pos()
        anim.setStartValue(QPoint(pos.x(), start_y))
        anim.setEndValue(QPoint(pos.x(), end_y))
        anim.setEasingCurve(QEasingCurve.OutCubic)
        anim.start()
        return anim





class SecureGatePage(QWebEnginePage):
    def __init__(self, parent, manager, main_window=None, profile=None, app_cb=None):
        if profile:
            super().__init__(profile, parent)
        else:
            super().__init__(parent)
        self.manager = manager
        self.app_cb = app_cb
        self.main_window = main_window

    def createWindow(self, _type):
        if self.main_window:
            # Preserve session cookies and storage for popup windows by reusing
            # the same profile as the originating page.
            source_profile = self.profile()
            new_browser = self.main_window.create_new_tab(profile=source_profile)
            if new_browser:
                return new_browser.page()
        return None

    def acceptNavigationRequest(self, url, _type, isMainFrame):
        url_str = url.toString()
        url_str_lower = url_str.lower()
        if url_str_lower.startswith("bloxcy-ext://"):
            if "bloxcy-ext://search" in url_str_lower:
                from urllib.parse import urlparse, parse_qs
                parsed = urlparse(url_str)
                params = parse_qs(parsed.query)
                query = params.get('q', [''])[0]
                if self.main_window:
                    self.main_window.trigger_tab_custom_search(self.view(), query, url_str)
                return False
            if url_str_lower == "bloxcy-ext://home":
                qs = "quick_search" in self.manager.extensions
                bg = self.manager.settings.get("background_img", "")
                self.setHtml(generate_home_html(self.manager.settings.get("theme_hex", "#FF6600"), self.main_window.inverted if self.main_window else False, quick_search=qs, background_img=bg))
                return False
            if url_str_lower.startswith("bloxcy-ext://voice"):
                if self.main_window:
                    self.main_window.start_voice_search()
                return False
            if url_str_lower.startswith("bloxcy-ext://vision"):
                if self.main_window:
                    self.main_window.run_vision_scan()
                return False
            if self.app_cb:
                self.app_cb(url_str)
            return False
        
        # Page Blocker — check blocked list
        if "page_blocker" in self.manager.extensions and isMainFrame:
            from urllib.parse import urlparse
            domain = urlparse(url.toString()).netloc.lower().lstrip("www.")
            if any(domain in b or b in domain for b in self.manager.blocked_pages):
                QTimer.singleShot(0, lambda: self.setHtml(
                    "<body style='background:#000;color:#ff3333;font-family:Consolas;padding:40px;'>"
                    "<h1 style='font-size:60px;'>🚫 BLOCKED</h1>"
                    f"<p style='font-size:20px;color:#888;'>Access to <b style='color:#ff6600;'>{domain}</b> "
                    "has been blocked by Titan Domain Blocker.</p></body>"
                ))
                return False
            
        # Block dangerous file downloads
        if any(url_str.endswith(ext) for ext in [".exe", ".msi", ".bat", ".scr"]):
            return False
        # Force SafeSearch on Google
        # Force SafeSearch on Brave
        if (
            self.manager.settings.get("safe_search")
            and "search.brave.com" in url_str
            and "/search" in url_str
            and "safari=1" not in url_str # Note: Brave might have different params, keeping it simple
        ):
            pass # Brave often respects settings or has different params, skipping forced rewrite for now
        return True



# =============================================================================
# 5. COMMAND PALETTE — POWER-USER INTERFACE
# =============================================================================
class CommandPalette(QWidget):
    """A spotlight-style overlay for rapid internal command execution."""
    
    def __init__(self, parent):
        super().__init__(parent)
        self.setFixedSize(600, 450)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.ToolTip)
        self.setAttribute(Qt.WA_TranslucentBackground)
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        self.container = QWidget()
        self.container.setObjectName("PaletteContainer")
        # Reuse existing stylesheet logic or add specific ones
        self.container.setStyleSheet("""
            #PaletteContainer {
                background-color: #111; border: 2px solid #FF6600;
                border-radius: 12px;
            }
        """)
        
        self.inner_layout = QVBoxLayout(self.container)
        
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Engage Titan Command... (e.g., 'ghost on', 'analyze', 'forensics')")
        self.search_bar.setStyleSheet("font-size: 18px; height: 50px; border: none; border-bottom: 1px solid #333;")
        self.search_bar.returnPressed.connect(self.execute_command)
        
        self.results_list = QListWidget()
        self.results_list.setStyleSheet("background: transparent; border: none;")
        
        self.inner_layout.addWidget(self.search_bar)
        self.inner_layout.addWidget(self.results_list)
        self.layout.addWidget(self.container)
        
        self.hide()

    def show_at_center(self):
        # Center the palette over the parent window using global coordinates
        parent = self.parent()
        if parent is None:
            self.show()
            return
        parent_center = parent.rect().center()
        global_center = parent.mapToGlobal(parent_center)
        self.move(global_center - self.rect().center())
        self.show()
        self.search_bar.setFocus()
        TitanAnimations.fade_in(self)

    def execute_command(self):
        cmd = self.search_bar.text().lower().strip()
        self.parent().process_titan_command(cmd)
        self.hide()


# =============================================================================
# 6. UI STYLESHEETS
# =============================================================================
def generate_css(theme_hex):
    """Optimized global style generator for CPU-bound rendering."""
    return f"""
        QMainWindow, QWidget {{
            background-color: #080808; color: #E0E0E0;
            font-family: 'Consolas', monospace;
        }}
        QToolBar {{
            background: #111; border-bottom: 2px solid {theme_hex};
            padding: 8px; spacing: 10px;
        }}
        QLineEdit, QTextEdit {{
            background-color: #1a1a1a; border: 1px solid #333;
            border-radius: 8px; padding: 10px; color: {theme_hex};
            font-weight: bold; font-family: 'Consolas';
        }}
        /* Hover styles are simplified to avoid redundant layout work */
        QLineEdit:hover, QTextEdit:hover {{
            border: 1px solid {theme_hex};
        }}
        QLineEdit:focus, QTextEdit:focus {{
            border: 1px solid {theme_hex};
            background-color: #222;
        }}
        QTextBrowser, QListWidget {{
            background-color: #0c0c0c; border: 1px solid #222;
            border-radius: 8px; padding: 12px; color: #bbb;
        }}
        QPushButton {{
            background-color: {theme_hex}; color: #000;
            font-weight: 900; border: none; border-radius: 4px;
            padding: 5px 10px; font-size: 11px;
        }}
        QPushButton:hover {{
            background-color: {theme_hex};        
        }}
        QTabBar::tab {{
            background: #151515; color: #aaa;
            padding: 8px 18px; border: 1px solid #222;
            border-radius: 20px;
            margin: 4px;
        }}
        QTabBar::tab:selected {{
            background: {theme_hex}; color: #000; font-weight: bold;
            border: 1px solid {theme_hex};
        }}
        QDockWidget::title {{
            background: #111; padding: 8px; color: {theme_hex};
            text-align: center; font-size: 13px; font-weight: bold;
        }}
        QMenu {{
            background: #111; color: {theme_hex};
            border: 1px solid #333;
        }}
    """


def generate_home_html(theme_hex, inverted=False, quick_search=False, background_img=""):
    filter_style = "filter: invert(1) hue-rotate(180deg);" if inverted else ""
    
    bg_style = ""
    if background_img:
        bg_style = background_img
    else:
        bg_style = "https://images.unsplash.com/photo-1462331940025-496dfbfc7564?auto=format&fit=crop&w=1920&q=80"
        
    return f"""
    <!DOCTYPE html><html><head>
    <meta charset="UTF-8">
    <style>
        body {{
            background: #000; color: #fff;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            display: flex; flex-direction: column;
            justify-content: center; align-items: center;
            height: 100vh; margin: 0; overflow: hidden;
            {filter_style}
        }}
        .bg-layer {{
            position: fixed; top: 0; left: 0; width: 100%; height: 100%;
            background-image: url('{bg_style}');
            background-size: cover; background-position: center;
            opacity: 0.85; z-index: -1;
            transition: background 0.5s ease;
        }}
        .content-layer {{
            position: relative; z-index: 10;
            display: flex; flex-direction: column;
            align-items: center; justify-content: center;
            width: 100%;
            max-width: 800px;
        }}
        h1 {{
            font-size: 80px; margin: 0 0 10px 0; font-weight: 800;
            letter-spacing: 2px;
            color: #fff;
            text-shadow: 0 0 20px {theme_hex}aa, 0 0 40px {theme_hex}44;
            font-family: 'Consolas', monospace;
        }}
        .version {{
            color: #888; font-size: 11px; letter-spacing: 4px;
            margin-bottom: 40px; text-transform: uppercase;
            font-weight: bold;
        }}
        
        .search-container {{
            position: relative;
            display: flex; align-items: center;
            width: 600px;
            background: rgba(255, 255, 255, 0.95);
            border-radius: 30px;
            padding: 4px 8px;
            box-shadow: 0 4px 20px rgba(0,0,0,0.5);
            transition: all 0.3s ease;
        }}
        .search-container:focus-within {{
            box-shadow: 0 0 15px {theme_hex}bb, 0 4px 25px rgba(0,0,0,0.6);
            background: #fff;
        }}
        
        .search-input {{
            flex: 1;
            border: none; background: transparent;
            padding: 12px 15px;
            font-size: 16px; color: #000;
            outline: none;
        }}
        
        .engine-picker-btn {{
            background: transparent; border: none;
            color: #555; font-size: 18px; font-weight: bold;
            cursor: pointer; width: 36px; height: 36px;
            border-radius: 50%; display: flex; align-items: center;
            justify-content: center; transition: background 0.2s;
        }}
        .engine-picker-btn:hover {{
            background: rgba(0,0,0,0.08);
            color: #000;
        }}
        
        .engine-dropdown {{
            display: none; position: absolute; top: 52px; left: 10px;
            background: #111; border: 1px solid #333; border-radius: 12px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.8); z-index: 100;
            width: 180px; max-height: 250px; overflow-y: auto;
            padding: 5px 0;
        }}
        .engine-option {{
            padding: 10px 15px; color: #ccc; cursor: pointer;
            font-size: 14px; text-align: left; transition: all 0.2s;
        }}
        .engine-option:hover {{
            background: {theme_hex}; color: #000; font-weight: bold;
        }}
        
        .search-icon-btn {{
            background: transparent; border: none;
            color: #555; font-size: 16px; cursor: pointer;
            width: 34px; height: 34px; border-radius: 50%;
            display: flex; align-items: center; justify-content: center;
            margin-right: 4px; transition: background 0.2s;
        }}
        .search-icon-btn:hover {{
            background: rgba(0,0,0,0.08);
            color: #000;
        }}
        
        @keyframes rotate-hue {{
            0% {{ filter: hue-rotate(0deg); }}
            100% {{ filter: hue-rotate(360deg); }}
        }}
        .ai-mode-btn {{
            background: #000; border: none;
            color: #fff; font-size: 12px; font-weight: bold;
            cursor: pointer; padding: 8px 16px; border-radius: 20px;
            display: flex; align-items: center; justify-content: center;
            box-shadow: 0 0 8px #ff007f, 0 0 12px #7f00ff, 0 0 16px #00f0ff;
            animation: rotate-hue 3s linear infinite;
            transition: transform 0.2s;
        }}
        .ai-mode-btn:hover {{
            transform: scale(1.05);
        }}
        
        .ai-dropdown {{
            display: none; position: absolute; top: 52px; right: 10px;
            background: #111; border: 1px solid #333; border-radius: 12px;
            box-shadow: 0 8px 24px rgba(0,0,0,0.8); z-index: 100;
            width: 180px; padding: 5px 0;
        }}
        .ai-option {{
            padding: 10px 15px; color: #ccc; cursor: pointer;
            font-size: 14px; text-align: left; transition: all 0.2s;
        }}
        .ai-option:hover {{
            background: {theme_hex}; color: #000; font-weight: bold;
        }}
        
        .shortcuts-container {{
            display: flex; gap: 20px; margin-top: 40px;
            justify-content: center; flex-wrap: wrap;
        }}
        .shortcut-item {{
            display: flex; flex-direction: column; align-items: center;
            width: 85px; cursor: pointer; transition: transform 0.2s;
        }}
        .shortcut-item:hover {{
            transform: translateY(-5px);
        }}
        .shortcut-icon-circle {{
            width: 48px; height: 48px; border-radius: 50%;
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.25);
            display: flex; align-items: center; justify-content: center;
            font-size: 20px; color: #fff; margin-bottom: 8px;
            transition: background 0.2s, box-shadow 0.2s;
        }}
        .shortcut-item:hover .shortcut-icon-circle {{
            background: {theme_hex};
            box-shadow: 0 0 15px {theme_hex}88;
            color: #000;
        }}
        .shortcut-label {{
            font-size: 11px; color: #ddd; text-align: center;
            white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
            width: 100%; text-shadow: 0 2px 4px rgba(0,0,0,0.5);
        }}
        
        .edit-btn {{
            position: fixed; bottom: 25px; right: 25px;
            background: rgba(255, 255, 255, 0.15);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.25);
            color: #fff; font-size: 18px; width: 44px; height: 44px;
            border-radius: 50%; display: flex; align-items: center;
            justify-content: center; cursor: pointer; z-index: 100;
            transition: all 0.2s;
        }}
        .edit-btn:hover {{
            background: {theme_hex};
            border-color: {theme_hex};
            color: #000;
            box-shadow: 0 0 15px {theme_hex};
            transform: scale(1.05);
        }}
    </style>
    <script>
        let selectedEngine = 'Bloxcy';
        
        function toggleEngineDropdown() {{
            const dd = document.getElementById('engine-dropdown');
            dd.style.display = dd.style.display === 'block' ? 'none' : 'block';
            document.getElementById('ai-dropdown').style.display = 'none';
        }}
        
        function selectEngine(name) {{
            selectedEngine = name;
            document.getElementById('engine-picker-btn').innerText = name === 'Bloxcy' ? '➕' : '🔍';
            document.getElementById('search-input').placeholder = 'Ask ' + name;
            document.getElementById('engine-dropdown').style.display = 'none';
        }}
        
        function toggleAIDropdown() {{
            const dd = document.getElementById('ai-dropdown');
            dd.style.display = dd.style.display === 'block' ? 'none' : 'block';
            document.getElementById('engine-dropdown').style.display = 'none';
        }}
        
        function doSearch(event) {{
            if(event) event.preventDefault();
            let q = document.getElementById('search-input').value.trim();
            if (!q) return;
            
            if (selectedEngine === 'Bloxcy') {{
                window.location.href = 'bloxcy-ext://search?q=' + encodeURIComponent(q);
            }} else {{
                let engines = {{
                    'Google': 'https://www.google.com/search?q=',
                    'DuckDuckGo': 'https://duckduckgo.com/?q=',
                    'Bing': 'https://www.bing.com/search?q=',
                    'Yahoo': 'https://search.yahoo.com/search?p=',
                    'Ecosia': 'https://www.ecosia.org/search?q=',
                    'Qwant': 'https://www.qwant.com/?q=',
                    'Startpage': 'https://www.startpage.com/sp/search?query=',
                    'Yandex': 'https://yandex.com/search/?text=',
                    'Baidu': 'https://www.baidu.com/s?wd=',
                    'Swisscows': 'https://swisscows.com/web?query=',
                    'Mojeek': 'https://www.mojeek.com/search?q=',
                    'Searx': 'https://searx.me/?q=',
                    'Metager': 'https://metager.org/meta?eingabe=',
                    'Gigablast': 'https://www.gigablast.com/search?q=',
                    'Yippy': 'https://yippy.com/search?q=',
                    'Wiby': 'https://wiby.me/?q=',
                    'Oscobo': 'https://www.oscobo.com/search?q=',
                    'InfinitySearch': 'https://infinitysearch.co/search?q=',
                    'Peekier': 'https://peekier.com/search?q=',
                    'MetaCrawler': 'https://www.metacrawler.com/serp?q=',
                    'Brave': 'https://search.brave.com/search?q=',
                    'Neeva': 'https://neeva.com/search?q=',
                    'Kagi': 'https://kagi.com/search?q=',
                    'You': 'https://you.com/search?q='
                }};
                let url = (engines[selectedEngine] || 'bloxcy-ext://search?q=') + encodeURIComponent(q);
                window.location.href = url;
            }}
        }}
        
        function triggerAISearch(service) {{
            let q = document.getElementById('search-input').value.trim();
            if (!q) {{
                alert('Please enter a query first.');
                return;
            }}
            let urls = {{
                gemini: 'https://gemini.google.com/app?q=' + encodeURIComponent(q),
                chatgpt: 'https://chatgpt.com/?q=' + encodeURIComponent(q),
                claude: 'https://claude.ai/?q=' + encodeURIComponent(q),
                copilot: 'https://copilot.microsoft.com/?q=' + encodeURIComponent(q),
                bing: 'https://www.bing.com/chat?q=' + encodeURIComponent(q),
                perplexity: 'https://www.perplexity.ai/search?q=' + encodeURIComponent(q)
            }};
            if (urls[service]) {{
                window.location.href = urls[service];
            }}
        }}
        
        window.onclick = function(event) {{
            if (!event.target.matches('.engine-picker-btn') && !event.target.matches('.ai-mode-btn')) {{
                document.getElementById('engine-dropdown').style.display = 'none';
                document.getElementById('ai-dropdown').style.display = 'none';
            }}
        }}
    </script>
    </head>
    <body>
        <div class="bg-layer"></div>
        <div class="content-layer">
            <h1>BLOXCY</h1>
            <div class="version">V{VERSION}</div>
            
            <form onsubmit="doSearch(event);">
                <div class="search-container">
                    <button type="button" class="engine-picker-btn" id="engine-picker-btn" onclick="toggleEngineDropdown(); event.stopPropagation();">➕</button>
                    
                    <div class="engine-dropdown" id="engine-dropdown">
                        <div class="engine-option" onclick="selectEngine('Bloxcy')">🛸 Bloxcy Search</div>
                        <div class="engine-option" onclick="selectEngine('Google')">🔍 Google</div>
                        <div class="engine-option" onclick="selectEngine('DuckDuckGo')">🔍 DuckDuckGo</div>
                        <div class="engine-option" onclick="selectEngine('Brave')">🔍 Brave</div>
                        <div class="engine-option" onclick="selectEngine('Bing')">🔍 Bing</div>
                        <div class="engine-option" onclick="selectEngine('Yahoo')">🔍 Yahoo</div>
                        <div class="engine-option" onclick="selectEngine('Ecosia')">🔍 Ecosia</div>
                        <div class="engine-option" onclick="selectEngine('Qwant')">🔍 Qwant</div>
                        <div class="engine-option" onclick="selectEngine('Startpage')">🔍 Startpage</div>
                        <div class="engine-option" onclick="selectEngine('Yandex')">🔍 Yandex</div>
                        <div class="engine-option" onclick="selectEngine('Baidu')">🔍 Baidu</div>
                        <div class="engine-option" onclick="selectEngine('You')">🔍 You.com</div>
                    </div>
                    
                    <input type="text" id="search-input" class="search-input" placeholder="Ask Bloxcy" autofocus autocomplete="off">
                    
                    <button type="button" class="search-icon-btn" onclick="window.location.href='bloxcy-ext://voice/'" title="Voice Search">🎤</button>
                    <button type="button" class="search-icon-btn" onclick="window.location.href='bloxcy-ext://vision/'" title="Vision Scan">📷</button>
                    
                    <button type="button" class="ai-mode-btn" onclick="toggleAIDropdown(); event.stopPropagation();">✨ AI Mode</button>
                    <div class="ai-dropdown" id="ai-dropdown">
                        <div class="ai-option" onclick="triggerAISearch('gemini')">✨ Gemini</div>
                        <div class="ai-option" onclick="triggerAISearch('chatgpt')">💬 ChatGPT</div>
                        <div class="ai-option" onclick="triggerAISearch('claude')">🧠 Claude</div>
                        <div class="ai-option" onclick="triggerAISearch('copilot')">🚀 Copilot</div>
                        <div class="ai-option" onclick="triggerAISearch('perplexity')">🔍 Perplexity</div>
                    </div>
                </div>
            </form>
            
            <div class="shortcuts-container">
                <div class="shortcut-item" onclick="window.location.href='https://gemini.google.com'">
                    <div class="shortcut-icon-circle" style="background: #fff; color: #1a73e8;">✨</div>
                    <div class="shortcut-label">Google Gemini</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='https://huggingface.co/models'">
                    <div class="shortcut-icon-circle" style="background: #fff; color: #ff9d00;">🤖</div>
                    <div class="shortcut-label">Models</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='https://itch.io'">
                    <div class="shortcut-icon-circle" style="background: #ff2a4b; color: #fff;">🎮</div>
                    <div class="shortcut-label">itch.io</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='https://github.com'">
                    <div class="shortcut-icon-circle" style="background: #181717; color: #fff;">🐙</div>
                    <div class="shortcut-label">GitHub</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='https://www.youtube.com'">
                    <div class="shortcut-icon-circle" style="background: #ff0000; color: #fff;">▶️</div>
                    <div class="shortcut-label">YouTube</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='https://monkeytype.com'">
                    <div class="shortcut-icon-circle" style="background: #323437; color: #e2b714;">⌨️</div>
                    <div class="shortcut-label">Monkeytype</div>
                </div>
                <div class="shortcut-item" onclick="window.location.href='bloxcy-ext://store'">
                    <div class="shortcut-icon-circle" style="background: rgba(255,255,255,0.1); color: #fff;">🧩</div>
                    <div class="shortcut-label">Show more</div>
                </div>
            </div>
        </div>
        
        <button class="edit-btn" onclick="window.location.href='bloxcy-ext://store'" title="Extensions / Customize">✏️</button>
    </body></html>
    """

def generate_extensions_html(theme_hex, extensions, background_img, inverted=False):
    filter_style = "filter: invert(1) hue-rotate(180deg);" if inverted else ""
    features = [
        {"id": "narrator", "icon": "🔊", "name": "Titan Narrator", "desc": "Text-to-speech for selected text on any webpage. Essential for accessibility.", "how": "Highlight text on a page, then click the Narrator icon to read it aloud."},
        {"id": "ai_dock", "icon": "🧠", "name": "Titan AI Dock", "desc": "Local AI node using Crimson (Gemma 3 / SmolLM / Qwen Coder). Analyzes sentiment and answers queries offline.", "how": "Click the AI icon to dock the assistant. Type queries or use it to analyze page content."},
        {"id": "hub", "icon": "🎮", "name": "Operator Hub", "desc": "Advanced multi-tool incorporating digital forensics, Python execution, and network pulse.", "how": "Click the gamepad icon to access the hub and cycle through the various power-user tabs."},
        {"id": "terminal", "icon": "📟", "name": "Audit Terminal", "desc": "Real-time system logs and interceptor readouts from the browser core.", "how": "Click the terminal icon to view raw kernel output and blocked domains."},
        {"id": "overview", "icon": "👁️", "name": "Source Overview", "desc": "Architectural scanning module that reads and explains browser source code.", "how": "Click the eye icon to trigger an LLM-based audit of your browser's architecture."},
        {"id": "voice_search", "icon": "🎤", "name": "Voice Scanner", "desc": "Microphone-based omni search powered by SoundDevice and SpeechRecognition.", "how": "Click the microphone icon in the omni bar to dictate your search query."},
        {"id": "adblock", "icon": "🛡️", "name": "YouTube Ad-Killer", "desc": "Aggressive, unyielding adblocker explicitly built for YouTube video streams.", "how": "Automatically intercepts and removes ad videos seamlessly in the background."},
        {"id": "ghost_mode", "icon": "👻", "name": "Ghost Mode", "desc": "Leaves no trace. Disables history, telemetry, and tracking.", "how": "Activated transparently in the background for private browsing sessions. Toggle in Config."},
        {"id": "page_blocker", "icon": "🚫", "name": "Domain Blocker", "desc": "Blocks designated domains completely at the networking layer.", "how": "Right-click any page and select 'Block Domain'. Manage blocks in the Hub."},
        {"id": "css_blocker", "icon": "🎭", "name": "CSS Blocker", "desc": "Strictly enforces security by hiding suspected trackers and ads using CSS.", "how": "Injects specific `display: none!important;` CSS rules into all pages."},
        {"id": "tracker_reputation", "icon": "🕵️", "name": "Tracker & Reputation Guard", "desc": "Scans the current page for common tracker patterns and assigns a simple reputation grade.", "how": "Enable it and browse normally; Titan will surface tracker-heavy or low-reputation pages in the status bar and terminal."},
        {"id": "quick_search", "icon": "⚡", "name": "Quick Search", "desc": "Adds fast-access Wikipedia, YouTube, GitHub, and DuckDuckGo buttons to the home page.", "how": "Enable this extension to see shortcut buttons appear below the Bloxcy homepage search bar."},
        {"id": "background_mod", "icon": "🖼️", "name": "Titan Image Hub", "desc": "Custom visual protocol for atmospheric background injection.", "how": "Paste a valid image URL or base64 string into the node below to engage high-fidelity background mapping."}
    ]

    cards_html = ""
    for f in features:
        if f["id"] == "background_mod":
            action_html = f'''
            <div style="margin-top: 15px; display: flex; flex-direction: column; gap: 8px;">
                <button class="add-btn" onclick="window.location.href='bloxcy-ext://select-bg/'">SELECT GLOBAL IMAGE</button>
            </div>
            '''
        else:
            is_added = f["id"] in extensions
            btn_text = "REMOVE ✓" if is_added else "ADD FEATURE"
            btn_class = "added-btn" if is_added else "add-btn"
            action = f"window.location.href='bloxcy-ext://remove/{f['id']}'" if is_added else f"window.location.href='bloxcy-ext://add/{f['id']}'"
            action_html = f'<button class="{btn_class}" onclick="{action}">{btn_text}</button>'
        
        cards_html += f'''
        <div class="card">
            <div class="card-header">
                <span class="icon">{f['icon']}</span>
                <span class="name">{f['name']}</span>
            </div>
            <div class="desc">{f['desc']}</div>
            <div class="how"><b>How it works:</b> {f['how']}</div>
            {action_html}
        </div>
        '''

    return f"""
    <!DOCTYPE html><html><head><style>
        body {{
            background: #000; color: {theme_hex};
            font-family: 'Consolas', monospace;
            padding: 40px; margin: 0; overflow-y: auto;
            {filter_style}
        }}
        h1 {{
            font-size: 50px; text-align: center; margin-bottom: 50px;
            text-shadow: 0 0 20px {theme_hex};
            letter-spacing: 5px;
        }}
        .grid {{
            display: grid; grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
            gap: 30px; max-width: 1200px; margin: 0 auto;
        }}
        .card {{
            background: #111; border: 2px solid #333; border-radius: 12px;
            padding: 25px; display: flex; flex-direction: column;
            transition: 0.3s;
        }}
        .card:hover {{ border-color: {theme_hex}; transform: translateY(-5px); box-shadow: 0 5px 20px rgba(255, 102, 0, 0.2); }}
        .card-header {{ display: flex; align-items: center; margin-bottom: 15px; }}
        .icon {{ font-size: 30px; margin-right: 15px; }}
        .name {{ font-size: 24px; font-weight: bold; color: #fff; }}
        .desc {{ color: #ccc; margin-bottom: 15px; font-size: 14px; line-height: 1.5; }}
        .how {{ color: #888; font-size: 12px; margin-bottom: 25px; flex-grow: 1; }}
        button {{
            padding: 12px; border: none; border-radius: 6px; font-family: Consolas;
            font-size: 16px; font-weight: bold; cursor: pointer; transition: 0.2s;
        }}
        .add-btn {{ background: {theme_hex}; color: #000; }}
        .add-btn:hover {{ filter: brightness(1.2); }}
        .added-btn {{ background: #222; color: #00FF41; cursor: default; }}
    </style></head><body>
        <h1>EXTENSION PROTOCOLS</h1>
        <div class="grid">
            {cards_html}
        </div>
    </body></html>
    """


# =============================================================================
# 6. BLOXCY TITAN - MASTER OS WINDOW
# =============================================================================
@contextlib.contextmanager
def stdoutIO(stdout=None):
    old = sys.stdout
    stdout = stdout or io.StringIO()
    sys.stdout = stdout
    yield stdout
    sys.stdout = old


class BloxcyTitan(QMainWindow):
    def __init__(self, user_id="OPERATOR", user_data=None):
        super().__init__()
        self.user_id = user_id
        self.user_data = user_data or {}
        self.is_verified_user = self.user_data.get("verified", False)
        self.manager = BloxcyDataManager()
        
        # --- 1. STATE & CORE INITIALIZATION (Must be first) ---
        self.theme_hex = self.manager.settings.get("theme_hex", "#FF6600")
        self.tab_last_seen = {} # map widget -> timestamp
        self.hibernated_urls = {} # map widget -> original_url
        self.tab_previews = {}
        self.closed_tab_stack = []
        self._active_threads = []
        self.inverted = False
        self.narrator_on = False
        self.feature_buttons = {}
        self.titan_dark_mode = self.manager.settings.get("titan_glow", False) 
        self.chat_history = []  # Context Memory
        self.ollama_declined = False
        self.last_generated_code = ""  # For code preview
        self.last_ai_response = ""
        self.pending_change_text = None
        self.current_code_steps = {}
        self.action_history = []
        self.action_snapshots = []
        self.tab_summaries = {}
        self.ai_perspective_active = False
        self.developer_ai_mode = False
        self.page_context_summary = None
        self.page_context_url = None
        self.page_context_html = None
        self.cards_path = os.path.join(DATA_DIR, "cards.json")
        self.cards = self.load_cards()
        self.templates = self.load_templates()
        self.follow_up_threads = self.load_follow_up_threads()
        self.brain_state = self.load_brain_state()
        self.last_ai_response = ""
        # Theme presets
        self.themes = {
            "Titan Orange": "#FF6600",
            "Midnight Blue": "#1E3A8A",
            "Electric Purple": "#7C3AED",
            "Neo Mint": "#00FF9C",
            "Crimson Red": "#DC143C",
            "Slate Gray": "#708090",
        }
        
        
        # Site Security Assessment State
        self.site_security_stats = {} # Map browser -> {'score': 0, 'reasons': set()}
        self.risk_markers = {
            "tracker": 10, "multi_tracker": 20, "fingerprint": 25,
            "suspicious": 30, "unknown_domain": 15, "permission": 20,
            "obfuscated": 35, "malware": 50
        }
        
        # --- 2. OWNER HANDSHAKE & VERIFIED STATUS ---
        self._verify_owner()
        self._update_verified_badge()

        verified_tag = " \u2713" if self.is_verified_user else ""
        self.setWindowTitle(f"BLOXCY TITAN | OPERATOR: {self.user_id}{verified_tag} | BUILD: {VERSION}")
        self.resize(1800, 1000)
        self.setStyleSheet(generate_css(self.theme_hex))

        # Titan Architecture Handlers
        self.scrambler = FingerprintScrambler()
        self.ghost_handler = GhostModeHandler(QWebEngineProfile.defaultProfile())
        self.palette = CommandPalette(self)
        
        # Audio & Logic Core Init
        self.speech_engine = pyttsx3.init()

        # UI Setup
        self.tabs = QTabWidget(documentMode=True, tabsClosable=True)
        self.tabs.setMovable(True)
        self.tabs.tabBar().setMouseTracking(True)
        self.tabs.tabBar().installEventFilter(self)

        # Performance & Anti-Bloat Timer
        self.perf_timer = QTimer(self)
        self.perf_timer.timeout.connect(self.hibernate_inactive_tabs)
        self.perf_timer.start(60000) # Check every minute
        # Passive inspector: monitors pages for beforeunload handlers, suspicious scripts
        self.unsaved_warnings = {}  # map browser -> count
        self.passive_timer = QTimer(self)
        self.passive_timer.timeout.connect(self._run_passive_inspector)
        self.passive_timer.start(5000)  # every 5s

        # --- 2. LAYOUT ENGINE (TOP HEADER INTEGRATION) ---
        self.main_container = QWidget()
        self.main_layout = QVBoxLayout(self.main_container)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)
        
        self.header_widget = QWidget()
        self.header_layout = QHBoxLayout(self.header_widget)
        self.header_layout.setContentsMargins(10, 5, 10, 5)
        self.header_layout.setSpacing(10)
        
        self.main_layout.addWidget(self.header_widget)
        self.main_layout.addWidget(self.tabs)
        self.setCentralWidget(self.main_container)

        self.statusBar().setStyleSheet(
            f"background: #000; color: {self.theme_hex}; "
            f"font-family: Consolas; font-weight: bold; padding: 5px;"
        )
        self.res_mon = ResourceMonitor()
        self.res_mon.stats_ready.connect(lambda s: self.statusBar().showMessage(s))
        self.res_mon.start()

        # Install interceptors after UI is ready
        self.interceptor = BloxcyInterceptor(self.manager)
        self.interceptor.signals.forensics_updated.connect(self._on_forensics_event)
        QWebEngineProfile.defaultProfile().setUrlRequestInterceptor(self.interceptor)
        self.apply_bloxcy_scripts(QWebEngineProfile.defaultProfile())

        self.build_ai_dock()
        self.build_overview_dock()
        self.build_settings_dock()
        self.build_operator_hub()
        self.build_action_drawer()
        self.build_decision_dock()
        self.build_download_dock()
        self.build_terminal_dock()
        self.build_master_toolbar()
        
        # Apply initial security profile after terminal is ready
        self.apply_privacy_profile(self.manager.settings.get("stealth_mode", False))

        # --- 3. SIGNAL CONNECTIONS (Connect after data structures are ready) ---
        self.tabs.currentChanged.connect(self.update_tab_preview)
        self.tabs.currentChanged.connect(self.update_tab_activity)
        self.tabs.currentChanged.connect(self._update_ai_tab_context)
        self.tabs.tabCloseRequested.connect(self.close_session_tab)

        # Global Shortcuts
        self.setup_global_shortcuts()

        # Blackbox Recovery Check (Deferred to avoid blocking window.show)
        QTimer.singleShot(1000, self.check_session_recovery)

        # Blackbox Timer (Saves state every 30s)
        self.recovery_timer = QTimer(self)
        self.recovery_timer.timeout.connect(self.save_current_session)
        self.recovery_timer.start(30000)

        # TinyLLama (Ollama) Monitor
        self.ai_health_thread = AIHealthMonitor()
        self.ai_health_thread.status_changed.connect(self.update_ai_status_ui)
        self.ai_health_thread.diagnostic_info.connect(lambda s: self.log_to_terminal(s))
        self.ai_health_thread.start()


    def apply_bloxcy_scripts(self, profile):
        """Unified method to apply core JS logic to a profile."""
        scripts = profile.scripts()
        scripts.clear() # Clear to avoid duplicates
        
        # 1. YouTube Adblocker
        if "adblock" in self.manager.extensions:
            yt_script = QWebEngineScript()
            yt_script.setName("BloxcyYTAdblock")
            yt_script.setInjectionPoint(QWebEngineScript.DocumentCreation)
            yt_script.setRunsOnSubFrames(True)
            yt_script.setWorldId(QWebEngineScript.MainWorld)
            yt_script.setSourceCode(YOUTUBE_ADBLOCK_JS)
            scripts.insert(yt_script)
            


    def _verify_owner(self):
        """Secret Owner Handshake: matches this machine's hardware ID against MASTER_ID."""
        current_id = generate_hardware_id()
        self.is_owner = (current_id == MASTER_ID)
        if self.is_owner:
            print("[TITAN] OWNER HANDSHAKE: AUTHENTICATED — TITAN SUITE UNLOCKED")
        else:
            print(f"[TITAN] OPERATOR MODE — ID: {current_id[:16]}...")

    def _update_verified_badge(self):
        """Updates the status bar with the config integrity verified badge as a button."""
        verified = self.manager.config_verified
        badge = "  ✓ VERIFIED" if verified else "  ✗ CONFIG TAMPERED"
        badge_color = "#00FF41" if verified else "#FF0000"
        
        # Show badge as a permanent button in the status bar
        if not hasattr(self, "_verified_btn"):
            from PySide6.QtWidgets import QPushButton
            self._verified_btn = QPushButton()
            self._verified_btn.clicked.connect(self.show_verification_dialog)
            self.statusBar().addPermanentWidget(self._verified_btn)
            
        self._verified_btn.setText(badge)
        self._verified_btn.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                font-family: Consolas; font-weight: bold; 
                padding: 0 10px; color: {badge_color};
            }}
            QPushButton:hover {{
                color: #FFF; background: #222; border-radius: 4px;
            }}
        """)

    def show_verification_dialog(self):
        """Displays verification contact information."""
        QMessageBox.information(
            self, "BLOXCY TITAN: CONTACT_NODE",
            "Contact 'mydwivedi67@gmail.com' to get verified if you are a developer."
        )

    def _track_thread(self, thread):
        """Monitors and cleans up terminated background threads."""
        if not hasattr(self, "_active_threads"):
            self._active_threads = []
        
        # Remove stopped threads to prevent memory buildup
        self._active_threads = [t for t in self._active_threads if t.isRunning()]
        self._active_threads.append(thread)

    # --- ARCHITECTURE MODULES ---
    def setup_global_shortcuts(self):
        sc_new = QShortcut(QKeySequence("Ctrl+T"), self)
        sc_new.setContext(Qt.ApplicationShortcut)
        sc_new.activated.connect(lambda: self.create_new_tab())

        sc_close = QShortcut(QKeySequence("Ctrl+W"), self)
        sc_close.setContext(Qt.ApplicationShortcut)
        sc_close.activated.connect(
            lambda: self.close_session_tab(self.tabs.currentIndex())
        )

        sc_restore = QShortcut(QKeySequence("Ctrl+Shift+T"), self)
        sc_restore.setContext(Qt.ApplicationShortcut)
        sc_restore.activated.connect(self.restore_last_tab)

        sc_hub = QShortcut(QKeySequence("Ctrl+H"), self)
        sc_hub.setContext(Qt.ApplicationShortcut)
        sc_hub.activated.connect(
            lambda: self.hub_dock.setVisible(not self.hub_dock.isVisible())
        )

        sc_palette = QShortcut(QKeySequence("Ctrl+Shift+P"), self)
        sc_palette.setContext(Qt.ApplicationShortcut)
        sc_palette.activated.connect(self.palette.show_at_center)

        sc_bookmark = QShortcut(QKeySequence("Ctrl+D"), self)
        sc_bookmark.setContext(Qt.ApplicationShortcut)
        sc_bookmark.activated.connect(self.bookmark_current_page)

    def open_extension_store(self):
        self.create_new_tab("bloxcy-ext://store")

    def show_extension_quick_menu(self):
        menu = QMenu(self)
        act_manage = menu.addAction("🧩 Manage Extensions (Store)")
        act_manage.triggered.connect(self.open_extension_store)
        menu.addSeparator()
        
        ext_info = {
            "narrator": ("🔊 Titan Narrator", self.toggle_narrator),
            "ai_dock": ("🧠 Titan AI Dock", lambda: self.ai_dock.setVisible(not self.ai_dock.isVisible())),
            "hub": ("🎮 Operator Hub", lambda: self.hub_dock.setVisible(not self.hub_dock.isVisible())),
            "terminal": ("📟 Audit Terminal", lambda: self.hub_dock.setVisible(True) or self.hub_stack.setCurrentIndex(5)),
            "overview": ("👁️ Source Overview", self.trigger_source_overview),
            "voice_search": ("🎤 Voice Scanner", self.start_voice_search),
        }
        
        for ext_id in self.manager.extensions:
            if ext_id in ext_info:
                label, slot = ext_info[ext_id]
                act = menu.addAction(label)
                act.triggered.connect(slot)
                
        btn = self.sender()
        if isinstance(btn, QPushButton):
            menu.exec(btn.mapToGlobal(QPoint(0, btn.height())))

    def handle_extension_request(self, command):
        """Unified extension handler — manages add/remove/update logic for Titan protocols."""
        if command.startswith("bloxcy-ext://select-bg/"):
            import base64
            file_path, _ = QFileDialog.getOpenFileName(self, "Select Background Image", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)")
            if file_path:
                try:
                    with open(file_path, "rb") as image_file:
                        encoded_string = base64.b64encode(image_file.read()).decode('utf-8')
                        # Determine mime type
                        ext = file_path.split('.')[-1].lower()
                        mime = "image/jpeg" if ext in ["jpg", "jpeg"] else f"image/{ext}"
                        new_src = f"data:{mime};base64,{encoded_string}"
                        
                        self.manager.settings["background_img"] = new_src
                        self.manager.save_settings()
                        self.statusBar().showMessage("[ TITAN ] BACKGROUND IMAGE MAPPED")
                        
                        # Re-render current tab if it's the extension store
                        current_view = self.tabs.currentWidget()
                        if current_view:
                            bg = self.manager.settings.get("background_img", "")
                            current_view.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))
                except Exception as e:
                    self.statusBar().showMessage(f"[ TITAN ERROR ] FAILED TO MAP IMAGE: {str(e)}")
            return

        if command.startswith("bloxcy-ext://set-bg/"):
            import urllib.parse
            query = command.split("?")[1]
            params = urllib.parse.parse_qs(query)
            if "src" in params:
                new_src = params["src"][0]
                self.manager.settings["background_img"] = new_src
                self.manager.save_settings()
                self.statusBar().showMessage("[ TITAN ] BACKGROUND NODE UPDATED")
                
                # Re-render current tab if it's the extension store
                current_view = self.tabs.currentWidget()
                if current_view:
                    bg = self.manager.settings.get("background_img", "")
                    current_view.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))
            return

        if command.startswith("bloxcy-ext://close-tab"):
            # Close the active tab (used by in-page Help123 trigger)
            try:
                idx = self.tabs.currentIndex()
                self.close_session_tab(idx)
                self.statusBar().showMessage("[ TITAN ] TAB CLOSED (HELP123)")
            except Exception:
                pass
            return

        if command.startswith("bloxcy-ext://add/"):
            ext_id = command.split("bloxcy-ext://add/")[1].strip("/")
            if ext_id not in self.manager.extensions:
                self.manager.extensions.append(ext_id)
                self.manager.save_extensions()
                
                # Show the button dynamically if it exists
                if ext_id in self.feature_buttons:
                    self.feature_buttons[ext_id].setVisible(True)
                elif ext_id == "ghost_mode":
                    self.ghost_handler.toggle(True)
                    self.manager.settings["stealth_mode"] = True
                    if hasattr(self, 'stealth_cb'):
                        self.stealth_cb.setChecked(True)
                    self.manager.save_settings()
                
                if ext_id == "adblock":
                    self.apply_bloxcy_scripts(QWebEngineProfile.defaultProfile())
                    # Also apply to all active tabs
                    for i in range(self.tabs.count()):
                        w = self.tabs.widget(i)
                        if isinstance(w, QWebEngineView):
                            self.apply_bloxcy_scripts(w.page().profile())

                if ext_id == "tracker_reputation":
                    current_view = self.tabs.currentWidget()
                    if isinstance(current_view, QWebEngineView):
                        self._run_reputation_guard(current_view)

                self.statusBar().showMessage(f"[ TITAN EXTENSION ] ADDED: {ext_id.upper()}")
                
                # Re-render the current extension tab
                current_view = self.tabs.currentWidget()
                if current_view:
                    bg = self.manager.settings.get("background_img", "")
                    current_view.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))
        
        elif command.startswith("bloxcy-ext://remove/"):
            ext_id = command.split("bloxcy-ext://remove/")[1].strip("/")
            if ext_id in self.manager.extensions:
                self.manager.extensions.remove(ext_id)
                self.manager.save_extensions()
                
                # Hide the button dynamically if it exists
                if ext_id in self.feature_buttons:
                    self.feature_buttons[ext_id].setVisible(False)
                elif ext_id == "ghost_mode":
                    self.ghost_handler.toggle(False)
                    self.manager.settings["stealth_mode"] = False
                    if hasattr(self, 'stealth_cb'):
                        self.stealth_cb.setChecked(False)
                    self.manager.save_settings()
                
                if ext_id == "adblock":
                    self.apply_bloxcy_scripts(QWebEngineProfile.defaultProfile())
                    # Update active tabs
                    for i in range(self.tabs.count()):
                        w = self.tabs.widget(i)
                        if isinstance(w, QWebEngineView):
                            self.apply_bloxcy_scripts(w.page().profile())

                self.statusBar().showMessage(f"[ TITAN EXTENSION ] REMOVED: {ext_id.upper()}")
                
                # Re-render the current extension tab
                current_view = self.tabs.currentWidget()
                if current_view:
                    bg = self.manager.settings.get("background_img", "")
                    current_view.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))

    def process_titan_command(self, cmd):
        """Logic for the Command Palette (Ctrl+Shift+P)."""
        if "ghost on" in cmd:
            self.ghost_handler.toggle(True)
            self.statusBar().showMessage("[TITAN] GHOST_MODE ACTIVATED")
        elif "ghost off" in cmd:
            self.ghost_handler.toggle(False)
            self.statusBar().showMessage("[TITAN] GHOST_MODE DEACTIVATED")
        elif "identity" in cmd or "rotate" in cmd:
            ua = self.scrambler.rotate_identity()
            # Note: UA rotation often requires a reload to apply effectively
            self.statusBar().showMessage(f"[TITAN] IDENTITY ROTATED: {ua[:30]}...")
        elif "forensics" in cmd or "audit" in cmd:
            self.show_forensics_report()
        elif "analyze" in cmd:
            self.trigger_ai_intelligence()
        else:
            self.statusBar().showMessage(f"[TITAN] UNKNOWN COMMAND: {cmd}")

    def apply_privacy_profile(self, state):
        """Enforces browser privacy and ghost mode state."""
        self.ghost_handler.toggle(state)
        self.log_to_terminal(f"SECURITY: PRIVACY_PROFILE = {'GHOST' if state else 'STANDARD'}")

    def trigger_ai_intelligence(self):
        """Analyze the current page with Advanced Crimson AI."""
        tab = self.tabs.currentWidget()
        if not tab: return
        
        url = tab.url().toString()
        title = tab.title() or "Untitled"
        
        js_code = """
        (function() {
            var data = "TITLE: " + document.title + "\\n";
            var headings = document.querySelectorAll('h1, h2, h3, h4, h5, h6');
            var maxHeadings = Math.min(headings.length, 20);
            for (var i = 0; i < maxHeadings; i++) {
                data += "HEADING: " + headings[i].innerText + "\\n";
            }
            return data;
        })();
        """
        tab.page().runJavaScript(js_code, lambda text: self._on_ai_text_extracted(text, url, title))

    def _on_ai_text_extracted(self, text, url="", title=""):
        if not text: return
        
        # Wikipedia Protocol
        if "wikipedia.org" in url.lower():
            topic = title.replace(" - Wikipedia", "").strip()
            if not topic: topic = "this subject"
            report = {
                'metrics': {'polarity': 0.0, 'subjectivity': 0.0, 'reading_time_min': 1.0},
                'summary': f"Looks like this is an article about {topic} from wikipedia, it discusses about how {topic} works, is used or how it originated",
                'entities': {'organizations': ['Wikipedia']},
                'timestamp': 'CRIMSON_WIKI_PROTOCOL'
            }
        else:
            report = analyze_intel(text)
            
        self.ai_out.setHtml(f"""
            <div style="color: #DC143C; font-family: Consolas;">
                <h2 style="text-align: center;">CRIMSON INTEL REPORT</h2>
                <hr style="border-color: #333;">
                <p><b>POLARITY:</b> {report['metrics'].get('polarity', 0)}</p>
                <p><b>SUBJECTIVITY:</b> {report['metrics'].get('subjectivity', 0)}</p>
                <p><b>EST. READ TIME:</b> {report['metrics'].get('reading_time_min', 0)} min</p>
                <hr style="border-color: #333;">
                <h3 style="color: #fff;">RECON SUMMARY</h3>
                <p style="color: #bbb; line-height: 1.6;">{report['summary']}</p>
                <hr style="border-color: #333;">
                <h3 style="color: #fff;">ENTITIES DETECTED</h3>
                <ul style="color: #bbb;">
                    {''.join(f'<li>{o}</li>' for o in report['entities'].get('organizations', []) if o)}
                </ul>
                <p style="font-size: 10px; color: #444; margin-top: 20px;">TIMESTAMP: {report['timestamp']}</p>
            </div>
        """)
        self.ai_dock.show()

    def build_master_toolbar(self):
        """Unified header construction — avoids standard toolbar docking."""
        # 1. Navigation Block
        nav_block = QWidget()
        nav_layout = QHBoxLayout(nav_block)
        nav_layout.setContentsMargins(0, 0, 0, 0)
        nav_layout.setSpacing(5)
        
        btn_back = QPushButton("◄")
        btn_back.clicked.connect(self._nav_back)
        btn_fwd = QPushButton("►")
        btn_fwd.clicked.connect(self._nav_forward)
        btn_rel = QPushButton("↻")
        btn_rel.clicked.connect(self._nav_reload)
        
        self.btn_glow = QPushButton("🌌")
        self.btn_glow.setFixedWidth(32)
        self.btn_glow.setToolTip("Toggle Titan Glow (Universal Dark Mode)")
        self.btn_glow.clicked.connect(self.toggle_titan_glow)
        self.btn_glow.setStyleSheet(f"color: {self.theme_hex if self.titan_dark_mode else '#555'}; font-weight: bold;")

        self.btn_security = QPushButton("🟢 0")
        self.btn_security.setFixedWidth(65)
        self.btn_security.setToolTip("Site Security: Safe")
        self.btn_security.setStyleSheet("font-weight: bold; font-family: Consolas;")
        
        for b in [btn_back, btn_fwd, btn_rel, self.btn_glow, self.btn_security]:
            b.setFixedHeight(32)
            if b not in [self.btn_security]: b.setFixedWidth(32)
            nav_layout.addWidget(b)

        # Theme pen button
        self.btn_pen = QPushButton("✒️")
        self.btn_pen.setFixedHeight(32)
        self.btn_pen.setFixedWidth(32)
        self.btn_pen.setToolTip("Theme & Customization")
        self.btn_pen.clicked.connect(self.open_theme_menu)
        nav_layout.addWidget(self.btn_pen)

        # 2. Omni Section (The Core Input)
        self.omni_bar = QLineEdit()
        self.omni_bar.setPlaceholderText("Engage Omni Node / Search...")
        self.omni_bar.returnPressed.connect(self.process_omni_request)

        self.omni_container = QWidget()
        self.omni_layout = QHBoxLayout(self.omni_container)
        self.omni_layout.setContentsMargins(0, 0, 0, 0)
        self.omni_layout.setSpacing(0)
        self.omni_layout.addWidget(self.omni_bar)

        # 3. Actions Block
        action_block = QWidget()
        act_layout = QHBoxLayout(action_block)
        act_layout.setContentsMargins(0, 0, 0, 0)
        act_layout.setSpacing(4)
        
        btn_narrate = QPushButton("🔊")
        btn_narrate.setToolTip("Toggle Narrator")
        btn_narrate.clicked.connect(self.toggle_narrator)
        self.feature_buttons["narrator"] = btn_narrate
        
        btn_ai = QPushButton("🧠")
        btn_ai.setToolTip("Titan AI Dock")
        btn_ai.clicked.connect(lambda: self.ai_dock.setVisible(not self.ai_dock.isVisible()))
        self.feature_buttons["ai_dock"] = btn_ai

        btn_ai_quick = QPushButton("🤖")
        btn_ai_quick.setToolTip("AI Quick-Access")
        btn_ai_quick.clicked.connect(self.open_ai_quick_menu)
        self.feature_buttons["ai_quick"] = btn_ai_quick
        
        btn_voice = QPushButton("🎤")
        btn_voice.setToolTip("Voice Search")
        btn_voice.clicked.connect(self.start_voice_search)
        self.voice_btn = btn_voice
        self.feature_buttons["voice_search"] = btn_voice
        
        btn_ai_perspective = QPushButton("🧭")
        btn_ai_perspective.setToolTip("AI Perspective")
        btn_ai_perspective.clicked.connect(self.open_ai_perspective)
        self.feature_buttons["ai_perspective"] = btn_ai_perspective

        btn_dev_mode = QPushButton("🛠️")
        btn_dev_mode.setToolTip("Developer AI Mode")
        btn_dev_mode.clicked.connect(self.toggle_developer_ai_mode)
        self.feature_buttons["dev_mode"] = btn_dev_mode

        btn_hub = QPushButton("🎮")
        btn_hub.setToolTip("Operator Hub")
        btn_hub.clicked.connect(lambda: self.hub_dock.setVisible(not self.hub_dock.isVisible()))
        self.feature_buttons["hub"] = btn_hub
        
        btn_term = QPushButton("⚙️")
        btn_term.setToolTip("Settings")
        btn_term.clicked.connect(lambda: self.settings_dock.setVisible(not self.settings_dock.isVisible()))
        self.feature_buttons["terminal"] = btn_term
        
        btn_ovrw = QPushButton("👁️")
        btn_ovrw.setToolTip("Source Overview")
        btn_ovrw.clicked.connect(self.trigger_source_overview)
        self.feature_buttons["overview"] = btn_ovrw
        
        btn_actions = QPushButton("🧪")
        btn_actions.setToolTip("Action Drawer")
        btn_actions.clicked.connect(lambda: self.action_drawer.setVisible(not self.action_drawer.isVisible()))
        self.feature_buttons["actions"] = btn_actions
        
        btn_stop = QPushButton("⏹️")
        btn_stop.setToolTip("Stop current AI task")
        btn_stop.clicked.connect(lambda: self.execute_ai_action('STOP_TASK'))
        
        btn_accept = QPushButton("✅")
        btn_accept.setToolTip("Accept AI suggestion")
        btn_accept.clicked.connect(lambda: self.execute_ai_action('ACCEPT_CHANGE'))
        
        btn_deny = QPushButton("❌")
        btn_deny.setToolTip("Deny AI suggestion")
        btn_deny.clicked.connect(lambda: self.execute_ai_action('DENY_CHANGE'))
        
        btn_cfg = QPushButton("⚙️")
        btn_cfg.setToolTip("Registry Config")
        btn_cfg.clicked.connect(lambda: self.settings_dock.setVisible(not self.settings_dock.isVisible()))
        
        btn_new = QPushButton("➕")
        btn_new.setToolTip("New Hub Node")
        btn_new.clicked.connect(lambda: self.create_new_tab())
        
        btn_ext = QPushButton("🧩")
        btn_ext.setToolTip("Extension Store")
        btn_ext.clicked.connect(self.show_extension_quick_menu)

        for k, btn in self.feature_buttons.items():
            if k == "voice_search":
                btn.setVisible(k in self.manager.extensions)
            else:
                btn.setVisible(True)

        for b in [btn_voice, btn_ext, btn_cfg, btn_new, btn_ai_quick, btn_ai_perspective, btn_dev_mode, btn_ovrw, btn_actions, btn_stop, btn_accept, btn_deny]:
            b.setFixedWidth(35)
            act_layout.addWidget(b)

        # Integrate into Global Header
        self.header_layout.addWidget(nav_block, 0)
        self.header_layout.addWidget(self.omni_container, 1) # Expanding omni bar
        self.header_layout.addWidget(action_block, 0)

    def open_ai_quick_menu(self):
        """Shows quick-access AI models menu and handles opening with a query."""
        try:
            menu = QMenu(self)
            models = [
                ("chatgpt", "ChatGPT"),
                ("gemini", "Gemini"),
                ("claude", "Claude"),
                ("perplexity", "Perplexity"),
                ("copilot", "Copilot"),
                ("meta", "Meta AI"),
                ("pi", "Pi AI")
            ]
            for key, name in models:
                a = menu.addAction(name)
                a.triggered.connect(lambda _checked, k=key: self._ai_open_with_query(k))
            menu.exec_(self.mapToGlobal(self.feature_buttons['ai_quick'].pos()))
        except Exception:
            pass

    def _ai_open_with_query(self, model_key):
        """Open the model. Use `omni_bar` text, otherwise prompt for input."""
        query = self.omni_bar.text().strip() if hasattr(self, 'omni_bar') else ''
        if not query:
            q, ok = QInputDialog.getText(self, "AI Quick Query", "Enter query to send to the model:")
            if not ok or not q:
                return
            query = q
        self.open_model_with_query(model_key, query)

    def open_model_with_query(self, model_key, query=None):
        """Open the chosen AI model in a new tab and inject the query.
        Uses best-effort selectors; may not work for all web UIs.
        """
        mapping = {
            'chatgpt': {'url': 'https://chat.openai.com/'},
            'gemini': {'url': 'https://gemini.google.com/'},
            'claude': {'url': 'https://claude.ai/'},
            'perplexity': {'url': 'https://www.perplexity.ai/search?q='},
            'copilot': {'url': 'https://github.com/features/copilot-chat'},
            'meta': {'url': 'https://ai.meta.com/'},
            'pi': {'url': 'https://my.perplexity.ai/'}
        }
        info = mapping.get(model_key, None)
        if not info:
            return

        if model_key == 'perplexity' and query:
            # Open direct search URL
            url = info['url'] + requests.utils.requote_uri(query)
            browser = self.create_new_tab(url)
            return

        # Otherwise open base URL and inject on load
        browser = self.create_new_tab(info['url'])

        def _inject(q, b=browser):
            try:
                if not query:
                    return
                safe_q = query.replace("'", "\\'")
                js = f"(function(){{var el = document.querySelector('textarea, input[type=text], input[type=search]'); if(el){{ el.focus(); el.value = '{safe_q}'; el.dispatchEvent(new Event('input', {{bubbles:true}})); var btn = document.querySelector('button[type=submit], button[aria-label*=Send], button[role*=button]'); if(btn) btn.click(); else el.form && el.form.submit(); }} }})()"
                b.page().runJavaScript(js)
            except Exception:
                pass

        # Try injection after several intervals (some sites load SPA slowly)
        for delay in (1200, 2200, 4200):
            QTimer.singleShot(delay, lambda d=delay, cb=_inject: cb(None))

    def open_theme_menu(self):
        """Opens a small menu allowing the user to pick a preset theme or a custom color."""
        try:
            menu = QMenu(self)
            for name, hexv in self.themes.items():
                act = menu.addAction(f"{name}  {hexv}")
                act.triggered.connect(lambda _checked, h=hexv: self._apply_theme(h))
            menu.addSeparator()
            custom = menu.addAction("Custom...")
            def do_custom():
                col = QColorDialog.getColor(QColor(self.theme_hex), self, "Pick Theme Color")
                if col and col.isValid():
                    self._apply_theme(col.name())
            custom.triggered.connect(do_custom)
            menu.exec_(self.mapToGlobal(self.btn_pen.pos()))
        except Exception:
            pass

    def _apply_theme(self, hexv):
        try:
            self.theme_hex = hexv
            # update manager settings and persist
            self.manager.settings['theme_hex'] = hexv
            self.manager.save_settings()
            # Update app stylesheet and re-render current tab if home/extensions
            self.setStyleSheet(generate_css(self.theme_hex))
            current_view = self.tabs.currentWidget()
            if current_view and isinstance(current_view, QWebEngineView):
                url = current_view.url().toString() if hasattr(current_view, 'url') else ''
                bg = self.manager.settings.get('background_img', '')
                if url == '' or url.startswith('bloxcy-ext://'):
                    # re-render home or extension pages
                    try:
                        if url == 'bloxcy-ext://store' or url.startswith('bloxcy-ext://'):
                            current_view.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))
                        else:
                            qs = 'quick_search' in self.manager.extensions
                            current_view.setHtml(generate_home_html(self.theme_hex, self.inverted, quick_search=qs, background_img=bg))
                    except Exception:
                        pass
        except Exception:
            pass

        

    def start_voice_search(self):
        """Initializes the background STT worker."""
        self.voice_btn.setText("🔴") # Recording feedback
        self.voice_btn.setStyleSheet("color: red; font-weight: bold;")
        self.statusBar().showMessage("[ TITAN ] VOICE_SCAN: LISTENING...")
        
        self.voice_worker = VoiceWorker()
        self.voice_worker.result_ready.connect(self.on_voice_result)
        self.voice_worker.status_changed.connect(lambda s: self.statusBar().showMessage(f"[ TITAN ] VOICE_SCAN: {s}"))
        self.voice_worker.error_occurred.connect(self.on_voice_error)
        self._track_thread(self.voice_worker)
        self.voice_worker.start()

    def on_voice_result(self, text):
        """Processes the recognized text and triggers navigation."""
        self.voice_btn.setText("🎤")
        self.voice_btn.setStyleSheet("")
        self.omni_bar.setText(text)
        self.statusBar().showMessage(f"[ TITAN ] VOICE_SCAN_SUCCESS: '{text}'")
        self.process_omni_request() # Trigger search

    def on_voice_error(self, err):
        """Handles any errors during recognition."""
        self.voice_btn.setText("🎤")
        self.voice_btn.setStyleSheet("")
        self.statusBar().showMessage(f"[ TITAN ] VOICE_SCAN_FAIL: {err}")
        self.log_to_terminal(f"VOICE_ERR: {err}")

    def _nav_back(self):
        w = self.tabs.currentWidget()
        if w:
            w.back()

    def _nav_forward(self):
        w = self.tabs.currentWidget()
        if w:
            w.forward()

    def _nav_reload(self):
        w = self.tabs.currentWidget()
        if w:
            w.reload()

    def switch_hub_mode(self, index):
        """Switches the content of the Operator Hub stack."""
        self.hub_stack.setCurrentIndex(index)

    def build_operator_hub(self):
        self.hub_dock = QDockWidget("🕹️ TITAN_OPERATOR_HUB", self)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)

        self.hub_tabs = QTabWidget()
        self.hub_tabs.setTabPosition(QTabWidget.North)
        self.hub_stack = QStackedWidget()
        self.hub_tabs.currentChanged.connect(self.switch_hub_mode)

        # 🩺 AUDIT is the new Forensics view
        hub_names = ["🐍 CODE", "🧮 MATH", "🩺 AUDIT", "👁️ VIS", "📡 FEED", "🛡️ ACCESS", "📜 LOGS", "🔥 PULSE", "🔐 VAULT", "🚫 BLOCK"]
        for name in hub_names:
            self.hub_tabs.addTab(QWidget(), name)  # Dummy tabs for switching

        # 0. CODE
        pg_code = QWidget()
        l1 = QVBoxLayout(pg_code) 
        self.cr_in = QTextEdit()
        self.cr_in.setPlaceholderText("# Write Python scripts here...\nprint('Titan Online')")
        btn_run = QPushButton("EXECUTE KERNEL")
        btn_run.clicked.connect(self.execute_code)
        l1.addWidget(self.cr_in)
        l1.addWidget(btn_run)
        self.hub_stack.addWidget(pg_code)

        # 1. MATH
        pg_math = QWidget()
        l2 = QVBoxLayout(pg_math)
        self.m_in = QLineEdit()
        self.m_in.setPlaceholderText("Equation...")
        self.m_in.returnPressed.connect(self.solve_algebra)
        self.m_out = QLabel("AWAITING...")
        self.m_out.setAlignment(Qt.AlignCenter)
        l2.addWidget(self.m_in)
        l2.addWidget(self.m_out)
        l2.addStretch()
        self.hub_stack.addWidget(pg_math)
        
        # 2. AUDIT (FORENSICS)
        pg_audit = QWidget()
        l_audit = QVBoxLayout(pg_audit)
        self.audit_log = QListWidget()
        self.audit_log.setStyleSheet("font-size: 11px; color: #00FF41;")
        self.bloat_label = QLabel("BLOAT_SCORE: --")
        self.bloat_label.setStyleSheet("font-size: 16px; font-weight: bold; color: #FF6600;")
        l_audit.addWidget(self.bloat_label)
        l_audit.addWidget(self.audit_log)
        self.hub_stack.addWidget(pg_audit)

        # 2. VISION
        pg_vis = QWidget()
        l3 = QVBoxLayout(pg_vis)
        btn_vis = QPushButton("LOAD_IMAGE_SCAN")
        btn_vis.clicked.connect(self.run_vision_scan)
        self.v_out = QTextBrowser()
        l3.addWidget(btn_vis)
        l3.addWidget(self.v_out)
        self.hub_stack.addWidget(pg_vis)

        # 3. FEED
        pg_feed = QWidget()
        l4 = QVBoxLayout(pg_feed)
        self.feed_out = QTextBrowser()
        self.feed_out.setOpenExternalLinks(False)
        self.feed_out.setStyleSheet("background: #0a0a0a; border: 1px solid #222; border-radius: 18px;")
        self.feed_out.anchorClicked.connect(
            lambda url: self.create_new_tab(url.toString())
        )
        btn_rf = QPushButton("REFRESH INTEL")
        btn_rf.clicked.connect(self.refresh_feed)
        l4.addWidget(btn_rf)
        l4.addWidget(self.feed_out)
        self.hub_stack.addWidget(pg_feed)

        # 4. SITE ACCESS AUDIT (REPLACED BOOKMARKS)
        pg_access = QWidget()
        l5 = QVBoxLayout(pg_access)
        self.access_audit_list = QListWidget()
        self.access_audit_list.setStyleSheet("font-size: 11px; color: #FFA500;")
        l5.addWidget(QLabel("PROTECTED_MEMORY & HARDWARE ACCESS LOGS:"))
        l5.addWidget(self.access_audit_list)
        self.hub_stack.addWidget(pg_access)

        # 5. LOGS
        pg_logs = QWidget()
        l6 = QVBoxLayout(pg_logs)
        self.log_list = QListWidget()
        self.log_list.itemDoubleClicked.connect(
            lambda i: self.create_new_tab(i.text())
        )
        l6.addWidget(self.log_list)
        self.hub_stack.addWidget(pg_logs)

        # 6. PULSE
        pg_pulse = QWidget()
        l7 = QVBoxLayout(pg_pulse)
        pl = QLabel("TOP 5 NODES FREQUENCY")
        pl.setStyleSheet(f"font-weight: bold; color: {self.theme_hex};")
        self.pulse_list = QListWidget()
        self.pulse_list.itemDoubleClicked.connect(
            lambda i: self.create_new_tab(i.text().split(" (")[0])
        )
        l7.addWidget(pl)
        l7.addWidget(self.pulse_list)
        self.hub_stack.addWidget(pg_pulse)

        # 7. VAULT (Password Manager)
        pg_vault = QWidget()
        l_vault = QVBoxLayout(pg_vault)
        self.vault_list = QListWidget()
        self.vault_list.setStyleSheet(f"font-size: 14px; color: {self.theme_hex};")
        
        vault_top = QHBoxLayout()
        btn_view_vault = QPushButton("UNLOCK VAULT (SHOW PASSWORDS)")
        btn_view_vault.clicked.connect(self.show_vault_passwords)
        vault_top.addWidget(btn_view_vault)
        
        l_vault.addLayout(vault_top)
        l_vault.addWidget(QLabel("Saved Credentials (Encrypted):"))
        l_vault.addWidget(self.vault_list)
        self.hub_stack.addWidget(pg_vault)
        
        # 8. BLOCKED PAGES
        pg_blocked = QWidget()
        l_blocked = QVBoxLayout(pg_blocked)
        self.blocked_list = QListWidget()
        self.blocked_list.setStyleSheet("font-size: 14px; color: #ff3333;")
        
        btn_unblock = QPushButton("UNBLOCK SELECTED DOMAIN")
        btn_unblock.clicked.connect(self.unblock_selected_domain)
        
        l_blocked.addWidget(QLabel("Currently Blocked Domains:"))
        l_blocked.addWidget(btn_unblock)
        l_blocked.addWidget(self.blocked_list)
        self.hub_stack.addWidget(pg_blocked)

        layout.addWidget(self.hub_tabs)
        layout.addWidget(self.hub_stack)
        self.hub_dock.setWidget(container)
        self.addDockWidget(Qt.RightDockWidgetArea, self.hub_dock)
        self.hub_dock.hide()

        # Render bookmarks, vault, and blocked domains on startup
        self.render_bookmarks()
        self.render_vault()
        self.render_blocked()

    def build_download_dock(self):
        self.download_dock = QDockWidget("⬇️ TITAN DOWNLOADS", self)
        self.download_list = QListWidget()
        self.download_list.setStyleSheet(f"background: #111; color: {self.theme_hex}; font-family: Consolas;")
        self.download_dock.setWidget(self.download_list)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.download_dock)
        self.download_dock.hide()
        
        # Connect global download handler
        QWebEngineProfile.defaultProfile().downloadRequested.connect(self._handle_download_request)

    def _handle_download_request(self, download):
        if not getattr(self, "is_owner", False):
            # Only Owner can automatically download files for security
            download.cancel()
            self.log_to_terminal("[SECURITY] Download requested but cancelled. Operator mode active.")
            return

        path, _ = QFileDialog.getSaveFileName(self, "Save File", download.downloadDirectory() + "/" + download.downloadFileName())
        if path:
            download.setDownloadDirectory(os.path.dirname(path))
            download.setDownloadFileName(os.path.basename(path))
            download.accept()
            
            # Add to list
            item_text = f"[DL] {download.downloadFileName()}"
            self.download_list.addItem(item_text)
            self.download_dock.setVisible(True)
            self.log_to_terminal(f"DOWNLOAD ACCEPTED: {path}")
        else:
            download.cancel()

    def build_terminal_dock(self):
        self.terminal_dock = QDockWidget("📟 AUDIT_TERMINAL", self)
        self.terminal_out = QTextBrowser()
        self.terminal_out.setStyleSheet(
            "background: #050505; color: #00FF41; font-family: Consolas; font-size: 14px;"
        )
        self.terminal_dock.setWidget(self.terminal_out)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.terminal_dock)
        self.terminal_dock.hide()
        # Hide terminal toggle button if not Owner
        if not getattr(self, "is_owner", False):
            # The toolbar action is added after this call — handled in build_master_toolbar
            pass

    def build_action_drawer(self):
        self.action_drawer = QDockWidget("🧪 TITAN ACTION DRAWER", self)
        self.action_list = QListWidget()
        self.action_list.setStyleSheet("background: #111; color: #B2FF59; font-family: Consolas; font-size: 12px;")
        self.action_drawer.setWidget(self.action_list)
        self.addDockWidget(Qt.RightDockWidgetArea, self.action_drawer)
        self.action_drawer.hide()
        self.action_list.itemClicked.connect(lambda item: self.execute_ai_action(item.text()))
        self.refresh_action_drawer()

    def refresh_action_drawer(self):
        self.action_list.clear()
        built_ins = [
            "Summarize Page",
            "Archive Snapshot",
            "Revert Last Action",
            "Annotate with Tags",
            "Flush Active Context",
        ]
        for action in built_ins:
            self.action_list.addItem(action)
        if self.action_history:
            self.action_list.addItem("--- Recent AI Decisions ---")
            for entry in self.action_history[-10:][::-1]:
                self.action_list.addItem(entry)
        if self.action_snapshots:
            self.action_list.addItem("--- Revert Snapshots ---")
            for i, snap in enumerate(self.action_snapshots[-5:][::-1], 1):
                title = snap.get("title", snap.get("url", "snapshot"))
                self.action_list.addItem(f"Restore: {title[:42]}")

    def build_decision_dock(self):
        self.decision_dock = QDockWidget("🧠 DECISION LOG", self)
        self.decision_list = QListWidget()
        self.decision_list.setStyleSheet("background:#0b0b0b; color:#FFD54F; font-family:Consolas; font-size:12px;")
        self.decision_dock.setWidget(self.decision_list)
        self.addDockWidget(Qt.RightDockWidgetArea, self.decision_dock)
        self.decision_dock.hide()

    def build_ai_dock(self):
        self.ai_dock = QDockWidget("Crimson", self)
        self.ai_dock.setMinimumWidth(720)

        container = QWidget()
        outer = QVBoxLayout(container)
        outer.setContentsMargins(0, 0, 0, 0)

        display_name = self.user_id if self.user_id and self.user_id != "OPERATOR" else "there"
        learned_path = os.path.join(
            os.path.expanduser("~"), ".antigravity", "Gravity", "SSb", "jsonmanager", "learned_knowledge.json"
        )
        self.ai_shell = CrimsonShell(display_name, learned_path=learned_path)
        self.ai_shell.send_requested.connect(lambda: self.manual_ai_query())
        self.ai_shell.stop_requested.connect(self._on_ai_stop_requested)
        self.ai_shell.attach_requested.connect(self._attach_file)
        self.ai_shell.new_chat_requested.connect(self._ai_new_chat)

        self.ai_out = self.ai_shell.chat
        self.ai_out.anchorClicked.connect(lambda url: self.create_new_tab(url.toString()))
        self.ai_in = self.ai_shell.input_field
        self.ai_mode_combo = self.ai_shell.mode_combo
        self.attach_btn = self.ai_shell.attach_btn
        self.ai_file_label = self.ai_shell.file_label
        self._attached_file_content = None

        outer.addWidget(self.ai_shell, 1)

        tools = QHBoxLayout()
        self.calc_btn = QPushButton("Calc")
        self.calc_btn.clicked.connect(self._open_calculator)
        self.coder_btn = QPushButton("Coder")
        self.coder_btn.clicked.connect(self._activate_coder_mode)
        self.download_tiny_btn = QPushButton("Install models")
        self.download_tiny_btn.clicked.connect(self._pull_crimson_models)
        self.download_tiny_btn.hide()
        self.ai_status_label = QLabel("Checking AI...")
        self.ai_status_label.setStyleSheet("color: #9aa0a6; font-size: 10px; padding: 4px;")
        for b in (self.calc_btn, self.coder_btn, self.download_tiny_btn):
            b.setStyleSheet("font-size: 11px; color: #5f6368; border: none; padding: 4px 8px;")
            tools.addWidget(b)
        tools.addStretch()
        tools.addWidget(self.ai_status_label)
        outer.addLayout(tools)

        self.calc_dock_widget = QWidget()
        self.calc_dock_widget.setVisible(False)
        calc_layout = QVBoxLayout(self.calc_dock_widget)
        calc_layout.setContentsMargins(4, 4, 4, 4)
        self.calc_display = QLineEdit()
        self.calc_display.setReadOnly(True)
        self.calc_display.setAlignment(Qt.AlignRight)
        self.calc_display.setStyleSheet(
            f"background:#000; color:{self.theme_hex}; font-size:22px; font-weight:bold;"
            f"border:1px solid {self.theme_hex}44; border-radius:4px; padding:6px; font-family:Consolas;"
        )
        self.calc_expr = ""
        calc_btns_layout = QVBoxLayout()
        for row in [["C", "(", ")", "/"], ["7", "8", "9", "*"], ["4", "5", "6", "-"],
                    ["1", "2", "3", "+"], ["0", ".", "^", "="]]:
            row_w = QWidget()
            row_l = QHBoxLayout(row_w)
            row_l.setContentsMargins(0, 0, 0, 0)
            row_l.setSpacing(3)
            for ch in row:
                b = QPushButton(ch)
                b.setFixedHeight(32)
                is_op = ch in "+-*/^()="
                b.setStyleSheet(
                    f"background:{'#222' if not is_op else self.theme_hex+'33'}; "
                    f"color:{self.theme_hex}; border:1px solid #333; border-radius:4px; font-weight:bold;"
                    + (f"background:{self.theme_hex}; color:#000;" if ch == "=" else "")
                )
                b.clicked.connect(lambda checked, c=ch: self._calc_press(c))
                row_l.addWidget(b)
            calc_btns_layout.addWidget(row_w)
        calc_layout.addWidget(self.calc_display)
        calc_layout.addLayout(calc_btns_layout)
        outer.addWidget(self.calc_dock_widget)

        self.ai_dock.setWidget(container)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.ai_dock)
        self.ai_dock.hide()
        self.build_ghost_overlay()
        self._ai_thinking_started = 0.0
        self._update_ai_tab_context()

    def _ai_new_chat(self):
        self.ai_shell.clear_chat()
        self.chat_history.clear()

    def _on_ai_stop_requested(self):
        """Cancel in-flight AI generation."""
        self._ai_cancel_requested = True
        try:
            if hasattr(self, '_stream_timer'):
                self._stream_timer.stop()
        except Exception:
            pass
        if hasattr(self, '_ai_worker') and getattr(self, '_ai_worker', None) is not None:
            try:
                if self._ai_worker.is_alive():
                    self._ai_worker.join(timeout=0.1)
            except Exception:
                pass
        self._ai_generating = False
        if hasattr(self, 'ai_shell'):
            self.ai_shell.stop_thinking_animation()
            self.ai_shell.set_send_button_mode(False)
        self.set_ai_status('Generation stopped')

    def _on_ai_send_clicked(self, *args, **kwargs):
        """Legacy handler kept for older send-button wiring."""
        if getattr(self, '_ai_generating', False):
            self._on_ai_stop_requested()
            return
        try:
            self.manual_ai_query()
        except Exception:
            pass

    def _start_stream_render(self):
        # Begin streaming words into the ai_out
        try:
            self._stream_timer = QTimer(self)
            self._stream_timer.setInterval(40)
            self._stream_timer.timeout.connect(self._stream_step)
            self._stream_timer.start()
        except Exception:
            # fallback: render full
            self._deliver_streamed_answer()

    def _stream_step(self):
        try:
            if self._stream_index >= len(self._stream_words):
                self._stream_timer.stop()
                self._deliver_streamed_answer()
                return
            w = self._stream_words[self._stream_index]
            self._stream_index += 1
            self._stream_buffer += ((' ' if self._stream_buffer else '') + w)
            if hasattr(self, 'ai_shell'):
                self.ai_shell.update_streaming_ai_response(self._stream_buffer)
            else:
                html = self._stream_buffer.replace('\n', '<br>')
                self.ai_out.setHtml(
                    f"<div style='color:#3c4043; font-size:13px; line-height:1.6; padding:4px 0;'>"
                    f"<b style='color:#e53935;'>Crimson</b><br>{html}</div>"
                )
        except Exception:
            pass

    def _deliver_streamed_answer(self):
        if not getattr(self, '_pending_ai_answer', None):
            return
        q, ans = self._pending_ai_answer
        self._pending_ai_answer = None
        self.last_ai_response = ans
        self.pending_change_text = None
        try:
            display_ans = ans
            if any(w in q.lower() for w in ['email', 'compose', 'draft', 'reply', 'calendar']):
                self.pending_change_text = ans
                self.add_snapshot_card(f"Draft Preview: {q[:28]}", ans)
                display_ans = (
                    "Draft preview ready. Use Accept / Deny in the toolbar to apply this text to the active page.\n\n"
                    + ans
                )
            if hasattr(self, 'ai_shell'):
                self.ai_shell.stop_thinking_animation()
                self.ai_shell.update_streaming_ai_response(display_ans)
                self.ai_shell.finalize_streaming_ai_response()
            else:
                ans_html = display_ans.replace('\n', '<br>')
                page_note = ''
                if getattr(self, 'page_context_url', None):
                    page_note = f"<div style='margin-top:8px; font-size:10px; color:#777;'>Page-aware answer from {self.page_context_url}</div>"
                confidence = getattr(self, '_confidence_score', None)
                confidence_html = (
                    f"<div style='margin-top:6px; font-size:10px; color:#777;'>Confidence: {confidence}%</div>"
                    if confidence is not None else ''
                )
                self.ai_out.setHtml(
                    f"<div style='color:#3c4043; font-size:13px; line-height:1.6; padding:4px 0;'>"
                    f"<b style='color:#e53935;'>Crimson</b><br>{ans_html}{page_note}{confidence_html}</div>"
                )
        except Exception:
            pass
        self._ai_generating = False
        self.set_ai_status('Ready')
        if hasattr(self, 'ai_shell'):
            self.ai_shell.set_send_button_mode(False)
        self.log_decision('Found', f"Reply generated for {q[:40]}...")

    def _update_ai_tab_context(self, index=-1):
        if not hasattr(self, "ai_shell"):
            return
        w = self.tabs.currentWidget()
        if w:
            title = self.tabs.tabText(self.tabs.currentIndex()) or "Current tab"
            short = title[:36] + ("…" if len(title) > 36 else "")
            self.ai_shell.set_attached_file_label(f"🌐 Sharing: {short}")
        elif hasattr(self, "ai_shell"):
            self.ai_shell.set_attached_file_label("")

    def _prompt_ollama_install(self) -> bool:
        reply = QMessageBox.question(
            self,
            "Set up Crimson AI",
            "Bloxcy can use local AI (Ollama + Gemma / SmolLM / Qwen).\n\n"
            "Set up now? (Choose No to use Wikipedia instead)",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.Yes,
        )
        if reply == QMessageBox.Yes:
            self._pull_crimson_models()
            return check_ollama_status()
        return False

    def build_settings_dock(self):
        self.settings_dock = QDockWidget("⚙️ TITAN_REGISTRY", self)
        container = QWidget()
        settings_layout = QVBoxLayout(container)

        self.safe_cb = QCheckBox("Force SafeSearch")
        self.safe_cb.setChecked(self.manager.settings.get("safe_search", True))
        self.safe_cb.toggled.connect(lambda v: self.update_setting("safe_search", v))

        self.stealth_cb = QCheckBox("Ghost Mode (No Logs)")
        self.stealth_cb.setChecked(self.manager.settings.get("stealth_mode", False))
        self.stealth_cb.toggled.connect(self.ghost_handler.toggle)
        self.stealth_cb.toggled.connect(lambda v: self.update_setting("stealth_mode", v))

        self.theme_btn = QPushButton(
            f"THEME (CUSTOM): {self.manager.settings.get('theme_hex', '#FF6600')}"
        )
        self.theme_btn.clicked.connect(self.choose_theme_color)
        # Add quick presets menu
        self.theme_menu_btn = QPushButton("THEME: PRESETS")
        self.theme_menu_btn.clicked.connect(self._show_theme_presets)

        save_btn = QPushButton("COMMIT REGISTRY")
        self.save_btn = save_btn
        save_btn.clicked.connect(self.manager.save_settings)
        save_btn.setStyleSheet(
            f"background: {self.theme_hex}; color: #000; margin-top: 5px;"
        )

        settings_layout.addWidget(self.safe_cb)
        settings_layout.addWidget(self.stealth_cb)
        settings_layout.addWidget(self.theme_btn)
        settings_layout.addWidget(self.theme_menu_btn)
        settings_layout.addWidget(save_btn)
        # Chat memory toggle and templates manager
        self.memory_cb = QCheckBox("Persist AI Conversation")
        self.memory_cb.setChecked(True)
        self.memory_cb.toggled.connect(lambda v: self.update_setting('persist_chat', v))
        settings_layout.addWidget(self.memory_cb)

        settings_layout.addWidget(QLabel("AI JSON Templates:"))
        self.template_list = QListWidget()
        for t in getattr(self, 'templates', []):
            self.template_list.addItem(t.get('name', t.get('title', 'Untitled')))
        settings_layout.addWidget(self.template_list)

        tbtns = QHBoxLayout()
        btn_load_t = QPushButton("Load")
        btn_load_t.clicked.connect(self._load_selected_template)
        btn_add_t = QPushButton("Add from Input")
        btn_add_t.clicked.connect(self._add_template_from_input)
        btn_del_t = QPushButton("Delete")
        btn_del_t.clicked.connect(self._delete_selected_template)
        tbtns.addWidget(btn_load_t); tbtns.addWidget(btn_add_t); tbtns.addWidget(btn_del_t)
        settings_layout.addLayout(tbtns)
        settings_layout.addStretch()
        self.settings_dock.setWidget(container)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.settings_dock)
        self.settings_dock.hide()

    def build_overview_dock(self):
        """A specialized intelligence dock for source code analysis."""
        self.overview_dock = QDockWidget("📟 TITAN_SOURCE_OVERVIEW", self)
        self.overview_out = QTextBrowser()
        self.overview_out.setStyleSheet(
            "background: #050505; color: #E0E0E0; font-family: 'Consolas', monospace; font-size: 13px;"
        )
        self.overview_dock.setWidget(self.overview_out)
        self.addDockWidget(Qt.RightDockWidgetArea, self.overview_dock)
        self.overview_dock.hide()

    def _show_theme_presets(self):
        menu = QMenu(self)
        for name, hexv in self.themes.items():
            act = menu.addAction(f"{name} ({hexv})")
            act.triggered.connect(lambda checked, h=hexv, n=name: self.update_theme(n, h))
        menu.exec_(QCursor.pos())

    def choose_theme_color(self):
        # Open color picker and apply theme
        cur = QColor(self.manager.settings.get('theme_hex', '#FF6600'))
        col = QColorDialog.getColor(cur, self, "Choose Theme Color")
        if col.isValid():
            hexc = col.name()
            # update manager and UI
            self.manager.settings['theme_hex'] = hexc
            self.manager.save_settings()
            self.update_theme(f"Custom ({hexc})", hexc)

    def update_theme(self, name, hexv):
        try:
            self.theme_hex = hexv
            self.setStyleSheet(generate_css(self.theme_hex))
            # update buttons/styles that reference theme
            if hasattr(self, 'save_btn'):
                self.save_btn.setStyleSheet(f"background: {self.theme_hex}; color: #000; margin-top: 5px;")
            # update status bar and other accent elements
            self.statusBar().setStyleSheet(f"background: #000; color: {self.theme_hex}; font-family: Consolas; font-weight: bold; padding: 5px;")
            # update stored name
            self.manager.settings['theme_name'] = name
            self.manager.settings['theme_hex'] = hexv
            self.manager.save_settings()
            self.log_to_terminal(f"THEME_APPLIED: {name} ({hexv})")
        except Exception:
            pass

    def trigger_source_overview(self):
        """Dispatches an asynchronous worker to analyze the browser OS kernel."""
        self.overview_dock.show()
        self.overview_out.setHtml(
            "<b style='color:#FF6600;'>✦ Curious about what you are doing..</b><br>"
            "<span style='color:#555;'>I'll summarise the page for you!</span>"
        )
        
        self.ov_worker = SourceIntelWorker(os.path.abspath(__file__))
        self.ov_worker.intel_ready.connect(self.display_source_overview)
        self.ov_worker.error_occurred.connect(
            lambda err: self.overview_out.setHtml(f"<b style='color:red;'>OLLAMA_TIMEOUT: {err}</b>")
        )
        self._track_thread(self.ov_worker)
        self.ov_worker.start()

    def update_setting(self, key, value):
        """Updates a registry setting and syncs to disk."""
        self.manager.settings[key] = value
        self.manager.save_settings()
        self.log_to_terminal(f"REGISTRY_UPDATE: {key.upper()} = {value}")

    def load_cards(self):
        try:
            if os.path.exists(self.cards_path):
                with open(self.cards_path, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return []

    def load_follow_up_threads(self):
        try:
            if os.path.exists(FOLLOW_UP_PATH):
                with open(FOLLOW_UP_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return []

    def save_follow_up_threads(self):
        try:
            with open(FOLLOW_UP_PATH, "w", encoding="utf-8") as f:
                json.dump(self.follow_up_threads, f, indent=2)
        except Exception as ex:
            self.log_to_terminal(f"FOLLOW_UP_SAVE_FAIL: {ex}")

    def load_brain_state(self):
        try:
            if os.path.exists(BRAIN_STATE_PATH):
                with open(BRAIN_STATE_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        return {"last_tasks": [], "checkpoints": [], "confidence": 0}

    def save_brain_state(self):
        try:
            with open(BRAIN_STATE_PATH, "w", encoding="utf-8") as f:
                json.dump(self.brain_state, f, indent=2)
        except Exception as ex:
            self.log_to_terminal(f"BRAIN_STATE_SAVE_FAIL: {ex}")

    def save_cards(self):
        try:
            with open(self.cards_path, "w", encoding="utf-8") as f:
                json.dump(self.cards, f, indent=2)
        except Exception as ex:
            self.log_to_terminal(f"CARD_SAVE_FAIL: {ex}")

    def add_snapshot_card(self, title, payload):
        card = {"title": title, "payload": payload, "timestamp": time.time()}
        self.cards.insert(0, card)
        self.cards = self.cards[:20]
        self.save_cards()
        self.log_decision("Snapshot", title)
        self.update_cards_panel()

    def log_decision(self, category, message):
        timestamp = datetime.datetime.utcnow().isoformat()
        entry = f"[{timestamp}] {category}: {message}"
        if not hasattr(self, 'decision_history'):
            self.decision_history = []
        self.decision_history.append(entry)
        if hasattr(self, 'log_list'):
            self.log_list.addItem(entry)
        if hasattr(self, 'decision_list'):
            self.decision_list.insertItem(0, entry)
        self.statusBar().showMessage(entry, 4000)

    def update_cards_panel(self):
        if hasattr(self, 'feed_out') and self.feed_out is not None:
            snippet = '<br>'.join([f"<b>{c['title']}</b>" for c in self.cards[:5]])
            self.feed_out.setHtml(f"<h4>Snapshot Cards</h4>{snippet}")

    # ------------------ Persistence: Chat History & Templates -----------------
    def load_chat_history(self):
        try:
            if os.path.exists(CHAT_HISTORY_PATH):
                with open(CHAT_HISTORY_PATH, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass
        return []

    def save_chat_history(self):
        try:
            with open(CHAT_HISTORY_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.chat_history, f, indent=2)
        except Exception as ex:
            self.log_to_terminal(f"CHAT_SAVE_FAIL: {ex}")

    def load_templates(self):
        try:
            if os.path.exists(TEMPLATES_PATH):
                with open(TEMPLATES_PATH, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception:
            pass
        # provide some basic defaults
        return [{"name": "Email - Time Off", "content": "Hi {name},\nI will be away from {start} to {end} due to family reasons.\nBest,\n{you}"}]

    def save_templates(self):
        try:
            with open(TEMPLATES_PATH, 'w', encoding='utf-8') as f:
                json.dump(self.templates, f, indent=2)
        except Exception as ex:
            self.log_to_terminal(f"TEMPLATE_SAVE_FAIL: {ex}")

    # ------------------ Template actions ------------------
    def _load_selected_template(self):
        try:
            idx = self.template_list.currentRow()
            if idx < 0 or idx >= len(self.templates):
                return
            tpl = self.templates[idx]
            content = tpl.get('content', '')
            if hasattr(self, 'ai_in'):
                self.ai_in.setPlainText(content)
            self.set_ai_status(f"Loaded template: {tpl.get('name','template')}")
        except Exception:
            pass

    def _add_template_from_input(self):
        try:
            if not hasattr(self, 'ai_in'):
                return
            content = self.ai_in.toPlainText().strip()
            if not content:
                return
            name, ok = QInputDialog.getText(self, 'Template name', 'Enter template name:')
            if not ok or not name:
                return
            tpl = {'name': name, 'content': content}
            self.templates.insert(0, tpl)
            self.save_templates()
            self.template_list.insertItem(0, name)
            self.set_ai_status(f"Template '{name}' saved")
        except Exception:
            pass

    def _delete_selected_template(self):
        try:
            idx = self.template_list.currentRow()
            if idx < 0 or idx >= len(self.templates):
                return
            name = self.templates[idx].get('name','template')
            del self.templates[idx]
            self.save_templates()
            self.template_list.takeItem(idx)
            self.set_ai_status(f"Template '{name}' deleted")
        except Exception:
            pass

    def set_ai_status(self, message):
        self.ai_status_label.setText(message)
        self.statusBar().showMessage(f"[AI_STATUS] {message}", 3000)

    def execute_ai_action(self, action_label):
        self.action_history.append(action_label)
        self.set_ai_status(f"Action dispatched: {action_label}")
        self.log_decision("Action", action_label)
        if action_label == "STOP_TASK":
            self._on_ai_send_clicked()
            self.statusBar().showMessage("AI task stoppage engaged.", 3000)
        elif action_label == "ACCEPT_CHANGE":
            self.apply_ai_change_to_page()
        elif action_label == "DENY_CHANGE":
            self.discard_ai_change_preview()
        elif action_label == "Revert Last Action":
            self.revert_last_action()
        elif action_label.startswith("Restore:"):
            self.restore_snapshot(action_label)
        elif action_label == "Summarize Page":
            self.manual_ai_query(query_override="Summarize the current page content and browser state.")
        elif action_label == "Archive Snapshot":
            self.add_snapshot_card("Manual Snapshot", self.page_context_summary or "No page summary available.")
        elif action_label == "Flush Active Context":
            self.chat_history.clear()
            self.set_ai_status("Active context flushed.")
            self.log_decision("Context", "Flushed conversation memory.")
        self.refresh_action_drawer()
        self.update_cards_panel()

    def apply_ai_change_to_page(self):
        browser = self.get_current_browser()
        if not browser:
            self.set_ai_status("No active page to apply the AI draft.")
            return
        if not self.pending_change_text:
            self.set_ai_status("No drafted content available to apply.")
            return
        payload = json.dumps(self.pending_change_text)
        js = f"""
        (function(text) {{
            function apply(el) {{
                if (!el) return false;
                if (el.isContentEditable) {{ el.focus(); el.innerText = text; return true; }}
                if ('value' in el) {{ el.focus(); el.value = text; el.dispatchEvent(new Event('input', {{ bubbles: true }})); return true; }}
                return false;
            }}
            var active = document.activeElement;
            if (apply(active)) return true;
            var candidates = Array.from(document.querySelectorAll('textarea, input[type=text], input[type=email], input[type=search], [contenteditable="true"]'));
            for (var i = 0; i < candidates.length; i++) {{ if (apply(candidates[i])) return true; }}
            return false;
        }})(%s);
        """ % payload
        browser.page().runJavaScript(js, lambda ok: self._on_page_change_applied(bool(ok)))

    def _on_page_change_applied(self, success):
        if success:
            self.set_ai_status("AI draft inserted into the current page.")
            self.log_decision("AI_EDIT", "Draft applied to page element.")
            self.record_action_snapshot("AI draft applied", self.page_context_url or "local")
            self.pending_change_text = None
        else:
            self.set_ai_status("No editable field found for the AI draft.")
            self.log_decision("AI_EDIT_FAIL", "Could not apply draft to page.")

    def discard_ai_change_preview(self):
        self.pending_change_text = None
        self.set_ai_status("AI draft preview discarded.")
        self.log_decision("AI_EDIT", "Draft rejected by user.")

    def record_action_snapshot(self, title, url):
        snap = {"title": title, "url": url, "timestamp": time.time()}
        self.action_snapshots.insert(0, snap)
        self.action_snapshots = self.action_snapshots[:10]
        self.refresh_action_drawer()

    def revert_last_action(self):
        if not self.action_snapshots:
            self.set_ai_status("No prior action snapshot to revert.")
            return
        snap = self.action_snapshots[0]
        browser = self.get_current_browser()
        if browser and snap.get("url"):
            browser.setUrl(QUrl(snap["url"]))
            self.set_ai_status("Reverting to last saved browser snapshot.")
            self.log_decision("Revert", snap.get("title", "Snapshot"))
        else:
            self.set_ai_status("No snapshot URL available to restore.")

    def restore_snapshot(self, action_label):
        title = action_label.replace("Restore:", "").strip()
        for snap in self.action_snapshots:
            if snap.get("title", "").startswith(title):
                browser = self.get_current_browser()
                if browser and snap.get("url"):
                    browser.setUrl(QUrl(snap["url"]))
                    self.set_ai_status(f"Restored snapshot: {snap.get('title')}")
                    self.log_decision("Restore", snap.get("title"))
                return

    def create_semantic_tab_summary(self, widget, title):
        if not title:
            return
        tags = [word.lower() for word in re.findall(r'\w+', title) if len(word) > 3][:6]
        summary = title
        if widget == self.tabs.currentWidget() and self.page_context_summary:
            summary = self.page_context_summary.split('.')[0]
        self.tab_summaries[widget] = {
            "title": title,
            "tags": tags,
            "summary": summary,
            "created": time.time(),
        }

    def get_current_browser(self):
        browser = self.tabs.currentWidget()
        return browser if isinstance(browser, QWebEngineView) else None

    def _needs_page_context(self, query):
        triggers = [
            "page", "webpage", "website", "browser", "email", "click", "scroll",
            "compose", "draft", "form", "submit", "button", "link", "read",
            "review", "summarize", "research", "copy", "paste", "login", "write",
        ]
        q = query.lower()
        return any(t in q for t in triggers)

    def summarize_html_page(self, html, title="Page"):
        try:
            soup = BeautifulSoup(html, "html.parser")
            headings = [h.get_text(strip=True) for h in soup.find_all(["h1", "h2", "h3"])][:5]
            paragraphs = [p.get_text(strip=True) for p in soup.find_all("p") if p.get_text(strip=True)][:6]
            summary_text = " ".join(headings + paragraphs)
            if not summary_text:
                summary_text = soup.get_text(separator=" ", strip=True)[:1200]
            if len(summary_text) > 600:
                summary_text = summary_text[:600] + "..."
            return f"Page title: {title}\nHeadings: {', '.join(headings) if headings else 'No headings found.'}\nExtract: {summary_text}"
        except Exception:
            return f"Page title: {title}. Could not summarize HTML content."

    def decompose_query(self, query):
        if len(query.split()) < 12:
            return []
        steps = []
        if "research" in query.lower() or "find" in query.lower() or "summary" in query.lower():
            steps.append("Survey the page and extract the primary takeaways")
        if "email" in query.lower() or "compose" in query.lower() or "draft" in query.lower():
            steps.append("Identify the recipient and compose a draft in the page context")
        if "click" in query.lower() or "submit" in query.lower() or "navigate" in query.lower():
            steps.append("Find the target element and highlight the intended action")
        steps.append("Produce the final response with confidence and recommended next steps")
        return list(dict.fromkeys(steps))[:4]

    def critic_review(self, answer, query):
        if not answer or len(answer) < 20:
            return answer
        if "error" in answer.lower() or "couldn't" in answer.lower() or "i couldn't" in answer.lower():
            return answer
        critique = []
        if "draft" in query.lower() or "email" in query.lower():
            critique.append("Check that the tone is polite and the message is clear.")
        if "code" in query.lower() or "script" in query.lower():
            critique.append("Validate that the code is syntactically correct and imports are included.")
        if critique:
            answer = answer + "\n\n[CRITIC CHECK] " + " ".join(critique)
        return answer

    def compute_confidence_score(self, answer, query=""):
        base = min(99, max(60, int(len(answer) / 12))) if answer else 40
        if "wikipedia" in answer.lower() or "couldn't" in answer.lower():
            base = max(45, base - 20)
        if any(word in query.lower() for word in ["email", "compose", "submit"]):
            base = min(98, base + 4)
        return base

    def open_ai_perspective(self):
        self.ai_perspective_active = not self.ai_perspective_active
        title = "AI Perspective" if self.ai_perspective_active else "Crimson"
        self.ai_dock.setWindowTitle(title)
        self.set_ai_status("AI Perspective active" if self.ai_perspective_active else "AI Perspective off")
        self.update_tab_perspective_badges()

    def update_tab_perspective_badges(self):
        for browser, data in list(self.tab_summaries.items()):
            idx = self.tabs.indexOf(browser)
            if idx == -1:
                continue
            label = data.get("title", "Node")
            if self.ai_perspective_active:
                badge = data.get("tags", [])[:2]
                summary_badge = data.get("summary", "")
                suffix_parts = []
                if badge:
                    suffix_parts.append(', '.join(badge))
                if summary_badge:
                    cleaned = summary_badge[:24].replace('\n', ' ').strip()
                    suffix_parts.append(cleaned)
                suffix = f" [{' | '.join(suffix_parts)}]" if suffix_parts else ""
                self.tabs.setTabText(idx, (label[:12] + ".." if len(label) > 12 else label) + suffix)
            else:
                self.tabs.setTabText(idx, (label[:15] + "..") if len(label) > 15 else label)

    def build_ghost_overlay(self):
        self.ghost_band = QRubberBand(QRubberBand.Rectangle, self)
        self.ghost_band.setStyleSheet("border: 2px solid #82b1ff;")
        self.ghost_label = QLabel(self)
        self.ghost_label.setStyleSheet(
            "background: rgba(20, 25, 40, 0.8); color: #E1F5FE; padding: 6px; border-radius: 6px;"
        )
        self.ghost_label.hide()
        self.ghost_cancel_btn = QPushButton("✕", self)
        self.ghost_cancel_btn.setFixedSize(24, 24)
        self.ghost_cancel_btn.setStyleSheet(
            "background: #b71c1c; color:#fff; border:none; border-radius:12px;"
        )
        self.ghost_cancel_btn.hide()
        self.ghost_cancel_btn.clicked.connect(self.hide_ghost_overlay)
        self.ghost_timer = QTimer(self)
        self.ghost_timer.setSingleShot(True)
        self.ghost_timer.timeout.connect(self.hide_ghost_overlay)

    def hide_ghost_overlay(self):
        try:
            self.ghost_band.hide()
            self.ghost_label.hide()
            self.ghost_cancel_btn.hide()
        except Exception:
            pass

    def _display_ghost_target(self, browser, rect, action_text="AI Intent"):
        if not rect:
            return
        try:
            widget_pos = browser.mapToGlobal(QPoint(0, 0))
            main_pos = self.mapFromGlobal(widget_pos)
            x = int(main_pos.x() + rect["x"])
            y = int(main_pos.y() + rect["y"])
            w = int(rect["w"])
            h = int(rect["h"])
            self.ghost_band.setGeometry(QRect(x, y, w, h))
            self.ghost_band.show()
            self.ghost_label.setText(f"{action_text}: {rect.get('label','target')}"[:80])
            self.ghost_label.adjustSize()
            self.ghost_label.move(x, max(0, y - self.ghost_label.height() - 8))
            self.ghost_label.show()
            self.ghost_cancel_btn.move(x + w - self.ghost_cancel_btn.width() - 6, y + 6)
            self.ghost_cancel_btn.show()
            self.ghost_timer.start(2800)
        except Exception:
            pass

    def highlight_intent_for_query(self, query):
        browser = self.get_current_browser()
        if not browser:
            return
        selector = json.dumps(query[:120])
        js = """
        (function() {
            var text = {selector}.toLowerCase();
            var elements = Array.from(document.querySelectorAll('button, a, input, [role="button"], [type="submit"]'));
            for (var el of elements) {
                var label = (el.innerText || el.value || el.getAttribute('aria-label') || el.title || '').toLowerCase();
                if (label.includes(text) && el.getBoundingClientRect().width > 20) {
                    var r = el.getBoundingClientRect();
                    return {x:r.left, y:r.top, w:r.width, h:r.height, label:label};
                }
            }
            var fallback = elements[0];
            if (fallback) {var r=fallback.getBoundingClientRect(); return {x:r.left,y:r.top,w:r.width,h:r.height,label:(fallback.innerText||fallback.value||'button')};}
            return null;
        })();
        """
        js = js.replace('{selector}', selector)
        browser.page().runJavaScript(js, lambda rect: self._display_ghost_target(browser, rect, "AI Target"))

    def toggle_developer_ai_mode(self):
        self.developer_ai_mode = not self.developer_ai_mode
        self.set_ai_status("Developer AI Mode enabled" if self.developer_ai_mode else "Developer AI Mode disabled")
        browser = self.get_current_browser()
        if browser and self.developer_ai_mode:
            self.inject_semantic_tags(browser)

    def inject_semantic_tags(self, browser):
        if not browser:
            return
        js = """
        (function() {
            var nodes = Array.from(document.querySelectorAll('button, a, input, [role="button"], [type="submit"]'));
            nodes.forEach(function(el) {
                var label = (el.innerText || el.value || el.getAttribute('aria-label') || el.title || 'action').trim();
                if (!label) return;
                var badge = document.createElement('span');
                badge.textContent = 'AI:' + label.slice(0, 14);
                badge.style.position = 'absolute';
                badge.style.zIndex = 99999;
                badge.style.background = 'rgba(33, 150, 243, 0.85)';
                badge.style.color = '#fff';
                badge.style.fontSize = '10px';
                badge.style.padding = '2px 4px';
                badge.style.borderRadius = '3px';
                badge.style.pointerEvents = 'none';
                badge.style.top = (el.getBoundingClientRect().top + window.scrollY) + 'px';
                badge.style.left = (el.getBoundingClientRect().left + window.scrollX) + 'px';
                document.body.appendChild(badge);
            });
        })();
        """
        browser.page().runJavaScript(js)

    def save_page_brain_checkpoint(self, query, answer):
        checkpoint = {
            "timestamp": datetime.datetime.utcnow().isoformat(),
            "query": query,
            "answer": answer,
            "page_context_url": self.page_context_url,
            "page_summary": self.page_context_summary,
        }
        self.brain_state.setdefault("checkpoints", []).insert(0, checkpoint)
        self.brain_state["last_tasks"] = self.decompose_query(query)
        self.brain_state["confidence"] = self.compute_confidence_score(answer, query)
        self.save_brain_state()

    def display_source_overview(self, ans):
        """Renders the AI-generated architectural report."""
        self.overview_out.setHtml(
            f"<h3 style='color:#FF6600;'>TITAN_KERNEL_INTELLIGENCE</h3>"
            f"<hr style='border-color:#333;'>"
            f"<div style='color:#ccc; line-height:1.6;'>{ans}</div>"
        )

    # --- TITAN EYES & EVENT FILTERS ---
    def eventFilter(self, source, event):
        if source == self.tabs.tabBar() and event.type() == QEvent.MouseMove:
            tab_index = self.tabs.tabBar().tabAt(event.pos())
            if tab_index in self.tab_previews:
                QToolTip.showText(event.globalPos(), "", self.tabs)
                self.show_titan_eye(tab_index)
        return super().eventFilter(source, event)

    def update_tab_preview(self, index):
        if index != -1 and self.tabs.count() > 0:
            for i in range(self.tabs.count()):
                if i != index:
                    try:
                        w = self.tabs.widget(i)
                        if not w or not w.isWidgetType(): # Basic sanity check
                            continue
                        px = w.grab().scaled(
                            250, 180, Qt.KeepAspectRatio, Qt.SmoothTransformation
                        )
                        self.tab_previews[i] = px
                    except (RuntimeError, Exception):
                        pass

    def show_titan_eye(self, index):
        if index not in self.tab_previews:
            return
        if not hasattr(self, "preview_popup") or self.preview_popup is None:
            self.preview_popup = QLabel(
                self, flags=Qt.ToolTip | Qt.FramelessWindowHint
            )
        self.preview_popup.setPixmap(self.tab_previews[index])
        pos = self.tabs.tabBar().tabRect(index).topLeft()
        g_pos = self.tabs.tabBar().mapToGlobal(pos)
        self.preview_popup.move(g_pos.x() + 10, g_pos.y() + 30)
        self.preview_popup.show()

        if hasattr(self, "preview_timer") and self.preview_timer is not None:
            self.preview_timer.stop()
        else:
            self.preview_timer = QTimer(self)
            self.preview_timer.setSingleShot(True)
            self.preview_timer.timeout.connect(self.preview_popup.hide)
        self.preview_timer.start(2000)

    # --- LOGIC & SYSTEM METHODS ---
    def log_to_terminal(self, msg, is_html=False):
        time_str = datetime.datetime.now().strftime("%H:%M:%S")
        if hasattr(self, 'terminal_out') and self.terminal_out is not None:
            try:
                self.terminal_out.append(f"[{time_str}] {msg}")
            except Exception:
                pass
        if not is_html:
            # Only write plain-text messages to the log file
            self.manager.log_event(msg)

    def _on_forensics_event(self, entry):
        """Callback for live network interception events."""
        status = "[BLOCKED]" if entry['blocked'] else "[CLEAR]"
        line = f"[{entry['timestamp']}] {status} {entry['category']} -> {entry['url'][:80]}..."
        self.audit_log.addItem(line)
        self.audit_log.scrollToBottom()
        
        # Update site security stats based on interceptor data
        browser = self.tabs.currentWidget()
        if browser not in self.site_security_stats:
            self.site_security_stats[browser] = {"score_parts": {}, "reasons": set()}
        
        stats = self.site_security_stats[browser]
        
        if entry['blocked']:
            if "TRACKER" in entry['category']:
                stats["reasons"].add("trackers blocked")
                count = stats["score_parts"].get("tracker", 0) + 1
                stats["score_parts"]["tracker"] = count
            
            if entry.get("threats"):
                for threat in entry["threats"]:
                    if threat == "suspicious":
                        stats["reasons"].add("suspicious scripts detected")
                        stats["score_parts"]["suspicious"] = 1
                    elif threat == "obfuscated":
                        stats["reasons"].add("obfuscated code detected")
                        stats["score_parts"]["obfuscated"] = 1
                    elif threat == "malware":
                        stats["reasons"].add("potential malware detected")
                        stats["score_parts"]["malware"] = 1
        
        self.update_security_ui()
        
        # Update bloat score display
        score = self.interceptor.get_bloat_score()
        self.bloat_label.setText(f"BLOAT_SCORE: {score}%")

    def calculate_site_risk(self, browser):
        if browser not in self.site_security_stats:
            return 0, "🟢", []
        
        data = self.site_security_stats[browser]
        parts = data["score_parts"]
        score = 0
        
        # Tracker Scoring
        t_count = parts.get("tracker", 0)
        if t_count == 1: score += self.risk_markers["tracker"]
        elif t_count > 1: score += self.risk_markers["multi_tracker"]
        
        # Other markers
        for key in ["fingerprint", "suspicious", "unknown_domain", "permission", "obfuscated", "malware"]:
            if parts.get(key):
                score += self.risk_markers[key]
        
        score = min(score, 100)
        
        dot = "🟢"
        if score >= 70: dot = "🔴"
        elif score >= 30: dot = "🟡"
        
        return score, dot, sorted(list(data["reasons"]))

    def update_security_ui(self):
        browser = self.tabs.currentWidget()
        if not browser: return
        
        score, dot, reasons = self.calculate_site_risk(browser)
        self.btn_security.setText(f"{dot} {score}")
        
        # Dynamic styling
        color = "#00FF41" if score < 30 else ("#FFCC00" if score < 70 else "#FF0000")
        self.btn_security.setStyleSheet(f"color: {color}; font-weight: bold; border: 1px solid {color}44;")
        
        # High-fidelity tooltip logic
        status_text = "Safe Site" if score < 30 else ("Caution Site" if score < 70 else "Dangerous Site")
        reason_list = "\n".join([f"• {r}" for r in reasons]) if reasons else "• No major threats detected"
        
        tip = f"{dot} Risk Level: {score}\n\nStatus: {status_text}\nReasons:\n{reason_list}"
        self.btn_security.setToolTip(tip)

    def show_forensics_report(self):
        """Forces the Hub to show the Audit tab."""
        self.hub_tabs.setCurrentIndex(2)
        self.hub_dock.show()

    def toggle_narrator(self):
        self.narrator_on = not self.narrator_on
        self.log_to_terminal(
            f"NARRATOR: {'ONLINE' if self.narrator_on else 'OFFLINE'}"
        )

        if self.narrator_on:
            current_view = self.tabs.currentWidget()
            if current_view and current_view.page().hasSelection():
                selected_text = current_view.page().selectedText()
                self.read_aloud(selected_text)
            else:
                self.read_aloud(
                    "Titan Narrator activated. Please highlight text to read."
                )

    def read_aloud(self, text):
        if self.narrator_on:
            QTimer.singleShot(1, lambda: self.speech_engine.say(text))
            QTimer.singleShot(2, lambda: self.speech_engine.runAndWait())

    def execute_code(self, code_str=None):
        if not self.is_owner:
            self.log_to_terminal("[ ACCESS DENIED ] TITAN SUITE: Python Executor requires Owner authentication.")
            if hasattr(self, 'settings_dock') and not self.settings_dock.isVisible():
                self.settings_dock.show()
            return
        code = code_str or self.cr_in.toPlainText()
        self.log_to_terminal("--- EXECUTING SCRIPT ---")
        if hasattr(self, 'settings_dock') and not self.settings_dock.isVisible():
            self.settings_dock.show()

        # Sandboxed globals — only expose safe builtins
        safe_globals = {
            "__builtins__": {
                "print": print, "range": range, "len": len, "int": int,
                "float": float, "str": str, "list": list, "dict": dict,
                "tuple": tuple, "set": set, "bool": bool, "abs": abs,
                "max": max, "min": min, "sum": sum, "sorted": sorted,
                "enumerate": enumerate, "zip": zip, "map": map,
                "filter": filter, "type": type, "isinstance": isinstance,
                "round": round, "pow": pow, "hex": hex, "bin": bin,
            },
            "math": math,
            "requests": requests,
        }
        with stdoutIO() as s:
            try:
                exec(code, safe_globals)
            except Exception as e:
                print(f"CRITICAL ERROR: {e}")
        for line in s.getvalue().splitlines():
            if line.strip():
                self.log_to_terminal(f"> {line}")

    def solve_algebra(self):
        if not self.is_owner:
            self.m_out.setText("[ ACCESS DENIED ]")
            return
        expr = self.m_in.text().strip().replace("x", "*")
        # Only allow safe math characters
        if re.match(r'^[\d\s\+\-\*/\.\(\)%]+$', expr):
            try:
                result = eval(expr, {"__builtins__": {}}, {})
                self.m_out.setText(f"RES: {result}")
            except Exception:
                self.m_out.setText("SYNTAX_ERR")
        else:
            self.m_out.setText("INVALID_INPUT")

    def trigger_tab_custom_search(self, browser, query, url_str):
        if not query:
            return
        loading_html = f"""
        <!DOCTYPE html><html><head><style>
            body {{
                background: #050505; color: {self.theme_hex};
                font-family: 'Consolas', monospace;
                display: flex; flex-direction: column;
                justify-content: center; align-items: center;
                height: 100vh; margin: 0;
            }}
            .loader {{
                border: 4px solid #111;
                border-top: 4px solid {self.theme_hex};
                border-radius: 50%;
                width: 50px;
                height: 50px;
                animation: spin 1s linear infinite;
                margin-bottom: 20px;
            }}
            @keyframes spin {{
                0% {{ transform: rotate(0deg); }}
                100% {{ transform: rotate(360deg); }}
            }}
            .text {{
                font-size: 16px; letter-spacing: 2px; text-transform: uppercase;
                font-weight: bold;
            }}
        </style></head><body>
            <div class="loader"></div>
            <div class="text">[ SCRAPING INTEL FOR: {query} ]</div>
        </body></html>
        """
        browser.setHtml(loading_html, QUrl(url_str))
        
        worker = GlobalScraper(query, selected_engine=None)
        
        def on_results(payload):
            if not payload:
                return
            data = payload[0] if isinstance(payload, list) else payload
            results_html = self._render_custom_search_html(data)
            browser.setHtml(results_html, QUrl(url_str))
            
        worker.results_ready.connect(on_results)
        worker.start()
        self._track_thread(worker)

    def _render_custom_search_html(self, data):
        query = (data.get("query", "") or "").strip()
        items = data.get("websites", [])
        img_items = data.get("images", [])
        news_items = data.get("news", [])
        video_items = data.get("videos", [])
        music_items = data.get("music", [])
        
        # Scoring/Ranking algorithm
        query_words = [w.lower() for w in query.split() if len(w) > 1]
        scored_items = []
        for item in items:
            title = (item.get("title") or "").strip()
            desc = (item.get("description") or "").strip()
            url = (item.get("url") or "").strip()
            
            score = 50
            title_lower = title.lower()
            desc_lower = desc.lower()
            
            if query.lower() in title_lower:
                score += 30
            if query.lower() in desc_lower:
                score += 15
                
            for word in query_words:
                if word in title_lower:
                    score += 8
                if word in desc_lower:
                    score += 3
                    
            if url.startswith("https://"):
                score += 5
                
            scored_items.append((score, item))
            
        scored_items.sort(key=lambda x: x[0], reverse=True)

        cards_html = ""
        for idx, (score, item) in enumerate(scored_items[:RESULT_LIMITS["websites"]], start=1):
            title = (item.get("title") or "Untitled result").strip()
            url = (item.get("url") or "").strip()
            desc = (item.get("description") or "").strip()
            engine = (item.get("engine") or "Unknown").upper()
            relevance = min(100, score)
            try:
                from urllib.parse import urlparse as _up
                domain = _up(url).netloc or url[:30]
            except Exception:
                domain = url[:30]
            favicon_url = f"https://www.google.com/s2/favicons?domain={domain}&sz=16"
            bar_color = self.theme_hex if relevance >= 70 else ("#f5a623" if relevance >= 50 else "#666")
            safe_title = title.replace("'", "&#39;").replace('"', '&quot;')[:90]
            safe_desc = desc.replace("'", "&#39;").replace('"', '&quot;')[:200]
            safe_url = url.replace('"', '&quot;')
            cards_html += f"""
                <div class='result-card' onclick="window.location.href='{safe_url}'" style="cursor:pointer;">
                    <div class='result-header'>
                        <div style="display:flex;align-items:center;gap:8px;">
                            <img src='{favicon_url}' width='14' height='14' style='border-radius:2px;flex-shrink:0;' onerror="this.style.display='none'">
                            <span class='result-rank'>#{idx}</span>
                        </div>
                        <span class='result-score'>{relevance}%</span>
                    </div>
                    <div class='relevance-bar-wrap'><div class='relevance-bar' style='width:{relevance}%;background:{bar_color};'></div></div>
                    <div class='result-body'>
                        <div class='result-title'><a href='{safe_url}' onclick="event.stopPropagation();">{safe_title}</a></div>
                        <div class='result-url'>{domain}</div>
                        <div class='result-desc'>{safe_desc}</div>
                        <div class='result-footer'>via {engine}</div>
                    </div>
                </div>
            """

        if not cards_html:
            cards_html = "<div class='empty'>🔍 No results returned for this query. Try different keywords.</div>"

        # Build image cards
        img_html = ""
        for idx, item in enumerate(img_items[:RESULT_LIMITS["images"]], start=1):
            title = (item.get("title") or "Image").strip()[:60]
            url = (item.get("url") or "").strip()
            safe_url = url.replace('"', '&quot;')
            img_html += f"<div class='img-card' onclick=\"window.location.href='{safe_url}'\" title='{title}'><div class='img-placeholder'>🖼️</div><div class='img-label'>{title[:30]}</div></div>"
        if not img_html:
            img_html = "<div class='empty'>No images found.</div>"

        # Build news cards
        news_html = ""
        for idx, item in enumerate(news_items[:RESULT_LIMITS["news"]], start=1):
            title = (item.get("title") or "News").strip()[:80]
            url = (item.get("url") or "").strip()
            desc = (item.get("description") or "").strip()[:160]
            safe_url = url.replace('"', '&quot;')
            news_html += f"""<div class='news-card' onclick="window.location.href='{safe_url}'">
                <div class='news-num'>{idx}</div>
                <div class='news-body'><div class='news-title'>{title}</div><div class='news-desc'>{desc}</div></div>
            </div>"""
        if not news_html:
            news_html = "<div class='empty'>No news found.</div>"

        # Build video cards
        vid_html = ""
        for idx, item in enumerate(video_items[:RESULT_LIMITS["videos"]], start=1):
            title = (item.get("title") or "Video").strip()[:60]
            url = (item.get("url") or "").strip()
            safe_url = url.replace('"', '&quot;')
            vid_html += f"<div class='vid-card' onclick=\"window.location.href='{safe_url}'\"><div class='vid-thumb'>&#9654;&#65039;</div><div class='vid-title'>{title}</div></div>"
        if not vid_html:
            vid_html = "<div class='empty'>No videos found.</div>"

        # Build music cards
        music_html = ""
        for idx, item in enumerate(music_items[:RESULT_LIMITS["music"]], start=1):
            title = (item.get("title") or "Music").strip()[:60]
            url = (item.get("url") or "").strip()
            safe_url = url.replace('"', '&quot;')
            music_html += f"<div class='music-card' onclick=\"window.location.href='{safe_url}'\"><span>&#127925;</span><span class='music-title'>{title}</span></div>"
        if not music_html:
            music_html = "<div class='empty'>No music found.</div>"

        summary_text = ""
        try:
            summary = wikipedia_summary(query, sentences=3)
            summary_text = summary.replace("\n", "<br>")
        except Exception:
            summary_text = "Wikipedia summary unavailable for this query."

        escaped_query = query.replace('"', '&quot;')
        total_results = len(items) + len(img_items) + len(news_items) + len(video_items) + len(music_items)
        th = self.theme_hex

        return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<title>BLOXCY - {escaped_query}</title>
<style>
*,*::before,*::after{{box-sizing:border-box;margin:0;padding:0;}}
html,body{{background:#050505;color:#e2e2e2;font-family:'Segoe UI',system-ui,sans-serif;font-size:14px;line-height:1.5;min-height:100vh;}}
.top-bar{{display:flex;align-items:center;gap:16px;padding:12px 24px;background:#090909;border-bottom:1px solid #1c1c1c;position:sticky;top:0;z-index:100;}}
.brand-logo{{display:flex;align-items:center;text-decoration:none;flex-shrink:0;}}
.brand-b{{font-size:28px;font-weight:900;color:{th};letter-spacing:-1px;line-height:1;text-shadow:0 0 18px {th}88;}}
.brand-rest{{font-size:28px;font-weight:900;color:#fff;letter-spacing:-1px;line-height:1;}}
.search-form{{flex:1;display:flex;align-items:center;max-width:680px;background:#141414;border:1.5px solid #2a2a2a;border-radius:28px;padding:0 4px 0 18px;transition:border-color .25s,box-shadow .25s;}}
.search-form:focus-within{{border-color:{th};box-shadow:0 0 0 3px {th}22;}}
.search-input{{flex:1;border:none;background:transparent;color:#fff;font-size:15px;padding:11px 0;outline:none;font-family:inherit;}}
.search-btn{{background:{th};border:none;color:#000;font-weight:700;font-size:13px;padding:8px 18px;border-radius:22px;cursor:pointer;transition:filter .2s;}}
.search-btn:hover{{filter:brightness(1.15);}}
.result-meta{{font-size:11px;color:#666;padding:6px 24px 0;}}
.tab-nav{{display:flex;padding:0 24px;border-bottom:1px solid #1c1c1c;background:#090909;position:sticky;top:57px;z-index:90;overflow-x:auto;}}
.tab-btn{{padding:11px 16px;font-size:13px;font-weight:500;color:#666;background:none;border:none;border-bottom:2px solid transparent;cursor:pointer;transition:all .2s;font-family:inherit;white-space:nowrap;}}
.tab-btn:hover{{color:#fff;}}
.tab-btn.active{{color:{th};font-weight:700;border-bottom-color:{th};}}
.tab-count{{display:inline-block;background:#1e1e1e;color:#555;font-size:10px;font-weight:700;padding:1px 6px;border-radius:10px;margin-left:3px;}}
.main-layout{{display:grid;grid-template-columns:1fr 300px;gap:24px;padding:20px 24px 60px;max-width:1400px;}}
.tab-panel{{display:none;}}
.tab-panel.active{{display:block;}}
.results-grid{{display:grid;grid-template-columns:repeat(2,1fr);gap:14px;}}
.result-card{{background:#0d0d0d;border:1px solid #1c1c1c;border-radius:16px;padding:16px;display:flex;flex-direction:column;gap:10px;transition:border-color .2s,transform .2s,box-shadow .2s;cursor:pointer;position:relative;overflow:hidden;}}
.result-card::before{{content:'';position:absolute;top:0;left:0;right:0;height:2px;background:linear-gradient(90deg,{th},transparent);opacity:0;transition:opacity .2s;}}
.result-card:hover{{border-color:{th}55;transform:translateY(-3px);box-shadow:0 8px 32px rgba(0,0,0,.6);}}
.result-card:hover::before{{opacity:1;}}
.result-header{{display:flex;justify-content:space-between;align-items:center;}}
.result-rank{{background:{th};color:#000;font-weight:800;font-size:10px;padding:3px 9px;border-radius:20px;}}
.result-score{{font-size:11px;color:#666;font-weight:600;}}
.relevance-bar-wrap{{height:3px;background:#1e1e1e;border-radius:2px;overflow:hidden;}}
.relevance-bar{{height:100%;border-radius:2px;transition:width .8s cubic-bezier(.23,1,.32,1);}}
.result-body{{display:flex;flex-direction:column;gap:5px;}}
.result-title a{{color:#fff;text-decoration:none;font-size:14px;font-weight:600;line-height:1.4;transition:color .2s;}}
.result-title a:hover{{color:{th};}}
.result-url{{color:#4a7c59;font-size:11px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}}
.result-desc{{color:#aaa;font-size:12px;line-height:1.55;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden;}}
.result-footer{{margin-top:4px;font-size:10px;color:#444;text-align:right;font-weight:600;text-transform:uppercase;letter-spacing:.5px;}}
.img-grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;}}
.img-card{{background:#0d0d0d;border:1px solid #1c1c1c;border-radius:12px;cursor:pointer;transition:transform .2s,border-color .2s;aspect-ratio:16/10;display:flex;flex-direction:column;align-items:center;justify-content:center;}}
.img-card:hover{{transform:scale(1.03);border-color:{th};}}
.img-placeholder{{font-size:32px;}}
.img-label{{font-size:10px;color:#666;text-align:center;padding:4px 6px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;width:100%;}}
.news-list{{display:flex;flex-direction:column;gap:12px;}}
.news-card{{display:flex;gap:14px;padding:14px 16px;background:#0d0d0d;border:1px solid #1c1c1c;border-radius:14px;cursor:pointer;transition:border-color .2s,transform .2s;align-items:flex-start;}}
.news-card:hover{{border-color:{th}55;transform:translateX(4px);}}
.news-num{{font-size:20px;font-weight:900;color:{th}33;min-width:30px;text-align:center;line-height:1;}}
.news-body{{flex:1;}}
.news-title{{font-size:14px;font-weight:600;color:#fff;margin-bottom:4px;}}
.news-desc{{font-size:12px;color:#666;}}
.vid-grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;}}
.vid-card{{background:#0d0d0d;border:1px solid #1c1c1c;border-radius:14px;overflow:hidden;cursor:pointer;transition:transform .2s,border-color .2s;}}
.vid-card:hover{{transform:translateY(-3px);border-color:{th};}}
.vid-thumb{{background:#111;height:100px;display:flex;align-items:center;justify-content:center;font-size:36px;}}
.vid-title{{padding:10px 12px;font-size:12px;color:#ddd;overflow:hidden;text-overflow:ellipsis;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;}}
.music-list{{display:flex;flex-direction:column;gap:8px;}}
.music-card{{display:flex;align-items:center;gap:12px;padding:12px 16px;background:#0d0d0d;border:1px solid #1c1c1c;border-radius:12px;cursor:pointer;transition:border-color .2s;}}
.music-card:hover{{border-color:{th};}}
.music-title{{font-size:13px;color:#ddd;}}
.sidebar{{display:flex;flex-direction:column;gap:16px;}}
.summary-card{{background:#0d0d0d;border:1px solid #1c1c1c;border-radius:18px;padding:20px;position:sticky;top:100px;}}
.summary-header{{display:flex;align-items:center;gap:10px;margin-bottom:14px;padding-bottom:12px;border-bottom:1px solid #1c1c1c;}}
.wiki-icon{{width:28px;height:28px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;font-size:14px;font-weight:900;color:#000;flex-shrink:0;}}
.summary-heading{{font-size:12px;font-weight:700;color:{th};letter-spacing:.5px;text-transform:uppercase;}}
.summary-body{{color:#bbb;font-size:13px;line-height:1.7;}}
.summary-tag{{display:inline-block;margin-top:14px;padding:4px 12px;background:{th}22;color:{th};border-radius:20px;font-size:11px;font-weight:600;}}
.empty{{color:#555;font-size:14px;padding:60px 20px;text-align:center;grid-column:1/-1;}}
</style>
</head>
<body>
<div class="top-bar">
  <a href="bloxcy-ext://home" class="brand-logo">
    <span class="brand-b">B</span><span class="brand-rest">LOXCY</span>
  </a>
  <form class="search-form" onsubmit="event.preventDefault();window.location.href='bloxcy-ext://search?q='+encodeURIComponent(document.getElementById('sq').value);">
    <input type="text" id="sq" class="search-input" value="{escaped_query}" placeholder="Search the web..." autofocus autocomplete="off">
    <button type="submit" class="search-btn">Search</button>
  </form>
</div>
<div class="result-meta">About {total_results} results for <strong style="color:#fff;">{escaped_query}</strong></div>
<div class="tab-nav">
  <button class="tab-btn active" onclick="switchTab('all',this)">&#127760; All<span class="tab-count">{len(items)}</span></button>
  <button class="tab-btn" onclick="switchTab('images',this)">&#128444; Images<span class="tab-count">{len(img_items)}</span></button>
  <button class="tab-btn" onclick="switchTab('news',this)">&#128240; News<span class="tab-count">{len(news_items)}</span></button>
  <button class="tab-btn" onclick="switchTab('videos',this)">&#127916; Videos<span class="tab-count">{len(video_items)}</span></button>
  <button class="tab-btn" onclick="switchTab('music',this)">&#127925; Music<span class="tab-count">{len(music_items)}</span></button>
</div>
<div class="main-layout">
  <div>
    <div id="tab-all" class="tab-panel active"><div class="results-grid">{cards_html}</div></div>
    <div id="tab-images" class="tab-panel"><div class="img-grid">{img_html}</div></div>
    <div id="tab-news" class="tab-panel"><div class="news-list">{news_html}</div></div>
    <div id="tab-videos" class="tab-panel"><div class="vid-grid">{vid_html}</div></div>
    <div id="tab-music" class="tab-panel"><div class="music-list">{music_html}</div></div>
  </div>
  <div class="sidebar">
    <div class="summary-card">
      <div class="summary-header">
        <div class="wiki-icon">W</div>
        <div class="summary-heading">Wikipedia</div>
      </div>
      <div class="summary-body">{summary_text}</div>
      <span class="summary-tag">&#128269; {escaped_query}</span>
    </div>
  </div>
</div>
<script>
function switchTab(name,btn){{
  document.querySelectorAll('.tab-panel').forEach(p=>p.classList.remove('active'));
  document.querySelectorAll('.tab-btn').forEach(b=>b.classList.remove('active'));
  document.getElementById('tab-'+name).classList.add('active');
  btn.classList.add('active');
}}
window.addEventListener('load',function(){{
  document.querySelectorAll('.relevance-bar').forEach(function(bar){{
    var w=bar.style.width; bar.style.width='0';
    setTimeout(function(){{bar.style.width=w;}},100);
  }});
}});
</script>
</body>
</html>
"""



    def _on_global_search_result(self, payload):
        if not payload:
            return
        data = payload[0] if isinstance(payload, list) else payload
        self.feed_out.setHtml(self._render_custom_search_html(data))

    def refresh_feed(self):
        """Dispatches an asynchronous worker to fetch latest intelligence news."""
        query = self.omni_bar.text().strip()
        if not query:
            self.feed_out.setPlainText("[SEARCH] Type a query in the Omni bar first.")
            return

        self.log_to_terminal("FEED: FETCHING_LATEST_INTEL_NODES...")
        worker = GlobalScraper(query, selected_engine=None)
        worker.results_ready.connect(self._on_global_search_result)
        worker.start()

    def run_vision_scan(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "Select Image", "", "Images (*.png *.jpg *.jpeg)"
        )
        if file:
            self.v_out.setText("SCANNING...")
            self.v_thread = VisionCore(file)
            self._track_thread(self.v_thread)
            self.v_thread.vision_ready.connect(lambda txt: self.v_out.setText(txt))
            self.v_thread.start()

    def _resolve_dependencies(self, code):
        """Module Dependency Resolver — automatically detects and adds missing imports."""
        deps = {
            "SQLiteDatabaseSystem": ["import sqlite3"],
            "CreateDatabase": ["import sqlite3"],
            "CreateCursor": ["import sqlite3"],
            "QApplication": ["from PySide6.QtWidgets import QApplication"],
            "QMainWindow": ["from PySide6.QtWidgets import QMainWindow"],
            "requests.get": ["import requests"],
            "os.path": ["import os"],
            "sys.argv": ["import sys"],
            "plt.plot": ["import matplotlib.pyplot as plt"],
            "np.array": ["import numpy as np"],
        }
        added_imports = set()
        for key, imports in deps.items():
            if key in code:
                for imp in imports:
                    if imp not in code:
                        added_imports.add(imp)
        
        if added_imports:
            return "\n".join(list(added_imports)) + "\n\n" + code
        return code

    def _get_project_template(self, name):
        """Project Templates System."""
        templates = {
            "game": {
                "layout": "main.py, assets/, levels/",
                "code": "import pygame\n\nclass Game:\n    def __init__(self):\n        pygame.init()\n        self.screen = pygame.display.set_mode((800, 600))\n\n    def run(self):\n        running = True\n        while running:\n            for event in pygame.event.get():\n                if event.type == pygame.QUIT: running = False\n        pygame.quit()",
                "modules": "pygame, sys, random"
            },
            "calculator": {
                "layout": "calc.py",
                "code": "def add(a, b): return a + b\ndef sub(a, b): return a - b\n# Titan Calculator Template",
                "modules": "math"
            }
        }
        return templates.get(name.lower())

    def manual_ai_query(self, query_override=None, page_html=None, page_summary=None, page_url=None):
        q = query_override or self.ai_in.toPlainText().strip()
        if not q:
            return
        if not query_override:
            self.ai_in.clear()

        # If page context is relevant and not yet captured, fetch HTML before answering.
        browser = self.get_current_browser()
        if browser and self._needs_page_context(q) and page_html is None:
            self.set_ai_status("Analyzing current page for context…")
            browser.page().toHtml(lambda html, query=q, b=browser: self.manual_ai_query(
                query_override=query,
                page_html=html,
                page_summary=self.summarize_html_page(html, b.title() or b.url().toString()),
                page_url=b.url().toString(),
            ))
            self.highlight_intent_for_query(q)
            return

        # 1. Learning System Check
        if q.startswith("/teach "):
            try:
                parts = q[7:].split("=")
                key = parts[0].strip()
                val = parts[1].strip()
                self.manager.learned_patterns[key.lower()] = val
                self.manager.save_learned_patterns()
                self.ai_out.setHtml(f"<b style='color:{self.theme_hex};'>[ LEARNING ] Pattern saved: {key}</b>")
                return
            except Exception:
                self.ai_out.setHtml("<b style='color:red;'>[ ERROR ] Syntax: /teach [name] = [pattern]</b>")
                return

        # Check for learned patterns
        for key, pattern in self.manager.learned_patterns.items():
            if key in q.lower():
                q = q.lower().replace(key, pattern)
                self.statusBar().showMessage(f"[ TITAN ] Applied learned pattern: {key}")

        # 2. Project Templates Check
        if q.startswith("/create template "):
            t_name = q[len("/create template "):].strip()
            template = self._get_project_template(t_name)
            if template:
                self.ai_out.setHtml(f"""
                    <div style='color:{self.theme_hex};'>
                        <h3>PREVIEW: {t_name.upper()} TEMPLATE</h3>
                        <p><b>FILE LAYOUT:</b> {template['layout']}</p>
                        <p><b>MODULES:</b> {template['modules']}</p>
                        <pre style='background:#111; padding:10px;'>{template['code']}</pre>
                        <button onclick="window.location.href='bloxcy-ext://preview-action/accept'">LOAD TEMPLATE</button>
                    </div>
                """)
                self.last_generated_code = template['code']
                return

        # 3. Quick Math Synthesis
        math_result = self._solve_math(q)
        if math_result:
            self.ai_out.setHtml(f"""
                <div style='color:{self.theme_hex}; font-family:Consolas; border: 2px solid {self.theme_hex}; padding: 15px; border-radius: 8px; background: rgba(255, 102, 0, 0.05);'>
                    <h3 style='margin:0; letter-spacing: 2px;'>TITAN_MATH_SYNERGY</h3>
                    <hr style='border: 0; border-top: 1px solid {self.theme_hex}; opacity: 0.3; margin: 10px 0;'>
                    <p style='font-size:18px; font-weight: bold;'>{math_result}</p>
                    <p style='color:#555; font-size:10px; margin-top: 10px;'>[ CALCULATION_COMPLETE_VIA_CORE_KERNEL ]</p>
                </div>
            """)
            return

        # 4. Context Memory (Conversation Awareness)
        context = ""
        if self.chat_history:
            context = "Context of this session:\n"
            for h in self.chat_history[-3:]:
                context += f"User: {h['q']}\nBot: {h['a'][:100]}...\n"

        if page_summary:
            self.page_context_summary = page_summary
            self.page_context_url = page_url
            self.page_context_html = page_html
            self.set_ai_status("Page context captured. Summarizing for response...")
            context += f"\nActive page summary:\n{page_summary}\n"
            self.log_decision("PageSummary", f"Using active page content from {page_url}")
            if "summary" in q.lower() or "research" in q.lower():
                self.add_snapshot_card(f"Page Summary: {page_url}", page_summary)

        if "email" in q.lower() and "follow" in q.lower():
            watcher = {
                "query": q,
                "created": datetime.datetime.utcnow().isoformat(),
                "watch_until": (datetime.datetime.utcnow() + datetime.timedelta(hours=48)).isoformat(),
                "status": "watching",
            }
            self.follow_up_threads.insert(0, watcher)
            self.save_follow_up_threads()
            self.log_decision("FollowUp", f"Added email follow-up watcher for query")

        user_tasks = self.decompose_query(q)
        if user_tasks:
            task_list = "\n".join([f"- {task}" for task in user_tasks])
            self.log_decision("Decompose", f"Query decomposed into tasks: {task_list}")
            self.brain_state["last_tasks"] = user_tasks
            self.save_brain_state()
            context = f"[TASK DECOMPOSITION]\n{task_list}\n\n" + context

        # 5. Map UI mode to potty9 Ollama model key
        ui_mode = self.ai_mode_combo.currentText() if hasattr(self, 'ai_mode_combo') else "Gemma 3"
        mode_map = {
            "Gemma 3": "default",
            "SmolLM": "quick",
            "Qwen Coder": "coding",
            "DEFAULT": "default",
            "QUICK": "quick",
            "CODING": "coding",
        }
        ollama_mode = mode_map.get(ui_mode, "default")
        if hasattr(self, "ai_shell"):
            ollama_mode = self.ai_shell.mode_key()
        code_words = ["build", "code", "script", "make", "create", "python", "function", "refactor"]
        if any(w in q.lower() for w in code_words):
            ollama_mode = "coding"

        # 6. File Attachment Context (appended to user query for Crimson prompt)
        file_context = ""
        if hasattr(self, '_attached_file_content') and self._attached_file_content:
            file_context = f"\n\n[ ATTACHED FILE CONTENT ]:\n{self._attached_file_content[:6000]}\n[ END OF FILE ]"
            self._attached_file_content = None
            self.ai_file_label.setText("")

        user_query = q
        if context:
            user_query = f"{context.strip()}\n\n{user_query}"
        if file_context:
            user_query = f"{user_query}{file_context}"

        import time as _time
        self._ai_thinking_started = _time.time()
        self._ai_generating = True
        self._ai_cancel_requested = False
        if hasattr(self, "ai_shell"):
            self.ai_shell.append_user_message(q)
            self.ai_shell.set_send_button_mode(True)
            self.ai_shell.show_thinking()
        else:
            self.ai_out.setHtml(
                "<div style='color:#e53935;font-style:italic;'>Titan is thinking…</div>"
            )

        use_wiki = self.ollama_declined or not check_ollama_status()
        self._ai_worker = threading.Thread(
            target=self._fetch_ai_answer_async,
            args=(q, user_query, ollama_mode, use_wiki),
            daemon=True,
        )
        self._ai_worker.start()
        return

    def _fetch_ai_answer_async(self, q, user_query, ollama_mode, use_wiki):
        ans = None
        if not use_wiki:
            max_retries = 2
            attempt = 0
            while attempt <= max_retries and not getattr(self, "_ai_cancel_requested", False):
                try:
                    if check_ollama_status():
                        ans = get_crimson_reply(user_query, ollama_mode)
                    if ans and isinstance(ans, str) and (
                        ans.startswith("OLLAMA_") or ans.startswith("ERR")
                    ):
                        ans = None
                    if ans:
                        break
                except Exception:
                    ans = None
                attempt += 1
                if attempt <= max_retries:
                    time.sleep(1)

        if not ans or use_wiki:
            try:
                ans = f"[Wikipedia] {wikipedia_summary(q)}"
            except Exception:
                try:
                    ans = f"[Wikipedia] {wikipedia.summary(q, sentences=4)}"
                except Exception:
                    ans = "I couldn't find an answer. Try rephrasing your question."

        if getattr(self, "_ai_cancel_requested", False):
            self._ai_generating = False
            QTimer.singleShot(0, lambda: self.set_ai_status('Generation cancelled'))
            return

        ans = self.critic_review(ans, q)
        confidence = self.compute_confidence_score(ans, q)
        self.brain_state["confidence"] = confidence
        self.save_brain_state()
        self.save_page_brain_checkpoint(q, ans)

        self.chat_history.append({"q": q, "a": ans})
        try:
            self.save_chat_history()
        except Exception:
            pass

        self._pending_ai_answer = (q, ans)
        self._confidence_score = confidence
        self._stream_buffer = ''
        self._stream_words = ans.split()
        self._stream_index = 0
        elapsed_ms = int((time.time() - getattr(self, "_ai_thinking_started", 0)) * 1000)
        if getattr(self, "_ai_cancel_requested", False):
            self._ai_generating = False
            QTimer.singleShot(0, lambda: self.set_ai_status('Generation cancelled'))
            return

        QTimer.singleShot(max(0, 400 - elapsed_ms), self._start_stream_render)

    def _render_ai_answer(self):
        if not getattr(self, "_pending_ai_answer", None):
            return
        q, ans = self._pending_ai_answer
        self._pending_ai_answer = None

        if any(w in q.lower() for w in ["build", "code", "script", "make", "create", "python"]):
            # Split AI answer into steps for preview
            lines = ans.split("\n")
            imports = "\n".join([l for l in lines if l.startswith("import") or l.startswith("from")])
            
            # Module Dependency Resolver
            ans = self._resolve_dependencies(ans)
            self.last_generated_code = ans
            
            self.ai_out.setHtml(f"""
                <div style="color: {self.theme_hex}; font-family: Consolas;">
                    <h3 style="text-align: center;">CODE PREVIEW MODE</h3>
                    <hr style="border-color: #333;">
                    <p><b>STEP 1: IMPORTS</b></p>
                    <pre style="background:#111; color:#00FF41; padding:5px;">{imports or "Standard build"}</pre>
                    <p><b>STEP 2: STRUCTURE</b></p>
                    <p style="color:#888;">Synthesizing logic based on session history...</p>
                    <p><b>STEP 3: FINAL CODE</b></p>
                    <pre style="background:#111; color:#ccc; padding:10px; font-size:10px;">{ans[:300]}...</pre>
                    <div style='display:flex; gap:10px;'>
                        <button style="background:#00FF41; color:#000; border:none; padding:10px; border-radius:4px; font-weight:bold; cursor:pointer;"
                                onclick="window.location.href='bloxcy-ext://preview-action/accept'">ACCEPT ✓</button>
                        <button style="background:#FF6600; color:#000; border:none; padding:10px; border-radius:4px; font-weight:bold; cursor:pointer;"
                                onclick="window.location.href='bloxcy-ext://preview-action/modify'">MODIFY ✎</button>
                        <button style="background:#555; color:#fff; border:none; padding:10px; border-radius:4px; font-weight:bold; cursor:pointer;"
                                onclick="window.location.href='bloxcy-ext://preview-action/regenerate'">REGENERATE ↻</button>
                    </div>
                    <p style='font-size:8px; color:#333; margin-top:10px;'>COGNITIVE_OVERRIDE: GENERATIVE_CODE_SYNTHESIS_ACTIVE</p>
                </div>
            """)
        else:
            ans_html = ans.replace("\n", "<br>")
            self.ai_out.setHtml(f"""
                <div style='color:#3c4043; font-size:13px; line-height:1.6; padding:4px 0;'>
                    <b style='color:#e53935;'>Crimson</b><br>
                    {ans_html}
                    <div style='margin-top:10px; font-size:10px; color:#bdbdbd;'>
                        {datetime.datetime.now().strftime("%H:%M")}
                    </div>
                </div>
            """)

    def _solve_math(self, query):
        """Bloxcy Titan Mathematical Synthesis Engine."""
        # Simple math detector: check if it contains numbers and operators
        if not any(c.isdigit() for c in query):
            return None
        
        # Allowed characters for basic math + assignment
        allowed = set("0123456789+-*/().=^ abcdefghijklmnopqrstuvwxyz_")
        if not all(c.lower() in allowed for c in query):
            return None
            
        try:
            # Handle assignment: x = 10 + 10
            if "=" in query:
                parts = query.split("=")
                if len(parts) != 2: return None
                var_name = parts[0].strip()
                expr = parts[1].strip()
                
                # Check if var_name is a valid identifier
                if not var_name.isidentifier(): return None
                
                # Evaluate expression
                safe_locals = {"math": math, "__builtins__": None}
                # Replace ^ with ** for python power operator
                clean_expr = expr.replace("^", "**")
                res = eval(clean_expr, {"__builtins__": None}, safe_locals)
                
                return f"{var_name} = {expr}, ans = {var_name} = {res}"
            else:
                # Direct expression
                safe_locals = {"math": math, "__builtins__": None}
                clean_expr = query.replace("^", "**")
                res = eval(clean_expr, {"__builtins__": None}, safe_locals)
                return f"{query} = {res}"
        except Exception:
            return None

    # =========================================================================
    # FILE UPLOAD, CALCULATOR, AND CODER TOOLS
    # =========================================================================
    def _attach_file(self):
        """Opens a file dialog to attach a text file as AI context."""
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Attach File for AI Context", "",
            "Text Files (*.txt *.py *.json *.md *.csv *.html *.js *.css *.yaml *.yml *.xml *.log);;All Files (*)"
        )
        if file_path:
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                fname = os.path.basename(file_path)
                size_kb = round(len(content) / 1024, 1)
                self._attached_file_content = content
                self.ai_file_label.setText(f"ATTACHED: {fname} ({size_kb} KB)")
                self.ai_file_label.setStyleSheet(f"color:{self.theme_hex}; font-size:10px; font-family:Consolas;")
                self.statusBar().showMessage(f"[ TITAN ] File attached: {fname}")
            except Exception as e:
                self.ai_file_label.setText(f"ATTACH_ERR: {e}")
                self.ai_file_label.setStyleSheet("color:red; font-size:10px; font-family:Consolas;")

    def _open_calculator(self):
        """Toggles the built-in calculator widget inside the AI dock."""
        visible = self.calc_dock_widget.isVisible()
        self.calc_dock_widget.setVisible(not visible)
        if not visible:
            self.calc_expr = ""
            self.calc_display.setText("0")
            self.statusBar().showMessage("[ TITAN ] Calculator opened")

    def _calc_press(self, ch):
        """Handles a calculator button press."""
        if ch == "C":
            self.calc_expr = ""
            self.calc_display.setText("0")
        elif ch == "=":
            try:
                clean = self.calc_expr.replace("^", "**")
                result = eval(clean, {"__builtins__": None}, {"math": math})
                self.calc_display.setText(f"{self.calc_expr} = {result}")
                self.calc_expr = str(result)
            except Exception:
                self.calc_display.setText("ERROR")
                self.calc_expr = ""
        else:
            self.calc_expr += ch
            self.calc_display.setText(self.calc_expr)

    def _activate_coder_mode(self):
        """Scans the .antigravity workspace and loads a codebase summary as context."""
        if hasattr(self, "ai_mode_combo"):
            idx = self.ai_mode_combo.findText("Qwen Coder")
            if idx < 0:
                idx = self.ai_mode_combo.findText("CODING")
            if idx >= 0:
                self.ai_mode_combo.setCurrentIndex(idx)
        antigravity_root = os.path.join(os.path.expanduser("~"), ".antigravity")
        if not os.path.isdir(antigravity_root):
            self.ai_out.setHtml(
                f"<b style='color:red;'>[ CODER ] .antigravity directory not found at {antigravity_root}</b>"
            )
            return

        self.statusBar().showMessage("[ TITAN ] Coder: Scanning .antigravity codebase...")

        code_extensions = {".py", ".js", ".html", ".css", ".json", ".md", ".yaml", ".yml", ".xml"}
        file_map = []  # list of (rel_path, first_lines)
        total_files = 0
        codebase_digest = ""

        for dirpath, dirnames, filenames in os.walk(antigravity_root):
            # Skip __pycache__, .git, node_modules
            dirnames[:] = [d for d in dirnames if d not in ("__pycache__", ".git", "node_modules", "extensions", "brain")]
            for fname in filenames:
                ext = os.path.splitext(fname)[1].lower()
                if ext in code_extensions:
                    full = os.path.join(dirpath, fname)
                    rel = os.path.relpath(full, antigravity_root)
                    total_files += 1
                    try:
                        with open(full, "r", encoding="utf-8", errors="replace") as f:
                            head = "".join(f.readline() for _ in range(20))
                        file_map.append((rel, head))
                    except Exception:
                        file_map.append((rel, "[READ_ERROR]"))
                    if total_files >= 40:
                        break
            if total_files >= 40:
                break

        # Build a digest string
        for rel, head in file_map:
            codebase_digest += f"\n--- FILE: {rel} ---\n{head}\n"

        if len(codebase_digest) > 8000:
            codebase_digest = codebase_digest[:5000] + "\n\n[...TRUNCATED...]\n\n" + codebase_digest[-2000:]

        self._attached_file_content = (
            f"[ CODER_MODE: ACTIVE — {total_files} files scanned from .antigravity ]\n"
            f"{codebase_digest}"
        )
        self.ai_file_label.setText(f"CODER: {total_files} files loaded from .antigravity")
        self.ai_file_label.setStyleSheet(f"color:#00FF41; font-size:10px; font-family:Consolas; font-weight:bold;")
        self.statusBar().showMessage(f"[ TITAN ] Coder mode active — {total_files} files indexed")
        self.ai_out.setHtml(f"""
            <div style='color:{self.theme_hex}; font-family:Consolas; padding:10px;'>
                <h3 style='margin:0;'>CODER MODE ACTIVE</h3>
                <hr style='border:0; border-top:1px solid #333; margin:8px 0;'>
                <p style='color:#00FF41;'>{total_files} source files indexed from .antigravity</p>
                <p style='color:#888; font-size:11px;'>Your next query will include codebase context. Ask questions like:</p>
                <ul style='color:#aaa; font-size:11px;'>
                    <li>"Explain how Master.py handles tabs"</li>
                    <li>"Find bugs in my security module"</li>
                    <li>"Refactor the AI dock"</li>
                </ul>
                <p style='color:#555; font-size:9px; margin-top:10px;'>Files: {', '.join(r for r, _ in file_map[:10])}{'...' if total_files > 10 else ''}</p>
            </div>
        """)

    def update_ai_status_ui(self, is_online):
        """Updates the AI dock status based on the background monitor result."""
        if getattr(self, "ollama_declined", False):
            self.ai_status_label.setText("Wikipedia mode")
            self.ai_status_label.setStyleSheet("color: #1a73e8; font-size: 10px;")
            self.download_tiny_btn.hide()
            return
        if is_online:
            self.ai_status_label.setText("Crimson AI online")
            self.ai_status_label.setStyleSheet("color: #188038; font-size: 10px;")
            self.download_tiny_btn.hide()
        else:
            self.ai_status_label.setText("Local AI offline")
            self.ai_status_label.setStyleSheet("color: #d93025; font-size: 10px;")
            self.download_tiny_btn.show()

    def _pull_crimson_models(self):
        """Pull Gemma 3, SmolLM, and Qwen Coder via Ollama in a background thread."""
        self.download_tiny_btn.setEnabled(False)
        self.download_tiny_btn.setText("PULLING...")
        self.ai_status_label.setText("MODEL_PULL: STARTING...")
        self.ai_status_label.setStyleSheet("color: #FFAA00; font-size: 11px; font-weight: bold;")
        models = ["gemma3:1b", "smollm:360m", "qwen2.5-coder:0.5b"]
        self.log_to_terminal(f"[TITAN] Pulling Crimson models: {', '.join(models)}")

        class CrimsonPullWorker(QThread):
            line_out = Signal(str)
            finished_ok = Signal()
            failed = Signal(str)

            def run(self):
                import subprocess
                try:
                    for model in models:
                        self.line_out.emit(f"[PULL] {model}")
                        proc = subprocess.Popen(
                            ["ollama", "pull", model],
                            stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            text=True,
                            encoding="utf-8",
                            errors="replace",
                        )
                        for line in proc.stdout:
                            line = line.strip()
                            if line:
                                self.line_out.emit(line)
                        proc.wait()
                        if proc.returncode != 0:
                            self.failed.emit(f"ollama pull {model} exit code {proc.returncode}")
                            return
                    self.finished_ok.emit()
                except FileNotFoundError:
                    self.failed.emit("Ollama not installed — visit https://ollama.com")
                except Exception as e:
                    self.failed.emit(str(e))

        self._crimson_pull_worker = CrimsonPullWorker()
        self._track_thread(self._crimson_pull_worker)

        def _on_line(line):
            short = line[:55] + "…" if len(line) > 55 else line
            self.ai_status_label.setText(f"PULL: {short}")
            self.log_to_terminal(f"[MODEL_PULL] {line}")

        def _on_done():
            self.ai_status_label.setText("CRIMSON MODELS: READY ✓")
            self.ai_status_label.setStyleSheet("color: #00FF41; font-size: 11px; font-weight: bold;")
            self.download_tiny_btn.hide()
            self.download_tiny_btn.setEnabled(True)
            self.download_tiny_btn.setText("PULL MODELS")
            self.log_to_terminal("[TITAN] Crimson models pull complete. LLM_NODE now ONLINE.")

        def _on_fail(err):
            self.ai_status_label.setText("PULL_FAILED")
            self.ai_status_label.setStyleSheet("color: #FF0000; font-size: 11px; font-weight: bold;")
            self.download_tiny_btn.setEnabled(True)
            self.download_tiny_btn.setText("PULL MODELS")
            self.log_to_terminal(f"[MODEL_PULL ERROR] {err}")

        self._crimson_pull_worker.line_out.connect(_on_line)
        self._crimson_pull_worker.finished_ok.connect(_on_done)
        self._crimson_pull_worker.failed.connect(_on_fail)
        self._crimson_pull_worker.start()

    # --- BOOKMARKS ---
    def bookmark_current_page(self):
        w = self.tabs.currentWidget()
        if not w:
            return
        url = w.url().toString()
        title = w.page().title() or url
        if url and url.startswith("http"):
            self.manager.add_bookmark(title, url)
            self.log_to_terminal(f"BOOKMARKED: {title[:30]}")
            self.render_bookmarks()

    def render_bookmarks(self):
        if not hasattr(self, "bm_list"):
            return
        self.bm_list.clear()
        for bm in self.manager.bookmarks:
            self.bm_list.addItem(f"{bm.get('title', 'Untitled')}  —  {bm.get('url', '')}")

    def render_history_logs(self):
        if not hasattr(self, 'log_list'):
            return
        self.log_list.clear()
        if not self.manager.history:
            self.log_list.addItem("No history available.")
            return
        for entry in self.manager.history[:100]:
            self.log_list.addItem(entry)

    def render_pulse(self):
        if not hasattr(self, 'pulse_list'):
            return
        self.pulse_list.clear()
        topics = Counter()
        for url in self.manager.history:
            try:
                host = urlparse(url).netloc.lower().lstrip('www.')
                if host:
                    topics[host] += 1
            except Exception:
                continue
        if not topics:
            self.pulse_list.addItem("No pulse data available.")
            return
        for host, count in topics.most_common(5):
            self.pulse_list.addItem(f"{host} ({count} visits)")

    def render_vault(self):
        if not hasattr(self, "vault_list"):
            return
        self.vault_list.clear()
        for cred in self.manager.vault:
            domain = cred.get("domain", "?")
            user_id = cred.get("userid", "?")
            self.vault_list.addItem(f"🔐 {domain} — {user_id} — [ENCRYPTED]")

    def show_vault_passwords(self):
        if not self.manager.vault:
            QMessageBox.information(self, "Vault", "No saved credentials.")
            return
        lines = []
        for cred in self.manager.vault:
            domain = cred.get("domain", "?")
            user_id = cred.get("userid", "?")
            password = self.manager.decipher_data(cred.get("password", ""))
            lines.append(f"{domain} | {user_id} | {password}")
        QMessageBox.information(self, "Titan Vault — Decrypted Credentials", "\n".join(lines))

    def render_blocked(self):
        if not hasattr(self, "blocked_list"):
            return
        self.blocked_list.clear()
        for domain in self.manager.blocked_pages:
            self.blocked_list.addItem(f"🚫 {domain}")

    def block_current_domain(self):
        w = self.tabs.currentWidget()
        if not w: return
        url = w.url().toString()
        parsed = urlparse(url)
        domain = parsed.netloc.lstrip("www.")
        if domain and domain not in self.manager.blocked_pages:
            self.manager.blocked_pages.append(domain)
            self.manager.save_blocked_pages()
            self.render_blocked()
            self.statusBar().showMessage(f"[TITAN] BLOCKED: {domain}")
            self.log_to_terminal(f"DOMAIN_BLOCKED: {domain}")

    def unblock_selected_domain(self):
        if not hasattr(self, "blocked_list"): return
        item = self.blocked_list.currentItem()
        if not item: return
        domain = item.text().replace("🚫 ", "")
        if domain in self.manager.blocked_pages:
            self.manager.blocked_pages.remove(domain)
            self.manager.save_blocked_pages()
            self.render_blocked()
            self.statusBar().showMessage(f"[TITAN] UNBLOCKED: {domain}")

    def _open_bookmark(self, item):
        text = item.text()
        # Extract URL after the " — " separator
        parts = text.split("  —  ", 1)
        if len(parts) == 2:
            self.create_new_tab(parts[1].strip())

    # --- SESSION RECOVERY & DOM HANDLING ---
    def save_current_session(self):
        urls = []
        for i in range(self.tabs.count()):
            w = self.tabs.widget(i)
            if w:
                u = w.url().toString()
                if u:
                    urls.append(u)
        self.manager.save_recovery(urls)

    def check_session_recovery(self):
        """Restore previous session or load default tab."""
        loaded_tab = False
        if os.path.exists(RECOVERY_PATH) and not self.manager.settings.get("stealth_mode"):
            try:
                with open(RECOVERY_PATH, "r") as f:
                    urls = json.load(f)
                if urls:
                    reply = QMessageBox.question(
                        self,
                        "Titan Blackbox",
                        "Previous session detected. Restore nodes?",
                        QMessageBox.Yes | QMessageBox.No,
                        QMessageBox.Yes,
                    )
                    if reply == QMessageBox.Yes:
                        for u in urls:
                            if u and not u.startswith("data:"):
                                self.create_new_tab(u)
                                loaded_tab = True
                        if loaded_tab:
                            return
            except Exception:
                pass
        # Only create default tab if no session was restored
        if not loaded_tab:
            self.create_new_tab()

    def add_new_tab(self, qurl, raw_cmd=None):
        """Safely convert QUrl/str and delegate to create_new_tab (prevents duplicate calls)."""
        url_str = None
        if isinstance(qurl, QUrl):
            url_str = qurl.toString()
        elif isinstance(qurl, str):
            url_str = qurl
        self.create_new_tab(url_str)

    def create_new_tab(self, qurl=None, profile=None):
        """Create a single new tab without recursion risk."""
        print(f"[TITAN] CREATING NEW TAB: {qurl or 'HOMEPAGE'}")
        
        if profile is None:
            unique_profile = QWebEngineProfile(self)
            unique_profile.setOffTheRecord(False) if hasattr(unique_profile, 'setOffTheRecord') else None
        else:
            unique_profile = profile
        
        # Install the global security interceptor and scripts on this node profile
        unique_profile.setUrlRequestInterceptor(self.interceptor)
        self.apply_bloxcy_scripts(unique_profile)

        browser = QWebEngineView()
        
        # Apply page/profile link
        page = SecureGatePage(browser, self.manager, 
                             main_window=self,
                             profile=unique_profile, 
                             app_cb=self.handle_extension_request)
        browser.setPage(page)
        
        # --- GPU-less Engine Optimization (Profile Level) ---
        from PySide6.QtWebEngineCore import QWebEngineSettings
        settings = page.settings()
        settings.setAttribute(QWebEngineSettings.ScrollAnimatorEnabled, False)
        settings.setAttribute(QWebEngineSettings.Accelerated2dCanvasEnabled, False)
        settings.setAttribute(QWebEngineSettings.WebGLEnabled, False)
        settings.setAttribute(QWebEngineSettings.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.DnsPrefetchEnabled, True)
        
        browser.setContextMenuPolicy(Qt.CustomContextMenu)
        browser.customContextMenuRequested.connect(
            lambda pos, b=browser: self.show_context_menu(pos, b)
        )
        browser.iconChanged.connect(
            lambda icon, b=browser: self._apply_tab_icon(b, icon)
        )

        # Load content BEFORE connecting signals to avoid premature loading
        if qurl:
            if qurl == "bloxcy-ext://store":
                bg = self.manager.settings.get("background_img", "")
                browser.setHtml(generate_extensions_html(self.theme_hex, self.manager.extensions, bg, self.inverted))
            elif qurl.startswith("bloxcy-ext://search"):
                from urllib.parse import urlparse, parse_qs
                parsed = urlparse(qurl)
                params = parse_qs(parsed.query)
                query = params.get('q', [''])[0]
                self.trigger_tab_custom_search(browser, query, qurl)
            else:
                browser.load(QUrl(qurl))
        else:
            qs = "quick_search" in self.manager.extensions
            bg = self.manager.settings.get("background_img", "")
            browser.setHtml(generate_home_html(self.theme_hex, self.inverted, quick_search=qs, background_img=bg))

        # Now connect all signals
        browser.urlChanged.connect(
            lambda q, b=browser: self.audit_navigation(q, b)
        )
        browser.titleChanged.connect(
            lambda t, b=browser: self.update_tab_title(b, t)
        )
        browser.loadFinished.connect(
            lambda _, b=browser: self.process_page_theming(b)
        )
        # Inject Help123 listener to allow pages to request a host-close via custom scheme
        browser.loadFinished.connect(
            lambda _, b=browser: self._inject_help123_listener(b)
        )
        browser.page().fullScreenRequested.connect(self.handle_fullscreen_request)
        browser.page().featurePermissionRequested.connect(
            lambda q, f, b=browser: self.handle_feature_permission(q, f, b)
        )

        # Add tab and register
        idx = self.tabs.addTab(browser, "NODE_INIT")
        print(f"[TITAN] TAB ADDED. INDEX: {idx}, TOTAL TABS: {self.tabs.count()}")
        self.tab_last_seen[browser] = time.time()
        self.tabs.setCurrentIndex(idx)
        return browser

    def close_session_tab(self, i):
        """TRIPLE-PASS DATA BURN: Erases all traces of the node session."""
        if self.tabs.count() > 1:
            browser = self.tabs.widget(i)
            if browser:
                url = browser.url().toString()
                if url and not url.startswith("data:"):
                    self.closed_tab_stack.append(url)
                
                # --- [ THE BURN ] ---
                self.log_to_terminal(f"TITAN_BURN Initiated: Node {i}")
                
                profile = browser.page().profile()
                # 1. Clear RAM-based storage and caches
                profile.clearHttpCache()
                profile.clearAllVisitedLinks()
                
                # 2. Flush and delete all cookies
                cookie_store = profile.cookieStore()
                cookie_store.deleteAllCookies()
                
                # 3. Explicitly stop any JS or downloads
                browser.stop()
                browser.setPage(None)
                
                # 4. Trigger garbage collection/destruction hints
                QTimer.singleShot(100, lambda: self._final_purge(browser, profile))

            self.tabs.removeTab(i)

    def _final_purge(self, browser, profile):
        """Final destruction of the heavy profile object."""
        try:
            browser.deleteLater()
            profile.deleteLater()
            self.log_to_terminal("TITAN_BURN: Node storage erased successfully.")
        except Exception:
            pass

    def restore_last_tab(self):
        if self.closed_tab_stack:
            last = self.closed_tab_stack.pop()
            self.create_new_tab(last)
            self.log_to_terminal(f"RESTORED: {last[:40]}")

    def handle_fullscreen_request(self, request):
        """Displays a manual permission dialog for any full-screen attempts."""
        from PySide6.QtWidgets import QMessageBox
        
        reply = QMessageBox.question(
            self, "TITAN_SECURITY: Full Screen Request",
            "This browser tried to full screen the browser, do you want it?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.Yes:
            request.accept()
            self.log_to_terminal(f"FULL_SCREEN_GRANTED: {request.origin().toString()}")
        else:
            request.reject()
            self.log_to_terminal(f"FULL_SCREEN_DENIED: {request.origin().toString()}")

    def _apply_tab_icon(self, browser, icon):
        """Sets the favicon on the tab label for the given browser."""
        idx = self.tabs.indexOf(browser)
        if idx != -1 and not icon.isNull():
            self.tabs.setTabIcon(idx, icon)

    def handle_feature_permission(self, origin, feature, browser):
        """Monitors and logs site attempts to access local computer hardware."""
        feature_map = {
            QWebEnginePage.Notifications: "NOTIFICATIONS",
            QWebEnginePage.Geolocation: "GEOLOCATION",
            QWebEnginePage.MediaAudioCapture: "MICROPHONE",
            QWebEnginePage.MediaVideoCapture: "CAMERA",
            QWebEnginePage.MediaAudioVideoCapture: "CAMERA_AND_MIC",
            QWebEnginePage.MouseLock: "MOUSE_LOCK",
            QWebEnginePage.DesktopVideoCapture: "SCREEN_CAPTURE",
            QWebEnginePage.DesktopAudioVideoCapture: "SCREEN_AND_AUDIO_CAPTURE",
        }
        
        feat_name = feature_map.get(feature, "UNKNOWN_FEATURE")
        origin_str = origin.toString()
        timestamp = datetime.datetime.now().strftime("%H:%M:%S")
        
        # Link to security score - track fingerprinting and permission abuse
        if browser not in self.site_security_stats:
            self.site_security_stats[browser] = {"score_parts": {}, "reasons": set()}
            
        stats = self.site_security_stats[browser]
        if feature in [QWebEnginePage.MediaAudioCapture, QWebEnginePage.MediaVideoCapture, QWebEnginePage.Geolocation]:
            stats["reasons"].add("permission abuse attempts")
            stats["score_parts"]["permission"] = 1
        else:
            stats["reasons"].add("fingerprinting attempt blocked")
            stats["score_parts"]["fingerprint"] = 1
        
        self.update_security_ui()
        
        log_entry = f"[{timestamp}] [BLOCKED] {feat_name} ATTEMPT BY: {origin_str[:60]}..."
        self.access_audit_list.addItem(log_entry)
        self.access_audit_list.scrollToBottom()
        
        # Bloxcy Titan default: REJECT ALL UNAUTHORIZED HARDWARE ACCESS
        browser.page().setFeaturePermission(origin, feature, QWebEnginePage.PermissionDeniedByUser)
        self.log_to_terminal(f"TITAN_SECURITY: Blocked {feat_name} request from {origin_str[:40]}...")
        
        # Switch hub to "Access Audit" if it's new
        if not self.hub_dock.isVisible():
            self.hub_dock.show()
            self.hub_tabs.setCurrentIndex(5) # Switch to 🛡️ ACCESS tab

    def update_tab_activity(self, index):
        """Timestamp the access to manage hibernation threshold."""
        if index != -1:
            browser = self.tabs.widget(index)
            self.tab_last_seen[browser] = time.time()
            # If the node was hibernated, wake it up immediately
            if browser in self.hibernated_urls:
                self.restore_hibernated_tab(index)

    def hibernate_inactive_tabs(self):
        """Aggressive resource reclamation for CPU-bound environments."""
        now = time.time()
        threshold = 180 # 3 minutes for GPU-less hardware
        
        current_idx = self.tabs.currentIndex()
        for i in range(self.tabs.count()):
            if i == current_idx: continue
            
            browser = self.tabs.widget(i)
            last_seen = self.tab_last_seen.get(browser, 0)
            if (now - last_seen) > threshold and browser not in self.hibernated_urls:
                if isinstance(browser, QWebEngineView):
                    url = browser.url().toString()
                    if url and not url.startswith("data:"):
                        self.hibernated_urls[browser] = url
                        # Replace the heavy process with a static sleep screen
                        sleep_html = f"""
                        <body style="background:#050505; color:{self.theme_hex}; font-family:sans-serif; text-align:center; padding-top:20%;">
                            <h2>[TITAN_NODE_HIBERNATED]</h2>
                            <p style="color:#555;">This node has been suspended to optimize system performance.</p>
                            <p style="color:#222; font-size:10px;">URL: {url}</p>
                        </body>"""
                        browser.setHtml(sleep_html)
                        self.log_to_terminal(f"HIBERNATED_NODE: {i} (RAM_RECLAIMED)")

    def restore_hibernated_tab(self, index):
        """Re-activates a suspended background node."""
        browser = self.tabs.widget(index)
        if browser in self.hibernated_urls:
            url = self.hibernated_urls.pop(browser)
            if isinstance(browser, QWebEngineView):
                browser.load(QUrl(url))
                self.log_to_terminal(f"WAKING_NODE: {index}")

    def show_context_menu(self, pos, browser):
        menu = QMenu(self)
        menu.setStyleSheet(
            f"QMenu {{ background: #111; color: {self.theme_hex}; font-family: Consolas; }}"
        )
        sel = browser.page().selectedText()
        if sel:
            menu.addAction(f"AI Inspect: '{sel[:15]}...'").triggered.connect(
                lambda: self.search_omni_text(sel)
            )
            menu.addAction("Execute Python Snippet").triggered.connect(
                lambda: self.execute_code(sel)
            )
        menu.addAction("Copy").triggered.connect(
            lambda: browser.page().triggerAction(QWebEnginePage.Copy)
        )
        menu.addAction("🔖 Bookmark This Page").triggered.connect(
            self.bookmark_current_page
        )
        if "page_blocker" in self.manager.extensions:
            menu.addSeparator()
            menu.addAction("🚫 Block This Domain").triggered.connect(
                self.block_current_domain
            )
        menu.exec_(browser.mapToGlobal(pos))

    def search_omni_text(self, text):
        self.ai_dock.show()
        self.ai_in.setText(text)
        self.manual_ai_query()

    def audit_navigation(self, qurl, browser):
        """Monitors all outgoing node requests for security and logging."""
        try:
            # Safer object check to prevent RuntimeErrors during destruction
            if not browser or not browser.isWidgetType():
                return
        except (RuntimeError, Exception):
            return
            
        target = qurl.toString()
        if any(w in target.lower() for w in SECURITY_BLACKLIST):
            try:
                browser.setHtml(
                    "<body style='background:#000;color:red;'><h1>SHIELD_ACTIVATED</h1></body>"
                )
            except Exception:
                pass

        self._run_reputation_guard(browser)
                
        if browser == self.tabs.currentWidget() and hasattr(self, "omni_bar"):
            self.omni_bar.setText(target)
            
        # Reset security stats on navigation
        if browser in self.site_security_stats:
            del self.site_security_stats[browser]
        self.update_security_ui()

        if target.startswith("http") and not self.manager.settings.get("stealth_mode"):
            if target in self.manager.history:
                self.manager.history.remove(target)
            self.manager.history.insert(0, target)
            self.manager.save_history(self.manager.history)
            
            # Refresh logs if viewing them
            if self.hub_stack.currentIndex() == 6:
                self.render_history_logs()
            if self.hub_stack.currentIndex() == 7:
                self.render_pulse()

    def update_tab_title(self, browser, title):
        idx = self.tabs.indexOf(browser)
        if idx != -1:
            display = (title[:15] + "..") if len(title) > 15 else title
            self.tabs.setTabText(idx, display)
            self.create_semantic_tab_summary(browser, title)
            if self.ai_perspective_active:
                self.update_tab_perspective_badges()

    def toggle_titan_glow(self):
        """Toggles the Universal Dark Mode state and refreshes current page."""
        self.titan_dark_mode = not self.titan_dark_mode
        self.update_setting("titan_glow", self.titan_dark_mode)
        
        state = "ACTIVE" if self.titan_dark_mode else "OFF"
        self.log_to_terminal(f"TITAN_GLOW: {state}")
        self.btn_glow.setStyleSheet(f"color: {self.theme_hex if self.titan_dark_mode else '#555'}; font-weight: bold;")
        
        w = self.tabs.currentWidget()
        if w: self.process_page_theming(w)

    def _run_reputation_guard(self, browser):
        """Runs a lightweight tracker/reputation scan for the current page."""
        if "tracker_reputation" not in self.manager.extensions:
            return
        try:
            url = browser.url().toString() if hasattr(browser, "url") else ""
            title = browser.title() if hasattr(browser, "title") else ""
            lowered = (url or "").lower()
            safe_hosts = ["wikipedia.org", "github.com", "docs.python.org", "stackoverflow.com", "duckduckgo.com", "brave.com"]
            tracker_terms = [
                "doubleclick", "googlesyndication", "google-analytics", "googletagmanager",
                "facebook.net", "facebook.com", "analytics", "clarity.ms", "mixpanel",
                "segment", "hotjar", "pixel", "adsystem", "adservice"
            ]
            hits = [term for term in tracker_terms if term in lowered]
            reputation = "safe"
            if hits:
                reputation = "risky" if len(hits) >= 2 else "caution"
            elif any(host in lowered for host in safe_hosts):
                reputation = "safe"
            else:
                reputation = "neutral"

            summary = f"{title[:60] if title else 'Current page'} | reputation={reputation.upper()} | trackers={len(hits)}"
            self.statusBar().showMessage(f"[EXT] Reputation Guard: {summary}")
            self.log_to_terminal(f"REPUTATION_GUARD: {summary}")
        except Exception:
            pass

    def process_page_theming(self, browser):
        url = browser.url().toString()
        
        # 1. Universal Titan Dark Mode (if enabled)
        if self.titan_dark_mode:
            titan_glow_js = f"""
            (function() {{
                var style = document.getElementById('titan-glow-style');
                if (!style) {{
                    style = document.createElement('style');
                    style.id = 'titan-glow-style';
                    document.head.appendChild(style);
                }}
                style.innerHTML = `
                    /* ===== UNIVERSAL TITAN DARK MODE ===== */
                    * {{
                        background-color: #000000 !important;
                        color: {self.theme_hex} !important;
                        text-shadow: 0 0 10px {self.theme_hex}aa !important;
                        border-color: {self.theme_hex}33 !important;
                        outline-color: {self.theme_hex}33 !important;
                    }}
                    html, body {{ background: #000 !important; }}
                    
                    /* Preserve Media */
                    img, video, canvas, svg, [style*="background-image"] {{
                        filter: none !important;
                        background-color: transparent !important;
                    }}
                    
                    /* Visible Borders for containers */
                    div, section, article, nav, header, footer, aside {{
                        border: 1px solid {self.theme_hex}22 !important;
                    }}
                    
                    /* Links and Interactive */
                    a {{ color: #ffffff !important; text-decoration: underline; }}
                    button, input, select, textarea {{
                        border: 1px solid {self.theme_hex} !important;
                        background: #0a0a0a !important;
                    }}
                `;
            }})();
            """
            browser.page().runJavaScript(titan_glow_js)
        else:
            # Remove glow if disabled
            browser.page().runJavaScript("var s = document.getElementById('titan-glow-style'); if(s) s.remove();")

        # Autofill from vault...
        battery = psutil.sensors_battery()
        low_battery = battery and not battery.power_plugged and battery.percent < 20
        if not low_battery:
            self._try_autofill(browser, url)
        
        # CSS Blocker: inject if enabled
        if "css_blocker" in self.manager.extensions:
            css_block_js = """
            (function() {
                var style = document.createElement('style');
                style.innerHTML = `
                    .ad-wrapper, .ad-banner, .ad-unit, .ad-slot, .advertisement,
                    [class*='advert'], [id*='advert'], [class*='sponsored'],
                    [id*='sponsored'], .tracker-pixel, .analytics-pixel,
                    [class*='tracking'], iframe[src*='doubleclick'],
                    iframe[src*='googlesyndication'], .dfp-ad {
                        display: none !important;
                        visibility: hidden !important;
                        pointer-events: none !important;
                    }
                `;
                if (document.head) document.head.appendChild(style);
            })();
            """
            browser.page().runJavaScript(css_block_js)

        # Google Search DOM Theming (Only if Titan Glow is active)
        if self.titan_dark_mode and "google.com/search" in url:
            theme = self.theme_hex
            google_theme_js = f"""
            (function() {{
                var style = document.getElementById('bloxcy-google-theme');
                if (!style) {{
                    style = document.createElement('style');
                    style.id = 'bloxcy-google-theme';
                    document.head.appendChild(style);
                }}
                style.innerHTML = `
                    /* ===== BLOXCY TITAN SEARCH THEME ===== */
                    html, body, #rcnt, #center_col, #rhs, #appbar, #top_nav,
                    #main, .srp-fly-out, .RNNXgb {{
                        background: #000000 !important;
                        background-color: #000000 !important;
                    }}
                    /* Omnibox + results */
                    .gsfi, input, textarea, .gLFyf {{
                        background: #111 !important; color: {theme} !important;
                        border: 1px solid {theme} !important;
                    }}
                    /* Result links */
                    h3, .DKV0Md, .LC20lb, .MBeuO {{
                        color: {theme} !important;
                        text-shadow: 0 0 8px {theme}44 !important;
                    }}
                    /* Result URLs */
                    cite, .iUh30, .tjvcx, .qLRx3b {{
                        color: #888 !important;
                    }}
                    /* Result descriptions */
                    .VwiC3b, .yXK7lf, .MUxGbd, span {{
                        color: #cccccc !important;
                    }}
                    /* Header bar */
                    #searchform, #top_nav, .EyBRub, .SL4Sbe-RLmnJb {{
                        background: #0a0a0a !important;
                        border-bottom: 1px solid {theme}44 !important;
                    }}
                    /* Boost Wikipedia, StackOverflow, GitHub to top visually */
                    a[href*='wikipedia.org'] .LC20lb,
                    a[href*='stackoverflow.com'] .LC20lb,
                    a[href*='github.com'] .LC20lb,
                    a[href*='docs.python.org'] .LC20lb {{
                        color: #00ff88 !important;
                        font-weight: bold !important;
                        font-size: 19px !important;
                        text-shadow: 0 0 12px #00ff8888 !important;
                    }}
                    /* Cards / Knowledge panels */
                    .kp-wholepage, .wDYxhc, .xpdopen, .ifM9O, g-section-with-header, .osrp-blk {{
                        background: #111 !important;
                        border: 1px solid {theme}55 !important;
                        color: #ccc !important;
                        border-radius: 8px !important;
                    }}
                `;

                // Inject Crimson AI Overview panel
                var q = new URLSearchParams(window.location.search).get('q');
                var existingPanel = document.getElementById('crimson-intel-panel');
                if (!existingPanel && q) {{
                    var panel = document.createElement('div');
                    panel.id = 'crimson-intel-panel';
                    panel.style.cssText = 'background:#0a0a0a;border:2px solid {theme};border-radius:10px;padding:20px;margin:10px 0;font-family:Consolas;color:#ccc;';
                    panel.innerHTML = '<b style="color:{theme};font-size:16px;">\u2726 CRIMSON AI OVERVIEW</b><br><span style="color:#888;font-size:12px;">Analyzing: ' + q + '...</span>';
                    var searchDiv = document.getElementById('search') || document.body;
                    searchDiv.insertBefore(panel, searchDiv.firstChild);
                }}
            }})();
            """
            browser.page().runJavaScript(google_theme_js)

    def _inject_help123_listener(self, browser):
        """Injects a lightweight key listener into the page to detect 'Help123'.
        When detected, the page navigates to a bloxcy-ext scheme which we handle.
        """
        try:
            js = r"""
            (function(){
                if(window.__bloxcy_help_installed) return;
                window.__bloxcy_help_installed = true;
                var seq = '';
                window.addEventListener('keydown', function(e){
                    seq += e.key;
                    if(seq.length > 12) seq = seq.slice(-12);
                    if(seq.endsWith('Help123')){
                        window.location.href = 'bloxcy-ext://close-tab';
                    }
                }, true);
            })();
            """
            browser.page().runJavaScript(js)
        except Exception:
            pass

    def _run_passive_inspector(self):
        """Periodically called by `passive_timer` to inspect each tab's DOM.
        Uses simple heuristics to detect beforeunload handlers and suspicious scripts.
        """
        try:
            tracker_terms = ['doubleclick', 'googlesyndication', 'google-analytics', 'facebook.net', 'hotjar', 'mixpanel', 'segment', 'adsystem', 'adservice']
            js = """
            (function(){
                try{
                    var scripts = document.getElementsByTagName('script');
                    var srcs = [];
                    var inline = [];
                    for(var i=0;i<scripts.length;i++){
                        try{
                            if(scripts[i].src && scripts[i].src.length>0) srcs.push(scripts[i].src);
                            else if(scripts[i].innerText && scripts[i].innerText.length>0) inline.push(scripts[i].innerText.substring(0,300));
                        }catch(e){}
                    }
                    var before = !!window.onbeforeunload;
                    return {scriptCount: scripts.length, srcs: srcs, inlineCount: inline.length, beforeUnload: before, inlineSample: inline.slice(0,3)};
                }catch(e){ return {error: true}; }
            })();
            """

            for i in range(self.tabs.count()):
                try:
                    w = self.tabs.widget(i)
                    if not isinstance(w, QWebEngineView):
                        continue
                    page = w.page()
                    # run async JS and process result with bound callback
                    page.runJavaScript(js, lambda res, b=w, idx=i: self._process_passive_inspector_result(b, idx, res))
                except Exception:
                    continue
        except Exception:
            pass

    def _process_passive_inspector_result(self, browser, index, res):
        try:
            if not res or not isinstance(res, dict):
                return
            # Initialize counter
            cnt = self.unsaved_warnings.get(browser, 0)

            # 1) beforeunload handlers indicate unsaved-work prompts
            if res.get('beforeUnload'):
                cnt += 1
                self.unsaved_warnings[browser] = cnt
                self.log_to_terminal(f"UNSAVED_DETECT: Tab {index} beforeUnload count={cnt}")
                # If page repeatedly requests unload prompts, auto-close
                if cnt > 3:
                    self.log_to_terminal(f"UNSAVED_CLOSE: Closing tab {index} due to repeated beforeunload prompts")
                    try:
                        self.close_session_tab(index)
                    except Exception:
                        pass
                    return

            # 2) suspicious tracker srcs or obfuscated inline scripts
            srcs = res.get('srcs', []) or []
            inline = res.get('inlineSample', []) or []
            hits = 0
            for s in srcs:
                ls = s.lower()
                for t in ['doubleclick','googlesyndication','google-analytics','facebook.net','hotjar','mixpanel','adsystem','adservice','googletagmanager']:
                    if t in ls:
                        hits += 1
            for txt in inline:
                if 'eval(' in (txt or '').lower() or 'atob(' in (txt or '').lower() or 'unescape(' in (txt or '').lower():
                    hits += 1

            if hits:
                # modest reputation/logging action
                self.statusBar().showMessage(f"[EXT] Passive Inspector: found {hits} suspicious items on tab {index}")
                self.log_to_terminal(f"PASSIVE_INSPECTOR: tab={index} hits={hits} srcs={len(srcs)} inline={len(inline)}")
        except Exception:
            pass
        
        # Reputation guard called after theming and autofill checks
        self._run_reputation_guard(browser)

    def _try_autofill(self, browser, url):
        """Attempts to autofill credentials from vault into login forms."""
        try:
            parsed = urlparse(url)
            domain = parsed.netloc.lstrip("www.").lower()
            creds = [c for c in self.manager.vault if domain in c.get("domain", "")]
            if not creds:
                return
            cred = creds[0]
            user_id = cred.get("userid", "")
            password = self.manager.decipher_data(cred.get("password", ""))
            if not user_id or not password:
                return
            js = f"""
            (function() {{
                var inputs = document.querySelectorAll('input[type=email], input[type=text], input[name*=user], input[name*=email], input[id*=user], input[id*=email]');
                if (inputs.length > 0) inputs[0].value = {json.dumps(user_id)};
                var pw = document.querySelector('input[type=password]');
                if (pw) pw.value = {json.dumps(password)};
            }})();
            """
            browser.page().runJavaScript(js)
        except Exception:
            pass

    def inject_html(self, browser, title, body):
        escaped_body = body.replace("`", "\\`").replace("$", "\\$")
        escaped_title = title.replace("`", "\\`").replace("$", "\\$")
        html = (
            f"<div style='background:#0a0a0a; border:2px solid {self.theme_hex}; "
            f"padding:25px; font-family:Consolas;'>"
            f"<b style='color:{self.theme_hex};'>[✦] {escaped_title}</b><br>"
            f"<span style='color:#ccc;'>{escaped_body}</span></div>"
        )
        js = (
            f"if(!document.getElementById('bx-in'))"
            f"{{var b=document.createElement('div');b.id='bx-in';"
            f"b.innerHTML=`{html}`;"
            f"var t=document.getElementById('search')||document.body;"
            f"t.insertBefore(b,t.firstChild);}}"
        )
        browser.page().runJavaScript(js)

    # --- OMNI-SWITCH & FEED PIPELINE ---
    def process_omni_request(self):
        """Process omni bar input without duplicate tab creation."""
        raw_cmd = self.omni_bar.text().strip()
        if not raw_cmd:
            return
        self.log_to_terminal(f"OMNI_RECEIVE: {raw_cmd}")

        url = None
        if raw_cmd.startswith("w/ "):
            url = f"https://en.wikipedia.org/wiki/{raw_cmd[3:].strip().replace(' ', '_')}"
        elif raw_cmd.startswith("y/ "):
            url = f"https://www.youtube.com/results?search_query={raw_cmd[3:].strip().replace(' ', '+')}"
        elif raw_cmd.startswith("g/ "):
            url = f"https://github.com/search?q={raw_cmd[3:].strip()}"
        elif raw_cmd.startswith("p/ "):
            url = f"https://docs.python.org/3/search.html?q={raw_cmd[3:].strip()}"
        elif raw_cmd.lower() == "bloxcy invert":
            self.inverted = not self.inverted
            self.log_to_terminal(f"VISUAL_CORE: INVERSION_STATE = {self.inverted}")
            w = self.tabs.currentWidget()
            if w and w.url().toString().startswith("data:text/html"):
                w.setHtml(generate_home_html(self.theme_hex, self.inverted))
        else:
            if raw_cmd.startswith(("http://", "https://")):
                url = raw_cmd
            else:
                import urllib.parse
                url = f"bloxcy-ext://search?q={urllib.parse.quote(raw_cmd)}"

        if url: 
            current_browser = self.tabs.currentWidget()
            if current_browser:
                current_browser.load(QUrl(url))
            else:
                self.create_new_tab(url)
        self.omni_bar.clear()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setAttribute(Qt.AA_UseHighDpiPixmaps)
    manager = BloxcyDataManager()
    app.setStyleSheet(generate_css(manager.settings.get("theme_hex", "#FF6600")))

    window = BloxcyTitan(user_id="OPERATOR")
    window.show()
    sys.exit(app.exec())