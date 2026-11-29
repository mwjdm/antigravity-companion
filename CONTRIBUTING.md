# Contributing

欢迎帮助改进 macOS 客户端适配、Intel 验证、代理配置兼容性和 Windows 版本。

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q src
swiftc -O src/observer.swift -o /tmp/companion-observer
```

修改安装或更新事务时请覆盖：用户仍在跑任务、提醒超时、软件手动更新、模块关闭、旧版本缓存、回退和并发锁。

请用合成配置/ASAR 测试，不提交应用安装包、汉化包、用户代理配置、订阅、令牌或会话日志。第三方资源由用户在运行时从明确信任的来源获取。

Issue 中请提供系统版本、芯片架构、软件版本、使用的模式与最小复现。`doctor` 的摘要适合用于诊断，原始代理配置不适合公开。
