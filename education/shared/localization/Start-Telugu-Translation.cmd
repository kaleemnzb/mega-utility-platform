@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
where py >nul 2>nul
if %errorlevel% equ 0 (
  py -3 "%~dp0bulk_translate.py" --interactive
) else (
  python "%~dp0bulk_translate.py" --interactive
)
pause
