import Foundation
import Vision

let data = FileHandle.standardInput.readDataToEndOfFile()
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.recognitionLanguages = ["zh-Hans", "en-US"]
request.usesLanguageCorrection = false
try VNImageRequestHandler(data: data).perform([request])

let lines = (request.results ?? []).compactMap { observation -> [String: Any]? in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    let rectangle = observation.boundingBox
    return [
        "text": candidate.string, "x": rectangle.minX,
        "y": 1 - rectangle.midY, "height": rectangle.height,
    ]
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject: lines))
