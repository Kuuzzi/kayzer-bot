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