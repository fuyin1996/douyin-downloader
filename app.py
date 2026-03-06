import os
import re
import subprocess
import requests
import time

def parse_share_text(text):
    """
    提取平台类型、链接和文案中的原标题
    """
    url_pattern = r'(https?://[^\s\u4e00-\u9fa5]+)'
    url_match = re.search(url_pattern, text)
    url = url_match.group(1) if url_match else None
    
    if not url:
        return 'unknown', None, None
        
    platform = 'douyin' if 'douyin.com' in url else 'xiaohongshu' if 'xhslink.com' in url or 'xiaohongshu.com' in url else 'unknown'
    
    title = None
    if platform == 'douyin' or platform == 'xiaohongshu':
        # 尝试从分享文案中提取 【作者】标题 的格式
        title_pattern = r'(【.*?】.*?)(?=\s*#|\s*http|$)'
        title_match = re.search(title_pattern, text)
        title = title_match.group(1).strip() if title_match else None
        
    return platform, url, title

def clean_filename(title):
    # 替换所有 Windows 文件名非法字符（包括换行符）
    illegal = r'\/:*?"<>|' + '\n\r\t'
    for ch in illegal:
        title = title.replace(ch, '')
    final_title = title.strip()
    if not final_title:
        final_title = "media_file"
    if len(final_title) > 80:
        final_title = final_title[:80]
    return final_title

def get_douyin_media_data(douyin_url):
    """
    先尝试用 requests 直接从页面 _ROUTER_DATA 提取（图文帖，速度快）；
    如果发现是普通视频或解析失败，再启动 Playwright 拦截视频流。
    返回: (title, media_type, video_url, images, audio_url)
    """
    import json as _json
    
    mobile_ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1"
    headers_mobile = {"User-Agent": mobile_ua}
    
    # 1. 先尝试 requests 方式快速获取图文数据
    try:
        r = requests.get(douyin_url, headers=headers_mobile, allow_redirects=True, timeout=10)
        html = r.text
        
        idx = html.find('window._ROUTER_DATA')
        if idx != -1:
            start = html.find('{', idx)
            depth = 0
            end = start
            for i in range(start, min(start + 300000, len(html))):
                if html[i] == '{': depth += 1
                elif html[i] == '}':
                    depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
            
            router_data = _json.loads(html[start:end])
            loader = router_data.get('loaderData', {})
            note_page = loader.get('note_(id)/page', {})
            video_info_res = note_page.get('videoInfoRes', {})
            item_list = video_info_res.get('item_list', [])
            
            if item_list:
                item = item_list[0]
                raw_desc = item.get('desc', '')
                author = item.get('author', {}).get('nickname', '')
                title = f"【{author}的作品】{raw_desc}" if author else raw_desc
                
                # 图文图片
                images_data = item.get('images', [])
                if images_data:
                    images = []
                    for img in images_data:
                        dl_urls = img.get('download_url_list', img.get('url_list', []))
                        if dl_urls:
                            images.append(dl_urls[0])
                    
                    # 背景音乐
                    audio_url = None
                    music = item.get('music', {})
                    play = music.get('play_url', {})
                    # play_url 可能是字符串或 dict
                    if isinstance(play, str):
                        au_url = play
                    elif isinstance(play, dict):
                        au_urls = play.get('url_list', [])
                        au_url = au_urls[0] if au_urls else play.get('uri', '')
                    else:
                        au_url = ''
                    if au_url:
                        # 处理 //example.com 形式的开头
                        if au_url.startswith('//'):
                            au_url = 'https:' + au_url
                        audio_url = au_url
                    
                    return title, 'image', None, images, audio_url
                else:
                    # 数据存在但没有 images —— 普通视频，继续走 Playwright
                    pass
    except Exception:
        pass
    
    # 2. 回退到 Playwright 方式处理普通视频
    code = f"""
from playwright.sync_api import sync_playwright
import re

url = "{douyin_url}"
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
            title = re.sub(r'\\s*-?\\s*抖音.*', '', raw_title).strip()
            if not title:
                title = "douyin_video"

        for _ in range(10):
            if video_url:
                break
            page.wait_for_timeout(1000)
        browser.close()
        
        if video_url:
            print(f"TITLE:{{title}}")
            print(f"URL:{{video_url}}")
        else:
            print("ERROR:未能截获视频流。")

except Exception as e:
    print(f"ERROR:引擎执行异常: {{e}}")
"""
    with open("pw_extractor.py", "w", encoding="utf-8") as f:
        f.write(code)
    result = subprocess.run(
        ["python", "pw_extractor.py"],
        capture_output=True,
        text=True,
        creationflags=subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0,
    )
    
    title = "douyin_video"
    v_url = None
    for line in result.stdout.splitlines():
        if line.startswith("TITLE:"):
            title = line.replace("TITLE:", "").strip()
        elif line.startswith("URL:"):
            v_url = line.replace("URL:", "").strip()
    if not v_url and "ERROR:" in result.stdout:
        print(f"⚠️ {result.stdout}")
    return title, 'video', v_url, [], None

def get_xhs_media_data(xhs_url):
    print("⏳ 正在请求解析小红书原始笔记数据...")
    
    # 1. 尝试获取跳转后的地址（处理 http://xhslink.com 这种短链）
    try:
        r_link = requests.get(xhs_url, allow_redirects=False, timeout=10)
        target_url = r_link.headers.get("Location", xhs_url)
    except Exception as e:
        print(f"ERROR: 短链解析失败: {e}")
        return "xhs_media", "normal", None, []
        
    # 2. 模拟移动端浏览器进行请求，这会让小红书返回包含 __INITIAL_STATE__ 的完整 HTML
    headers = {
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh-Hans;q=0.9",
    }
    
    try:
        r = requests.get(target_url, headers=headers, timeout=15)
        r.raise_for_status()
        html = r.text
        
        # 3. 正则提取 window.__INITIAL_STATE__
        idx = html.find('window.__INITIAL_STATE__=')
        if idx == -1:
            print("ERROR: 未能找到 __INITIAL_STATE__，可能触发了滑块验证或接口已变更。")
            return "xhs_media", "normal", None, []
            
        start_json = idx + len('window.__INITIAL_STATE__=')
        end_script = html.find('</script>', start_json)
        json_str = html[start_json:end_script].strip()
        if json_str.endswith(';'):
            json_str = json_str[:-1]
            
        json_str = json_str.replace('undefined', 'null')
        
        # 4. 解析 JSON 数据
        import json
        state = json.loads(json_str)
        note_data_wrapper = state.get("noteData", {}).get("data", {}).get("noteData", {})
        
        if not note_data_wrapper:
            print("ERROR: INITIAL_STATE 中未找到 noteData")
            return "xhs_media", "normal", None, []
            
        title = note_data_wrapper.get("title", "")
        if not title:
            title = note_data_wrapper.get("desc", "")[:30]
            
        author = note_data_wrapper.get("user", {}).get("nickName", "xhs_user")
        media_type = note_data_wrapper.get("type", "normal")
        
        v_url = None
        images = []
        
        audio_url = None

        if media_type == 'video':
            streams = note_data_wrapper.get("video", {}).get("media", {}).get("stream", {})
            h264_list = streams.get("h264", []) or []
            h265_list = streams.get("h265", []) or []

            # 合并所有流，按 quality（码率/清晰度标识）降序，取最高画质
            def best_url(stream_list):
                if not stream_list:
                    return None
                sorted_list = sorted(
                    stream_list,
                    key=lambda x: x.get("quality", x.get("videoBitrate", 0)),
                    reverse=True,
                )
                return sorted_list[0].get("masterUrl", "") or sorted_list[0].get("backupUrls", [""])[0]

            # 优先 h265（画质更高），其次 h264
            v_url = best_url(h265_list) or best_url(h264_list)
        else:
            image_list = note_data_wrapper.get("imageList", [])
            for img in image_list:
                trace_id = img.get("traceId", "")
                if trace_id:
                    images.append(f"https://ci.xiaohongshu.com/{trace_id}?imageView2/2/w/1080/format/jpg")
                else:
                    url_default = img.get("url", "")
                    if url_default:
                        images.append(url_default)

            # 提取图文配乐
            music = note_data_wrapper.get("music", {})
            if music:
                audio_url = (
                    music.get("audioUrl")
                    or music.get("audio", {}).get("url")
                    or music.get("playUrl")
                )

        final_title = f"【{author}】{title}"
        return final_title, media_type, v_url, images, audio_url
        
    except Exception as e:
        print(f"ERROR: 获取/解析小红书数据异常: {e}")
        return "xhs_media", "normal", None, []


def download_douyin(url, expected_title=None):
    download_dir = 'downloads'
    if not os.path.exists(download_dir):
        os.makedirs(download_dir)

    extracted_title, media_type, stream_url, images, audio_url = get_douyin_media_data(url)
    
    # 标题优先级：从文案取的 > API 返回的
    final_title = expected_title if expected_title else extracted_title
    final_title = clean_filename(final_title)
    timestamp = int(time.time())
    
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
        "Referer": "https://www.douyin.com/"
    }

    if media_type == 'image' and images:
        # 图文模式：创建文件夹下载所有图片 + 配乐
        folder_name = f"{final_title}_{timestamp}"
        folder_path = os.path.join(download_dir, folder_name)
        os.makedirs(folder_path, exist_ok=True)
        
        print(f"\n↓ 检测到抖音【图文】，共 {len(images)} 张图片，开始下载到文件夹...")
        
        success_count = 0
        for i, img_url in enumerate(images):
            save_path = os.path.join(folder_path, f"{i+1}.jpg")
            try:
                response = requests.get(img_url, headers=headers, timeout=20)
                response.raise_for_status()
                with open(save_path, 'wb') as f:
                    f.write(response.content)
                success_count += 1
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 张图片下载失败: {e}")
        
        # 下载配乐
        if audio_url:
            audio_path = os.path.join(folder_path, "配乐.mp3")
            try:
                response = requests.get(audio_url, headers=headers, timeout=20)
                response.raise_for_status()
                with open(audio_path, 'wb') as f:
                    f.write(response.content)
                print(f"  🎵 配乐已下载")
            except Exception as e:
                print(f"  ⚠️ 配乐下载失败: {e}")
        
        print(f"✅ 图文下载完成！共成功下载 {success_count}/{len(images)} 张图片。")
        print(f"📁 已保存至文件夹: {folder_path}")
        
    elif stream_url:
        # 视频模式
        save_path = os.path.join(download_dir, f"{final_title}_{timestamp}.mp4")
        print(f"\n↓ 成功截获抖音高清视频流！开始下载: {final_title[:20]}...")
        try:
            response = requests.get(stream_url, headers=headers, stream=True, timeout=20)
            response.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            print(f"✅ 下载成功！")
            print(f"📁 视频已保存至: {save_path}")
        except Exception as e:
            print(f"\n❌ 下载保存出错: {e}")
    else:
        print("\n❌ 提取失败：未能通过沙盒浏览器拦截到抖音无水印视频流。这可能是由于极其严格的新版反爬导致。")


def download_xhs(url, expected_title=None):
    download_dir = 'downloads'
    if not os.path.exists(download_dir):
        os.makedirs(download_dir)

    extracted_title, media_type, v_url, images, audio_url = get_xhs_media_data(url)
    
    if not v_url and not images:
        print("\n❌ 提取失败：未能从该小红书链接中提取到视频或图片数据。这可能是由于图文失效或提取不到公开源导致。")
        return
        
    final_title = extracted_title if (extracted_title and extracted_title != "xhs_media") else expected_title
    if not final_title:
        final_title = "xhs_media"
    final_title = clean_filename(final_title)
    timestamp = int(time.time())

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
        "Referer": "https://www.xiaohongshu.com/"
    }

    if media_type == 'video' and v_url:
        save_path = os.path.join(download_dir, f"{final_title}_{timestamp}.mp4")
        print(f"\n↓ 检测到小红书【视频】，开始下载: {final_title[:20]}...")
        try:
            response = requests.get(v_url, headers=headers, stream=True, timeout=20)
            response.raise_for_status()
            with open(save_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            print(f"✅ 小红书视频下载成功！")
            print(f"📁 视频已保存至: {save_path}")
        except Exception as e:
            print(f"\n❌ 下载保存出错: {e}")
            
    elif images:
        print(f"\n↓ 检测到小红书【图文笔记】，共含有 {len(images)} 张图片，开始创建图集拉取...")
        folder_name = f"{final_title}_{timestamp}"
        folder_path = os.path.join(download_dir, folder_name)
        os.makedirs(folder_path, exist_ok=True)
        
        success_count = 0
        for i, img_url in enumerate(images):
            save_path = os.path.join(folder_path, f"{i+1}.jpg")
            try:
                response = requests.get(img_url, headers=headers, timeout=20)
                response.raise_for_status()
                with open(save_path, 'wb') as f:
                    f.write(response.content)
                success_count += 1
            except Exception as e:
                print(f"  ⚠️ 第 {i+1} 张图片下载失败: {e}")
                
        print(f"✅ 下载完成！共成功下载 {success_count}/{len(images)} 张超清原图。")
        print(f"📁 图片已经批量保存至图册文件夹: {folder_path}")

def main():
    print("=" * 60)
    print("🚀 抖音 / 小红书 无水印提取工具 (双平台终极版) 已启动 🚀")
    print("💡 提示：本程序支持双平台自适应判断，全自动提取全高清音视频/图集！")
    print("按 'q' 并回车即可退出程序")
    print("=" * 60)

    while True:
        try:
            text = input("\n👉 请粘贴分享文案(同时支持抖音或小红书): ").strip()
            if text.lower() == 'q':
                print("👋 感谢使用，再会！")
                break
                
            if not text:
                continue

            platform, url, text_title = parse_share_text(text)
            
            if platform == 'douyin':
                print(f"\n🔗 识别为【抖音】平台: {url}")
                if text_title:
                    print(f"📄 从文案抓出原标题: {text_title}")
                print("⏳ 正在唤醒沙盒浏览器拦截无水印视频流，请等待几秒钟...")
                download_douyin(url, text_title)
            elif platform == 'xiaohongshu':
                print(f"\n🔗 识别为【小红书】平台: {url}")
                if text_title:
                    print(f"📄 从文案抓出原标题: {text_title}")
                print("⏳ 正在唤醒沙盒浏览器解析笔记原数据，请等待几秒钟...")
                download_xhs(url, text_title)
            else:
                print("\n❌ 未能在输入的文案中找到受支持的链接（请粘贴必须包含 v.douyin.com，xhslink.com 或 xiaohongshu.com 的文本）。")
                
        except KeyboardInterrupt:
            print("\n👋 感谢使用，再会！")
            break
        except Exception as e:
            print(f"\n⚠️ 发生意外错误: {e}")

if __name__ == "__main__":
    main()
