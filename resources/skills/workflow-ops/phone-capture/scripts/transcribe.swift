// transcribe <audio file> <locale>: the file's speech as text on stdout, one finished phrase per line.
// Apple's on-device speech recognition (macOS 26 SpeechTranscriber): no audio or text leaves the Mac.
// capture.py compiles this into output/phone-capture/bin/ once per source version.
import AVFoundation
import Foundation
import Speech

@main struct Transcribe {
    static func main() async {
        let args = CommandLine.arguments
        guard args.count == 3 else {
            FileHandle.standardError.write("usage: transcribe <audio file> <locale>\n".data(using: .utf8)!)
            exit(2)
        }
        do {
            guard let locale = await SpeechTranscriber.supportedLocale(equivalentTo: Locale(identifier: args[2])) else {
                throw NSError(domain: "transcribe", code: 1, userInfo: [NSLocalizedDescriptionKey: "locale \(args[2]) not supported"])
            }
            let transcriber = SpeechTranscriber(locale: locale, preset: .transcription)
            if let install = try await AssetInventory.assetInstallationRequest(supporting: [transcriber]) {
                try await install.downloadAndInstall()   // the language model, once per locale, from Apple
            }
            let analyzer = SpeechAnalyzer(modules: [transcriber])
            let lines = Task { try await transcriber.results.reduce(into: [String]()) { $0.append(String($1.text.characters)) } }
            let file = try AVAudioFile(forReading: URL(fileURLWithPath: args[1]))
            if let end = try await analyzer.analyzeSequence(from: file) {
                try await analyzer.finalizeAndFinish(through: end)
            } else {
                await analyzer.cancelAndFinishNow()
            }
            print(try await lines.value.map { $0.trimmingCharacters(in: .whitespaces) }.joined(separator: "\n"))
        } catch {
            FileHandle.standardError.write("transcribe: \(error.localizedDescription)\n".data(using: .utf8)!)
            exit(1)
        }
    }
}
