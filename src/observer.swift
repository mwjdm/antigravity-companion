import AppKit
import Foundation
let root = URL(fileURLWithPath: CommandLine.arguments[0]).resolvingSymlinksInPath().deletingLastPathComponent()
let configURL = root.appendingPathComponent("config.json")
func settings() -> [String: Any] {
    guard let data = try? Data(contentsOf: configURL),
          let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return [:] }
    return object
}
let apps = ["com.google.GeminiMacOS": "Gemini", "com.google.antigravity": "Antigravity", "com.openai.codex": "ChatGPT", "com.openai.chat": "ChatGPT"]
let queue = DispatchQueue(label: "companion.application-events")
var started = Set<pid_t>()
func dispatch(_ app: NSRunningApplication, event: String) {
    guard let id = app.bundleIdentifier, let name = apps[id] else { return }
    let paths = settings()["paths"] as? [String: String] ?? [:]
    let key = name.lowercased()
    let expected = paths[key] ?? "/Applications/\(name).app"
    guard app.bundleURL?.standardizedFileURL.path == URL(fileURLWithPath: expected).standardizedFileURL.path else { return }
    if event == "started" {
        if started.contains(app.processIdentifier) { return }
        started.insert(app.processIdentifier)
    }
    queue.async {
        let task = Process()
        let python = settings()["python"] as? String ?? "/usr/bin/python3"
        task.executableURL = URL(fileURLWithPath: python)
        task.arguments = [root.appendingPathComponent("worker.py").path, name, event]
        do { try task.run(); task.waitUntilExit() }
        catch { fputs("Companion worker failed: \(error)\n", stderr) }
    }
}
let center = NSWorkspace.shared.notificationCenter
var tokens: [NSObjectProtocol] = []
tokens.append(center.addObserver(forName: NSWorkspace.willLaunchApplicationNotification, object: nil, queue: .main) { note in
    if let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication { dispatch(app, event: "preparing") }
})
tokens.append(center.addObserver(forName: NSWorkspace.didLaunchApplicationNotification, object: nil, queue: .main) { note in
    if let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication { dispatch(app, event: "started") }
})
tokens.append(center.addObserver(forName: NSWorkspace.didTerminateApplicationNotification, object: nil, queue: .main) { note in
    if let app = note.userInfo?[NSWorkspace.applicationUserInfoKey] as? NSRunningApplication {
        started.remove(app.processIdentifier)
        dispatch(app, event: "terminated")
    }
})
for app in NSWorkspace.shared.runningApplications { dispatch(app, event: "started") }
fputs("Antigravity Companion ready\n", stderr)
RunLoop.main.run()
