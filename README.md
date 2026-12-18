# EPUB Calibre Audit Tool

解壓縮後直接放進書的總目錄，雙擊 `run_audit.bat` 即可產出 `epub_audit_report.txt`。

## 檔案內容
- `audit_epub.py`：核心盤點腳本（支援輸入/輸出路徑參數）
- `run_audit.bat`：Windows 批次啟動器（自動處理尾端反斜線與 `text` / `Text` / `OEBPS` / `OPS` 目錄）
- `README.md`：說明檔

## 使用方式
1. 雙擊 `run_audit.bat`（自動掃描同層目錄並輸出報告）。
2. 或在終端機指定輸入與輸出資料夾：
   `run_audit.bat "C:\書的總目錄" "D:\報告輸出資料夾"`
