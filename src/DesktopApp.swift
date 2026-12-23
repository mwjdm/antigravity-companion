import AppKit
import Foundation

let runtimeRoot = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Antigravity Companion")

final class RouteRow {
    let key: String
    let group = NSPopUpButton(frame: .zero, pullsDown: false)
    let node = NSPopUpButton(frame: .zero, pullsDown: false)
    init(_ key: String) { self.key = key }
}

final class CompanionApp: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var rows: [RouteRow] = []
    var buttons: [NSButton] = []
    var latest: [String: Any] = [:]
    var busy = false
    var dirty = false
    let queue = DispatchQueue(label: "companion.desktop.backend")
    let core = NSTextField(labelWithString: "正在读取本机状态…")
    let detail = NSTextField(wrappingLabelWithString: "窗口可以随时关闭，自动接管继续在后台运行。")
    let message = NSTextField(wrappingLabelWithString: "设置在本机保存，断网时也能打开此界面。")
    let capsule = NSTextField(labelWithString: "正在读取胶囊版本…")
    let progress = NSProgressIndicator(frame: NSRect(x: 28, y: 28, width: 18, height: 18))

    func label(_ text: String, _ frame: NSRect, size: CGFloat = 13, weight: NSFont.Weight = .regular, color: NSColor = .labelColor) -> NSTextField {
        let field = NSTextField(labelWithString: text)
        field.frame = frame; field.font = .systemFont(ofSize: size, weight: weight); field.textColor = color
        return field
    }
    func button(_ title: String, _ frame: NSRect, _ action: Selector) -> NSButton {
        let button = NSButton(title: title, target: self, action: action)
        button.bezelStyle = .rounded; button.frame = frame; window.contentView!.addSubview(button); buttons.append(button)
        return button
    }
    func line(_ y: CGFloat) {
        let box = NSBox(frame: NSRect(x: 28, y: y, width: 844, height: 1)); box.boxType = .separator
        window.contentView!.addSubview(box)
    }
    func applicationDidFinishLaunching(_ notification: Notification) {
        let menu = NSMenu()
        let appItem = NSMenuItem(); menu.addItem(appItem)
        let appMenu = NSMenu(); appItem.submenu = appMenu
        appMenu.addItem(withTitle: "显示代理与胶囊", action: #selector(showWindow), keyEquivalent: ",").target = self
        appMenu.addItem(NSMenuItem.separator())
        appMenu.addItem(withTitle: "退出设置窗口", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q")
        let editItem = NSMenuItem(); menu.addItem(editItem)
        let edit = NSMenu(title: "编辑"); editItem.submenu = edit
        edit.addItem(withTitle: "拷贝", action: #selector(NSText.copy(_:)), keyEquivalent: "c")
        edit.addItem(withTitle: "全选", action: #selector(NSText.selectAll(_:)), keyEquivalent: "a")
        let windowItem = NSMenuItem();menu.addItem(windowItem)
        let windowMenu = NSMenu(title:"窗口");windowItem.submenu = windowMenu
        windowMenu.addItem(withTitle:"关闭窗口",action:#selector(NSWindow.performClose(_:)),keyEquivalent:"w")
        NSApplication.shared.windowsMenu = windowMenu
        NSApplication.shared.mainMenu = menu
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 900, height: 722), styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "AI Proxy · 代理与胶囊"; window.delegate = self; window.isReleasedWhenClosed = false
        window.center(); window.contentView!.wantsLayer = true; window.contentView!.layer?.backgroundColor = NSColor.windowBackgroundColor.cgColor
        let view = window.contentView!
        view.addSubview(label("AI PROXY", NSRect(x: 28,y: 670,width: 200,height: 18), size: 11, weight: .semibold, color: .secondaryLabelColor))
        view.addSubview(label("三款 AI，各自选路。", NSRect(x: 28,y: 624,width: 600,height: 38), size: 28, weight: .semibold))
        core.frame = NSRect(x: 28,y: 590,width: 840,height: 23); core.font = .systemFont(ofSize: 15,weight: .medium); view.addSubview(core)
        detail.frame = NSRect(x: 28,y: 548,width: 844,height: 34); detail.font = .systemFont(ofSize: 12); detail.textColor = .secondaryLabelColor; view.addSubview(detail)
        line(534)
        view.addSubview(label("应用", NSRect(x: 28,y: 505,width: 170,height: 19),size: 11,color: .secondaryLabelColor))
        view.addSubview(label("代理组", NSRect(x: 223,y: 505,width: 230,height: 19),size: 11,color: .secondaryLabelColor))
        view.addSubview(label("此应用的节点", NSRect(x: 487,y: 505,width: 380,height: 19),size: 11,color: .secondaryLabelColor))
        for (index, pair) in [("antigravity","Antigravity"),("gemini","Gemini"),("chatgpt","ChatGPT")].enumerated() {
            let row = RouteRow(pair.0); rows.append(row)
            let y = CGFloat(450 - index * 76)
            let icon = NSImageView(frame: NSRect(x: 28,y: y-1,width: 36,height: 36)); icon.image = NSWorkspace.shared.icon(forFile: "/Applications/\(pair.1).app"); view.addSubview(icon)
            view.addSubview(label(pair.1,NSRect(x: 76,y: y+7,width: 140,height: 23),size: 14,weight: .medium))
            row.group.frame = NSRect(x: 218,y: y,width: 250,height: 32); row.group.target = self; row.group.action = #selector(groupChanged(_:)); row.group.tag = index; view.addSubview(row.group)
            row.node.frame = NSRect(x: 482,y: y,width: 390,height: 32); row.node.target = self; row.node.action = #selector(nodeChanged(_:)); view.addSubview(row.node)
        }
        view.addSubview(label("“固定节点”只用于对应 AI；跟随代理组时，沿用客户端的节点选择。",NSRect(x: 28,y: 268,width: 844,height: 21),size: 12,color: .secondaryLabelColor))
        line(250)
        view.addSubview(label("Antigravity 胶囊",NSRect(x: 28,y: 212,width: 230,height: 23),size: 15,weight: .semibold))
        capsule.frame = NSRect(x: 28,y: 184,width: 515,height: 23); capsule.font = .systemFont(ofSize: 12);capsule.textColor = .secondaryLabelColor;view.addSubview(capsule)
        _ = button("修复胶囊启动",NSRect(x: 552,y: 197,width: 142,height: 36),#selector(repairCapsule))
        _ = button("检查并更新胶囊",NSRect(x: 700,y: 197,width: 172,height: 36),#selector(updateCapsule))
        line(165)
        _ = button("刷新状态",NSRect(x: 23,y: 115,width: 104,height: 34),#selector(refresh))
        _ = button("打开代理客户端",NSRect(x: 133,y: 115,width: 157,height: 34),#selector(openProxy))
        _ = button("修复自动接管",NSRect(x: 296,y: 115,width: 145,height: 34),#selector(repair))
        _ = button("查看日志",NSRect(x: 447,y: 115,width: 105,height: 34),#selector(openLog))
        let save = button("保存并应用",NSRect(x: 720,y: 115,width: 152,height: 34),#selector(save)); save.keyEquivalent = "s"; save.bezelColor = .controlAccentColor
        message.frame = NSRect(x: 28,y: 52,width: 844,height: 50); message.font = .systemFont(ofSize: 12);message.maximumNumberOfLines = 3;view.addSubview(message)
        view.addSubview(label("自动接管随登录运行 · 关闭窗口不停止代理 · 软件更新与中文由官方提供",NSRect(x: 55,y: 24,width: 817,height: 20),size: 11,color: .secondaryLabelColor))
        progress.style = .spinning;progress.controlSize = .small;progress.isDisplayedWhenStopped = false;view.addSubview(progress)
        showWindow()
        request("bootstrap", payload: [:], timeout: 30) { _ in self.refresh() }
        Timer.scheduledTimer(withTimeInterval: 20,repeats: true) { _ in if !self.busy && !self.dirty { self.refresh() } }
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { return true }
    func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply { return dirty && !windowShouldClose(window) ? .terminateCancel : .terminateNow }
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows flag: Bool) -> Bool { showWindow(); return true }
    @objc func showWindow() { window?.makeKeyAndOrderFront(nil); NSApplication.shared.activate(ignoringOtherApps: true) }
    func windowShouldClose(_ sender: NSWindow) -> Bool {
        if dirty {
            let alert = NSAlert();alert.messageText = "分流设置还没有保存";alert.informativeText = "返回后点击“保存并应用”，或者放弃本次修改。";alert.addButton(withTitle:"返回设置");alert.addButton(withTitle:"放弃修改")
            if alert.runModal() == .alertFirstButtonReturn { return false }
            dirty = false
        }
        return true
    }
    func setBusy(_ value: Bool) {
        busy = value
        for button in buttons { button.isEnabled = !value }
        for row in rows { row.group.isEnabled = !value;row.node.isEnabled = !value }
        if value { progress.startAnimation(nil) } else { progress.stopAnimation(nil) }
    }
    func python() -> String {
        if let data = try? Data(contentsOf: runtimeRoot.appendingPathComponent("config.json")), let config = try? JSONSerialization.jsonObject(with: data) as? [String:Any], let path = config["python"] as? String, FileManager.default.isExecutableFile(atPath:path) { return path }
        for path in ["/opt/homebrew/bin/python3","/usr/local/bin/python3","/usr/bin/python3"] { if FileManager.default.isExecutableFile(atPath:path) { return path } }
        return "/usr/bin/python3"
    }
    func request(_ action: String, payload: [String:Any] = [:], timeout: TimeInterval = 180, completion: @escaping ([String:Any]?) -> Void) {
        if busy { return };setBusy(true)
        if action != "status" { message.textColor = .secondaryLabelColor;message.stringValue = action == "capsule_update" ? "正在检查胶囊插件，请稍候…" : "正在处理本机设置…" }
        let interpreter = python()
        let bundleBackend = Bundle.main.resourceURL!.appendingPathComponent("backend")
        let script = action == "bootstrap" ? bundleBackend.appendingPathComponent("desktop_bootstrap.py") : runtimeRoot.appendingPathComponent("desktop.py")
        var args = payload;args["action"] = action
        queue.async {
            var response: [String:Any]?
            do {
                let process = Process();process.executableURL = URL(fileURLWithPath:interpreter);process.arguments = [script.path]
                let input = Pipe(), output = Pipe(), error = Pipe();process.standardInput = input;process.standardOutput = output;process.standardError = error
                try process.run();input.fileHandleForWriting.write(try JSONSerialization.data(withJSONObject:args));try? input.fileHandleForWriting.close()
                let deadline = DispatchWorkItem { if process.isRunning { process.terminate() } };DispatchQueue.global().asyncAfter(deadline:.now()+timeout,execute:deadline)
                let data = output.fileHandleForReading.readDataToEndOfFile();let stderr = error.fileHandleForReading.readDataToEndOfFile();process.waitUntilExit();deadline.cancel()
                response = try? JSONSerialization.jsonObject(with:data) as? [String:Any]
                if response == nil { let text = String(data:stderr,encoding:.utf8) ?? "";response = ["ok":false,"error":text.isEmpty ? "本机组件未能完成操作。请点“修复自动接管”，或查看日志。" : String(text.suffix(600))] }
            } catch { response = ["ok":false,"error":"无法启动本机组件：\(error.localizedDescription)。请确认 Python 3 已安装。"] }
            let final = response
            DispatchQueue.main.async {
                self.setBusy(false)
                if final?["ok"] as? Bool != true { self.message.textColor = .systemRed;self.message.stringValue = final?["error"] as? String ?? "操作失败";completion(nil);return }
                let result = final?["result"] as? [String:Any] ?? [:]
                if let text = result["message"] as? String, !text.isEmpty, action != "status" { self.message.textColor = .labelColor;self.message.stringValue = text }
                completion(result)
            }
        }
    }
    var groups: [String:[String:Any]] { latest["groups"] as? [String:[String:Any]] ?? [:] }
    func select(_ menu: NSPopUpButton, value: String) {
        if let item = menu.itemArray.first(where: { ($0.representedObject as? String) == value }) { menu.select(item) }
    }
    func item(_ menu: NSPopUpButton, title: String, value: String) { menu.addItem(withTitle:title);menu.lastItem?.representedObject = value }
    func selected(_ menu: NSPopUpButton) -> String { menu.selectedItem?.representedObject as? String ?? "" }
    func populateNodes(_ row: RouteRow, selected value: String) {
        let group = selected(row.group).isEmpty ? (latest["default_group"] as? String ?? "") : selected(row.group)
        row.node.removeAllItems()
        let current = groups[group]?["now"] as? String ?? ""
        item(row.node,title:current.isEmpty ? "跟随代理组当前选择" : "跟随代理组 · \(current)",value:"")
        for node in groups[group]?["nodes"] as? [String] ?? [] { item(row.node,title:node,value:node) }
        if !value.isEmpty && !row.node.itemArray.contains(where:{($0.representedObject as? String)==value}) { item(row.node,title:value+"（待连接确认）",value:value) }
        select(row.node,value:value)
    }
    func render(_ data: [String:Any]) {
        latest = data
        let online = data["online"] as? Bool == true, observer = data["observer"] as? Bool == true, active = data["session"] as? Bool == true && data["tun"] as? Bool == true
        core.textColor = active && observer ? .systemTeal : .secondaryLabelColor
        core.stringValue = "\(active ? "● 自动代理已接管" : online ? "● 代理内核已连接" : "○ 代理内核未连接")   ·   \(observer ? "后台自动运行" : "后台未运行")"
        detail.stringValue = online ? "当前有 \(data["running_count"] as? Int ?? 0) 款 AI 运行。保存后，新连接会使用新节点；正在进行的请求可能沿用原连接。" : "界面与设置均可离线使用。代理未连接时，可保存设置，连接恢复后再修复接管。"
        let appGroups = data["app_groups"] as? [String:String] ?? [:], nodes = data["app_nodes"] as? [String:String] ?? [:]
        let defaultGroup = data["default_group"] as? String ?? "auto"
        for row in rows {
            row.group.removeAllItems();item(row.group,title:"沿用默认 · \(defaultGroup)",value:"")
            for group in groups.keys.sorted() { item(row.group,title:group,value:group) }
            let target = appGroups[row.key] ?? ""
            if !target.isEmpty && groups[target] == nil { item(row.group,title:target+"（待连接确认）",value:target) }
            select(row.group,value:target);populateNodes(row,selected:nodes[row.key] ?? "")
        }
        let plugin = data["plugin"] as? String ?? ""
        capsule.stringValue = "\(plugin.isEmpty ? "尚未安装" : "v"+plugin) · \(data["capsule_ready"] as? Bool == true ? "单图标启动已就绪" : "启动支持待检查") · 软件更新与中文交给官方"
        if data["pending"] as? Bool == true { message.stringValue = "有已保存但待应用的设置。连接代理后，点“修复自动接管”。" }
        else if !online { message.stringValue = data["message"] as? String ?? "代理未连接" }
    }
    @objc func groupChanged(_ sender: NSPopUpButton) { dirty = true;populateNodes(rows[sender.tag],selected:"");message.stringValue = "分流设置已修改。点击“保存并应用”后生效。" }
    @objc func nodeChanged(_ sender: NSPopUpButton) { dirty = true;message.stringValue = "节点已修改。点击“保存并应用”后生效。" }
    @objc func refresh() { if dirty { message.stringValue = "有尚未保存的修改，请先保存；刷新不会覆盖你的选择。";return };request("status",timeout:35) { data in if let data = data { self.render(data) } } }
    @objc func save() {
        var groupValues: [String:String] = [:],nodeValues: [String:String] = [:]
        for row in rows { groupValues[row.key] = selected(row.group);nodeValues[row.key] = selected(row.node) }
        request("save",payload:["groups":groupValues,"nodes":nodeValues]) { data in if data != nil { self.dirty = false;self.refresh() } }
    }
    @objc func repair() { if dirty { message.stringValue = "请先保存分流设置，再修复自动接管。";return };request("repair") { data in if data != nil { self.refresh() } } }
    @objc func repairCapsule() { request("capsule_repair",timeout:360) { data in if data != nil && !self.dirty { self.refresh() } } }
    @objc func updateCapsule() { request("capsule_update",timeout:360) { data in if data != nil && !self.dirty { self.refresh() } } }
    @objc func openProxy() { let path = latest["proxy_app"] as? String ?? "/Applications/Clash Party.app";NSWorkspace.shared.open(URL(fileURLWithPath:path)) }
    @objc func openLog() { NSWorkspace.shared.open(runtimeRoot.appendingPathComponent("companion.log")) }
}
if CommandLine.arguments.count == 3 && CommandLine.arguments[1] == "--write-icon" {
    let image = NSImage(size:NSSize(width:1024,height:1024))
    image.lockFocus()
    NSColor(calibratedRed:0.95,green:0.97,blue:1,alpha:1).setFill()
    NSBezierPath(roundedRect:NSRect(x:0,y:0,width:1024,height:1024),xRadius:222,yRadius:222).fill()
    let center = NSPoint(x:512,y:512)
    for (point,color) in [(NSPoint(x:260,y:700),NSColor.systemTeal),(NSPoint(x:770,y:700),NSColor.systemBlue),(NSPoint(x:512,y:258),NSColor.systemIndigo)] {
        color.withAlphaComponent(0.5).setStroke()
        let path = NSBezierPath();path.move(to:point);path.line(to:center);path.lineWidth=52;path.stroke()
        color.setFill();NSBezierPath(ovalIn:NSRect(x:point.x-88,y:point.y-88,width:176,height:176)).fill()
    }
    NSColor(calibratedRed:0.12,green:0.24,blue:0.44,alpha:1).setFill()
    NSBezierPath(ovalIn:NSRect(x:390,y:390,width:244,height:244)).fill()
    NSColor.white.setFill();NSBezierPath(ovalIn:NSRect(x:472,y:472,width:80,height:80)).fill()
    image.unlockFocus()
    if let tiff=image.tiffRepresentation,let bitmap=NSBitmapImageRep(data:tiff),let png=bitmap.representation(using:.png,properties:[:]) { try png.write(to:URL(fileURLWithPath:CommandLine.arguments[2])) }
    exit(0)
}
let application = NSApplication.shared
let delegate = CompanionApp()
application.delegate = delegate
application.setActivationPolicy(.regular)
application.run()
