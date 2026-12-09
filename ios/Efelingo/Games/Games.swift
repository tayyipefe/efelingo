// SPDX-License-Identifier: AGPL-3.0-only
// The games that come with the app (games.json, the same file as on the Android phone) and the "Oyun seç" sheet, as
// GamePicker.kt on Android: the chosen game's names stay English in the translation and its terms are translated so.
import EfelingoCore
import SwiftUI

/// The catalogue and the game chosen now. The reading asks it on every line, so a new choice counts from the next line.
final class Games {
    static let shared = Games()

    let catalog: GameCatalog
    private let lock = NSLock()
    private var pack = GamePack()
    private var glossary = Glossary.Empty

    private init() {
        let text = Bundle.main.url(forResource: "games", withExtension: "json")
            .flatMap { try? String(contentsOf: $0, encoding: .utf8) } ?? "[]"
        catalog = GameCatalog(text)
    }

    /// "" is every game: no game information.
    func choose(_ game: String) {
        let chosen = catalog.pack(game)
        let terms = Glossary.of(chosen)
        lock.lock()
        pack = chosen
        glossary = terms
        lock.unlock()
    }

    var current: GamePack {
        lock.lock()
        defer { lock.unlock() }
        return pack
    }

    var currentGlossary: Glossary {
        lock.lock()
        defer { lock.unlock() }
        return glossary
    }
}

/// Every game as a card; "Her oyun" first. The chosen one has a green edge.
struct GamePicker: View {
    @EnvironmentObject private var model: AppModel
    @Environment(\.dismiss) private var dismiss
    @State private var query = ""

    private var games: [GamePack] {
        let all = Games.shared.catalog.games
        let wanted = query.trimmingCharacters(in: .whitespaces)
        if wanted.isEmpty { return all }
        return all.filter { $0.game.range(of: wanted, options: [.caseInsensitive, .diacriticInsensitive]) != nil }
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text("\(Games.shared.catalog.games.count) oyun. Seçtiğin oyunun kişi ve yer adları çevrilmez, terimleri doğru çevrilir.")
                        .font(Hand.font(17))
                        .foregroundStyle(Ink.pencil)
                    Hint(text: "Oyunun burada yoksa \"Her oyun\" ile de çalışır.")
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 150), spacing: 14)], spacing: 14) {
                        if query.isEmpty {
                            card(name: "Her oyun", detail: "Oyun bilgisi kullanılmaz", tint: Ink.note, chosen: model.game.isEmpty) {
                                pick("")
                            }
                        }
                        ForEach(games, id: \.game) { pack in
                            card(name: pack.game, detail: "\(pack.names.count) isim, \(pack.terms.count) terim",
                                 tint: Self.tint(pack.game), chosen: model.game == pack.game) {
                                pick(pack.game)
                            }
                        }
                    }
                    if games.isEmpty {
                        Text("Bu adla bir oyun yok. \"Her oyun\" ile de çalışır.")
                            .font(Hand.font(17))
                            .foregroundStyle(Ink.faint)
                    }
                }
                .padding(.leading, 30)
                .padding(.trailing, 18)
                .padding(.vertical, 16)
            }
            .background(Paper())
            .searchable(text: $query, prompt: "Oyun ara")
            .navigationTitle("Oyun seç")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Kapat") { dismiss() }
                }
            }
        }
    }

    private func pick(_ game: String) {
        model.game = game
        dismiss()
    }

    private func card(name: String, detail: String, tint: Color, chosen: Bool, pick: @escaping () -> Void) -> some View {
        Button(action: pick) {
            VStack(alignment: .leading, spacing: 6) {
                HStack(alignment: .top) {
                    Text(name)
                        .font(Hand.font(19, bold: true))
                        .foregroundStyle(Ink.blue)
                        .multilineTextAlignment(.leading)
                        .fixedSize(horizontal: false, vertical: true)
                    Spacer(minLength: 4)
                    if chosen {
                        Image(systemName: "checkmark.circle.fill").foregroundStyle(Ink.green)
                    }
                }
                Spacer(minLength: 0)
                Text(detail).font(Hand.font(14)).foregroundStyle(Ink.tabText)
            }
            .padding(12)
            .frame(maxWidth: .infinity, minHeight: 92, alignment: .topLeading)
            .background(RoundedRectangle(cornerRadius: 6).fill(tint.opacity(0.55)))
            .overlay(RoundedRectangle(cornerRadius: 6).stroke(chosen ? Ink.green : Color.clear, lineWidth: 3))
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(chosen ? .isSelected : [])
    }

    /// The same colour for a game every time (Swift's own hash changes between starts).
    private static func tint(_ game: String) -> Color {
        let sum = game.unicodeScalars.reduce(0) { $0 &+ Int($1.value) }
        return Ink.tabs[sum % Ink.tabs.count]
    }
}
