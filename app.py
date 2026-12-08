import os
import re
import json
import urllib.parse
import requests
import telebot
from flask import Flask, request

# ═══════════════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════════════

BOT_TOKEN = "9143508518:AAEi2My8mcnygEgXHp5o7udIhcxfH_qXzKI"
WEBHOOK_URL = os.environ.get("WEBHOOK_URL", "")

# ⚠️ YOUR PROXY IS SET HERE
PROXY = "http://167.99.3.26:6180" 

NF_BROWSE_URL = "https://www.netflix.com/browse"
NF_NFTOKEN_URL = "https://ios.prod.ftl.netflix.com/iosui/user/15.48"

NF_NFTOKEN_PARAMS = {
    "appVersion": "15.48.1", "config": '{"gamesInTrailersEnabled":"false","isTrailersEvidenceEnabled":"false"}',
    "device_type": "NFAPPL-02-", "esn": "NFAPPL-02-IPHONE8%3D1-PXA-02026U9VV5O8AUKEAEO8PUJETCGDD4PQRI9DEB3MDLEMD0EACM4CS78LMD334MN3MQ3NMJ8SU9O9MVGS6BJCURM1PH1MUTGDPF4S4200",
    "idiom": "phone", "iosVersion": "15.8.5", "isTablet": "false", "languages": "en-US", "locale": "en-US",
    "maxDeviceWidth": "375", "model": "saget", "modelType": "IPHONE8-1", "odpAware": "true",
    "path": '["account","token","default"]', "pathFormat": "graph", "pixelDensity": "2.0",
    "progressive": "false", "responseFormat": "json",
}

NF_NFTOKEN_HEADERS = {
    "User-Agent": "Argo/15.48.1 (iPhone; iOS 15.8.5; Scale/2.00)",
    "x-netflix.request.attempt": "1", "x-netflix.context.app-version": "15.48.1",
    "x-netflix.context.locales": "en-US", "x-netflix.client.iosversion": "15.8.5",
}

BROWSER_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0 Safari/537.36"}

bot = telebot.TeleBot(BOT_TOKEN, threaded=False)
app = Flask(__name__)

# ═══════════════════════════════════════════════════════════════════════════
# CORE LOGIC
# ═══════════════════════════════════════════════════════════════════════════

def parse_cookie_string(content: str) -> dict:
    content = content.strip()
    if not content: return None
    cookies = {}
    if content.startswith("{"):
        try: return {str(k): str(v) for k, v in json.loads(content).items()}
        except: pass
    elif content.startswith("["):
        try:
            for item in json.loads(content):
                if "name" in item: cookies[item["name"]] = item["value"]
            return cookies
        except: pass
    for part in re.split(r"[;\n]+", content):
        part = part.strip()
        if not part or "=" not in part: continue
        if part.lower().startswith("cookie:"): part = part[7:].strip()
        if "\t" in part:
            fields = part.split("\t")
            if len(fields) >= 7: cookies[fields[5]] = fields[6]
        else:
            name, _, value = part.partition("=")
            cookies[name.strip()] = value.strip().strip('"').strip("'")
    return cookies if cookies else None

def build_session(cookies: dict) -> requests.Session:
    session = requests.Session()
    session.headers.update(BROWSER_HEADERS)
    for name, value in cookies.items():
        if name in ("NetflixId", "SecureNetflixId") and "%" in value:
            value = urllib.parse.unquote(value)
        session.cookies.set(name, value, domain=".netflix.com", path="/")
    return session

def generate_nftoken(session: requests.Session) -> str:
    try:
        orig_headers = dict(session.headers)
        session.headers.clear()
        session.headers.update(NF_NFTOKEN_HEADERS)
        
        proxies = {"http": PROXY, "https": PROXY}
        
        r = session.get(NF_NFTOKEN_URL, params=NF_NFTOKEN_PARAMS, timeout=20, verify=False, proxies=proxies)
        
        session.headers.clear()
        session.headers.update(orig_headers)

        if r.status_code == 200:
            data = r.json()
            return ((data.get("value") or {}).get("account") or {}).get("token", {}).get("default", {}).get("token")
        else:
            print(f"Proxy returned status: {r.status_code}")
    except Exception as e:
        print(f"Token Error: {e}")
    return None

# ═══════════════════════════════════════════════════════════════════════════
# TELEGRAM HANDLERS
# ═══════════════════════════════════════════════════════════════════════════

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    bot.reply_to(message, "👋 Send me a Netflix cookie and I will generate links.")

@bot.message_handler(content_types=['text'])
def handle_text(message):
    if message.text.startswith('/'): return
    msg = bot.reply_to(message, "⏳ Parsing...")
    cookies = parse_cookie_string(message.text)
    if not cookies:
        bot.edit_message_text("❌ Invalid format.", chat_id=msg.chat.id, message_id=msg.message_id)
        return
    session = build_session(cookies)
    try:
        r = session.get(NF_BROWSE_URL, timeout=10, allow_redirects=False)
        if r.status_code == 200 and ("profileGate" in r.text):
            bot.edit_message_text("✅ Alive! Generating token via proxy...", chat_id=msg.chat.id, message_id=msg.message_id)
            token = generate_nftoken(session)
            if token:
                links = f"🎬 <b>Links</b>\n\n💻 <a href='https://www.netflix.com/?nftoken={token}'>PC</a>\n📱 <a href='https://www.netflix.com/unsupported?nftoken={token}'>Mobile</a>\n📺 <a href='https://www.netflix.com/tv2?nftoken={token}'>TV</a>"
                bot.edit_message_text(links, chat_id=msg.chat.id, message_id=msg.message_id, parse_mode="HTML", disable_web_page_preview=True)
            else:
                bot.edit_message_text("⚠️ Proxy failed or plan doesn't support token.", chat_id=msg.chat.id, message_id=msg.message_id)
        else:
            bot.edit_message_text("❌ Dead cookie.", chat_id=msg.chat.id, message_id=msg.message_id)
    except Exception as e:
        bot.edit_message_text(f"❌ Error: {str(e)[:50]}", chat_id=msg.chat.id, message_id=msg.message_id)

# ═══════════════════════════════════════════════════════════════════════════
# FLASK ROUTES
# ═══════════════════════════════════════════════════════════════════════════

@app.route('/', methods=['POST'])
def webhook():
    if request.headers.get('content-type') == 'application/json':
        bot.process_new_updates([telebot.types.Update.de_json(request.get_data().decode('utf-8'))])
        return '', 200
    return 'Forbidden', 403

@app.route('/', methods=['GET'])
def index():
    if WEBHOOK_URL:
        bot.set_webhook(url=WEBHOOK_URL)
        return f"Webhook set.", 200
    return "Bot running. Set WEBHOOK_URL.", 200
