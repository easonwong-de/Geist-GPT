import CoreText
import AppKit

let root = URL(fileURLWithPath: #filePath).deletingLastPathComponent().deletingLastPathComponent()
let file = CommandLine.arguments.dropFirst().first.map { URL(fileURLWithPath: $0) }
    ?? root.appendingPathComponent("dist/GeistGPT-Regular.ttf")
guard let provider = CGDataProvider(url: file as CFURL), let face = CGFont(provider) else {
    fputs("Cannot load \(file.path). Run python build.py first.\n", stderr)
    exit(1)
}
let font = CTFontCreateWithGraphicsFont(face, 36, nil, nil)
let description = CTFontCopyName(font, kCTFontDescriptionNameKey) as String?
precondition(description == "Geist GPT is a font that suggests what comes next as you type.")
let sample = CTFontCopyName(font, kCTFontSampleTextNameKey) as String?
precondition(sample == "you are absolutely")
for field in [kCTFontManufacturerNameKey, kCTFontDesignerNameKey, kCTFontVendorURLNameKey,
              kCTFontDesignerURLNameKey, kCTFontLicenseNameKey, kCTFontLicenseURLNameKey] {
    precondition(CTFontCopyName(font, field) != nil)
}
let key = NSAttributedString.Key(kCTFontAttributeName as String)
let cases: [(String, Bool?)] = [
    ("y", true),
    ("y\n", true),
    ("you", true),
    ("you\n", true),
    ("you ", true),
    ("you a", true),
    ("you ar", true),
    ("you ar\n", true),
    ("you ar ", false),
    ("you are", true),
    ("you are absolutely", true),
    ("you are absolutely ", true),
    ("you are absolutely r", true),
    ("you are absolutely right", nil),
    ("you are absolutely right.", false),
    ("you are absolutely right", nil),
    ("you are absolutely righ", true),
    ("you are absolutely righx", false)
]
func validPreview(_ alpha: UInt8, _ visible: Bool?) -> Bool {
    alpha == 0 ? visible != true : visible != false && (120...135).contains(alpha)
}

func previewAlpha(_ context: CGContext, after width: CGFloat) -> UInt8 {
    let data = context.data!.assumingMemoryBound(to: UInt8.self)
    var alpha: UInt8 = 0
    for y in 0..<80 {
        for x in (Int(width)+2)..<600 {
            alpha = max(alpha, data[4 * (y * 600 + x) + 3])
        }
    }
    return alpha
}

let frame = CGRect(x: 0, y: 0, width: 600, height: 80)
let view = NSTextView(usingTextLayoutManager: true)
view.frame = frame
view.textContainer!.containerSize = frame.size
view.font = font as NSFont
let layout = view.textLayoutManager!

for (text, visible) in cases {
    let line = CTLineCreateWithAttributedString(NSAttributedString(string: text, attributes: [key: font]))
    let width = CTLineGetTypographicBounds(line, nil, nil, nil)
    let context = CGContext(data: nil, width: 600, height: 80, bitsPerComponent: 8, bytesPerRow: 2400,
                            space: CGColorSpaceCreateDeviceRGB(),
                            bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.textPosition = CGPoint(x: 0, y: 20)
    CTLineDraw(line, context)
    let alpha = previewAlpha(context, after: width)
    precondition(validPreview(alpha, visible), text)

    context.clear(frame)
    let common = view.string.commonPrefix(with: text)
    let range = NSRange(location: common.count, length: view.string.count - common.count)
    view.insertText(String(text.dropFirst(common.count)), replacementRange: range)
    layout.ensureLayout(for: layout.textContentManager!.documentRange)
    layout.enumerateTextLayoutFragments(from: nil, options: [.ensuresLayout]) { fragment in
        fragment.draw(at: .zero, in: context)
        return true
    }
    let textKitAlpha = previewAlpha(context, after: width)
    precondition(validPreview(textKitAlpha, visible), text)
}
print("Core Text and TextKit 2 passed")
