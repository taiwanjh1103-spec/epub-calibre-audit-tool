import os
import re
import sys
import threading
import traceback
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext
from collections import Counter, defaultdict

# ---- Optional drag & drop (tkinterdnd2) ----
HAS_DND = False
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    HAS_DND = True
except Exception:
    HAS_DND = False


def find_target_dir(book_dir: str) -> str:
    for name in ("text", "Text", "OEBPS", "OPS"):
        candidate = os.path.join(book_dir, name)
        if os.path.isdir(candidate):
            return candidate
    return book_dir


def parse_dnd_paths(raw_data: str) -> list:
    """Parse tkinterdnd2 drop event string (handles braces & spaces on Windows)."""
    if not raw_data:
        return []
    paths = []
    # Match {path with spaces} or non-whitespace tokens
    for m in re.finditer(r'\{([^}]+)\}|(\S+)', raw_data):
        p = m.group(1) or m.group(2)
        if p:
            paths.append(p.strip().strip('"'))
    return paths


def run_audit(input_dir: str, output_dir: str, log_cb=None) -> str:
    def log(msg: str):
        if log_cb:
            log_cb(msg)

    raw_in = input_dir.strip().strip('"').strip("'")
    if not raw_in or not os.path.exists(raw_in):
        raise FileNotFoundError(f"找不到輸入路徑：{input_dir}")

    book_dir = os.path.abspath(raw_in)
    if os.path.isfile(book_dir) and book_dir.lower().endswith(".epub"):
        raise ValueError("目前僅支援解壓縮後的資料夾，請先解壓縮 EPUB 或拖入資料夾。")

    target_dir = find_target_dir(book_dir)
    out_dir = os.path.abspath(output_dir.strip().strip('"').strip("'") or book_dir)
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "epub_audit_report.txt")

    log(f"掃描目錄：{target_dir}")

    p_total = Counter()
    p_bold = Counter()
    fn_files = 0
    fn_count = 0
    nested_sup = 0
    lang_en = 0
    html_files = 0
    examples = defaultdict(list)

    p_re = re.compile(r'<p\s+class="([^"]+)"[^>]*>(.*?)</p>', re.S)
    b_re = re.compile(r'<b\s+class="([^"]+)"')
    dl_re = re.compile(r'<dl\s+class="footnote"\s+id="([^"]+)"')
    sup_re = re.compile(r'<sup[^>]*>\s*<a[^>]*>\s*<sup[^>]*>')

    for root, _, files in os.walk(target_dir):
        for fn in sorted(files):
            if not fn.lower().endswith((".html", ".xhtml")):
                continue
            html_files += 1
            path = os.path.join(root, fn)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as f:
                    txt = f.read()
            except Exception as e:
                log(f"[略過] {fn}: {e}")
                continue

            if 'lang="en"' in txt:
                lang_en += 1
            nested_sup += len(sup_re.findall(txt))
            dls = dl_re.findall(txt)
            if dls:
                fn_files += 1
                fn_count += len(dls)

            for cls, inner in p_re.findall(txt):
                p_total[cls] += 1
                bs = b_re.findall(inner)
                if bs:
                    p_bold[cls] += 1
                    if len(examples[cls]) < 2:
                        snippet = re.sub(r"\s+", " ", inner).strip()[:60]
                        examples[cls].append(f"{fn} ({bs[0]}): {snippet}")

    lines = [
        "=== 全書盤點報告 ===",
        f"輸入目錄: {book_dir}",
        f"掃描目錄: {target_dir}",
        f"HTML/XHTML 檔案數: {html_files}",
        f'lang="en" 檔案數: {lang_en}',
        f"巢狀 sup>a>sup 總數: {nested_sup}",
        f"包含 dl.footnote 的檔案數: {fn_files} (註解總條數: {fn_count})",
        "",
        "--- 各 <p class> 統計 ---",
    ]
    for cls, total in p_total.most_common():
        bc = p_bold[cls]
        pct = (bc / total * 100) if total else 0
        lines.append(f"{cls:15s} | 總數: {total:6d} | 含<b>: {bc:6d} ({pct:5.1f}%)")
        for ex in examples[cls]:
            lines.append(f"    範例 -> {ex}")

    with open(report_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    log(f"完成！共掃描 {html_files} 個檔案。")
    log(f"報告已輸出：{report_path}")
    return report_path


BaseWindow = TkinterDnD.Tk if HAS_DND else tk.Tk


class AuditApp(BaseWindow):
    def __init__(self):
        super().__init__()
        self.title("EPUB Audit Tool")
        self.geometry("460x290")
        self.minsize(420, 260)
        self.configure(bg="#1E1E24")

        # 顏色主題（現代深色緊湊風）
        self.c_bg = "#1E1E24"
        self.c_card = "#282832"
        self.c_input = "#18181D"
        self.c_border = "#3A3A48"
        self.c_text = "#F1F1F4"
        self.c_muted = "#9A9AA8"
        self.c_accent = "#4F8CFF"
        self.c_accent_hover = "#3B78E7"
        self.c_drop_bg = "#232634"
        self.c_drop_active = "#2C354D"

        self.input_var = tk.StringVar()
        self.output_var = tk.StringVar()
        self.sync_output = tk.BooleanVar(value=True)
        self.last_report = ""

        self._build_ui()

    def _build_ui(self):
        font_ui = ("Microsoft JhengHei UI", 9)
        font_bold = ("Microsoft JhengHei UI", 9, "bold")
        font_mono = ("Consolas", 8)

        # 頂部拖曳區
        self.drop_frame = tk.Frame(
            self,
            bg=self.c_drop_bg,
            highlightbackground=self.c_accent if HAS_DND else self.c_border,
            highlightthickness=1,
            cursor="hand2",
        )
        self.drop_frame.pack(fill="x", padx=10, pady=(10, 6))

        hint_text = (
            "拖曳 EPUB 解壓縮總目錄 / text 資料夾到此處（或點擊選擇）"
            if HAS_DND
            else "點擊選擇 EPUB 解壓縮總目錄 / text 資料夾"
        )
        self.drop_label = tk.Label(
            self.drop_frame,
            text=hint_text,
            bg=self.c_drop_bg,
            fg=self.c_text,
            font=font_bold,
            pady=10,
        )
        self.drop_label.pack(fill="x")

        self.drop_frame.bind("<Button-1>", lambda e: self.pick_input())
        self.drop_label.bind("<Button-1>", lambda e: self.pick_input())

        if HAS_DND:
            for w in (self, self.drop_frame, self.drop_label):
                w.drop_target_register(DND_FILES)
                w.dnd_bind("<<Drop>>", self._on_drop)
                w.dnd_bind("<<DragEnter>>", self._on_drag_enter)
                w.dnd_bind("<<DragLeave>>", self._on_drag_leave)

        # 輸入 / 輸出緊湊表單
        card = tk.Frame(
            self,
            bg=self.c_card,
            highlightbackground=self.c_border,
            highlightthickness=1,
        )
        card.pack(fill="x", padx=10, pady=(0, 6))

        self._make_row(card, "輸入", self.input_var, self.pick_input, font_ui, top=True)
        self._make_row(card, "輸出", self.output_var, self.pick_output, font_ui, top=False)

        # 操作列
        act = tk.Frame(self, bg=self.c_bg)
        act.pack(fill="x", padx=10, pady=(0, 6))

        chk = tk.Checkbutton(
            act,
            text="同步輸出至輸入目錄",
            variable=self.sync_output,
            bg=self.c_bg,
            fg=self.c_muted,
            activebackground=self.c_bg,
            activeforeground=self.c_text,
            selectcolor=self.c_input,
            font=font_ui,
            bd=0,
            highlightthickness=0,
        )
        chk.pack(side="left")

        self.btn_open = tk.Button(
            act,
            text="開報告",
            font=font_ui,
            bg=self.c_card,
            fg=self.c_text,
            activebackground=self.c_border,
            activeforeground=self.c_text,
            disabledforeground="#5E5E6E",
            relief="flat",
            bd=0,
            padx=10,
            pady=4,
            state="disabled",
            cursor="hand2",
            command=self.open_report,
        )
        self.btn_open.pack(side="right", padx=(6, 0))

        self.btn_run = tk.Button(
            act,
            text="開始盤點",
            font=font_bold,
            bg=self.c_accent,
            fg="#FFFFFF",
            activebackground=self.c_accent_hover,
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            padx=14,
            pady=4,
            cursor="hand2",
            command=self.start_audit,
        )
        self.btn_run.pack(side="right")

        # 精簡日誌區
        self.log_box = scrolledtext.ScrolledText(
            self,
            height=6,
            font=font_mono,
            bg=self.c_input,
            fg="#D6D6E0",
            insertbackground=self.c_text,
            relief="flat",
            bd=0,
            highlightbackground=self.c_border,
            highlightthickness=1,
            state="disabled",
        )
        self.log_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _make_row(self, parent, label_text, var, cmd, font_ui, top=True):
        row = tk.Frame(parent, bg=self.c_card)
        row.pack(fill="x", padx=8, pady=(7 if top else 3, 3 if top else 7))

        tk.Label(
            row,
            text=label_text,
            width=4,
            anchor="w",
            bg=self.c_card,
            fg=self.c_muted,
            font=font_ui,
        ).pack(side="left")

        entry = tk.Entry(
            row,
            textvariable=var,
            bg=self.c_input,
            fg=self.c_text,
            insertbackground=self.c_text,
            relief="flat",
            highlightbackground=self.c_border,
            highlightthickness=1,
            font=font_ui,
        )
        entry.pack(side="left", fill="x", expand=True, padx=(4, 6), ipady=2)

        btn = tk.Button(
            row,
            text="瀏覽",
            font=font_ui,
            bg="#353542",
            fg=self.c_text,
            activebackground="#454556",
            activeforeground=self.c_text,
            relief="flat",
            bd=0,
            padx=9,
            pady=2,
            cursor="hand2",
            command=cmd,
        )
        btn.pack(side="left")

    def _on_drag_enter(self, event):
        self.drop_frame.config(bg=self.c_drop_active)
        self.drop_label.config(bg=self.c_drop_active)
        return event.action

    def _on_drag_leave(self, event):
        self.drop_frame.config(bg=self.c_drop_bg)
        self.drop_label.config(bg=self.c_drop_bg)
        return event.action

    def _on_drop(self, event):
        self._on_drag_leave(event)
        paths = parse_dnd_paths(event.data)
        if paths:
            self.set_input_path(paths[0])
            self.append_log(f"已拖曳：{paths[0]}")
        return event.action

    def set_input_path(self, path: str):
        path = path.strip().strip('"')
        if os.path.isfile(path):
            path = os.path.dirname(path)
        self.input_var.set(path)
        if self.sync_output.get() or not self.output_var.get().strip():
            self.output_var.set(path)

    def pick_input(self):
        folder = filedialog.askdirectory(title="選擇 EPUB 總目錄或 text 資料夾")
        if folder:
            self.set_input_path(folder)

    def pick_output(self):
        folder = filedialog.askdirectory(title="選擇報告輸出資料夾")
        if folder:
            self.sync_output.set(False)
            self.output_var.set(folder)

    def append_log(self, msg: str):
        def _write():
            self.log_box.config(state="normal")
            self.log_box.insert("end", msg + "\n")
            self.log_box.see("end")
            self.log_box.config(state="disabled")

        self.after(0, _write)

    def start_audit(self):
        in_dir = self.input_var.get().strip()
        out_dir = self.output_var.get().strip() or in_dir
        if not in_dir:
            messagebox.showwarning("提示", "請先拖曳或選擇輸入資料夾。")
            return

        self.btn_run.config(state="disabled")
        self.btn_open.config(state="disabled")
        self.log_box.config(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.config(state="disabled")

        def worker():
            try:
                report = run_audit(in_dir, out_dir, log_cb=self.append_log)
                self.last_report = report
                self.after(0, lambda: self.btn_open.config(state="normal"))
                self.after(0, lambda: messagebox.showinfo("完成", f"報告已輸出：\n{report}"))
            except Exception as e:
                self.append_log(f"[錯誤] {e}")
                self.after(0, lambda msg=str(e): messagebox.showerror("執行失敗", msg))
            finally:
                self.after(0, lambda: self.btn_run.config(state="normal"))

        threading.Thread(target=worker, daemon=True).start()

    def open_report(self):
        if self.last_report and os.path.exists(self.last_report):
            if sys.platform == "win32":
                os.startfile(self.last_report)


def main():
    try:
        app = AuditApp()
        app.mainloop()
    except Exception:
        err = traceback.format_exc()
        # Write crash log next to exe/script so silent closes are always diagnosable
        base = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
        try:
            with open(os.path.join(base, "epub_audit_error.log"), "w", encoding="utf-8") as f:
                f.write(err)
        except Exception:
            pass
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("EPUB Audit Tool 啟動失敗", err)
            r.destroy()
        except Exception:
            pass


if __name__ == "__main__":
    main()
