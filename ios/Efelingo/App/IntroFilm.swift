// SPDX-License-Identifier: AGPL-3.0-only
// The opening film of Efelingo (acilis.mp4, the same as on the Android phone and the television), at every start of the
// app; a touch goes on. Near its end the page darkens with the film, as FilmView.kt does.
import AVFoundation
import SwiftUI
import UIKit

struct IntroFilm: View {
    let done: () -> Void
    @State private var dark = false

    static let page = Color(hex: 0xfcfcfb)
    static let desk = Color(hex: 0x39404a)

    var body: some View {
        ZStack {
            (dark ? Self.desk : Self.page).ignoresSafeArea()
            FilmPlayer(darken: {
                withAnimation(.easeInOut(duration: 0.6)) { dark = true }
            }, done: done)
            .ignoresSafeArea()
        }
        .contentShape(Rectangle())
        .onTapGesture(perform: done)
        .accessibilityLabel("Açılış filmi. Geçmek için dokun.")
    }
}

/// The film itself, drawn to fit the screen; tells when it is about to end and when it ended (or could not play).
private struct FilmPlayer: UIViewRepresentable {
    let darken: () -> Void
    let done: () -> Void

    /// The page darkens this long before the film ends.
    private static let getsDark = 1.25

    final class Screen: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        var film: AVPlayerLayer { layer as! AVPlayerLayer }
    }

    final class Coordinator {
        var player: AVPlayer?
        var watch: Any?
        var ends: [NSObjectProtocol] = []
        var darkened = false
        var finished = false
    }

    func makeCoordinator() -> Coordinator { Coordinator() }

    func makeUIView(context: Context) -> Screen {
        let screen = Screen()
        screen.backgroundColor = .clear
        screen.film.videoGravity = .resizeAspect
        guard let url = Bundle.main.url(forResource: "acilis", withExtension: "mp4") else {
            DispatchQueue.main.async(execute: done)
            return screen
        }
        // the film's sound follows the silent switch and leaves other sound playing
        try? AVAudioSession.sharedInstance().setCategory(.ambient)
        let player = AVPlayer(url: url)
        let coordinator = context.coordinator
        coordinator.player = player
        screen.film.player = player
        let finish = done
        let finished: (Notification) -> Void = { _ in
            guard !coordinator.finished else { return }
            coordinator.finished = true
            finish()
        }
        for name in [AVPlayerItem.didPlayToEndTimeNotification, AVPlayerItem.failedToPlayToEndTimeNotification] {
            coordinator.ends.append(NotificationCenter.default.addObserver(forName: name, object: player.currentItem,
                                                                           queue: .main, using: finished))
        }
        let darken = self.darken
        coordinator.watch = player.addPeriodicTimeObserver(forInterval: CMTime(value: 1, timescale: 10), queue: .main) { now in
            guard let item = player.currentItem else { return }
            if item.status == .failed { finished(Notification(name: AVPlayerItem.failedToPlayToEndTimeNotification)) }
            let length = item.duration.seconds
            guard length.isFinite, !coordinator.darkened, now.seconds >= length - Self.getsDark else { return }
            coordinator.darkened = true
            darken()
        }
        player.play()
        // a film that never starts does not hold the app
        DispatchQueue.main.asyncAfter(deadline: .now() + 20) {
            guard !coordinator.finished else { return }
            coordinator.finished = true
            finish()
        }
        return screen
    }

    func updateUIView(_ screen: Screen, context: Context) {}

    static func dismantleUIView(_ screen: Screen, coordinator: Coordinator) {
        coordinator.finished = true
        coordinator.player?.pause()
        if let watch = coordinator.watch { coordinator.player?.removeTimeObserver(watch) }
        coordinator.ends.forEach { NotificationCenter.default.removeObserver($0) }
        screen.film.player = nil
    }
}
