// phone-play-watch <spool dir> [<ask spool dir> [<work spool dir>]]: the only reader of ~/Library/Messages/chat.db,
// for scripts/phone_play.py and the phone-ask and work-queue skills. Full Disk Access goes to this binary, and a child would inherit it,
// so it starts no process at all: a text that looks like a play or stop command is written to
// <spool dir>/<rowid>.cmd, and launchd's separate job com.cbrain.phone-play-handle (no Full Disk Access) acts on it.
// A text starting with "Ask:" goes to <ask spool dir>/<rowid>.ask as {rowid, age, text, cut}, for com.cbrain.phone-ask.
// For the work queue (com.cbrain.work-intake): a text starting with "Todo:", "T12", "ok T12", "drop T12" or "prio T12 1"
// goes to <work spool dir>/<rowid>.work as {rowid, age, kind: text, text, cut}; a voice message (any audio attachment)
// is copied there as <rowid>.<ext> first (only this binary may read Messages' attachments), then <rowid>.work says
// {rowid, age, kind: audio, audio}. An attachment not yet downloaded is tried again for 10 minutes.
// Every 3 s it reads new iMessages in your 1:1 thread with yourself (~/.config/cbrain/imessage-to). Skipped: SMS (a
// sender can be faked), the Mac's own "Jarvis:" answers, the second copy of a self-text, commands older than 5
// minutes (sent while the Mac slept) and anything else. Prompts up to 7 days old are queued, and phone-ask refuses
// one older than 12 hours with a reply. At start it re-queues the prompts of the last 12 hours, so a restart loses none;
// phone-ask skips the ones it already saw. Texts are never logged.
// Test only: PHONE_PLAY_DB and PHONE_PLAY_HANDLE replace the database and handle, PHONE_PLAY_ONCE=1 reads
// everything already there once and exits.
import Foundation
import SQLite3

let env = ProcessInfo.processInfo.environment
let home = FileManager.default.homeDirectoryForCurrentUser.path
let dbPath = env["PHONE_PLAY_DB"] ?? home + "/Library/Messages/chat.db"
let handleFile = home + "/.config/cbrain/imessage-to"
let maxAge = 300.0, dupWindow = 15.0, poll: UInt32 = 3
let askMaxAge = 12 * 3600.0, askSpoolChars = 8000   // longer texts are cut and flagged; phone-ask refuses them
let askLiveMaxAge = 7 * 86400.0   // older: history an iCloud re-sync brings back, dropped without a reply
let audioMaxBytes = 50_000_000, audioWait = 600.0
let query = """
    SELECT m.ROWID, m.text, m.attributedBody, m.date,
      (SELECT a.filename FROM message_attachment_join x JOIN attachment a ON a.ROWID = x.attachment_id
       WHERE x.message_id = m.ROWID AND (m.is_audio_message = 1 OR a.mime_type LIKE 'audio/%'
             OR a.uti = 'com.apple.coreaudio-format') LIMIT 1)
    FROM message m
    JOIN chat_message_join j ON j.message_id = m.ROWID JOIN chat c ON c.ROWID = j.chat_id
    WHERE c.chat_identifier = ? AND c.style = 45 AND m.service = 'iMessage' AND m.ROWID > ? AND m.item_type = 0
    ORDER BY m.ROWID
    """

func log(_ s: String) { print(s); fflush(stdout) }

/// Newer macOS leaves `text` empty and keeps it in the attributedBody typedstream, after "NSString" + 5 header bytes.
func body(_ text: String?, _ blob: [UInt8]) -> String {
    if let t = text, !t.isEmpty { return t }
    let tag = Array("NSString".utf8)
    guard blob.count > tag.count, let i = (0...(blob.count - tag.count)).first(where: { Array(blob[$0..<$0 + tag.count]) == tag })
    else { return "" }
    var p = i + tag.count + 5
    guard p < blob.count else { return "" }
    var n = Int(blob[p]); p += 1
    if n == 0x81, p + 2 <= blob.count { n = Int(blob[p]) | Int(blob[p + 1]) << 8; p += 2 }
    else if n == 0x82, p + 4 <= blob.count {
        n = Int(blob[p]) | Int(blob[p + 1]) << 8 | Int(blob[p + 2]) << 16 | Int(blob[p + 3]) << 24; p += 4
    }
    return String(decoding: blob[p..<min(p + n, blob.count)], as: UTF8.self)
}

/// Seconds since the message was sent. chat.db counts from 2001-01-01, in nanoseconds on current macOS.
func age(_ date: Int64) -> Double {
    let secs = date > 1_000_000_000_000 ? Double(date) / 1e9 : Double(date)
    return Date().timeIntervalSinceReferenceDate - secs
}

/// (rowid, text, age in seconds, audio attachment path or nil)
func rows(_ handle: String, after: Int64) throws -> [(Int64, String, Double, String?)] {
    var db: OpaquePointer?
    defer { sqlite3_close(db) }
    guard sqlite3_open_v2("file:\(dbPath)?mode=ro", &db, SQLITE_OPEN_READONLY | SQLITE_OPEN_URI, nil) == SQLITE_OK
    else { throw NSError(domain: String(cString: sqlite3_errmsg(db)), code: 1) }
    var st: OpaquePointer?
    defer { sqlite3_finalize(st) }
    guard sqlite3_prepare_v2(db, query, -1, &st, nil) == SQLITE_OK
    else { throw NSError(domain: String(cString: sqlite3_errmsg(db)), code: 2) }
    let transient = unsafeBitCast(-1, to: sqlite3_destructor_type.self)
    sqlite3_bind_text(st, 1, handle, -1, transient)
    sqlite3_bind_int64(st, 2, after)
    var out: [(Int64, String, Double, String?)] = []
    while sqlite3_step(st) == SQLITE_ROW {
        let text = sqlite3_column_text(st, 1).map { String(cString: $0) }
        var blob: [UInt8] = []
        if let b = sqlite3_column_blob(st, 2) {
            blob = Array(UnsafeBufferPointer(start: b.assumingMemoryBound(to: UInt8.self), count: Int(sqlite3_column_bytes(st, 2))))
        }
        let t = body(text, blob).replacingOccurrences(of: "\u{FFFC}", with: "").trimmingCharacters(in: .whitespacesAndNewlines)
        let audio = sqlite3_column_text(st, 4).map { String(cString: $0) }
            .map { $0.hasPrefix("~/") ? home + $0.dropFirst() : $0 }
        out.append((sqlite3_column_int64(st, 0), t, age(sqlite3_column_int64(st, 3)), audio))
    }
    return out
}

/// Only command-shaped texts reach the disk; phone_play.py parses them exactly.
func isCommand(_ text: String) -> Bool {
    let t = text.lowercased()
    return t.count <= 60 && t.range(of: "^([0-9]|(stop|stopp|pause|play|listen to|spiel|spiele)( .*)?)[.!]*$",
                                    options: .regularExpression) != nil
}

func isPrompt(_ text: String) -> Bool {
    text.range(of: "^ask:\\s*\\S", options: [.regularExpression, .caseInsensitive]) != nil
}

func isWork(_ text: String) -> Bool {
    text.range(of: "^(todo:\\s*\\S|t[0-9]{1,5}\\b|(ok|drop)\\s+t[0-9]{1,5}[.!]*$|prio\\s+t[0-9]{1,5}\\s+[123][.!]*$)",
               options: [.regularExpression, .caseInsensitive]) != nil
}

func spool(_ dir: String, _ rowid: Int64, _ data: Data, _ ext: String) {
    let tmp = URL(fileURLWithPath: "\(dir)/.\(rowid).tmp"), dst = URL(fileURLWithPath: "\(dir)/\(rowid).\(ext)")
    guard !FileManager.default.fileExists(atPath: dst.path) else { return }
    do {
        try data.write(to: tmp)
        try FileManager.default.moveItem(at: tmp, to: dst)
    } catch { log("spool failed: \(error.localizedDescription)") }
}

func spoolPrompt(_ dir: String, _ rowid: Int64, _ text: String, _ secs: Double) {
    let item: [String: Any] = ["rowid": rowid, "age": Int(secs), "text": String(text.prefix(askSpoolChars)),
                               "cut": text.count > askSpoolChars]
    guard let data = try? JSONSerialization.data(withJSONObject: item) else { return log("spool failed: json") }
    spool(dir, rowid, data, "ask")
}

func spoolWork(_ dir: String, _ rowid: Int64, _ item: [String: Any]) {
    var item = item
    item["rowid"] = rowid
    guard let data = try? JSONSerialization.data(withJSONObject: item) else { return log("spool failed: json") }
    spool(dir, rowid, data, "work")
}

/// true when the voice message was queued or will never be (too big, unreadable); false while it is still downloading.
func spoolAudio(_ dir: String, _ rowid: Int64, _ path: String, _ secs: Double) -> Bool {
    let fm = FileManager.default
    guard let size = (try? fm.attributesOfItem(atPath: path))?[.size] as? Int, size > 0 else { return false }
    guard size <= audioMaxBytes else { log("skipped a voice message over \(audioMaxBytes / 1_000_000) MB"); return true }
    let ext = String(URL(fileURLWithPath: path).pathExtension.lowercased().filter { $0.isLetter || $0.isNumber }.prefix(5))
    let name = "\(rowid).\(ext.isEmpty ? "caf" : ext)", tmp = "\(dir)/.\(rowid).audio.tmp"
    do {
        if !fm.fileExists(atPath: "\(dir)/\(name)") {
            try? fm.removeItem(atPath: tmp)
            try fm.copyItem(atPath: path, toPath: tmp)
            try fm.moveItem(atPath: tmp, toPath: "\(dir)/\(name)")
        }
    } catch { log("voice message not copied: \(error.localizedDescription)"); return true }
    spoolWork(dir, rowid, ["age": Int(secs), "kind": "audio", "audio": name])
    return true
}

@main
struct Watch {
    static func main() {
        let args = CommandLine.arguments
        guard (2...4).contains(args.count) else {
            log("usage: phone-play-watch <spool dir> [<ask spool dir> [<work spool dir>]]"); exit(2)
        }
        let dir = args[1], askDir: String? = args.count >= 3 ? args[2] : nil, workDir: String? = args.count == 4 ? args[3] : nil
        for d in [dir, askDir, workDir].compactMap({ $0 }) {
            try? FileManager.default.createDirectory(atPath: d, withIntermediateDirectories: true)
        }
        let handle = env["PHONE_PLAY_HANDLE"]
            ?? (try? String(contentsOfFile: handleFile, encoding: .utf8))?.trimmingCharacters(in: .whitespacesAndNewlines) ?? ""
        guard !handle.isEmpty else { log("off: no handle in \(handleFile)"); sleep(3600); exit(1) }
        let once = env["PHONE_PLAY_ONCE"] == "1"
        var last: Int64 = 0, seen: [String: (sent: Date, at: Date)] = [:], failures = 0
        var pending: [Int64: (path: String, secs: Double, since: Date)] = [:]   // voice messages still downloading
        /// The second copy of a self-text arrives within seconds of the first; true for the first.
        /// Compared by send time, so the backlog read at start keeps a same-text retry sent later.
        func fresh(_ text: String, _ secs: Double) -> Bool {
            let sent = Date(timeIntervalSinceNow: -secs)
            if let t = seen[text], abs(sent.timeIntervalSince(t.sent)) < dupWindow { return false }
            seen = seen.filter { Date().timeIntervalSince($0.value.at) < 3600 }
            seen[text] = (sent, Date())
            return true
        }
        func take(_ rowid: Int64, _ text: String, _ secs: Double, _ audio: String?, atStart: Bool) {
            guard !text.hasPrefix("Jarvis:") else { return }
            if let workDir, let audio {   // the work queue drops copies of one recording by content
                guard secs <= askLiveMaxAge else { return }
                if !spoolAudio(workDir, rowid, audio, secs) { pending[rowid] = (audio, secs, Date()) }
                return
            }
            if let workDir, isWork(text) {
                guard secs <= askLiveMaxAge else { return }
                if fresh(text, secs) {
                    spoolWork(workDir, rowid, ["age": Int(secs), "kind": "text", "text": String(text.prefix(askSpoolChars)),
                                               "cut": text.count > askSpoolChars])
                }
                return
            }
            if let askDir, isPrompt(text) {
                guard secs <= askLiveMaxAge else { return }
                if fresh(text, secs) { spoolPrompt(askDir, rowid, text, secs) }   // phone-ask refuses an old one, with a reply
                return
            }
            guard !atStart, isCommand(text) else { return }
            if secs > maxAge { log("skipped a text sent \(Int(secs / 60)) min ago"); return }
            if fresh(text, secs) { spool(dir, rowid, Data(text.utf8), "cmd") }
        }
        do {
            if !once {
                let all = try rows(handle, after: 0)
                last = all.last?.0 ?? 0
                for (rowid, text, secs, audio) in all where secs <= askMaxAge { take(rowid, text, secs, audio, atStart: true) }
            }
        } catch {
            log("off: chat.db not readable (\(error.localizedDescription)); grant this binary Full Disk Access")
            sleep(600); exit(1)   // launchd restarts it; the pause keeps the log from flooding
        }
        log("watching your own thread")
        while true {
            do {
                let new = try rows(handle, after: last)
                failures = 0
                for (rowid, text, secs, audio) in new {
                    last = rowid
                    take(rowid, text, secs, audio, atStart: false)
                }
            } catch {   // keeps `last`, so a text sent meanwhile is still read; a restart would skip it
                failures += 1
                if failures == 1 { log("read failed: \(error.localizedDescription)") }
                if failures >= 100 { log("read failed 100 times in a row; exiting"); exit(1) }
            }
            if let workDir {
                for (rowid, p) in pending {
                    let waited = Date().timeIntervalSince(p.since)
                    if spoolAudio(workDir, rowid, p.path, p.secs + waited) { pending[rowid] = nil }
                    else if waited > audioWait { pending[rowid] = nil; log("a voice message never finished downloading") }
                }
            }
            if once { exit(0) }
            sleep(poll)
        }
    }
}
