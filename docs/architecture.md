# 实现与配置

## 运行目录

```text
~/Library/Application Support/Antigravity Companion/
├── config.json                     用户配置，权限 0600
├── observer                        Swift 应用事件助手
├── companion.log / observer.log    本地诊断
├── proxy-session.yaml              临时 Mihomo 配置，权限 0600
├── tun-session.json                进入会话前的恢复信息
├── localization-cache.noindex/     最多两个版本
├── prepared-update.noindex/        最多一个待安装应用
├── prepared-update.json            基准版本、目标版本和功能快照
└── previous-app.noindex/            一个软件回退与配置快照
```

LaunchAgent：`~/Library/LaunchAgents/io.github.antigravity-companion.plist`。

源码不包含任何已生成的配置、会话、日志、应用或汉化包。这些内容只在用户本机产生，不应提交到仓库。临时代理配置包含用户代理条目，因此权限设为 0600，退出会话后也不应上传。

## 可配置项

```sh
./companion configure --proxy-group "PROXY"
./companion configure --clash-config "/实际配置目录/config.yaml"
./companion configure --proxy-app "/Applications/Clash Party.app"
./companion configure --control-socket "/实际控制接口/mihomo.sock"
./companion configure --node "/实际安装目录/bin/node"
./companion configure --antigravity "/Applications/Antigravity.app"
```

其他功能开关位于 `config.json` 的 `features`：

```json
{
  "features": {
    "proxy": true,
    "updates": true,
    "localization": true,
    "capsule": true,
    "capsule_updates": true
  }
}
```

配置每次执行都重新读取，模式切换不用重新编译助手。代理关闭时其会话监控会恢复原配置；软件更新或汉化关闭时，待提交安装会再次核对开关。

## 事件和任务

观察 `willLaunch` / `didLaunch` / `didTerminate`。每个 Antigravity 新 PID 只启动一次维护，不把“激活已有窗口”当作新启动。Swift 主线程只调度工作，实际代理准备与文件操作放在工作进程里。

软件更新和胶囊维护拥有不同工作进程、同一安装锁。软件准备期间，胶囊应用补丁让出安装锁；插件自己的更新不占应用安装锁。代理会话恢复监控只在有接管会话时检查进程存活，不定时联网查软件版本。

## 代理边界

当前适配 Clash Party 导出的 YAML 与 Mihomo Unix 控制接口。读取系统 HTTP/HTTPS 代理，只接受本机地址；端口每次读取，不写死。必要时启动所配置的代理 App。

使用临时副本启用 TUN、调整嗅探、添加 AI 进程规则，不改订阅。优先识别既有 `PrivacyProxy` / `PROXY` 等选择组，无法唯一识别时要求配置组名；不改变组内已选节点。支持通过配置指定控制 socket。

恢复前比较基准配置摘要。用户在会话中改过配置时，保留新配置而不是盲目覆盖。程序启动事件不是一个能阻断 App 首个网络请求的系统过滤器，因此不宣称启动前零竞态。

## 版本与安装

官方更新接口与官网下载页同时查询，最高版本优先，相同版本优先带校验摘要的 ZIP。每个来源独立缓存和记录失败，缓存有效期六小时；双方都失败时不能确认最新版本。

汉化按实际目标 App 版本匹配。源首页超前时，可复用摘要正确的缓存或读取对应历史标签；不按 README 的“+”推断未知未来版本兼容。现有汉化匹配时不查询同版本更新。没有匹配包时，用户可选择等待、忽略该软件版本，或本次先更新官方原版。该选择只跳过本次汉化，不永久关闭汉化模块；后续仍为已安装的新版本查找匹配包。已发现的汉化下载或验证失败时，也必须由用户明确选择后才跳过汉化。

更新事务：

```text
发现 → 匹配汉化（可关闭）→ 下载官方 App → 验证原始 Google 签名
 → 暂存汉化与胶囊（可分别关闭）→ 本地签名校验 → 保留待安装副本
 → 用户保存退出 → 再验基准版本、功能开关和签名 → 替换/失败回退
```

完整 ASAR 替换需要目标平台外置原生文件匹配；胶囊补丁只改主入口，保留其他 ASAR 内容，更新头完整性和入口完整性摘要。首次补丁、未知未来版本和其他平台兼容应单独验证。

## 旧私有版迁移

早期用户若已有 `com.mwjdm.ai-dock-proxy` 助手，可运行：

```sh
./companion install --migrate
```

安装器编译新助手后关闭旧的登录任务，将仍在运行的代理会话及其原始恢复快照交给新监控，不清除应用数据。旧任务保留并禁用，便于回退；注册新助手失败时恢复旧任务。旧版本若正在准备或等待安装更新，应先完成/暂缓那次更新，再迁移。

旧 Auto Proxy App 与 CDP 启动器不会自动删除，Dock 请固定真正的 App。公开安装器不重写用户的整个 Dock 配置。

## 卸载范围

卸载移除自己的 LaunchAgent 并恢复代理会话；不删除官方 App、agy-capsule 插件或其用户设置。`--purge` 只清理固定的 Companion 数据目录。仍有活跃设置交接时暂留数据，待 App 退出后再次清理。

## 跨版本保留签名身份

默认的 ad-hoc 签名以 cdhash 作为身份，应用内容变化可能导致 macOS 权限重新授权。已有本地代码签名证书时，可选择稳定身份：

```sh
security find-identity -v -p codesigning
./companion configure --sign-identity 证书的40位SHA1指纹
```

证书和私钥保留在用户钥匙串，仓库不保存或分发私钥。只在本机 signing.json 中记录证书指纹（0600，已加入 gitignore）。汉化、胶囊和后续更新统一通过 signing.py 签名；配置证书丢失或失效时停止安装，不悄悄回退为临时签名。

签名保留应用标识、entitlements 和 flags；验证指定要求绑定所选证书且不再是 cdhash。第一次从旧身份迁移，通常仍需用户在系统设置中重新授权。macOS 自身的权限策略、手动安装原版、证书更换等仍可能要求再次授权；本项目不读写或绕过 TCC 权限数据库。
