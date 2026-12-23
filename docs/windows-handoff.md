# Windows 移植交接

当前成品是 macOS App。Windows 版需要移植，不能直接运行 macOS 构建。

可交给 AI 的提示词：

> 请将本仓库当前 AI Proxy 移植为 Windows 原生设置 App 和独立后台服务。保留 Antigravity、Gemini、ChatGPT 的启动自动代理、每应用固定节点、独立多选候选池、内核自动测速与故障切换。退出设置窗口不停止后台，登录后自动运行。复用已有 Mihomo，通过其受保护控制接口管理临时配置，全部 AI 退出后恢复用户配置。不要编写软件更新器或汉化器，不要修改、替换或重签 AI 应用。agy-capsule 按其官方 Windows 文档通过启动参数接入，保留插件设置。使用独立临时内核验证候选隔离与故障恢复，并提供可视化诊断。

移植时处理 Windows 进程名、服务/登录任务、Mihomo 控制接口、权限与文件锁差异。后台退出判断应考虑真实进程树，不能只凭窗口或主进程消失就断定所有进程已结束。官方软件更新交给原客户端，不创建第三方安装流程。

胶囊参考：[官方 Windows 安装文档](https://github.com/Lumidarin/agy-capsule/blob/main/docs/windows-install.md)。
