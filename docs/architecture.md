# AI Proxy 架构

## 三层职责

1. `DesktopApp.swift` 提供设置、节点搜索、多选和测速页面，调用 `desktop.py` 的本机 JSON 接口。
2. `observer.swift` 作为用户级 LaunchAgent 常驻，监听 Antigravity、Gemini、ChatGPT 的启动和退出。前台退出不影响后台。
3. `proxy_session.py` 管理临时 TUN 会话，`auto_routing.py` 为各 AI 生成独立的 URLTest 候选组，实际测速与择优由已有的 Mihomo 内核执行。

## 状态与恢复

用户配置、候选列表和运行日志保存在 `~/Library/Application Support/Antigravity Companion/`。原配置始终作为恢复依据；临时 YAML 写入 Mihomo 工作目录，满足内核的安全路径要求。

会话记录原 TUN、模式、原配置摘要、内核 socket 与守护 PID。运行中修改节点时保留这份原始恢复信息。所有 AI 退出后恢复；原配置在会话期间发生变化时，保留用户的新配置。

核心重启后守护重新接管，旧会话守护在交接后退出。自动候选组只含用户选中的真实代理节点；回退也限制在候选内。单个候选从订阅消失时保留仍存在的候选，全部消失则要求重新配置。

系统代理开关不控制临时 TUN，因此可关闭系统代理并继续使用 AI。网站仍受原分流规则影响，项目不保证所有浏览器流量都直连。

## 官方应用与胶囊

`app_support.py` 仅读取应用身份、版本和进程。`capsule.py` 只维护插件目录，通过官方 CLI 参数启动 Anti，不写入第三方应用的安装目录。

胶囊端口状态必须同时满足端口文件存在、监听有效、监听 PID 属于当前 Anti。仅凭旧端口文件不能认定胶囊启动已就绪。

从原 Dock 图标冷启动不会附带胶囊参数；需要底栏胶囊时从 AI Proxy 的启动按钮进入。官方更新可正常替换应用，无需重打补丁或重签。插件更新与软件更新完全分离。

`signing.py` 仅允许构建 AI Proxy 自身，明确拒绝重签 Antigravity 及其他第三方 App。
