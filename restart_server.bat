@echo off
REM 稳定的服务器重启脚本
echo ========================================
echo 正在停止现有服务器...
REM 优雅地关闭所有Python进程
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8002" ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a 2>nul
)
timeout /t 2 /nobreak >nul

echo 清理完成，正在启动服务器...
echo ========================================
".venv\Scripts\python.exe" run.py
pause
