import AppKit
import Foundation
import Vision

// Reads text from one image with the macOS Vision framework and prints a JSON list of lines.
let args = CommandLine.arguments
guard args.count > 1, let image = NSImage(contentsOfFile: args[1]),
    let cg = image.cgImage(forProposedRect: nil, context: nil, hints: nil)
else {
    FileHandle.standardError.write("cannot open image\n".data(using: .utf8)!)
    exit(2)
}
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = true
try VNImageRequestHandler(cgImage: cg, options: [:]).perform([request])
var out: [[String: Any]] = []
for observation in request.results ?? [] {
    guard let best = observation.topCandidates(1).first else { continue }
    let b = observation.boundingBox
    out.append([
        "text": best.string, "confidence": best.confidence,
        "left": b.minX, "top": 1 - b.maxY, "right": b.maxX, "bottom": 1 - b.minY,
    ])
}
print(String(data: try JSONSerialization.data(withJSONObject: out), encoding: .utf8)!)
