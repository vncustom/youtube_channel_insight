@echo off
cd /d %~dp0
call .venv\Scripts\activate
python crawl_youtube.py
pause
