import asyncio
import requests
import time
import os
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

URL = "https://live173.baby/?PUT=a_show&AID=281294&FID=2179135"
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
DISCORD_WEBHOOK = os.getenv("DISCORD_WEBHOOK", "")
CHECK_INTERVAL = 30

last_live = False
previous_status = None


def send_discord(msg):
    try:
        requests.post(DISCORD_WEBHOOK, json={"content": msg}, timeout=10)
        print(f"[通知] {msg}")
    except Exception as e:
        print(f"[Discord 錯誤] {e}")


def notify(msg):
    print(f"[NOTIFY] {msg}")
    if DISCORD_WEBHOOK:
        send_discord(msg)
    else:
        print("⚠️ DISCORD_WEBHOOK 未設定！")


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

        # 啟動時發送測試通知
        notify("🤖 監控程式已啟動！")

        print("開始監控...")

        while True:
            try:
                is_live = await check_live(page)

                if is_live and not last_live:
                    notify("🔴 主播開播了！")
                elif not is_live and last_live:
                    notify("⭕ 主播已下線")

                last_live = is_live

                status = get_status()
                if status:
                    print(f"[{time.strftime('%H:%M:%S')}] 狀態：{status}")

                    if previous_status == "一對一忙線中" and status != "一對一忙線中":
                        notify(f"🔔 主播已從一對一忙線中離開！\n目前狀態：{status}")

                    previous_status = status

            except Exception as e:
                print(f"[ERROR] {e}")
                try:
                    await page.close()
                    page = await browser.new_page()
                except Exception:
                    pass

            await asyncio.sleep(CHECK_INTERVAL)


asyncio.run(main())
