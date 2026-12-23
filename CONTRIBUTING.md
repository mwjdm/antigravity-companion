# 参与 AI Proxy

围绕三款 AI 的自动代理、节点页面、独立候选池和官方胶囊启动提交改动。保持前后台分离，避免让设置窗口承担常驻任务。

提交前运行 `python3 -m unittest discover -s tests -v`。涉及原生界面时编译 `src/DesktopApp.swift` 并运行 `--self-test-auto-ui`；涉及自动候选时使用 `tests/mihomo_auto_smoke.py` 在隔离内核测试。

请勿提交订阅、节点凭据、用户配置、应用安装包或日志。不要增加汉化器、AI 软件更新器或官方应用补丁；胶囊通过外部启动参数接入，官方签名须保留。
