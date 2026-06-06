#!/usr/bin/env python3
"""🍅 番茄钟 — 桌面番茄工作法计时器"""

import tkinter as tk
from tkinter import messagebox
import time
import os
import json

# ── 配置 ─────────────────────────────────────────────────
CFG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pomodoro_config.json")
DEFAULTS = {"work": 25, "short": 5, "long": 15, "interval": 4, "ontop": True}

def cfg_load():
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            return {**DEFAULTS, **json.load(f)}
    except:
        return dict(DEFAULTS)

def cfg_save(d):
    try:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(d, f, indent=2, ensure_ascii=False)
    except:
        pass

# ── 配色 (Tokyo Night) ──────────────────────────────────
CLR = {
    "bg":       "#1a1b26",
    "bg2":      "#24283b",
    "surf":     "#414868",
    "surf2":    "#565f89",
    "fg":       "#c0caf5",
    "dim":      "#9aa5ce",
    "muted":    "#565f89",
    "red":      "#f7768e",
    "green":    "#9ece6a",
    "blue":     "#7aa2f7",
    "yellow":   "#e0af68",
    "cyan":     "#7dcfff",
    "white":    "#ffffff",
    "black":    "#1a1b26",
}

MD = {
    "work":        {"label": "聚焦", "emoji": "🍅", "color": CLR["red"]},
    "short_break": {"label": "小憩", "emoji": "☕", "color": CLR["green"]},
    "long_break":  {"label": "长休", "emoji": "🌴", "color": CLR["blue"]},
}

FONT = "Microsoft YaHei UI"
MONO = "Consolas"

# ── 声音 ─────────────────────────────────────────────────
def alert_sound():
    try:
        import winsound
        for f, d in [(880, 120), (1100, 120), (1320, 280)]:
            winsound.Beep(f, d)
            time.sleep(0.05)
    except:
        print("\a")

# ── 应用 ─────────────────────────────────────────────────
class Pomodoro:
    def __init__(self, root):
        self.root = root
        self.root.title("番茄钟")
        self.root.geometry("380x560")
        self.root.minsize(340, 500)
        self.root.configure(bg=CLR["bg"])

        c = self.cfg = cfg_load()

        # 计时参数
        self.T = {"work": c["work"] * 60, "short_break": c["short"] * 60, "long_break": c["long"] * 60}
        self.long_interval = c["interval"]

        self.mode = "work"
        self.total = self.T[self.mode]
        self.remaining = self.total
        self.running = False
        self.paused = False
        self.sessions = 0
        self._job = None
        self._settings_open = False

        self.ontop = tk.BooleanVar(value=c["ontop"])
        self.root.attributes("-topmost", self.ontop.get())

        self._make_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self._refresh()

    # ── UI 构建 ──────────────────────────────────────────
    def _make_ui(self):
        P = {"bd": 0, "highlightthickness": 0}

        # 主容器
        body = tk.Frame(self.root, bg=CLR["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=24, pady=(20, 8))

        # ── 环形画布 ──
        R, W, pad = 110, 10, 20
        csize = (R + pad) * 2
        self.cv = tk.Canvas(body, width=csize, height=csize, bg=CLR["bg"], **P)
        self.cv.pack(pady=(0, 8))

        cx = cy = R + pad
        self.cv.create_text(cx, cy - 56, tags="modetxt", fill=CLR["red"],
                            font=(FONT, 15, "bold"))
        self.cv.create_text(cx, cy, tags="timetxt", fill=CLR["white"],
                            font=(MONO, 56, "bold"))
        self.cv.create_text(cx, cy + 56, tags="statxt", fill=CLR["dim"],
                            font=(FONT, 11))

        self.ring_r, self.ring_w, self.ring_cx, self.ring_cy = R, W, cx, cy

        # ── 按钮行 ──
        bar = tk.Frame(body, bg=CLR["bg"])
        bar.pack(pady=(8, 6))

        self.btn_start = self._btn(bar, "▶  开始", self._on_start, CLR["green"], CLR["bg"])
        self.btn_start.pack(side=tk.LEFT, padx=3)

        self.btn_pause = self._btn(bar, "⏸  暂停", self._on_pause, CLR["yellow"], CLR["bg"])
        self.btn_pause.pack(side=tk.LEFT, padx=3)

        self.btn_reset = self._btn(bar, "↺  重置", self._on_reset, CLR["surf"], CLR["fg"])
        self.btn_reset.pack(side=tk.LEFT, padx=3)

        # ── 模式切换 ──
        mbar = tk.Frame(body, bg=CLR["bg"])
        mbar.pack(pady=(6, 8))
        self.mode_btns = {}
        for mode_key in ("work", "short_break", "long_break"):
            m = MD[mode_key]
            b = tk.Button(mbar, text=f"{m['emoji']} {m['label']}",
                          command=lambda mk=mode_key: self._switch(mk),
                          font=(FONT, 9), bg=CLR["bg2"], fg=CLR["dim"],
                          activebackground=CLR["surf"], activeforeground=m["color"],
                          relief=tk.FLAT, padx=10, pady=3, cursor="hand2", bd=0)
            b.pack(side=tk.LEFT, padx=2)
            self.mode_btns[mode_key] = b

        # ── 进度点 ──
        self.dot_frame = tk.Frame(body, bg=CLR["bg"])
        self.dot_frame.pack(pady=(4, 4))

        # ── 设置面板 ──
        self.set_panel = tk.Frame(body, bg=CLR["bg2"])

        sf = tk.Frame(self.set_panel, bg=CLR["bg2"])
        sf.pack(padx=16, pady=12, fill=tk.X)

        tk.Label(sf, text="⚙ 设置", font=(FONT, 12, "bold"),
                 bg=CLR["bg2"], fg=CLR["fg"]).pack(anchor=tk.W, pady=(0, 8))

        self.spins = {}
        rows = [
            ("工作时长", "work",   1, 120, "分钟"),
            ("短休息",   "short",  1, 60,  "分钟"),
            ("长休息",   "long",   1, 120, "分钟"),
            ("长休间隔", "interval", 1, 10, "个番茄"),
        ]
        for label, key, lo, hi, unit in rows:
            r = tk.Frame(sf, bg=CLR["bg2"])
            r.pack(fill=tk.X, pady=2)
            tk.Label(r, text=label, font=(FONT, 10),
                     bg=CLR["bg2"], fg=CLR["dim"]).pack(side=tk.LEFT)

            holder = tk.Frame(r, bg=CLR["bg2"])
            holder.pack(side=tk.RIGHT)
            sb = tk.Spinbox(holder, from_=lo, to=hi, width=4, justify=tk.CENTER,
                            font=(MONO, 10), bg=CLR["surf"], fg=CLR["fg"],
                            buttonbackground=CLR["surf2"], relief=tk.FLAT,
                            insertbackground=CLR["fg"], highlightbackground=CLR["surf2"],
                            highlightthickness=1)
            sb.pack(side=tk.RIGHT)
            sb.delete(0, tk.END)
            val = self.cfg[key] if key != "interval" else self.cfg["interval"]
            sb.insert(0, str(val))
            self.spins[key] = sb

            tk.Label(holder, text=unit, font=(FONT, 9),
                     bg=CLR["bg2"], fg=CLR["muted"]).pack(side=tk.RIGHT, padx=(3, 0))

        self._btn(sf, "✓  应用", self._apply, CLR["blue"], CLR["bg"]).pack(pady=(8, 0))

        # ── 底部 ──
        bot = tk.Frame(body, bg=CLR["bg"])
        bot.pack(side=tk.BOTTOM, fill=tk.X, pady=(6, 0))

        tk.Checkbutton(bot, text="置顶", variable=self.ontop, command=self._toggle_top,
                       bg=CLR["bg"], fg=CLR["muted"], selectcolor=CLR["surf"],
                       activebackground=CLR["bg"], activeforeground=CLR["fg"],
                       font=(FONT, 9)).pack(side=tk.LEFT)

        self.btn_set = tk.Button(bot, text="⚙ 设置", command=self._toggle_settings,
                                 font=(FONT, 9), bg=CLR["bg"], fg=CLR["muted"],
                                 activebackground=CLR["bg"], activeforeground=CLR["fg"],
                                 relief=tk.FLAT, padx=6, pady=1, cursor="hand2", bd=0)
        self.btn_set.pack(side=tk.RIGHT)

    def _btn(self, parent, text, cmd, bg, fg):
        return tk.Button(parent, text=text, command=cmd,
                         font=(FONT, 10, "bold"), bg=bg, fg=fg,
                         activebackground=CLR["surf2"], activeforeground=CLR["white"],
                         relief=tk.FLAT, padx=14, pady=5, cursor="hand2", bd=0)

    # ── 进度点 ───────────────────────────────────────────
    def _draw_dots(self):
        for w in self.dot_frame.winfo_children():
            w.destroy()
        n = self.long_interval
        filled = self.sessions % n
        for i in range(n):
            c = CLR["red"] if i < filled else CLR["muted"]
            tk.Label(self.dot_frame, text="●", font=("", 9),
                     bg=CLR["bg"], fg=c).pack(side=tk.LEFT, padx=3)
        tk.Label(self.dot_frame, text=f"  {self.sessions}个",
                 font=(FONT, 9), bg=CLR["bg"], fg=CLR["dim"]).pack(side=tk.LEFT, padx=(4, 0))

    # ── 环形进度 ─────────────────────────────────────────
    def _ring(self, ratio):
        self.cv.delete("ring")
        cx, cy, r, w = self.ring_cx, self.ring_cy, self.ring_r, self.ring_w

        # 轨道
        self.cv.create_oval(cx - r, cy - r, cx + r, cy + r,
                            outline=CLR["surf"], width=w, tags="ring")

        if ratio <= 0.001:
            return

        color = MD[self.mode]["color"]
        # 从12点顺时针：start=90, extent 负数为逆时针 → 用负 extent 让弧从12点向右走
        self.cv.create_arc(cx - r, cy - r, cx + r, cy + r,
                           start=90, extent=-360 * ratio,
                           outline=color, width=w, style=tk.ARC, tags="ring")

    # ── 刷新显示 ─────────────────────────────────────────
    def _refresh(self):
        m, s = self.remaining // 60, self.remaining % 60
        self.cv.itemconfig("timetxt", text=f"{m:02d}:{s:02d}")
        color = MD[self.mode]["color"]
        self.cv.itemconfig("modetxt",
                           text=f"{MD[self.mode]['emoji']} {MD[self.mode]['label']}",
                           fill=color)

        if self.paused:
            st = "⏸  已暂停"
        elif self.running:
            st = "▶  计时中"
        else:
            st = "准备开始"
        self.cv.itemconfig("statxt", text=st)

        # 按钮状态
        if self.running and not self.paused:
            self.btn_start.config(text="▶  开始", state=tk.DISABLED,
                                  bg=CLR["surf"], fg=CLR["muted"])
            self.btn_pause.config(state=tk.NORMAL, bg=CLR["yellow"], fg=CLR["bg"])
        elif self.running and self.paused:
            self.btn_start.config(text="▶  继续", state=tk.NORMAL,
                                  bg=CLR["green"], fg=CLR["bg"])
            self.btn_pause.config(state=tk.DISABLED, bg=CLR["surf"], fg=CLR["muted"])
        else:
            self.btn_start.config(text="▶  开始", state=tk.NORMAL,
                                  bg=CLR["green"], fg=CLR["bg"])
            self.btn_pause.config(state=tk.DISABLED, bg=CLR["surf"], fg=CLR["muted"])

        # 模式按钮高亮
        for mk, b in self.mode_btns.items():
            md = MD[mk]
            if mk == self.mode:
                b.config(fg=md["color"], font=(FONT, 9, "bold"))
            else:
                b.config(fg=CLR["dim"], font=(FONT, 9))

        self._ring(self.remaining / self.total if self.total > 0 else 0)
        self._draw_dots()

    # ── 模式切换 ─────────────────────────────────────────
    def _switch(self, mode):
        if self.running:
            if not messagebox.askyesno("切换", "正在计时，切换将停止。确定吗？"):
                return
            self._stop()
        self.mode = mode
        self.total = self.T[mode]
        self.remaining = self.total
        self.running = False
        self.paused = False
        self._refresh()

    def _next(self):
        if self.mode == "work":
            self.sessions += 1
            return "long_break" if self.sessions % self.long_interval == 0 else "short_break"
        return "work"

    def _done(self):
        self._stop()
        alert_sound()

        # 闪烁
        try:
            self.root.attributes("-topmost", True)
            self.root.update()
            time.sleep(0.06)
            self.root.attributes("-topmost", self.ontop.get())
        except:
            pass

        nxt = self._next()
        labels = {"work": "🍅 工作结束！", "short_break": "☕ 小憩结束！", "long_break": "🌴 长休结束！"}
        nlabels = {"work": "🍅 工作", "short_break": "☕ 短休息", "long_break": "🌴 长休息"}
        messagebox.showinfo("番茄钟", f"{labels.get(self.mode)}\n→ {nlabels.get(nxt)}")

        self.mode = nxt
        self.total = self.T[nxt]
        self.remaining = self.total
        self.running = True
        self.paused = False
        self._refresh()
        self._tick()

    # ── 计时控制 ─────────────────────────────────────────
    def _on_start(self):
        if self.running and not self.paused:
            return
        self.paused = False
        self.running = True
        self._refresh()
        self._tick()

    def _on_pause(self):
        if not self.running or self.paused:
            return
        self.paused = True
        self._stop()
        self._refresh()

    def _on_reset(self):
        if self.running:
            if not messagebox.askyesno("重置", "确定重置当前计时？"):
                return
        self._stop()
        self.running = False
        self.paused = False
        self.remaining = self.T[self.mode]
        self.total = self.T[self.mode]
        self._refresh()

    def _tick(self):
        if self._job is not None:
            self.root.after_cancel(self._job)
        self._job = None

        if not self.running or self.paused:
            return
        if self.remaining <= 0:
            self._done()
            return

        self.remaining -= 1
        self._refresh()
        self._job = self.root.after(1000, self._tick)

    def _stop(self):
        if self._job is not None:
            self.root.after_cancel(self._job)
            self._job = None

    # ── 设置 ─────────────────────────────────────────────
    def _toggle_settings(self):
        if self._settings_open:
            self.set_panel.pack_forget()
            self._settings_open = False
            self.btn_set.config(text="⚙ 设置", fg=CLR["muted"])
        else:
            self.set_panel.pack(after=self.dot_frame, fill=tk.X, pady=(8, 0))
            self._settings_open = True
            self.btn_set.config(text="⚙ 收起", fg=CLR["blue"])

    def _apply(self):
        try:
            vals = {k: int(sb.get()) for k, sb in self.spins.items()}
        except ValueError:
            messagebox.showerror("错误", "请输入有效数字")
            return
        if any(v < 1 for v in vals.values()):
            messagebox.showerror("错误", "所有时长必须 ≥ 1")
            return

        self.T = {"work": vals["work"] * 60, "short_break": vals["short"] * 60,
                  "long_break": vals["long"] * 60}
        self.long_interval = vals["interval"]

        self.cfg.update(work=vals["work"], short=vals["short"], long=vals["long"],
                        interval=vals["interval"], ontop=self.ontop.get())
        cfg_save(self.cfg)

        if not self.running:
            self.remaining = self.T[self.mode]
            self.total = self.T[self.mode]
        self._refresh()
        self._toggle_settings()
        messagebox.showinfo("✓", "设置已保存")

    def _toggle_top(self):
        self.root.attributes("-topmost", self.ontop.get())

    def _close(self):
        self._stop()
        self.cfg["ontop"] = self.ontop.get()
        cfg_save(self.cfg)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()

    # 图标
    try:
        ico = tk.PhotoImage(width=32, height=32)
        for x in range(32):
            for y in range(32):
                d = (x - 16) ** 2 + (y - 16) ** 2
                if d < 130:
                    ico.put("#f7768e", (x, y))
                if 100 < d < 115 and y < 16:
                    ico.put("#ffb3c6", (x, y))
        root.iconphoto(True, ico)
    except:
        pass

    Pomodoro(root)
    root.mainloop()
