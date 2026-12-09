// YoRHa Helper text field for macOS: a borderless field laid exactly over the wallpaper's own title field,
// so typing looks like it happens in the wallpaper (WallpaperMachine sends wallpapers no key presses).
// Args: x y w h viewW viewH fontPx inkRGB paperRGB max text   (CSS px from the page; RGB as "r,g,b")
// Prints the text and exits 0 on Enter or clicking elsewhere; exits 1 on Esc or after 3 minutes.
import AppKit

let a = CommandLine.arguments
if a.count < 12 || [1, 2, 3, 4, 5, 6, 7].contains(where: { Double(a[$0]) == nil }) || Int(a[10]) == nil { exit(2) }
let x = Double(a[1])!, y = Double(a[2])!, w = Double(a[3])!, h = Double(a[4])!
let vw = Double(a[5])!, vh = Double(a[6])!, fpx = Double(a[7])!, maxLen = Int(a[10])!
let start = a[11]

func rgb(_ s: String) -> NSColor {
    let p = s.split(separator: ",").compactMap { Double($0.trimmingCharacters(in: .whitespaces)) }
    return p.count == 3 ? NSColor(srgbRed: p[0] / 255, green: p[1] / 255, blue: p[2] / 255, alpha: 1) : .textColor
}
let ink = rgb(a[8]), paper = rgb(a[9])

// The display showing this wallpaper: the one whose size matches the page's viewport (else the main one).
let screen = NSScreen.screens.first { abs($0.frame.width - vw) < 2 && abs($0.frame.height - vh) < 2 } ?? NSScreen.main!
let sx = screen.frame.width / vw, sy = screen.frame.height / vh
let rect = NSRect(x: screen.frame.minX + x * sx, y: screen.frame.maxY - (y + h) * sy, width: w * sx, height: h * sy)

let fontURL = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
    .appendingPathComponent("fonts/IBMPlexSansThai-Light.ttf")
CTFontManagerRegisterFontsForURL(fontURL as CFURL, .process, nil)
let font = NSFont(name: "IBMPlexSansThai-Light", size: fpx * sy) ?? NSFont.systemFont(ofSize: fpx * sy, weight: .light)

final class Panel: NSPanel { override var canBecomeKey: Bool { true } }

final class Delegate: NSObject, NSApplicationDelegate, NSTextFieldDelegate, NSWindowDelegate {
    let panel = Panel(contentRect: rect, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    let field = NSTextField()
    var done = false

    func finish(_ ok: Bool) {
        if done { return }
        done = true
        if ok { FileHandle.standardOutput.write((String(field.stringValue.prefix(maxLen)) + "\n").data(using: .utf8)!) }
        exit(ok ? 0 : 1)
    }

    func applicationDidFinishLaunching(_ n: Notification) {
        panel.level = .floating
        panel.backgroundColor = paper
        panel.hasShadow = false
        panel.delegate = self
        let box = NSView(frame: NSRect(origin: .zero, size: rect.size))
        box.wantsLayer = true
        box.layer?.borderColor = ink.cgColor
        box.layer?.borderWidth = max(1, sx)
        panel.contentView = box
        let fh = ceil(font.ascender - font.descender + font.leading) + 4
        let pad = 16 * sx
        field.frame = NSRect(x: pad, y: (rect.height - fh) / 2, width: rect.width - pad * 2, height: fh)
        field.stringValue = start
        field.font = font
        field.textColor = ink
        field.backgroundColor = paper
        field.drawsBackground = true
        field.isBordered = false
        field.focusRingType = .none
        field.delegate = self
        field.cell?.usesSingleLineMode = true
        field.cell?.isScrollable = true
        box.addSubview(field)
        NSApp.activate(ignoringOtherApps: true)
        panel.makeKeyAndOrderFront(nil)
        panel.makeFirstResponder(field)
        if let ed = field.currentEditor() {
            ed.selectedRange = NSRange(location: start.utf16.count, length: 0)
            (ed as? NSTextView)?.insertionPointColor = ink
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 180) { self.finish(false) }
        // Self-test: YORHA_INPUT_TEST="text" types it and presses Enter (no keyboard needed).
        if let t = ProcessInfo.processInfo.environment["YORHA_INPUT_TEST"] {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
                self.field.currentEditor()?.insertText(t)
                self.controlTextDidChange(Notification(name: NSControl.textDidChangeNotification))
                _ = self.control(self.field, textView: NSTextView(), doCommandBy: #selector(NSResponder.insertNewline(_:)))
            }
        }
    }

    func controlTextDidChange(_ n: Notification) {
        if field.stringValue.count > maxLen { field.stringValue = String(field.stringValue.prefix(maxLen)) }
    }

    func control(_ c: NSControl, textView: NSTextView, doCommandBy sel: Selector) -> Bool {
        if sel == #selector(NSResponder.insertNewline(_:)) { finish(true); return true }
        if sel == #selector(NSResponder.cancelOperation(_:)) { finish(false); return true }
        return false
    }

    // Clicking anywhere else keeps what was typed, like leaving a normal text field.
    func windowDidResignKey(_ n: Notification) { finish(true) }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let d = Delegate()
app.delegate = d
app.run()
