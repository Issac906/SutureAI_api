@echo off
chcp 65001 >nul
echo ========================================================
echo   SutureAI 缝合训练动作事件分析平台 启动脚本
echo ========================================================

cd /d "%~dp0"

set PYTHON_EXE=C:\Users\28042\AppData\Local\hermes\installs\4c0dacbbfb2f49ea\environments\467f938e6fad4a3b98f49d7be09f654d\venv\Scripts\python.exe

if not exist "%PYTHON_EXE%" (
    echo [错误] 找不到已安装依赖的 Python 环境！
    pause
    exit /b 1
)

echo [1/2] 正在启动后端服务 (FastAPI + Uvicorn)...
echo 服务地址: http://127.0.0.1:8000
echo API 文档: http://127.0.0.1:8000/docs
echo 按 Ctrl + C 可停止服务
echo ========================================================

"%PYTHON_EXE%" -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
pause
