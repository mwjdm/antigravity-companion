<div align="center">

# Antigravity Companion

**一个图标打开 AI，三款应用自动代理，胶囊随手可用。**

Antigravity · Gemini · ChatGPT · macOS · 原生设置 App

[![CI](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml/badge.svg)](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-13%2B-black)](#安装)

[快速开始](#安装) · [功能一览](#它能做什么) · [官方中文模式](#官方中文来了就把更新交还官方) · [实现与配置](docs/architecture.md)

</div>

不必先点一个代理启动器，再去找真正的软件。把 Antigravity、Gemini 和 ChatGPT 固定在 Dock，照常点击，Companion 会在启动时准备代理。运行中始终是原来的 App 图标。

默认只维护三款应用的自动代理，以及 Antigravity 的 [agy-capsule](https://github.com/Lumidarin/agy-capsule) 胶囊。软件更新与中文交给官方，不再查询第三方汉化包。历史增强模式作为可选功能保留在下方。

## 它能做什么

| 你要的体验 | Companion 来处理 |
| --- | --- |
| **Dock 只留一个图标** | 固定真正的 App；后台助手不占 Dock，不额外创建启动器。 |
| **启动就准备代理** | 检测本机代理，必要时启动 Clash Party，并接入临时 TUN 会话。 |
| **三款 AI，共用一套接管** | Antigravity、Gemini、ChatGPT 共享会话，全部退出后恢复原配置。 |
| **网站正常访问，AI 继续在线** | 三款 AI 已接管后，可以关闭系统代理，让需要直连的网站按直连规则访问；AI 仍通过 TUN 保持连接。 |
| **胶囊直接出现在对话框** | 在 Antigravity 主入口启用胶囊所需的本机随机调试端口，更新后重新应用。 |
| **插件也能自动更新** | 从 agy-capsule 官方仓库检查并更新插件，保留设置。 |

### 实测体验：关掉系统代理，三个 AI 也能继续用

有些网站开着系统代理时反而访问异常。实测在 Antigravity、Gemini、ChatGPT 已启动并完成接管后，**关闭系统代理，相关网站恢复正常访问，三个 AI 也能继续联网使用**，不用为了开网页而担心把 AI 一起断网。

这里关的是代理客户端的“系统代理”开关；客户端与代理核心继续运行，AI 的 TUN 接管仍然保留。具体网站是否直连，沿用你已有的分流规则。

**三款应用都保留自动代理；胶囊只用于 Antigravity。默认关闭 Companion 软件更新和第三方汉化。**

## 安装

需要 macOS 13+、Python 3.9+、已有的 Clash Party / Mihomo。胶囊需要 Node.js 18+。从源码构建 App 时需要 Apple Command Line Tools，构建后打开 App 无需联网或再次编译。

```sh
git clone https://github.com/mwjdm/antigravity-companion.git
cd antigravity-companion
python3 src/build_app.py --output "$HOME/Applications/AI Proxy.app"
open "$HOME/Applications/AI Proxy.app"
```

**AI Proxy** 是统一的本机设置入口。首次打开会安装并注册随登录运行的后台助手；平时继续点真正的 **Antigravity / Gemini / ChatGPT** 图标，设置窗口可以关闭。

已有早期启动器的用户，先运行 `./companion install --mode official-chinese --migrate` 平滑接管，再打开 AI Proxy。完成接管后，可删除旧的 Gemini Auto Proxy / Antigravity Auto Proxy 启动器。

### 在 App 里调整

- **每款 AI 单独选择**：可以跟随已有代理组，也可以从组中选择固定节点。GPT 和 Anti 即使选择同一个组，也可以固定到不同节点；不会替整个代理组切换节点。
- **独立节点页面**：点击代理组或节点进入选择页，支持搜索、地区筛选、延迟排序、单节点测速与测试当前筛选结果。读取已有 Clash / Mihomo 的延迟记录，测速复用同一内核的 [单节点延迟接口](https://wiki.metacubex.one/api/#proxiesproxies_namedelay)，显示毫秒延迟，不进行带宽下载测试。
- **自动选择（每个 AI 独立）**：先选一个节点，开启“自动选择”，再勾选至少两个候选，也可用“选中筛选”批量加入。保存后由 Mihomo 自动测速并选择低延迟节点，每 30 秒检测，断线后在候选内重新选择，关闭设置 App 后继续工作。选择“跟随代理组当前选择”会关闭自动模式；三个 AI 的候选列表互不影响，全部候选不可用时也不会转到列表外。切换作用于后续连接，不会续上已经中断的请求。
- **保存并应用**：本机保存后更新运行中的分流，新连接立即使用新选择。正在运行的请求可能沿用已有连接。
- **离线仍能打开**：读取本机缓存的节点列表，保存待应用设置；连接恢复后点“修复自动接管”。
- **修复自动接管**：启动已有代理客户端、恢复后台助手并重建 AI 分流。
- **胶囊**：单独修复启动支持，或检查并更新插件。
- **查看日志**：连接异常时直接打开本机日志，无需依赖聊天窗口。

关闭设置 App 不会停止后台助手。Antigravity 应用菜单中的 **代理与胶囊…**（`⌘⌥U`）也可打开此 App，旧进程的入口会在下次启动后刷新。

代理客户端和核心需要继续运行。App 不管理订阅，不包含节点账号，也不接管浏览器。订阅、节点增删仍在原有代理客户端中操作。

### 命令行配置（可选）

```sh
./companion configure --clash-config "/你的/config.yaml" --proxy-group "你的代理组"
./companion configure --chatgpt-group "GPT专用" --antigravity-group "Anti专用"
```

命令行配置后，退出三款 AI 并重新打开，或在 AI Proxy 中点“修复自动接管”。已有组或固定节点被订阅移除时，App 会提示重新选择。

### 日常使用

- **启动应用**：直接点 Dock 原图标。
- **软件更新和中文**：使用 Antigravity 官方设置。
- **胶囊插件**：后台维护，也可以在面板中手动更新。
- **查看工作状态**：运行 `./companion doctor`。

## 官方中文来了，就把更新交还官方

第三方汉化是当前的便利，不应成为将来的负担。这个项目从一开始就把代理、软件更新、汉化和胶囊分开。

已有安装切换到精简模式，执行一次：

```sh
./companion mode official-chinese
```

这会**停止 Companion 的软件更新检查和第三方汉化检查**，把软件更新交还官方；自动代理、单图标启动、胶囊和插件更新仍然可用。

如果连胶囊增强也不需要，切成纯代理模式：

```sh
./companion mode proxy-only
```

仍需旧版第三方汉化与更新流程时，可选择历史增强模式：

```sh
./companion mode enhanced
```

| 模式 | 自动代理 | Companion 软件更新 | 第三方汉化 | 胶囊与插件更新 |
| --- | :---: | :---: | :---: | :---: |
| `enhanced` | ✓ | ✓ | ✓ | ✓ |
| `official-chinese` | ✓ | — | — | ✓ |
| `proxy-only` | ✓ | — | — | — |

模式切换控制后续行为；已经注入应用的第三方汉化不会被强行移除。需要干净的官方中文界面时，退出后从官网下载原版 App 替换一次即可。详情见 [官方中文迁移](docs/official-chinese.md)。

## 历史增强模式：中文、软件和胶囊怎样配合

- 软件与已安装汉化匹配：不查同版本词条更新。
- 软件要升级：先找适配目标版本的汉化；源首页已更高版本时，继续找缓存或历史版本。
- 没有匹配汉化：可以选“等待汉化”，也可以选“仍然更新”，先用官方原版界面；匹配包可用后再提示补装，不跨版本套用旧汉化。
- 软件升级时：在暂存副本中完成汉化、胶囊兼容处理和签名验证，再等待你退出。
- 胶囊插件更新有自己的开关和检查流程，不受汉化版本号影响。

汉化候选来自 [liominsb](https://github.com/liominsb/Antigravity-Chinese-Localization)、[qqxpee](https://github.com/qqxpee/antigravity2-cn) 和 [Silas-02](https://github.com/Silas-02/antigravity-desktop-cn)。同等适配版本优先沿用上次成功的来源，首次优先 liominsb。

## 技术细节与适用范围

<details>
<summary>展开：启动事件、代理会话、应用补丁与平台验证</summary>

- **启动事件**：一个用户级 LaunchAgent 通过 `NSWorkspace` 监听应用启动和退出，不轮询联网检查版本。它只在相关应用启动时执行工作。
- **代理**：已有 Clash Party 的 Unix 控制接口负责临时 TUN 配置。保留节点选择；恢复时检查原配置摘要，避免覆盖你在会话期间的新修改。启动事件与首次联网可能存在短暂时间差，代理准备失败会显示提示。
- **软件来源**：只读官方接口与官网下载页中的 Antigravity **App** 对应架构链接，不把 IDE、CLI 或其他平台版本混入比较。ZIP 核对官方 SHA512；DMG 只读挂载并检查原始 Google 签名，再进入增强流程。
- **应用修改**：中文汉化和胶囊启动支持会修改 Antigravity 的 ASAR，并进行本地重签名；配置固定代码签名证书后持续沿用该身份，不再保留原包的 Google 签名。Gemini、ChatGPT 的应用文件不修改。
- **兼容性**：目前已实机验证 Apple Silicon macOS 与 Clash Party。Intel 的版本发现路径和配置已提供，尚未完成 Intel 实机安装验证。其他 Mihomo 客户端可以配置路径与 socket，仍需按其配置格式验证。
- **调试端口**：胶囊只启用 `127.0.0.1` 随机 CDP 端口。关闭胶囊模块后不再添加补丁，现有补丁需用原版应用替换才能彻底去掉。
- **数据范围**：仓库不包含应用安装包、汉化包、订阅、代理凭据、用户会话或运行日志。安装后的本机配置与状态位于 `~/Library/Application Support/Antigravity Companion/`。

</details>

更多配置与状态机见 [架构说明](docs/architecture.md)。Windows 适配另见 [交接说明](docs/windows-handoff.md)，本仓库当前不提供 Windows 安装器。

## 卸载

```sh
./companion uninstall
```

移除后台助手并恢复代理会话，保留 App、插件和用户数据。软件更新开关会在 Antigravity 退出后交还官方；退出后可再次执行以下命令清理 Companion 自身的数据：

```sh
./companion uninstall --purge
```

## 开发与反馈

```sh
python3 -m unittest discover -s tests -v
swiftc -O src/observer.swift -o /tmp/companion-observer
```

欢迎提交实际使用中的版本、代理客户端和最小复现步骤。提 Issue 前可运行 `./companion doctor`，它不会输出完整代理配置或凭据。

感谢汉化包作者与 [agy-capsule](https://github.com/Lumidarin/agy-capsule) 提供的功能。Companion 是将这些能力连接起来的独立社区工具，与 Google、OpenAI 及相关客户端没有官方隶属关系。

[MIT License](LICENSE)
