// YoRHa Helper calendar watcher: reads the Mac's calendars with EventKit and prints the wallpaper's
// "Calendar entries as text" line (2026-12-03 18:30 Dentist | 2026-12-25 Christmas) on start and again
// every time any calendar changes (EKEventStoreChanged), so the helper always holds a fresh copy.
// Repeating events appear on each date. Exits 3 when calendar access is denied.
import EventKit
import Foundation

let store = EKEventStore()
let skip: Set<String> = ["Siri Suggestions", "Scheduled Reminders"]
let fmtDay = DateFormatter(), fmtTime = DateFormatter()
fmtDay.locale = Locale(identifier: "en_US_POSIX"); fmtDay.dateFormat = "yyyy-MM-dd"
fmtTime.locale = Locale(identifier: "en_US_POSIX"); fmtTime.dateFormat = "HH:mm"
var last = ""

func emit() {
    let cal = Calendar.current
    let start = cal.date(byAdding: .day, value: -1, to: cal.startOfDay(for: Date()))!
    let end = cal.date(byAdding: .day, value: 61, to: start)!
    let cals = store.calendars(for: .event).filter { !skip.contains($0.title) }
    var rows = Set<String>()
    for e in store.events(matching: store.predicateForEvents(withStart: start, end: end, calendars: cals)) {
        let title = (e.title ?? "").replacingOccurrences(of: "[|\\s]+", with: " ", options: .regularExpression)
            .trimmingCharacters(in: .whitespaces)
        let t = String((title.isEmpty ? "(no title)" : title).prefix(60))
        rows.insert(fmtDay.string(from: e.startDate) + (e.isAllDay ? "" : " " + fmtTime.string(from: e.startDate)) + " " + t)
    }
    let line = rows.sorted().prefix(80).joined(separator: " | ")  // the wallpaper keeps at most 80
    if line != last || last.isEmpty {
        last = line
        print(line.isEmpty ? "-" : line)  // "-" = no events (an empty line would look like a read error)
        fflush(stdout)
    }
}

store.requestFullAccessToEvents { ok, _ in
    guard ok else { FileHandle.standardError.write("calendar access denied\n".data(using: .utf8)!); exit(3) }
    DispatchQueue.main.async {
        emit()
        NotificationCenter.default.addObserver(forName: .EKEventStoreChanged, object: store, queue: .main) { _ in emit() }
        // Midnight rolls the 60-day window forward even when nothing changed.
        Timer.scheduledTimer(withTimeInterval: 900, repeats: true) { _ in emit() }
    }
}
RunLoop.main.run()
