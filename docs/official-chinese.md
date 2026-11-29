# 官方中文与模块退出路径

官方中文发布后，不需要继续维护另一套汉化检查器。Companion 不猜测界面里出现几个中文词是否代表官方本地化完成，而是提供明确的一次切换。

```sh
./companion mode official-chinese
```

## 立即发生什么

- `features.updates=false`：软件发现入口直接返回，不请求版本清单或官网下载页。
- `features.localization=false`：不查询汉化源，不下载或注入汉化。
- 已经打开的更新窗口不能越过功能开关继续安装；等待退出的更新会暂停。
- 待安装副本若和当前功能选择不一致，不会继续提交。
- 代理保留；胶囊启动支持与插件更新仍可独立工作。

## 怎样交还官方更新

Companion 记录一次“交还官方更新”的本地操作。Antigravity 仍在运行时不改写其活跃设置；退出事件到来后恢复 `autoCheckForUpdates`。如果切换时软件已经关闭，立即恢复。

切换模式不会自动退出应用，也不会清除应用数据。若切换后立刻卸载助手，请先退出 Antigravity，再运行卸载，这样设置交接可以完成。

## 已经注入的汉化怎么办

关闭模块是停止后续检查和注入，不是把当前安装反向改写。最直接的迁移方式是：

1. 切换 `official-chinese`。
2. 保存工作并真正退出 Antigravity。
3. 从 https://antigravity.google/download 下载官方 Mac App，替换原应用。
4. 再启动，在官方设置中选择中文。

这样移除旧的第三方汉化，也恢复官方应用包。若仍启用胶囊，首次启动可能再准备一个仅含胶囊启动支持的本地副本；不需要该行为时用 `proxy-only` 模式。

## 更彻底地剥离

```sh
./companion mode proxy-only
```

此时不再运行 Companion 的软件更新、汉化、胶囊修复或插件更新。代理是独立模块，不依赖上述文件中的更新入口。

模块关系：

```text
observer.swift → worker.py → proxy_session.py
                         ├→ update_check.py → official_releases.py
                         │                   └→ localization.py
                         └→ capsule.py
```

`runtime.py` 是开关和路径的唯一入口。未来若移除第三方汉化代码，在关闭该模块后可以删除 `localization.py`；ASAR 读取已放在独立的 `asar.py`，更新器只在汉化开关开启时导入汉化模块；目前的纯代理执行路径不会导入这些更新模块。为了卸载时恢复原软件设置，卸载工具会只读导入相关工具函数，不执行版本发现。
