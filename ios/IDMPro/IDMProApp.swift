import SwiftUI
import WebKit
import AVFoundation

// IDM Pro by Nyiboyz — iOS companion app.
// The download engine runs in the desktop app (Server mode); this
// app connects over the home Wi-Fi with the full responsive UI.
// Personal, non-commercial use only. Copyright (c) 2026 Nyiboyz.

@main
struct IDMProApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
    }
}

struct ContentView: View {
    @AppStorage("serverURL") private var serverURL: String = ""
    @State private var draftURL: String = ""
    @State private var showingScanner = false

    var body: some View {
        Group {
            if let url = URL(string: serverURL), !serverURL.isEmpty {
                WebView(url: url)
                    .ignoresSafeArea(edges: .bottom)
            } else {
                connectView
            }
        }
        .sheet(isPresented: $showingScanner) {
            QRScannerView { code in
                showingScanner = false
                connect(code)
            }
        }
    }

    private var connectView: some View {
        VStack(spacing: 18) {
            Spacer()
            Text("IDM Pro")
                .font(.system(size: 42, weight: .heavy))
            Text("by Nyiboyz")
                .foregroundStyle(.secondary)
            Text("Start IDM Pro on your PC in Server mode, then scan "
                 + "the QR code in Guide → Phone / server mode, or "
                 + "type the Wi-Fi address shown there.")
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)
                .padding(.horizontal)
            TextField("http://192.168.1.10:5000", text: $draftURL)
                .textFieldStyle(.roundedBorder)
                .keyboardType(.URL)
                .autocapitalization(.none)
                .disableAutocorrection(true)
                .padding(.horizontal)
            Button("Connect") { connect(draftURL) }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
            Button("Scan QR code") { showingScanner = true }
                .buttonStyle(.bordered)
                .controlSize(.large)
            Spacer()
            Text("Personal, non-commercial use only")
                .font(.footnote)
                .foregroundStyle(.secondary)
                .padding(.bottom)
        }
        .padding()
    }

    private func connect(_ raw: String) {
        var value = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !value.isEmpty else { return }
        if !value.hasPrefix("http://") && !value.hasPrefix("https://") {
            value = "http://" + value
        }
        serverURL = value
    }
}

struct WebView: UIViewRepresentable {
    let url: URL

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.allowsInlineMediaPlayback = true
        let webView = WKWebView(frame: .zero, configuration: configuration)
        webView.allowsBackForwardNavigationGestures = true
        webView.load(URLRequest(url: url))
        return webView
    }

    func updateUIView(_ webView: WKWebView, context: Context) {
        if webView.url != url {
            webView.load(URLRequest(url: url))
        }
    }
}

struct QRScannerView: UIViewControllerRepresentable {
    let onCode: (String) -> Void

    func makeUIViewController(context: Context) -> QRScannerController {
        let controller = QRScannerController()
        controller.onCode = onCode
        return controller
    }

    func updateUIViewController(
        _ controller: QRScannerController, context: Context
    ) {}
}

final class QRScannerController: UIViewController,
    AVCaptureMetadataOutputObjectsDelegate {

    var onCode: ((String) -> Void)?
    private let session = AVCaptureSession()
    private var didScan = false

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = .black
        guard let device = AVCaptureDevice.default(for: .video),
              let input = try? AVCaptureDeviceInput(device: device),
              session.canAddInput(input) else { return }
        session.addInput(input)
        let output = AVCaptureMetadataOutput()
        guard session.canAddOutput(output) else { return }
        session.addOutput(output)
        output.setMetadataObjectsDelegate(self, queue: .main)
        output.metadataObjectTypes = [.qr]
        let preview = AVCaptureVideoPreviewLayer(session: session)
        preview.videoGravity = .resizeAspectFill
        preview.frame = view.bounds
        view.layer.addSublayer(preview)
        DispatchQueue.global(qos: .userInitiated).async {
            self.session.startRunning()
        }
    }

    override func viewWillDisappear(_ animated: Bool) {
        super.viewWillDisappear(animated)
        if session.isRunning { session.stopRunning() }
    }

    func metadataOutput(
        _ output: AVCaptureMetadataOutput,
        didOutput metadataObjects: [AVMetadataObject],
        from connection: AVCaptureConnection
    ) {
        guard !didScan,
              let object = metadataObjects.first
                as? AVMetadataMachineReadableCodeObject,
              let value = object.stringValue else { return }
        didScan = true
        session.stopRunning()
        onCode?(value)
    }
}
