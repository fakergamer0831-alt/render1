import asyncio
import requests
import time
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

URL = "https://live173.baby/?PUT=a_show&AID=281294&FID=2179135"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "")
CHECK_INTERVAL = 30

last_live = False
previous_status = None


# ✅ 假網頁伺服器，防止 Render 休眠
class KeepAlive(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"alive")
    def log_message(self, format, *args):
        pass  # 不印 log


def start_server():
    server = HTTPServer(("0.0.0.0", 8080), KeepAlive)
    server.serve_forever()


def send_discord(msg):
    try:
        requests.post(DISCORD_WEBHOOK, json={"content": msg}, timeout=10)
        print(f"[通知] {msg}")
    except Exception as e:
        print(f"[Discord 錯誤] {e}")


def get_status():
    try:
        res = requests.get(URL, headers=HEADERS, timeout=10)
        res.encoding = "big5"
        soup = BeautifulSoup(res.text, "html.parser")
        tag = soup.find("font", {"color": "RED"})
        return tag.get_text(strip=True) if tag else "離線"
    except Exception as e:
        print(f"[抓取錯誤] {e}")
        return None


async def check_live(page):
    try:
        await page.goto(URL, timeout=15000)
        await page.wait_for_timeout(5000)
        is_offline = await page.locator('img[src*="offline.gif"]').count() > 0
        return not is_offline
    except Exception as e:
        print(f"[偵測錯誤] {e}")
        return False


async def main():
    global last_live, previous_status

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()

        print("開始監控...")

        while True:
            try:
                is_live = await check_live(page)

                if is_live and not last_live:
                    send_discord("🔴 主播開播了！")
                elif not is_live and last_live:
                    send_discord("⭕ 主播已下線")

                last_live = is_live

                status = get_status()
                if status:
                    print(f"[{time.strftime('%H:%M:%S')}] 狀態：{status}")

                    if previous_status == "一對一忙線中" and status != "一對一忙線中":
                        send_discord(f"🔔 主播已從一對一忙線中離開！\n目前狀態：{status}")

                    previous_status = status

            except Exception as e:
                print(f"[ERROR] {e}")
                try:
                    await page.close()
                    page = await browser.new_page()
                except Exception:
                    pass

            await asyncio.sleep(CHECK_INTERVAL)


# 啟動假伺服器（背景執行）
threading.Thread(target=start_server, daemon=True).start()

asyncio.run(main())
