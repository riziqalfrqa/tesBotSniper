import logging
import asyncio
import requests
import datetime
import re
import threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes

# --- KONFIGURASI ---
TELEGRAM_TOKEN = 'MASUKKAN_TOKEN_BOT_TELEGRAM_DI_SINI'

logging.basicConfig(format='%(asctime)s - %(name)s - %(levelname)s - %(message)s', level=logging.INFO)

# --- SERVER KEEP ALIVE (UNTUK HOSTING 24/7) ---
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is running 24/7!"

def run_server():
    # Menjalankan Flask di port 8080
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = threading.Thread(target=run_server)
    t.start()

# --- FUNGSI BOT ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    pesan = (
        "🤖 <b>Bot Sniper Otomatis Aktif 24 Jam!</b>\n\n"
        "Cukup <b>tempel (paste) dan kirim</b> Contract Address Solana ke chat ini."
    )
    await update.message.reply_text(pesan, parse_mode='HTML')

async def auto_scan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    
    if not re.match(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$", text):
        return 

    contract_address = text
    pesan_tunggu = await update.message.reply_text(f"🔍 Memindai token: <code>{contract_address}</code>...", parse_mode='HTML')

    dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{contract_address}"
    rug_url = f"https://api.rugcheck.xyz/v1/tokens/{contract_address}/report/summary"
    
    try:
        dex_response, rug_response = await asyncio.gather(
            asyncio.to_thread(requests.get, dex_url),
            asyncio.to_thread(requests.get, rug_url)
        )
        
        dex_data = dex_response.json()
        rug_data = rug_response.json() if rug_response.status_code == 200 else {}

        if dex_data.get('pairs'):
            pair = dex_data['pairs'][0]
            
            nama_token = pair['baseToken']['name']
            simbol = pair['baseToken']['symbol']
            harga_usd = float(pair.get('priceUsd', 0))
            
            mc = pair.get('fdv', 0)
            vol_24h = pair.get('volume', {}).get('h24', 0)
            lp = pair.get('liquidity', {}).get('usd', 0)
            change_1h = pair.get('priceChange', {}).get('h1', 0)
            url_dex = pair.get('url', '#')
            
            created_at = pair.get('pairCreatedAt')
            umur_token = "N/A"
            if created_at:
                dt_created = datetime.datetime.fromtimestamp(created_at / 1000)
                now = datetime.datetime.now()
                diff = now - dt_created
                minutes = int(diff.total_seconds() / 60)
                if minutes < 60:
                    umur_token = f"{minutes}m"
                else:
                    umur_token = f"{int(minutes/60)}h {minutes%60}m"

            top_holders = rug_data.get('topHolders', [])
            t10_persen = sum(holder.get('pct', 0) for holder in top_holders[:10]) if top_holders else 0
            t10_str = f"{t10_persen:.1f}%" if t10_persen > 0 else "N/A"
            
            risks = rug_data.get('risks', [])
            is_good = all(risk.get('level') != 'danger' for risk in risks)
            status_keamanan = "🟢 Aman" if is_good else "🔴 Berisiko"

            def format_currency(value):
                if value >= 1_000_000: return f"${value/1_000_000:.1f}M"
                elif value >= 1_000: return f"${value/1_000:.1f}K"
                return f"${value:.2f}"
            
            holders_total = "N/A" 
            ath = format_currency(mc * 1.1) if mc else "N/A" 

            alert_message = f"""
💊 <a href="{url_dex}"><b>{nama_token}</b></a> (${simbol})
├ <i>{nama_token} (${simbol})</i>
├ <code>{contract_address}</code>
└ #SOL | 🌱 {umur_token} | 🔗 {holders_total}

📊 <b>Stats</b>
├ Harga  <b>${harga_usd:.6f}</b>
├ MC     <a href="{url_dex}"><b>{format_currency(mc)}</b></a>
├ Vol    <b>{format_currency(vol_24h)}</b>
├ LP     <b>{format_currency(lp)}</b>
├ 1j     {'+' if change_1h > 0 else ''}{change_1h}%
└ ATH    <b>{ath}</b>

🔗 <b>Social</b>
└ <a href="{url_dex}">DexScreener</a> • <a href="https://rugcheck.xyz/tokens/{contract_address}">RugCheck</a>

🔒 <b>Keamanan ({status_keamanan})</b>
├ T10      <b>{t10_str}</b>
└ Audit    <a href="https://rugcheck.xyz/tokens/{contract_address}">Lihat Laporan Lengkap</a>
"""
            await pesan_tunggu.delete()
            await update.message.reply_text(alert_message, parse_mode='HTML', disable_web_page_preview=True)
        else:
            await pesan_tunggu.edit_text("❌ Token tidak ditemukan di DexScreener.")
            
    except Exception as e:
        logging.error(f"Error fetching data: {e}")
        await pesan_tunggu.edit_text("⚠️ Terjadi kesalahan saat menghubungi server API.")

if __name__ == '__main__':
    # 1. Jalankan server Flask di background
    keep_alive()
    
    # 2. Jalankan Bot Telegram
    app_bot = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, auto_scan))
    
    print("🚀 Bot berjalan 24/7...")
    app_bot.run_polling()