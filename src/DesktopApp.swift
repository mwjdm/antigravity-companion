import AppKit
import Foundation

let runtimeRoot = FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Library/Application Support/Antigravity Companion")

final class RouteRow {
    let key: String
    let group = NSButton(title:"",target:nil,action:nil)
    let node = NSButton(title:"",target:nil,action:nil)
    var groupValue = ""
    var nodeValue = ""
    var autoEnabled = false
    var autoNodes: [String] = []
    init(_ key: String) { self.key = key }
}

final class CompanionApp: NSObject, NSApplicationDelegate, NSWindowDelegate {
    var window: NSWindow!
    var settingsView: NSView!
    var picker: NodePicker?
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
        edit.addItem(withTitle:"撤销",action:Selector(("undo:")),keyEquivalent:"z")
        edit.addItem(withTitle:"剪切",action:#selector(NSText.cut(_:)),keyEquivalent:"x")
        edit.addItem(withTitle:"粘贴",action:#selector(NSText.paste(_:)),keyEquivalent:"v")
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
        settingsView = view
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
            row.group.frame = NSRect(x: 218,y: y,width: 250,height: 32); row.group.target = self; row.group.action = #selector(openNodes(_:)); row.group.tag = index;row.group.bezelStyle = .rounded;row.group.alignment = .left;row.group.lineBreakMode = .byTruncatingTail; view.addSubview(row.group)
            row.node.frame = NSRect(x: 482,y: y,width: 390,height: 32); row.node.target = self; row.node.action = #selector(openNodes(_:));row.node.tag=index;row.node.bezelStyle = .rounded;row.node.alignment = .left;row.node.lineBreakMode = .byTruncatingTail; view.addSubview(row.node)
        }
        view.addSubview(label("固定节点或自动候选只用于对应 AI；跟随 Clash 则沿用客户端的节点选择。",NSRect(x: 28,y: 268,width: 844,height: 21),size: 12,color: .secondaryLabelColor))
        line(250)
        view.addSubview(label("Antigravity 胶囊",NSRect(x: 28,y: 212,width: 230,height: 23),size: 15,weight: .semibold))
        capsule.frame = NSRect(x: 28,y: 184,width: 480,height: 23); capsule.font = .systemFont(ofSize: 12);capsule.textColor = .secondaryLabelColor;view.addSubview(capsule)
        _ = button("启动 Anti（含胶囊）",NSRect(x: 518,y: 197,width: 190,height: 36),#selector(launchCapsule))
        _ = button("更新胶囊插件",NSRect(x: 714,y: 197,width: 158,height: 36),#selector(updateCapsule))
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
    func populateNodes(_ row:RouteRow) {
        let fallback=latest["default_group"] as? String ?? "auto"
        let group=row.groupValue.isEmpty ? fallback : row.groupValue
        row.group.title=(row.groupValue.isEmpty ? "默认 · "+fallback : row.groupValue)+"  ›"
        let current=groups[group]?["now"] as? String ?? group
        if row.autoEnabled {
            let selected=(latest["auto_current"] as? [String:String])?[row.key] ?? ""
            row.node.title="自动 · \(row.autoNodes.count) 个候选 · \(selected.isEmpty ? "测速中" : selected)  ›"
        } else { row.node.title=(row.nodeValue.isEmpty ? "跟随代理组 · "+current : row.nodeValue)+"  ›" }
        row.node.toolTip="打开节点页面：搜索、筛选与测速"
    }
    @objc func openNodes(_ sender:NSButton) {
        guard !busy && sender.tag<rows.count else{return}
        picker=NodePicker(owner:self,row:rows[sender.tag]);window.contentView=picker!.view;window.makeFirstResponder(picker!.search)
    }
    func returnToSettings() { window.contentView=settingsView;picker=nil }
    func render(_ data: [String:Any]) {
        latest = data
        let online = data["online"] as? Bool == true, observer = data["observer"] as? Bool == true, active = data["session"] as? Bool == true && data["tun"] as? Bool == true
        core.textColor = active && observer ? .systemTeal : .secondaryLabelColor
        core.stringValue = "\(active ? "● 自动代理已接管" : online ? "● 代理内核已连接" : "○ 代理内核未连接")   ·   \(observer ? "后台自动运行" : "后台未运行")"
        detail.stringValue = online ? "当前有 \(data["running_count"] as? Int ?? 0) 款 AI 运行。保存后，新连接会使用新节点；正在进行的请求可能沿用原连接。" : "界面与设置均可离线使用。代理未连接时，可保存设置，连接恢复后再修复接管。"
        let appGroups = data["app_groups"] as? [String:String] ?? [:], nodes = data["app_nodes"] as? [String:String] ?? [:]
        let automatic=data["app_auto"] as? [String:[String:Any]] ?? [:]
        for row in rows {
            let record=automatic[row.key] ?? [:]
            row.autoEnabled=record["enabled"] as? Bool == true;row.autoNodes=record["nodes"] as? [String] ?? []
            row.groupValue=appGroups[row.key] ?? "";row.nodeValue=nodes[row.key] ?? "";populateNodes(row)
        }
        let plugin = data["plugin"] as? String ?? ""
        capsule.stringValue = "\(plugin.isEmpty ? "尚未安装" : "v"+plugin) · \(data["capsule_ready"] as? Bool == true ? "胶囊启动已就绪" : "请从左侧按钮启动以启用胶囊") · 软件更新与中文交给官方"
        if data["pending"] as? Bool == true { message.stringValue = "有已保存但待应用的设置。连接代理后，点“修复自动接管”。" }
        else if !online { message.stringValue = data["message"] as? String ?? "代理未连接" }
    }
    @objc func refresh() { if picker != nil { return };if dirty { message.stringValue = "有尚未保存的修改，请先保存；刷新不会覆盖你的选择。";return };request("status",timeout:35) { data in if let data=data { self.render(data) } } }
    @objc func save() {
        var groupValues: [String:String] = [:],nodeValues: [String:String] = [:],autoValues:[String:[String:Any]] = [:]
        for row in rows { groupValues[row.key] = row.groupValue;nodeValues[row.key] = row.autoEnabled ? "" : row.nodeValue;autoValues[row.key] = ["enabled":row.autoEnabled,"nodes":row.autoNodes] }
        request("save",payload:["groups":groupValues,"nodes":nodeValues,"auto":autoValues]) { data in if data != nil { self.dirty = false;self.refresh() } }
    }
    @objc func repair() { if dirty { message.stringValue = "请先保存分流设置，再修复自动接管。";return };request("repair") { data in if data != nil { self.refresh() } } }
    @objc func launchCapsule() { request("capsule_launch",timeout:360) { data in if data != nil && !self.dirty { self.refresh() } } }
    @objc func updateCapsule() { request("capsule_update",timeout:360) { data in if data != nil && !self.dirty { self.refresh() } } }
    @objc func openProxy() { let path = latest["proxy_app"] as? String ?? "/Applications/Clash Party.app";NSWorkspace.shared.open(URL(fileURLWithPath:path)) }
    @objc func openLog() { NSWorkspace.shared.open(runtimeRoot.appendingPathComponent("companion.log")) }
}
final class FlippedCanvas: NSView { override var isFlipped: Bool { true } }

final class NodePicker: NSObject, NSSearchFieldDelegate {
    unowned let owner: CompanionApp
    let row: RouteRow
    let view = NSView(frame: NSRect(x:0,y:0,width:900,height:722))
    let sidebar = NSScrollView(frame:NSRect(x:24,y:110,width:184,height:452))
    let scroll = NSScrollView(frame:NSRect(x:224,y:110,width:652,height:410))
    let search = NSSearchField(frame:NSRect(x:228,y:579,width:414,height:30))
    let region = NSSegmentedControl(labels:["全部","香港","台湾","日本","新加坡","美国","其他"],trackingMode:.selectOne,target:nil,action:nil)
    let sort = NSButton(checkboxWithTitle:"延迟优先",target:nil,action:nil)
    let test = NSButton(title:"测当前筛选",target:nil,action:nil)
    let apply = NSButton(title:"保存并应用",target:nil,action:nil)
    let autoToggle = NSButton(checkboxWithTitle:"自动选择（多选候选）",target:nil,action:nil)
    let selectFiltered = NSButton(title:"选中筛选",target:nil,action:nil)
    let summary = NSTextField(wrappingLabelWithString:"")
    var chosenGroup: String
    var chosenNode: String
    var automatic:Bool
    var candidates:Set<String>
    var measurements: [String:[String:Any]]
    var visible: [String] = []
    var testing = false
    var stopping = false
    var testingNames = Set<String>()
    var groupButtons: [NSButton] = []
    var groupNames: [String] = []
    var lastTestText = "复用 Clash 内核最近的延迟记录 · ms 为延迟，不是下载速度"

    init(owner:CompanionApp,row:RouteRow) {
        self.owner=owner;self.row=row;chosenGroup=row.groupValue;chosenNode=row.nodeValue;automatic=row.autoEnabled;candidates=Set(row.autoNodes)
        measurements=owner.latest["measurements"] as? [String:[String:Any]] ?? [:]
        super.init()
        candidates.formIntersection(Set(allNodes))
        view.wantsLayer=true;view.layer?.backgroundColor=NSColor.windowBackgroundColor.cgColor
        let back=NSButton(title:"‹ 返回设置",target:self,action:#selector(back));back.bezelStyle = .rounded;back.frame=NSRect(x:22,y:672,width:120,height:30);view.addSubview(back)
        let reload=NSButton(title:"刷新列表",target:self,action:#selector(refreshList));reload.bezelStyle = .rounded;reload.frame=NSRect(x:754,y:672,width:122,height:30);view.addSubview(reload)
        let names=["antigravity":"Antigravity","gemini":"Gemini","chatgpt":"ChatGPT"]
        view.addSubview(owner.label("\(names[row.key] ?? row.key) · 选择节点",NSRect(x:28,y:627,width:844,height:37),size:26,weight:.semibold))
        view.addSubview(owner.label("跟随 Clash 时不启用自动模式。开启后至少多选 2 个候选，只在候选中择优切换。",NSRect(x:28,y:603,width:844,height:20),size:12,color:.secondaryLabelColor))
        view.addSubview(owner.label("代理组",NSRect(x:28,y:579,width:180,height:22),size:12,weight:.medium))
        autoToggle.frame=NSRect(x:526,y:633,width:346,height:28);autoToggle.target=self;autoToggle.action=#selector(toggleAutomatic);autoToggle.toolTip="先选择一个节点后启用；跟随 Clash 时禁用。核心每 30 秒检测候选，前台退出后继续切换。";view.addSubview(autoToggle)
        selectFiltered.frame=NSRect(x:650,y:577,width:110,height:34);selectFiltered.target=self;selectFiltered.action=#selector(selectVisible);selectFiltered.bezelStyle = .rounded;view.addSubview(selectFiltered)
        search.placeholderString="搜索名称、国家或地区";search.delegate=self;view.addSubview(search)
        test.target=self;test.action=#selector(testVisible);test.bezelStyle = .rounded;test.frame=NSRect(x:650,y:577,width:226,height:34);view.addSubview(test)
        region.frame=NSRect(x:228,y:535,width:468,height:28);region.selectedSegment=0;region.target=self;region.action=#selector(filtersChanged);view.addSubview(region)
        sort.frame=NSRect(x:720,y:536,width:152,height:26);sort.target=self;sort.action=#selector(filtersChanged);view.addSubview(sort)
        sidebar.hasVerticalScroller=true;sidebar.borderType = .noBorder;sidebar.drawsBackground=false;view.addSubview(sidebar)
        scroll.hasVerticalScroller=true;scroll.borderType = .noBorder;scroll.drawsBackground=false;view.addSubview(scroll)
        let line=NSBox(frame:NSRect(x:28,y:97,width:844,height:1));line.boxType = .separator;view.addSubview(line)
        summary.frame=NSRect(x:28,y:32,width:650,height:57);summary.font = .systemFont(ofSize:11);summary.maximumNumberOfLines=3;view.addSubview(summary)
        apply.frame=NSRect(x:702,y:42,width:170,height:36);apply.target=self;apply.action=#selector(confirm);apply.bezelStyle = .rounded;apply.bezelColor = .controlAccentColor;view.addSubview(apply)
        buildGroups();render()
    }
    var resolvedGroup: String { chosenGroup.isEmpty ? owner.latest["default_group"] as? String ?? "" : chosenGroup }
    var allNodes: [String] { owner.groups[resolvedGroup]?["nodes"] as? [String] ?? [] }
    func buildGroups() {
        let canvas=FlippedCanvas(frame:NSRect(x:0,y:0,width:180,height:max(452,(owner.groups.count+1)*36)))
        groupNames=[""]+owner.groups.keys.sorted();groupButtons=[]
        for (index,name) in groupNames.enumerated() {
            let button=NSButton(title:name.isEmpty ? "沿用默认" : name,target:self,action:#selector(changeGroup(_:)))
            button.frame=NSRect(x:2,y:index*36,width:172,height:32);button.bezelStyle = .rounded;button.alignment = .left;button.font = .systemFont(ofSize:12);button.lineBreakMode = .byTruncatingTail;button.toolTip=name.isEmpty ? "沿用默认 · \(resolvedGroup)" : name;button.tag=index
            button.contentTintColor=name==chosenGroup ? .controlAccentColor : .secondaryLabelColor;button.isEnabled = !testing;groupButtons.append(button);canvas.addSubview(button)
        }
        sidebar.documentView=canvas
    }
    func controlTextDidChange(_ notification:Notification) { render() }
    @objc func filtersChanged() { render() }
    @objc func changeGroup(_ sender:NSButton) {
        if testing { return }
        chosenGroup=groupNames[sender.tag];chosenNode="";automatic=false;candidates=[];lastTestText="复用 Clash 内核最近的延迟记录 · ms 为延迟，不是下载速度"
        for (index,button) in groupButtons.enumerated() { button.contentTintColor=groupNames[index]==chosenGroup ? .controlAccentColor : .secondaryLabelColor }
        render()
    }
    func filteredNodes() -> [String] {
        let text=search.stringValue.trimmingCharacters(in:.whitespacesAndNewlines)
        let regions=["香港","台湾","日本","新加坡","美国"]
        var nodes=allNodes.filter { name in
            let match=text.isEmpty || name.localizedCaseInsensitiveContains(text)
            let selected=region.selectedSegment
            let inRegion=selected==0 || (selected>=1 && selected<=5 ? name.contains(regions[selected-1]) : !regions.contains(where:{name.contains($0)}))
            return match && inRegion
        }
        if sort.state == .on {
            let order=Dictionary(uniqueKeysWithValues:nodes.enumerated().map{($0.element,$0.offset)})
            nodes.sort { a,b in
                let ad=measurements[a]?["delay"] as? Int ?? 0,bd=measurements[b]?["delay"] as? Int ?? 0
                let av=ad>0 ? ad : Int.max,bv=bd>0 ? bd : Int.max
                return av==bv ? (order[a] ?? 0)<(order[b] ?? 0) : av<bv
            }
        }
        return nodes
    }
    func render() {
        visible=filteredNodes()
        let origin=scroll.contentView.bounds.origin
        let names=[""]+visible
        let height=max(410,((names.count+1)/2)*88)
        let canvas=FlippedCanvas(frame:NSRect(x:0,y:0,width:634,height:height))
        for (index,name) in names.enumerated() {
            let card=NSView(frame:NSRect(x:(index%2)*318+4,y:(index/2)*88+4,width:306,height:76))
            let selected=automatic ? !name.isEmpty && candidates.contains(name) : chosenNode==name
            card.wantsLayer=true;card.layer?.cornerRadius=9;card.layer?.borderWidth=selected ? 1.5 : 0.6
            card.layer?.borderColor=(selected ? NSColor.controlAccentColor : NSColor.separatorColor).cgColor
            card.layer?.backgroundColor=(selected ? NSColor.controlAccentColor.withAlphaComponent(0.07) : NSColor.controlBackgroundColor).cgColor
            let title=name.isEmpty ? "跟随代理组当前选择" : name
            let choose=NSButton(title:(automatic && !name.isEmpty ? "" : selected ? "✓ " : "")+title,target:self,action:#selector(chooseNode(_:)))
            if automatic && !name.isEmpty { choose.setButtonType(.switch);choose.state=selected ? .on : .off;choose.isEnabled = !isBuiltin(name) }
            choose.frame=NSRect(x:10,y:39,width:286,height:28);choose.isBordered=false;choose.alignment = .left;choose.font = .systemFont(ofSize:13,weight:.medium);choose.lineBreakMode = .byTruncatingTail;choose.toolTip=title;choose.tag=index;card.addSubview(choose)
            var text="尚未测速";var color=NSColor.secondaryLabelColor
            if name.isEmpty { text=owner.groups[resolvedGroup]?["now"] as? String ?? resolvedGroup }
            else if testingNames.contains(name) { text="测速中…" }
            else if let record=measurements[name],let delay=record["delay"] as? Int {
                text=delay>0 ? "\(delay) ms" : "超时 / 不可用"
                color=delay<=0 ? .systemRed : delay<300 ? .systemTeal : delay<700 ? .systemOrange : .secondaryLabelColor
            }
            let latency=owner.label(text,NSRect(x:14,y:14,width:210,height:20),size:11,color:color)
            latency.toolTip=measurements[name]?["tested_at"] as? String;card.addSubview(latency)
            if !name.isEmpty {
                let single=NSButton(title:"测速",target:self,action:#selector(testOne(_:)));single.frame=NSRect(x:234,y:8,width:65,height:28);single.bezelStyle = .rounded;single.font = .systemFont(ofSize:11);single.tag=index;single.isEnabled = !testing;single.toolTip="测试 \(name)";card.addSubview(single)
            }
            canvas.addSubview(card)
        }
        if visible.isEmpty {
            canvas.addSubview(owner.label("没有符合筛选条件的节点",NSRect(x:18,y:105,width:590,height:28),size:14,color:.secondaryLabelColor))
        }
        scroll.documentView=canvas
        scroll.contentView.scroll(to:NSPoint(x:0,y:min(origin.y,CGFloat(max(0,height-410)))));scroll.reflectScrolledClipView(scroll.contentView)
        let selectedText=automatic ? "自动选择 · 已选 \(candidates.count) 个候选 · 每 30 秒检测" : "已选：\(chosenNode.isEmpty ? "跟随代理组" : chosenNode)"
        summary.stringValue="显示 \(visible.count) / \(allNodes.count) 个节点 · \(selectedText)\n\(lastTestText)"
        test.title=testing ? "停止测速" : automatic ? "测候选（\(candidates.count)）" : "测当前筛选（\(visible.count)）"
        selectFiltered.isHidden = !automatic;selectFiltered.isEnabled = !testing
        test.frame=automatic ? NSRect(x:762,y:577,width:114,height:34) : NSRect(x:650,y:577,width:226,height:34)
        autoToggle.state=automatic ? .on : .off
        autoToggle.isEnabled = !testing && (automatic || (!chosenNode.isEmpty && !isBuiltin(chosenNode)))
        apply.isEnabled = !testing && !owner.busy && (!automatic || candidates.count>=2)
        for button in groupButtons { button.isEnabled = !testing }
    }
    func isBuiltin(_ name:String) -> Bool { ["DIRECT","REJECT","REJECT-DROP","COMPATIBLE","PASS"].contains(name.uppercased()) }
    @objc func toggleAutomatic() {
        if testing { return }
        automatic=autoToggle.state == .on
        if automatic { if !chosenNode.isEmpty && !isBuiltin(chosenNode) { candidates.insert(chosenNode) };chosenNode="";lastTestText="请多选至少 2 个候选；内核持续测速，断线后只在候选中切换。" }
        else { chosenNode=allNodes.first(where:{candidates.contains($0)}) ?? "" }
        render()
    }
    @objc func selectVisible() { guard automatic && !testing else{return};candidates.formUnion(visible.filter{!isBuiltin($0)});render() }
    @objc func chooseNode(_ sender:NSButton) {
        let names=[""]+visible;guard sender.tag<names.count else{return};let name=names[sender.tag]
        if name.isEmpty { automatic=false;candidates=[];chosenNode="" }
        else if automatic { guard !isBuiltin(name) else{return};if candidates.contains(name) { candidates.remove(name) } else { candidates.insert(name) } }
        else { chosenNode=name }
        render()
    }
    @objc func testOne(_ sender:NSButton) { guard !testing && sender.tag>0 && sender.tag<=visible.count else{return};startTests([visible[sender.tag-1]]) }
    @objc func testVisible() {
        if testing { stopping=true;lastTestText="正在停止；本批请求结束后停止测速。";render();return }
        startTests(automatic ? allNodes.filter{candidates.contains($0)} : visible)
    }
    func startTests(_ names:[String]) {
        guard !owner.busy && !names.isEmpty else{return}
        testing=true;stopping=false;runBatch(names,offset:0)
    }
    func runBatch(_ names:[String],offset:Int) {
        guard owner.picker === self else { testing=false;return }
        if stopping || offset>=names.count { testing=false;testingNames=[];lastTestText=stopping ? "已停止测速，保留已完成的结果。" : "测速完成 · 复用 Clash 内核 · 延迟不代表下载速度";render();return }
        let end=min(offset+12,names.count),chunk=Array(names[offset..<end]);testingNames=Set(chunk)
        lastTestText="正在测速 \(offset+1)–\(end) / \(names.count) · 不更改任何节点选择";render()
        owner.request("delay",payload:["group":resolvedGroup,"nodes":chunk],timeout:40) { result in
            guard self.owner.picker === self else { self.testing=false;return }
            if let result=result {
                let incoming=result["measurements"] as? [String:[String:Any]] ?? [:]
                self.measurements.merge(incoming,uniquingKeysWith:{$1})
                self.runBatch(names,offset:end)
            } else { self.testing=false;self.testingNames=[];self.lastTestText="测速未完成，请检查代理内核连接后重试。";self.render() }
        }
    }
    @objc func refreshList() {
        guard !testing && !owner.busy else{return}
        owner.request("status",timeout:35) { data in
            guard self.owner.picker === self else{return}
            if let data=data { self.owner.latest=data;self.measurements.merge(data["measurements"] as? [String:[String:Any]] ?? [:],uniquingKeysWith:{$1});self.candidates.formIntersection(Set(self.allNodes));self.buildGroups();self.lastTestText="节点列表已刷新 · 复用 Clash 内核最近的延迟记录";self.render() }
        }
    }
    @objc func back() { stopping=true;owner.latest["measurements"]=measurements;owner.returnToSettings() }
    @objc func confirm() {
        guard !testing && !owner.busy && (!automatic || candidates.count>=2) else{return}
        row.groupValue=chosenGroup;row.nodeValue=automatic ? "" : chosenNode;row.autoEnabled=automatic;row.autoNodes=automatic ? allNodes.filter{candidates.contains($0)} : [];owner.dirty=true;owner.populateNodes(row)
        owner.returnToSettings();owner.save()
    }
}

if CommandLine.arguments.contains("--self-test-auto-ui") {
    _ = NSApplication.shared
    let app=CompanionApp()
    app.latest=["default_group":"PROXY","groups":["PROXY":["now":"A","nodes":["A","B"]]],"measurements":[:]]
    let row=RouteRow("chatgpt");row.nodeValue="A"
    let page=NodePicker(owner:app,row:row);app.picker=page
    precondition(page.autoToggle.isEnabled)
    page.autoToggle.state = .on;page.toggleAutomatic()
    precondition(page.automatic && page.candidates==Set(["A"]) && !page.apply.isEnabled)
    let choice=NSButton();choice.tag=2;page.chooseNode(choice)
    precondition(page.candidates==Set(["A","B"]) && page.apply.isEnabled)
    precondition(row.nodeValue=="A" && !row.autoEnabled)
    choice.tag=0;page.chooseNode(choice)
    precondition(!page.automatic && page.candidates.isEmpty && page.chosenNode.isEmpty && !page.autoToggle.isEnabled)
    let other=RouteRow("antigravity");let independent=NodePicker(owner:app,row:other)
    precondition(!independent.autoToggle.isEnabled && !other.autoEnabled && other.autoNodes.isEmpty)
    print("Native UI state checks passed: independent pools, multiselect, minimum two, follow disables auto")
    exit(0)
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
