@echo off
setlocal
cd /d "%~dp0"
set "PY=%LOCALAPPDATA%\GyanGem\studio-env\Scripts\python.exe"
where node >nul 2>&1 || goto missing
if not exist "%PY%" (
    py -3 -m venv "%LOCALAPPDATA%\GyanGem\studio-env" || goto failed
)
"%PY%" -c "import docx; assert docx.__version__=='1.2.0'" 2>nul || (
    "%PY%" -m pip install python-docx==1.2.0 || goto failed
)
if not exist "..\..\education\shared\tests\node_modules\ajv-formats\package.json" (
    call npm --prefix "..\..\education\shared\tests" install --ignore-scripts --no-package-lock --no-audit --no-fund || goto failed
)
"%PY%" -B studio.py || goto failed
exit /b 0

:missing
echo Please install Node.js LTS with npm and reopen the launcher.
:failed
echo Check Python 3.10+ with Tk and the Python launcher, Node.js, and first-run Internet access.
pause
exit /b 1
