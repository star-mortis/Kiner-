@echo off
setlocal enabledelayedexpansion

:: 切换到脚本所在目录
cd /d "%~dp0"

:: ── 查找并初始化 Conda ──
set "CONDA_FOUND=0"

:: 1) 先尝试 conda 是否已在 PATH 中
where conda >nul 2>nul
if !errorlevel! equ 0 (
    set "CONDA_FOUND=1"
    call conda activate kiner_env 2>nul
    if !errorlevel! equ 0 goto :launch
    echo [WARN] conda activate failed, trying direct init...
)

:: 2) 尝试从常见安装路径初始化 Conda
for %%D in (
    "D:\anaconda"
    "%USERPROFILE%\anaconda3"
    "%USERPROFILE%\miniconda3"
    "C:\ProgramData\anaconda3"
    "C:\ProgramData\miniconda3"
) do (
    if exist %%~D\Scripts\activate.bat (
        call %%~D\Scripts\activate.bat kiner_env 2>nul
        if !errorlevel! equ 0 (
            set "CONDA_FOUND=1"
            goto :launch
        )
    )
)

:: 3) 还是找不到，直接尝试用 D:\anaconda 下的 Python
if exist "D:\anaconda\envs\kiner_env\python.exe" (
    set "CONDA_FOUND=1"
    set "PATH=D:\anaconda\envs\kiner_env;D:\anaconda\envs\kiner_env\Library\bin;D:\anaconda\envs\kiner_env\Scripts;!PATH!"
    echo [INFO] Direct Python path mode
    goto :launch
)

:: 4) 彻底找不到
echo ================================================================
echo  [ERROR]  未找到 Conda 安装。
echo           请确保 Anaconda / Miniconda 已安装。
echo           常见路径: D:\anaconda, C:\ProgramData\anaconda3
echo ================================================================
pause
exit /b 1

:launch
echo [INFO] 使用 Python:
where python
echo.
echo [INFO] 启动 Kiner...
python run.py

pause
endlocal
