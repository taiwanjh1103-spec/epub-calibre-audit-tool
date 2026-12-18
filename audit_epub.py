import os
import re
import sys
from collections import Counter, defaultdict


def find_target_dir(book_dir: str) -> str:
    for name in ("text", "Text", "OEBPS", "OPS"):
        candidate = os.path.join(book_dir, name)
        if os.path.isdir(candidate):
            return candidate
    return book_dir


def main():
    raw_in = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    raw_out = sys.argv[2] if len(sys.argv) > 2 else raw_in

    book_dir = os.path.abspath(raw_in.strip().strip('"').strip("'").rstrip("\\/"))
    out_dir = os.path.abspath(raw_out.strip().strip('"').strip("'").rstrip("\\/"))
    os.makedirs(out_dir, exist_ok=True)

    target_dir = find_target_dir(book_dir)
    report_path = os.path.join(out_dir, "epub_audit_report.txt")

    print(f"[1/2] 掃描目錄: {target_dir}")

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
                print(f"  [略過讀取失敗] {fn}: {e}")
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

    print(f"[2/2] 盤點完成！共掃描 {html_files} 個檔案。")
    print(f"報告已輸出至: {report_path}")


if __name__ == "__main__":
    main()
