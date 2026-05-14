@echo off
:: 切换到脚本所在目录
cd /d "%~dp0"

:: 唤醒 Conda 的 kiner_env 虚拟环境
call conda activate kiner_env

:: 启动
python run.py

pause
