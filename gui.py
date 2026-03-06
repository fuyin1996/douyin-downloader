import os
import sys
import time
import threading
import subprocess
import customtkinter as ctk
from tkinter import messagebox

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

DOWNLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "downloads")

FONT = "Microsoft YaHei UI"

COLORS = {
    "bg_dark":       "#1a1a1a",
    "bg_card":       "#242424",
    "bg_hover":      "#2e2e2e",
    "accent":        "#e8622a",
    "accent_hover":  "#ff7a3d",
    "text_primary":  "#ffffff",
    "text_secondary":"#a0a0a0",
    "text_muted":    "#666666",
    "border":        "#333333",
    "success":       "#4caf50",
    "error":         "#f44336",
    "warning":       "#ff9800",
}


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("媒体下载器")
        self.geometry("460x560")
        self.minsize(400, 500)
        self.configure(fg_color=COLORS["bg_dark"])
        self.is_downloading = False

        try:
            self.iconbitmap(os.path.join(os.path.dirname(__file__), "icon.ico"))
        except Exception:
            pass

        self._build()

    def _build(self):
        # ── 顶部栏 ──────────────────────────────────────────
        topbar = ctk.CTkFrame(self, fg_color=COLORS["bg_card"], height=52, corner_radius=0)
        topbar.pack(fill="x")
        topbar.pack_propagate(False)

        ctk.CTkLabel(
            topbar,
            text="🎵  媒体下载器",
            text_color=COLORS["text_primary"],
            font=(FONT, 16, "bold"),
        ).pack(side="left", padx=18)

        ctk.CTkButton(
            topbar,
            text="打开目录",
            width=72, height=32,
            fg_color=COLORS["bg_hover"],
            hover_color="#3a3a3a",
            text_color=COLORS["text_secondary"],
            font=(FONT, 12),
            corner_radius=8,
            command=self._open_downloads,
        ).pack(side="right", padx=12, pady=10)

        # ── 中央内容 ─────────────────────────────────────────
        content = ctk.CTkFrame(self, fg_color="transparent")
        content.pack(fill="both", expand=True, padx=36, pady=24)

        # Logo
        logo_wrap = ctk.CTkFrame(content, fg_color="transparent")
        logo_wrap.pack(pady=(12, 24))

        ctk.CTkLabel(
            logo_wrap,
            text="⬇",
            font=(FONT, 48),
            text_color=COLORS["accent"],
            fg_color=COLORS["bg_card"],
            width=96, height=96,
            corner_radius=48,
        ).pack()

        ctk.CTkLabel(
            logo_wrap,
            text="抖音 · 小红书  无水印下载",
            text_color=COLORS["text_secondary"],
            font=(FONT, 12),
        ).pack(pady=(8, 0))

        # 输入区
        input_card = ctk.CTkFrame(content, fg_color=COLORS["bg_card"], corner_radius=12,
                                   border_width=1, border_color=COLORS["border"])
        input_card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            input_card,
            text="粘贴分享链接",
            text_color=COLORS["text_muted"],
            font=(FONT, 11),
            anchor="w",
        ).pack(anchor="w", padx=14, pady=(10, 3))

        self.text_box = ctk.CTkTextbox(
            input_card,
            height=90,
            fg_color=COLORS["bg_hover"],
            text_color=COLORS["text_primary"],
            border_width=0,
            corner_radius=8,
            font=(FONT, 13),
            wrap="word",
        )
        self.text_box.pack(fill="x", padx=10, pady=(0, 10))
        self.text_box.bind("<Control-Return>", lambda e: self._start_download())
        self.text_box.bind("<Button-3>", self._show_context_menu)

        # 按钮行
        btn_row = ctk.CTkFrame(content, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 14))
        btn_row.grid_columnconfigure(0, weight=1)
        btn_row.grid_columnconfigure(1, weight=2)

        ctk.CTkButton(
            btn_row,
            text="清除",
            height=44,
            fg_color=COLORS["bg_card"],
            hover_color=COLORS["bg_hover"],
            text_color=COLORS["text_secondary"],
            font=(FONT, 13),
            corner_radius=10,
            border_width=1,
            border_color=COLORS["border"],
            command=self._clear,
        ).grid(row=0, column=0, padx=(0, 8), sticky="ew")

        self.dl_btn = ctk.CTkButton(
            btn_row,
            text="开始下载",
            height=44,
            fg_color=COLORS["accent"],
            hover_color=COLORS["accent_hover"],
            text_color="white",
            font=(FONT, 14, "bold"),
            corner_radius=10,
            command=self._start_download,
        )
        self.dl_btn.grid(row=0, column=1, sticky="ew")

        # 状态栏
        status_card = ctk.CTkFrame(content, fg_color=COLORS["bg_card"], corner_radius=10,
                                    border_width=1, border_color=COLORS["border"])
        status_card.pack(fill="x")

        self.status_icon_lbl = ctk.CTkLabel(status_card, text="💡", font=(FONT, 16))
        self.status_icon_lbl.pack(side="left", padx=(12, 4), pady=12)

        self.status_lbl = ctk.CTkLabel(
            status_card,
            text="支持抖音视频、图文，小红书视频、图文笔记",
            text_color=COLORS["text_secondary"],
            font=(FONT, 12),
            anchor="w",
            wraplength=320,
        )
        self.status_lbl.pack(side="left", fill="x", expand=True, padx=(0, 12), pady=12)

        # 进度条（隐藏）
        self.progress = ctk.CTkProgressBar(
            content,
            fg_color=COLORS["bg_card"],
            progress_color=COLORS["accent"],
            height=4, corner_radius=2,
        )
        self.progress.set(0)

    # ── 操作 ─────────────────────────────────────────────────

    def _show_context_menu(self, event):
        import tkinter as tk
        inner = self.text_box._textbox  # 底层 tk.Text 组件

        def paste():
            try:
                text = self.clipboard_get()
                inner.insert(tk.INSERT, text)
            except Exception:
                pass

        def select_all():
            inner.tag_add(tk.SEL, "1.0", tk.END)
            inner.mark_set(tk.INSERT, tk.END)

        menu = tk.Menu(self, tearoff=0,
                       bg=COLORS["bg_card"], fg=COLORS["text_primary"],
                       activebackground=COLORS["accent"], activeforeground="white",
                       bd=0, font=(FONT, 12))
        menu.add_command(label="  粘贴", command=paste)
        menu.add_command(label="  全选", command=select_all)
        menu.add_separator()
        menu.add_command(label="  清除", command=self._clear)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _open_downloads(self):
        os.makedirs(DOWNLOADS_DIR, exist_ok=True)
        os.startfile(DOWNLOADS_DIR)

    def _clear(self):
        self.text_box.delete("1.0", "end")

    def _set_status(self, icon, text, color=None):
        self.status_icon_lbl.configure(text=icon)
        self.status_lbl.configure(text=text, text_color=color or COLORS["text_secondary"])

    def _start_download(self):
        if self.is_downloading:
            return
        text = self.text_box.get("1.0", "end").strip()
        if not text:
            self._set_status("⚠️", "请先粘贴分享链接或文案", COLORS["warning"])
            return

        self.is_downloading = True
        self.dl_btn.configure(text="下载中...", state="disabled", fg_color=COLORS["text_muted"])
        self.progress.pack(fill="x", pady=(8, 0))
        self.progress.start()
        threading.Thread(target=self._do_download, args=(text,), daemon=True).start()

    def _do_download(self, text):
        try:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import importlib, app as dl
            importlib.reload(dl)
            import requests as req

            self._set_status("🔍", "正在识别链接平台...")
            platform, url, text_title = dl.parse_share_text(text)

            if platform == "unknown" or not url:
                self._finish(False, "未识别到支持的链接（抖音/小红书）")
                return

            os.makedirs(DOWNLOADS_DIR, exist_ok=True)
            ts = int(time.time())
            headers_dy = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.douyin.com/"}
            headers_xhs = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.xiaohongshu.com/"}

            if platform == "douyin":
                self._set_status("⏳", "正在解析抖音内容，请稍候...")
                title, media_type, stream_url, images, audio_url = dl.get_douyin_media_data(url)
                name = dl.clean_filename(text_title or title)

                if media_type == "image" and images:
                    self._set_status("⬇️", f"下载抖音图文 {len(images)} 张...")
                    folder = os.path.join(DOWNLOADS_DIR, f"{name}_{ts}")
                    os.makedirs(folder, exist_ok=True)
                    for i, u in enumerate(images):
                        try:
                            r = req.get(u, headers=headers_dy, timeout=20)
                            r.raise_for_status()
                            with open(os.path.join(folder, f"{i+1}.jpg"), "wb") as f:
                                f.write(r.content)
                        except Exception:
                            pass
                    if audio_url:
                        try:
                            r = req.get(audio_url, headers=headers_dy, timeout=20)
                            r.raise_for_status()
                            with open(os.path.join(folder, "配乐.mp3"), "wb") as f:
                                f.write(r.content)
                        except Exception:
                            pass
                    self._finish(True, f"下载完成！{name[:30]}")
                elif stream_url:
                    self._set_status("⬇️", "下载抖音视频中...")
                    path = os.path.join(DOWNLOADS_DIR, f"{name}_{ts}.mp4")
                    r = req.get(stream_url, headers=headers_dy, stream=True, timeout=60)
                    r.raise_for_status()
                    with open(path, "wb") as f:
                        for chunk in r.iter_content(8192):
                            if chunk:
                                f.write(chunk)
                    self._finish(True, f"下载完成！{name[:30]}")
                else:
                    self._finish(False, "提取失败：未能截获抖音无水印视频流")

            elif platform == "xiaohongshu":
                self._set_status("⏳", "正在解析小红书内容，请稍候...")
                title, media_type, v_url, images, audio_url = dl.get_xhs_media_data(url)
                name = dl.clean_filename(title if title and title != "xhs_media" else (text_title or "xhs_media"))

                if not v_url and not images:
                    self._finish(False, "提取失败：未能获取小红书媒体数据")
                    return

                if media_type == "video" and v_url:
                    self._set_status("⬇️", "下载小红书视频中...")
                    path = os.path.join(DOWNLOADS_DIR, f"{name}_{ts}.mp4")
                    r = req.get(v_url, headers=headers_xhs, stream=True, timeout=60)
                    r.raise_for_status()
                    with open(path, "wb") as f:
                        for chunk in r.iter_content(8192):
                            if chunk:
                                f.write(chunk)
                    self._finish(True, f"下载完成！{name[:30]}")
                elif images:
                    self._set_status("⬇️", f"下载小红书图文 {len(images)} 张...")
                    folder = os.path.join(DOWNLOADS_DIR, f"{name}_{ts}")
                    os.makedirs(folder, exist_ok=True)
                    for i, u in enumerate(images):
                        try:
                            r = req.get(u, headers=headers_xhs, timeout=20)
                            r.raise_for_status()
                            with open(os.path.join(folder, f"{i+1}.jpg"), "wb") as f:
                                f.write(r.content)
                        except Exception:
                            pass
                    if audio_url:
                        try:
                            r = req.get(audio_url, headers=headers_xhs, timeout=20)
                            r.raise_for_status()
                            with open(os.path.join(folder, "配乐.mp3"), "wb") as f:
                                f.write(r.content)
                        except Exception:
                            pass
                    self._finish(True, f"下载完成！{name[:30]}")

        except Exception as e:
            self._finish(False, f"出错：{str(e)[:80]}")

    def _finish(self, success, message):
        self.is_downloading = False

        def _ui():
            self.progress.stop()
            self.progress.pack_forget()
            self.dl_btn.configure(text="开始下载", state="normal", fg_color=COLORS["accent"])
            if success:
                self._set_status("✅", message, COLORS["success"])
                self.text_box.delete("1.0", "end")
            else:
                self._set_status("❌", message, COLORS["error"])

        self.after(0, _ui)


if __name__ == "__main__":
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    App().mainloop()
