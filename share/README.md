# Kiner — AI 结对编程机甲

Kiner 是一个 Windows/macOS 桌面端的 AI 开发助手，将 LLM 意图理解与系统终端深度结合，提供硬核的结对编程体验。

## 核心功能

- **左侧意图缓冲区**：输入需求后，由 DeepSeek/Gemini 大模型进行深度分析、架构梳理，输出结构化的 Markdown 方案
- **右侧嵌入式终端**：基于 xterm.js + 系统 PTY 的真实交互式终端
- **手势分发系统**：底部长按拖拽——向左拖拽发送给 AI 蒸馏分析，向右拖拽直接发给终端执行
- **四种技能模式**（突触插槽）：
  - 通用分析 (GENERAL) — 语义拆解与背景梳理
  - 设想合成 (CREATIVE) — 跨学科天马行空的创意
  - 规划架构 (PLANNER) — 严谨的多步骤执行计划
  - 决策执行 (EXECUTIVE) — 拍板方案 + 生成代码

## 技术栈

| 层 | 技术 |
|---|------|
| GUI | PyQt6 + QWebEngineView |
| 终端 | xterm.js v5.5 + pywinpty (Windows) / zsh PTY (macOS) |
| LLM | DeepSeek API (主) / Google Gemini API (副) |
| 语言 | Python 3.11+ |

## 项目结构

```
share/
├── run.py                  # 入口文件
├── requirements.txt        # Python 依赖
├── kiner_launcher.bat      # Windows 启动脚本 (Conda)
├── .env.example            # 配置文件模板
├── .gitignore
├── README.md
├── kiner/                  # 核心源码
│   ├── config/             # 配置 & 提示词
│   │   ├── settings.py     # 加载 API Key
│   │   └── prompts.py      # AI 系统提示词
│   ├── core/
│   │   └── workers.py      # 后台工作线程 (Refiner/Executor/Shell)
│   ├── agent/
│   │   ├── llm_provider/   # LLM 接口
│   │   │   ├── base.py     # 抽象基类
│   │   │   ├── deepseek.py # DeepSeek (OpenAI 兼容)
│   │   │   └── gemini.py   # Google Gemini
│   │   └── tools/          # 工具层
│   │       ├── system_terminal.py  # Windows PTY
│   │       └── file_editor.py      # 文件读写
│   └── ui/                 # 前端界面
│       ├── main_window.py  # 主窗口 (全部布局和交互逻辑)
│       ├── components/
│       │   ├── director_bar.py    # 手势分发栏
│       │   ├── terminal_view.py   # xterm.js 桥接
│       │   └── skill_slot.py      # 技能模式选择器
│       └── web/
│           ├── terminal.html      # xterm.js 前端页面
│           └── assets/            # xterm.js 静态资源
└── scripts/
    └── download_xterm.py  # 下载 xterm.js 离线资源
```

## 快速开始

### 1. 环境要求

- Windows 10+ 或 macOS 12+
- Python 3.11+
- Conda (推荐) 或 venv

### 2. 创建虚拟环境

```bash
# 使用 Conda
conda create -n kiner_env python=3.11
conda activate kiner_env

# 或使用 venv
python -m venv venv
venv\Scripts\activate
```

### 3. 安装依赖

```bash
pip install -r requirements.txt
```

### 4. 配置 API Key

```bash
# 复制配置文件模板
copy .env.example .env

# 编辑 .env，填入你的 API Key
# DEEPSEEK_API_KEY=sk-xxx    (必填)
# GEMINI_API_KEY=xxx         (可选)
```

获取 API Key:
- DeepSeek: https://platform.deepseek.com/api_keys
- Gemini: https://aistudio.google.com/apikey

### 5. 运行

```bash
# 直接运行
python run.py

# 或使用启动脚本 (需先确认 conda 环境名为 kiner_env)
kiner_launcher.bat
```

## 操作说明

| 操作 | 功能 |
|------|------|
| 底部输入框输入内容 | 输入开发需求 |
| 底部栏**长按 300ms** | 激活导演模式 |
| 长按后**向左拖拽** | 发送给 AI 蒸馏分析（左侧缓冲区） |
| 长按后**向右拖拽** | 直接作为命令执行（右侧终端） |
| 点击左侧输出中的命令 | 自动发送到右侧终端 |
| `Ctrl + ←` / `Ctrl + →` | 切换焦点面板 |
| `Esc` | 取消当前操作 |

## 注意事项

- **不要提交 `.env` 文件**——它包含你的 API Key，已在 `.gitignore` 中排除
- 首次运行时确保网络通畅（需要访问 DeepSeek API）
- Windows 终端是真实的 cmd.exe，macOS 终端使用系统 zsh，请注意命令安全性
- Windows 使用 pywinpty，macOS 不安装该依赖

## License

仅供学习和交流使用。
