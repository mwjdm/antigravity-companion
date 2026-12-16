<div align="center">

# Antigravity Companion

**一个图标打开 AI，把代理、更新和中文交给后台。**

Antigravity · Gemini · ChatGPT · macOS

[![CI](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml/badge.svg)](https://github.com/mwjdm/antigravity-companion/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![macOS](https://img.shields.io/badge/macOS-13%2B-black)](#安装)

[快速开始](#安装) · [功能一览](#它能做什么) · [官方中文模式](#官方中文来了就把更新交还官方) · [实现与配置](docs/architecture.md)

</div>

不必先点一个代理启动器，再去找真正的软件。把 Antigravity、Gemini 和 ChatGPT 固定在 Dock，照常点击，Companion 会在启动时准备代理。运行中始终是原来的 App 图标。

对 Antigravity，它还把官方软件更新、中文汉化和 [agy-capsule](https://github.com/Lumidarin/agy-capsule) 胶囊串成一条顺手的流程：发现新版、准备适配包，等你跑完任务，再继续安装。

## 它能做什么

| 你要的体验 | Companion 来处理 |
| --- | --- |
| **Dock 只留一个图标** | 固定真正的 App；后台助手不占 Dock，不额外创建启动器。 |
| **启动就准备代理** | 检测本机代理，必要时启动 Clash Party，并接入临时 TUN 会话。 |
| **三款 AI，共用一套接管** | Antigravity、Gemini、ChatGPT 共享会话，全部退出后恢复原配置。 |
| **网站正常访问，AI 继续在线** | 三款 AI 已接管后，可以关闭系统代理，让需要直连的网站按直连规则访问；AI 仍通过 TUN 保持连接。 |
| **不错过官网已发布的新版** | 同时核对官方更新接口和官网下载页，选择较新的对应架构 App。 |
| **中文跟着软件版本走** | 匹配时不联网查汉化；需要升级时，从固定来源查找对应版本。 |
| **任务跑完再更新** | 下载、汉化、胶囊兼容处理都先准备好；可选择退出后自动更新。 |
| **弹窗过了，安装包还在** | 待安装版本持久保存，下次继续，不重复下载。 |
| **胶囊直接出现在对话框** | 在 Antigravity 主入口启用胶囊所需的本机随机调试端口，更新后重新应用。 |
| **插件也能自动更新** | 从 agy-capsule 官方仓库检查并更新插件，保留设置。 |
| **不把备份堆满硬盘** | 汉化缓存两版、旧软件一版、待安装软件一版，成功后清理旧文件。 |

### 实测体验：关掉系统代理，三个 AI 也能继续用

有些网站开着系统代理时反而访问异常。实测在 Antigravity、Gemini、ChatGPT 已启动并完成接管后，**关闭系统代理，相关网站恢复正常访问，三个 AI 也能继续联网使用**，不用为了开网页而担心把 AI 一起断网。

这里关的是代理客户端的“系统代理”开关；客户端与代理核心继续运行，AI 的 TUN 接管仍然保留。具体网站是否直连，沿用你已有的分流规则。

**更新与汉化只用于 Antigravity。Gemini 和 ChatGPT 只接入自动代理。**

## 安装

需要 macOS 13+、Python 3.9+ 和 Apple Command Line Tools。启用汉化或胶囊还需要 Node.js 18+。代理部分使用已有的 Clash Party / Mihomo，沿用你选择的节点。

```sh
git clone https://github.com/mwjdm/antigravity-companion.git
cd antigravity-companion
./companion install
```

装好后，把真正的 **Antigravity / Gemini / ChatGPT** 固定在 Dock，正常点击即可。首次安装 agy-capsule 后，在 Antigravity 的 **Plugins** 面板中启用它；需要应用启动兼容补丁时，Companion 会先准备副本，再请你保存退出。

如果你的代理配置不在 Clash Party 默认目录，或者使用不同的代理组：

```sh
./companion configure --clash-config "/你的/config.yaml" --proxy-group "你的代理组"
```

只想要启动自动代理？安装时就可以选：

```sh
./companion install --mode proxy-only
```

依赖尚未准备好时，可先安装 Python / Node，并按系统提示安装 Command Line Tools：

```sh
xcode-select --install
```

### 同一个 App 的可视化面板

在 Antigravity 的应用菜单中选择 **更新与维护…**，或按 **⌘⌥U**。面板显示本机版本、官方版本、待安装状态和实时日志，可主动检查更新、先更新官方原版、补装汉化、继续安装或更新胶囊插件。手动操作不受提醒冷却限制。

面板是 Antigravity 自己的窗口，不封装新 App，不新增 Dock 图标。首次接入或版本替换后，通过现有兼容补丁流程安装入口；保存退出后生效。

### 日常使用

- **启动应用**：直接点 Dock 原图标。
- **任务还没跑完**：更新准备好后选“退出后自动更新”，做完再按 `⌘Q`。
- **晚点再装**：选“稍后处理”；已准备好的包会保留。
- **继续上次更新**：运行 `./companion resume`。
- **只看更新情况**：运行 `./companion check --only`。
- **查看工作状态**：运行 `./companion doctor`。

## 官方中文来了，就把更新交还官方

第三方汉化是当前的便利，不应成为将来的负担。这个项目从一开始就把代理、软件更新、汉化和胶囊分开。

如果以后官方中文已经够用，执行一次：

```sh
./companion mode official-chinese
```

这会**停止 Companion 的软件更新检查和第三方汉化检查**，把软件更新交还官方；自动代理、单图标启动、胶囊和插件更新仍然可用。

如果连胶囊增强也不需要，切成纯代理模式：

```sh
./companion mode proxy-only
```

以后想切回当前完整体验：

```sh
./companion mode enhanced
```

| 模式 | 自动代理 | Companion 软件更新 | 第三方汉化 | 胶囊与插件更新 |
| --- | :---: | :---: | :---: | :---: |
| `enhanced` | ✓ | ✓ | ✓ | ✓ |
| `official-chinese` | ✓ | — | — | ✓ |
| `proxy-only` | ✓ | — | — | — |

模式切换控制后续行为；已经注入应用的第三方汉化不会被强行移除。需要干净的官方中文界面时，退出后从官网下载原版 App 替换一次即可。详情见 [官方中文迁移](docs/official-chinese.md)。

## 中文、软件和胶囊怎样配合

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
- **应用修改**：中文汉化和胶囊启动支持会修改 Antigravity 的 ASAR，并进行本地 ad-hoc 重签名，不再保留原包的 Google 签名。Gemini、ChatGPT 的应用文件不修改。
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
