// Prints a local HTML file to an A4 PDF with macOS's own WebKit, then prints the page count.
// Used by make_architecture_pdf.py on a Mac with no Chrome, Edge or Python PDF packages.
//   swift research/macos_print_pdf.swift in.html out.pdf
import AppKit
import PDFKit
import WebKit

let args = CommandLine.arguments
guard args.count == 3 else { print("usage: in.html out.pdf"); exit(2) }
let input = URL(fileURLWithPath: args[1]), output = URL(fileURLWithPath: args[2])

final class Printer: NSObject, WKNavigationDelegate {
    let view = WKWebView(frame: NSRect(x: 0, y: 0, width: 794, height: 1123))
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) {
            let info = NSPrintInfo()
            info.paperSize = NSSize(width: 595.28, height: 841.89)  // A4 in points
            for side in ["top", "bottom", "left", "right"] {
                info.setValue(31.2, forKey: side + "Margin")       // 11 mm
            }
            info.horizontalPagination = .fit
            info.verticalPagination = .automatic
            info.jobDisposition = .save
            info.dictionary()[NSPrintInfo.AttributeKey.jobSavingURL] = output
            let op = webView.printOperation(with: info)
            op.showsPrintPanel = false
            op.showsProgressPanel = false
            op.view?.frame = NSRect(x: 0, y: 0, width: 595, height: 842)
            op.runModal(for: NSWindow(), delegate: nil, didRun: nil, contextInfo: nil)
            DispatchQueue.main.asyncAfter(deadline: .now() + 1.5) {
                print(PDFDocument(url: output)?.pageCount ?? 0)
                exit(0)
            }
        }
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.prohibited)
let printer = Printer()
printer.view.navigationDelegate = printer
printer.view.loadFileURL(input, allowingReadAccessTo: input.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 60) { print(0); exit(1) }
app.run()
