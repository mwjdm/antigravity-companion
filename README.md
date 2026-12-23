<div align="center">

# AI Proxy

**三个 AI，各自选路。关掉系统代理，AI 继续在线。**

Antigravity · Gemini · ChatGPT · macOS

[![CI](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml/badge.svg)](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-13%2B-black)](#开始使用)

[下载 App](https://github.com/mwjdm/antigravity-companion/releases/latest) · [开始使用](#开始使用) · [技术说明](docs/architecture.md)

</div>

把真正的 Antigravity、Gemini 和 ChatGPT 固定在 Dock，照常打开。AI Proxy 在后台准备代理；需要选节点、测速或排查连接时，再打开设置 App。

前后台独立：**设置窗口可以关，`⌘Q` 也可以退。** 登录电脑后，后台会自动启动，继续照顾这三款 AI。

## 日常用得上的功能

| 功能 | 使用体验 |
| --- | --- |
| **原图标，单图标** | 三款 AI 继续使用原来的 Dock 图标，不为每个软件再放一个启动器。 |
| **系统代理关了，AI 仍在线** | 通过临时 TUN 和应用分流接管 AI；系统代理开关可以单独关闭，网站沿用自己的直连/代理规则。 |
| **三个 AI，各选各的** | 每个应用分别设置跟随 Clash、固定节点或自动候选，互不替整个代理组切换节点。 |
| **节点多，也好找** | 独立节点页面，支持搜索、地区筛选、延迟排序和刷新列表。 |
| **测速直接复用 Clash** | 读取现有内核的测速记录，也能单测节点、批量测筛选结果或只测候选。 |
| **候选里自动选路** | 多选节点后优先低延迟，节点失联时在候选列表内自动切换；设置 App 退出后仍运行。 |
| **连不上也能打开设置** | 页面和设置在本机运行，离线可查看缓存节点、保存待应用设置，并提供修复与日志入口。 |
| **官方 Anti 与胶囊** | 保留 Google 官方安装包和签名，从 AI Proxy 带参数启动 Anti，插件可以独立更新。 |

### 网站想直连，AI 又得继续用

先正常打开 AI 并完成接管，再关闭 Clash 的**系统代理**开关。Clash 内核继续运行，AI 走后台的临时 TUN 分流；不适合代理的网站可以按直连规则访问。

不需要你手动开 TUN：后台临时启用内核的 TUN，三款 AI 全部退出后恢复原状态。Clash 界面的开关可能不会同步反映临时配置，实际状态以 AI Proxy 面板为准。

网站是否直连仍由分流规则决定。关闭系统代理不等于关闭 Clash 内核，也不等于所有网站都改走直连。

## 开始使用

下载 [最新版本](https://github.com/mwjdm/antigravity-companion/releases/latest) 的 `AI-Proxy-macOS-arm64.zip`，解压后将 **AI Proxy.app** 放入应用程序文件夹并打开。当前成品面向 Apple Silicon Mac。

需要 macOS 13+、Python 3.9+，以及已有的 Clash Party / Mihomo。胶囊更新使用 Node.js 18+。项目不提供节点订阅，继续使用你原有的代理客户端。

首次打开 App 会安装用户级后台助手。之后：

1. 把真正的三个 AI App 固定在 Dock，照常启动。
2. 需要改节点时，打开 **AI Proxy**。
3. 选好后点 **保存并应用**。
4. 设置窗口用完可以直接退出，后台随登录运行。

### 自动选节点

每个 AI 独立操作：进入节点页，先选择一个节点，再开启 **自动选择（多选候选）**。勾选至少两个候选，也可以点 **选中筛选** 批量加入，最后保存。

内核每 30 秒检测候选并优先选择低延迟节点。节点失联后，后续连接会在候选内重新选择；不会临时借用列表外的节点。全部候选不可用时需要等待恢复或自己调整列表。

选择 **跟随代理组当前选择** 会关闭自动模式。延迟测试以毫秒显示，不是下载带宽测速；已经中断的请求不会因为换节点而自动续上。

### 使用 Antigravity 胶囊

在 AI Proxy 点 **启动 Anti（含胶囊）**，通过官方启动参数打开 Antigravity；在 Anti 中启用已有的 [agy-capsule](https://github.com/Lumidarin/agy-capsule) 插件。

如果 Anti 已经运行但没有开启胶囊所需端口，先保存工作并用 `⌘Q` 退出，再点这个按钮。实际运行的仍是原版 Anti，Dock 中只有它自己的图标。

**原版 Dock 图标冷启动不会附带调试参数。** 需要输入框底栏胶囊时，从 AI Proxy 启动；Anti 已启动后，继续点原 Dock 图标即可切回窗口。插件设置保留，并提供独立更新入口。

新版不再修改 Anti 的安装包，也不再汉化、检查/安装 AI 软件更新或重签官方 App。中文和软件更新全部使用官方功能。

## 从源码构建

构建需要 Apple Command Line Tools：

```sh
git clone https://github.com/mwjdm/antigravity-companion.git
cd antigravity-companion
python3 src/build_app.py --output "$HOME/Applications/AI Proxy.app"
open "$HOME/Applications/AI Proxy.app"
```

已有 AI Proxy 安装可以直接覆盖 App，节点、自动候选和后台配置继续复用。新版会移除退休的汉化和软件更新模块。已经修改过的 Anti 需要从 [官网](https://antigravity.google/download/) 替换一次干净的原版 App；账号、项目和插件数据位于用户目录，不需要删除。

仓库沿用原地址，当前代码和发行版已更新为 AI Proxy。

## 更多配置与技术细节

<details>
<summary>展开：后台、兼容性、胶囊参数和签名</summary>

- 前台是原生 AppKit 设置 App；后台是独立的用户级 LaunchAgent，通过 NSWorkspace 监听应用启动与退出。
- 启动 AI 时准备临时 TUN 配置，应用分流优先于原规则。三款 AI 全部退出后恢复原配置与原来的 TUN 状态；配置在期间被用户修改时会保留新配置。
- 自动候选使用三个独立的 Mihomo URLTest 组，检测和切换由内核负责。代理核心重启后，后台会重新建立接管。
- 现有 Clash Party 已实机验证。其他 Mihomo 客户端需要配置工作目录与 Unix socket，并确认配置格式兼容。
- 已验证 Apple Silicon；Intel 可自行构建，尚未做 Intel 实机验证。
- 胶囊仅通过 `--remote-debugging-address=127.0.0.1 --remote-debugging-port=0` 启动参数接入，使用本机随机端口。不会修改 ASAR、替换官方可执行文件或改动其签名。
- AI Proxy 自身可使用本机证书签名；公开构建尚未做 Apple 公证。首次使用成品时按 macOS 的本地 App 打开流程操作。签名程序明确拒绝签署 Antigravity 或其他第三方 App。
- 配置和日志保存在 `~/Library/Application Support/Antigravity Companion/`，沿用原目录以便升级。仓库和发行包不包含代理账号、订阅、用户配置或会话。

</details>

非默认客户端可用命令行配置：

```sh
./companion configure --clash-config "/你的/config.yaml" --proxy-app "/Applications/你的代理客户端.app"
./companion configure --proxy-group "你的代理组" --control-socket "/你的/mihomo.sock"
./companion configure --no-capsule-updates
./companion doctor
```

[架构说明](docs/architecture.md) · [Windows 移植交接](docs/windows-handoff.md)

## 卸载与开发

```sh
./companion uninstall
```

移除后台助手并恢复代理会话；原来的三个 AI、代理客户端和插件数据保留。再删除 AI Proxy.app 即可。

测试与构建检查：

```sh
python3 -m unittest discover -s tests -v
swiftc -O src/DesktopApp.swift -o /tmp/ai-proxy-ui
/tmp/ai-proxy-ui --self-test-auto-ui
python3 tests/mihomo_auto_smoke.py /你的/mihomo
```

最后一项在独立临时内核和本机模拟节点上验证低延迟选择、故障切换与恢复，不修改正在使用的代理配置。

感谢 [Mihomo](https://github.com/MetaCubeX/mihomo) 与 [agy-capsule](https://github.com/Lumidarin/agy-capsule)。这是独立社区项目，与 Google、OpenAI 及代理客户端没有官方隶属关系。

[MIT License](LICENSE)
