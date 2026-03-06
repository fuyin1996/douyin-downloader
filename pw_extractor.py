
from playwright.sync_api import sync_playwright
import re

url = "https://v.douyin.com/sd6e4aRWD4k/"
video_url = None
title = "douyin_video"

try:
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            args=["--mute-audio", "--no-sandbox", "--disable-setuid-sandbox"]
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
        )
        page = context.new_page()
        
        def handle_response(response):
            global video_url
            if response.status in (200, 206):
                content_type = response.headers.get("content-type", "")
                if "video" in content_type or ".mp4" in response.url.lower() or "v26.douyinvod.com" in response.url or "v26-web.douyinvod.com" in response.url:
                    video_url = response.url

        page.on("response", handle_response)
        page.goto(url, wait_until="commit", timeout=15000)
        page.wait_for_timeout(2000)
        
        raw_title = page.title()
        if raw_title:
            title = re.sub(r'\s*-?\s*抖音.*', '', raw_title).strip()
            if not title:
                title = "douyin_video"

        for _ in range(10):
            if video_url:
                break
            page.wait_for_timeout(1000)
        browser.close()
        
        if video_url:
            print(f"TITLE:{title}")
            print(f"URL:{video_url}")
        else:
            print("ERROR:未能截获视频流。")

except Exception as e:
    print(f"ERROR:引擎执行异常: {e}")
