# Kiner

AI Agent 桌面应用 — 基于 PyQt6，集成 DeepSeek / Gemini 大模型，通过手势交互完成"输入→蒸馏→执行"的开发工作流。

## 界面

```
┌───────────────────┬───────────────────┐
│                   │                   │
│   意图缓冲区        │   终端 (xterm.js)  │
│   (AI 蒸馏结果)     │   (持久 CMD)      │
│                   │                   │
│  Synapse Slots    │                   │
│  [通用][设想][规划][决策]              │
├───────────────────┴───────────────────┤
│  Director Bar  ·  手势拖拽状态栏        │
├───────────────────────────────────────┤
│  🎯 输入框 (回车蒸馏 / $命令直达终端)   │
└───────────────────────────────────────┘
```

## 核心功能

- **手势拖拽交互** — 在输入框按住鼠标左键，左滑蒸馏到 AI 缓冲区，右滑直接写入终端
- **四种思维模式 (Synapse Slots)** — 通用分析 / 设想合成 / 规划架构 / 决策执行，切换不同的 AI 人格
- **多 LLM 支持** — DeepSeek + Google Gemini，抽象 BaseLLM 接口方便扩展
- **持久 PTY 终端** — Windows 使用 pywinpty/cmd.exe，macOS 使用系统 zsh，支持 xterm.js 前端渲染
- **呼吸发光动效** — 任务执行时左右面板有翠绿/蓝色呼吸光晕
- **暗色主题** — 类似现代 IDE 的深色 UI

## 环境要求

- **Windows 10+** 或 **macOS 12+**
- Python 3.10+
- Conda (推荐)

## 快速开始

```bash
# 1. 克隆仓库
git clone https://github.com/star-mortis/Kiner-.git
cd Kiner-

# 2. 创建虚拟环境
conda create -n kiner_env python=3.11 -y
conda activate kiner_env

# 3. 安装依赖
pip install -r requirements.txt

# 4. 配置 API Key
copy share\.env.example .env
# 编辑 .env，填入你的 DeepSeek 和 Gemini API Key

# 5. 运行
python run.py
```

Windows 可以双击 `kiner_launcher.bat` 一键启动；macOS 直接执行 `python3 run.py`。

### macOS 打包

在 macOS 上执行以下命令生成可分发的 ZIP（并同时生成可选的 DMG）：

```bash
sh scripts/package_macos.sh
```

生成的文件位于 `dist/`：

```text
Kiner-macOS-<架构>-<版本>.zip
Kiner-macOS-<架构>-<版本>.dmg
```

ZIP 解压后得到 `Kiner.app`，将它拖到“应用程序”即可。应用依赖会被封装到 `.app` 内，
不需要重复创建 Python 虚拟环境。API Key 请首次保存到：
`~/Library/Application Support/Kiner/.env`。

## 使用方式

| 操作 | 效果 |
|------|------|
| `输入文字 + 回车` | 发送到 AI 蒸馏 (蒸馏模式) |
| `输入文字 + 左滑` | 切换到蒸馏模式并蒸馏 |
| `$命令 + 回车` | 直接执行 shell 命令 |
| `输入文字 + 右滑` | 切换到直达终端模式 |
| `点击 ▶ 按钮` | 将蒸馏结果下发到终端执行 |
| `Ctrl+←/→` | 切换焦点区域 (缓冲区/终端/输入框) |
| `Esc` | 中断正在运行的 AI 任务 |

## 项目结构

```
Kiner/
├── kiner/                  # 核心代码
│   ├── agent/
│   │   ├── llm_provider/   # LLM 接入层 (BaseLLM → DeepSeek, Gemini)
│   │   ├── orchestrator.py # 编排逻辑
│   │   └── tools/          # Agent 工具 (文件编辑, 系统终端)
│   ├── config/
│   │   ├── prompts.py      # 系统提示词 + 四种技能槽人设
│   │   └── settings.py     # 环境变量加载
│   ├── core/
│   │   ├── events.py       # 事件系统
│   │   └── workers.py      # 后台线程 (蒸馏Worker, ShellWorker)
│   ├── ui/
│   │   ├── main_window.py  # 主窗口 + 手势覆盖层 + 呼吸动效
│   │   ├── components/     # DirectorBar, SkillSlot, TerminalView
│   │   ├── web/            # xterm.js 前端资源
│   │   └── styles/         # QSS 主题
│   └── utils/              # 日志工具
├── share/                  # 模板文件 (.env.example 等)
├── scripts/                # 辅助脚本
├── run.py                  # 入口文件
└── requirements.txt        # Python 依赖
```

## 扩展 LLM 接入

实现 `BaseLLM` 接口即可接入新的大模型：

```python
from kiner.agent.llm_provider.base import BaseLLM

class MyProvider(BaseLLM):
    def generate(self, prompt: str, system_prompt: str = "") -> str:
        ...

    def generate_stream(self, prompt: str, system_prompt: str = "") -> Generator[str]:
        ...
```

## License

MIT
