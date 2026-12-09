// SPDX-License-Identifier: AGPL-3.0-only
// Swift port of the parts of Packs.kt the iPhone needs: a game's names and terms (games.json, the same file as on
// Android) and a speaker name read badly. The iPhone has no game script and no patch texts.
import Foundation

/// A speaker read this much like a game's name is that name.
private let NAME_LIKE: Float = 0.7

/// The names and terms of a game, known before the game shows them.
public struct GamePack: Equatable {
    public let game: String
    public let names: [String]
    /// English → Turkish.
    public let terms: [String: String]

    public init(game: String = "", names: [String] = [], terms: [String: String] = [:]) {
        self.game = game
        self.names = names
        self.terms = terms
    }

    /// "CAI - Run" is "Cal: Run" when the game has a Cal.
    public func fixSpeaker(_ text: String) -> String {
        let (speaker, body) = splitSpeaker(text)
        guard let speaker else { return text }
        let look = Self.squeezeLook(speaker)
        let best = names.map { (score: similarity($0, speaker), name: $0) }
            .filter { $0.score >= NAME_LIKE || Self.squeezeLook($0.name) == look }
            .max { $0.score < $1.score }
        guard let name = best?.name, name != speaker else { return text }
        return "\(name): \(body)"
    }

    /// The letters reading mixes up most are the same here: i, 1 and l; 0 and o.
    private static func squeezeLook(_ name: String) -> String {
        String(squeeze(name).map { c -> Character in
            switch c {
            case "i", "1": return "l"
            case "0": return "o"
            default: return c
            }
        })
    }

    public static func parse(_ text: String) -> GamePack? {
        guard let object = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [String: Any] else { return nil }
        return from(object)
    }

    private static func from(_ data: [String: Any]) -> GamePack {
        let names = (data["names"] as? [Any])?.compactMap { $0 as? String } ?? []
        let terms = (data["terms"] as? [String: Any])?.compactMapValues { $0 as? String } ?? [:]
        return GamePack(game: data["game"] as? String ?? "", names: names, terms: terms)
    }

    /// One game, or a list of them (the catalog that comes with the app); a broken one is left out.
    public static func parseAll(_ text: String) -> [GamePack] {
        let trimmed = String(text.drop(while: { $0.isWhitespace }))
        if !trimmed.hasPrefix("[") { return parse(text).map { [$0] } ?? [] }
        guard let list = (try? JSONSerialization.jsonObject(with: Data(trimmed.utf8))) as? [Any] else { return [] }
        return list.compactMap { ($0 as? [String: Any]).map(from) }
    }
}

/// The games that come with the app, by name; "Her oyun" (no game) is the empty pack.
public struct GameCatalog {
    public let games: [GamePack]

    public init(_ text: String) {
        games = GamePack.parseAll(text).sorted { $0.game.lowercased() < $1.game.lowercased() }
    }

    /// The pack of the game chosen; the empty pack for none or one that is not known.
    public func pack(_ game: String) -> GamePack {
        game.isEmpty ? GamePack() : games.first { $0.game == game } ?? GamePack()
    }
}
