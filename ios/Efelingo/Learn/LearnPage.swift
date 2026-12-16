// SPDX-License-Identifier: AGPL-3.0-only
// The "Öğren" page of the iPhone, as on the Android phone: the lines heard in the games with the Turkish of their
// words, read word by word, a quiz in turns of exercises (cards, listening, matching) that asks the weak words more
// often, the streak and the daily goal with an evening reminder, the badges, the most heard words and the file for Anki.
// Everything stays on this iPhone.
import EfelingoCore
import SwiftUI
import UIKit

struct LearnPage: View {
    @ObservedObject private var lessons = Lessons.shared
    @State private var reading = false
    @State private var quizzing = false
    @State private var sharing: SharedFile?
    @State private var confirmClear = false
    @State private var noCards = false
    @State private var remind = Settings().remind
    @State private var remindDenied = false
    /// Gemini was picked for the meanings without a key: the Çeviri page has to get one first.
    @State private var needsKey = false
    /// "Defter ve ayarlar" is open: the goal, the reminder, the meanings, the most heard words, Anki and clearing.
    @State private var more = false

    private struct Frequent: Identifiable {
        let word: String
        let count: Int
        let meaning: String?
        var id: String { word }
    }

    var body: some View {
        let tally = lessons.book.tally()
        let frequent = lessons.book.frequentFresh(8).map {
            Frequent(word: $0.word, count: $0.count, meaning: lessons.book.meaning($0.word))
        }
        NavigationStack {
            List {
                Section {
                    if tally.lines == 0 {
                        Text("Oyunda geçen her cümle bu iPhone'daki bir deftere yazılır; her kelimenin Türkçesi altında durur.")
                            .font(Hand.font(16))
                            .foregroundStyle(Ink.faint)
                    }
                    Text(LearnText.today(lessons.progress.today())).font(Hand.font(17)).foregroundStyle(Ink.pencil)
                    Button {
                        quizzing = true
                    } label: {
                        Text("Kısa pratik").font(Hand.font(26, bold: true)).foregroundStyle(Ink.blue)
                            .frame(maxWidth: .infinity, minHeight: 48)
                    }
                    .buttonStyle(MarkerButtonStyle(on: false))
                    Button {
                        lessons.askGame = true
                    } label: {
                        Label("Oyuna dön", systemImage: "gamecontroller")
                    }
                } header: {
                    Heading(text: "Bugün")
                } footer: {
                    Hint(text: LearnText.practice(learned: tally.learned) + ". Oyuna dön Başla sayfasını açar.")
                }

                Section {
                    HStack {
                        TallyBox(name: "Cümle", count: tally.lines)
                        TallyBox(name: "Kelime", count: tally.words)
                        TallyBox(name: "Öğrenilen", count: tally.learned)
                    }
                    switch lessons.lookup {
                    case .working:
                        Text("Kelime anlamları aranıyor…").font(Hand.font(15)).foregroundStyle(Ink.faint)
                    case .noTranslator:
                        Text("Kelime anlamları için Çeviri sayfasından bir çevirici seç.")
                            .font(Hand.font(15, bold: true))
                            .foregroundStyle(Ink.red)
                    case .idle:
                        EmptyView()
                    }
                    Button {
                        reading = true
                    } label: {
                        Label("Kelime kelime oku", systemImage: "text.word.spacing")
                    }
                    Text(LearnText.week(lessons.progress.week(),
                                        newWords: lessons.book.newWords(since: Int64(Date().timeIntervalSince1970 * 1000) - 7 * 86_400_000)))
                        .font(Hand.font(16))
                        .foregroundStyle(Ink.pencil)
                    let stats = lessons.badgeStats()
                    let kept = lessons.progress.badges()
                    Text(LearnText.badges(stats, kept: kept)).font(Hand.font(16)).foregroundStyle(Ink.pencil)
                    BadgeRows(shown: Set(Badges.shown(stats, kept: kept).map(\.id)))
                } header: {
                    Heading(text: "Defterim")
                } footer: {
                    Hint(text: "Oyunda duyduğun cümleler ve kelimeleri bu iPhone'da birikir.")
                }

                Section {
                    if lessons.teacherOn && !more {
                        Text(LearnText.teacherOn).font(Hand.font(15)).foregroundStyle(Ink.faint)
                    }
                    Button {
                        more.toggle()
                    } label: {
                        Label(more ? "Defter ve ayarları gizle" : "Defter ve ayarlar",
                              systemImage: more ? "chevron.up" : "chevron.down")
                    }
                } footer: {
                    if !more { Hint(text: "Günlük hedef, hatırlatma, kelime anlamları, en çok geçenler, Anki ve defteri silme burada.") }
                }

                if more {
                    Section {
                        HStack(spacing: 8) {
                            Text("Günlük hedef").font(Hand.font(17)).foregroundStyle(Ink.pencil)
                            Spacer(minLength: 4)
                            ForEach(LearnProgress.GOALS, id: \.self) { goal in
                                Chip(text: "\(goal)", chosen: lessons.goal == goal) { lessons.goal = goal }
                            }
                        }
                        Toggle(isOn: Binding(get: { remind }, set: { on in
                            EveningReminder.set(on) { now in
                                remind = now
                                if on && !now { remindDenied = true }
                            }
                        })) {
                            Text("Akşam 8'de hatırlat").font(Hand.font(17)).foregroundStyle(Ink.pencil)
                        }
                        .tint(Ink.green)
                    } header: {
                        Heading(text: "Seri ve hedef")
                    } footer: {
                        Hint(text: "Kelime sına'da günlük hedefi tutturdukça seri büyür; 7 günde bir, kaçan bir günü kurtaran seri koruyucu kazanırsın. Hatırlatma yalnız hedef tamam değilse gelir. Seri kutusunu ana ekrana eklemek için ana ekranda boş bir yere basılı tut, sol üstteki + ile Efelingo'yu seç. Kutu serini ve bugünkü hedefini gösterir; dokununca kelime sınavı açılır.")
                    }

                    Section {
                        HStack(spacing: 8) {
                            Chip(text: "Gemini öğretmen", chosen: lessons.teacherOn) {
                                if Settings().geminiKey.isEmpty { needsKey = true; return }
                                Settings().meanings = "gemini"
                                lessons.changed()
                                lessons.catchUp()
                            }
                            Chip(text: "Telefon", chosen: !lessons.teacherOn) {
                                Settings().meanings = "phone"
                                lessons.changed()
                            }
                        }
                    } header: {
                        Heading(text: "Kelime anlamları")
                    } footer: {
                        Hint(text: LearnText.meanings(lessons.teacherOn))
                    }

                    if !frequent.isEmpty {
                        Section {
                            ForEach(frequent) { item in
                                Button {
                                    lessons.speak(item.word)
                                } label: {
                                    HStack {
                                        Text(item.word).font(Hand.font(18, bold: true)).foregroundStyle(Ink.blue)
                                        Spacer()
                                        Text(item.meaning ?? "…").foregroundStyle(Ink.pencil)
                                        Text("\(item.count)×").font(Hand.font(14)).foregroundStyle(Ink.faint)
                                    }
                                }
                            }
                        } header: {
                            Heading(text: "En çok geçenler")
                        } footer: {
                            Hint(text: "Kelimeye dokununca sesli okunur.")
                        }
                    }

                    Section {
                        Button {
                            if let url = lessons.ankiFile() { sharing = SharedFile(url: url) } else { noCards = true }
                        } label: {
                            Label("Anki'ye aktar", systemImage: "square.and.arrow.up")
                        }
                        Button(role: .destructive) {
                            confirmClear = true
                        } label: {
                            Label("Defteri sil", systemImage: "trash")
                        }
                    } footer: {
                        Hint(text: "Anki dosyası anlamı bilinen kelimeleri, geçtikleri cümleyle birlikte taşır.")
                    }
                }
            }
            .onPaper()
            .navigationTitle("Öğren")
            .onAppear {
                lessons.open = true
                lessons.catchUp()
                if lessons.askQuiz { lessons.askQuiz = false; quizzing = true }
            }
            .onDisappear { lessons.open = false }
            .alert("Gemini anahtarı gerekli", isPresented: $needsKey) {
                Button("Tamam", role: .cancel) {}
            } message: {
                Text("Öğretmen senin Gemini anahtarınla çalışır. Anahtarı Çeviri sayfasında gir, sonra burada Gemini öğretmeni seç.")
            }
            .onChange(of: lessons.askQuiz) { ask in
                if ask { lessons.askQuiz = false; quizzing = true }
            }
            .onReceive(lessons.$changes) { _ in remind = Settings().remind }   // turned on from the quiz's question
            .sheet(isPresented: $reading) { ReadView() }
            .sheet(isPresented: $quizzing) { QuizView() }
            .sheet(item: $sharing) { file in
                ShareSheet(items: [file.url]).presentationDetents([.medium, .large])
            }
            .confirmationDialog("Defterdeki bütün cümleler, kelimeler, seri, puanlar ve rozetler silinsin mi? Geri alınamaz.", isPresented: $confirmClear,
                                titleVisibility: .visible) {
                Button("Sil", role: .destructive) { lessons.clear() }
                Button("Vazgeç", role: .cancel) {}
            }
            .alert("Henüz anlamı bilinen kelime yok.", isPresented: $noCards) {
                Button("Tamam", role: .cancel) {}
            }
            .alert("Bildirim izni yok", isPresented: $remindDenied) {
                Button("Ayarları aç") {
                    if let url = URL(string: UIApplication.openSettingsURLString) { UIApplication.shared.open(url) }
                }
                Button("Vazgeç", role: .cancel) {}
            } message: {
                Text("Hatırlatma için Ayarlar › Efelingo › Bildirimler'den izin ver.")
            }
        }
    }
}

/// The badges, one line for each kind: earned ones filled in gold, the ones to come only a faint ring.
private struct BadgeRows: View {
    let shown: Set<String>
    private static let gold = Color(hex: 0xe8bf5a)
    private static let names: [(Badges.Kind, String)] = [(.streak, "Seri"), (.learned, "Öğrenilen"), (.met, "Oyunda")]

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            ForEach(Self.names.indices, id: \.self) { row in
                HStack(spacing: 6) {
                    Text(Self.names[row].1).font(Hand.font(15)).foregroundStyle(Ink.pencil).frame(width: 74, alignment: .leading)
                    ForEach(Badges.ALL.filter { $0.kind == Self.names[row].0 }, id: \.id) { badge in
                        medal(badge, have: shown.contains(badge.id))
                    }
                    Spacer(minLength: 0)
                }
            }
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(shown.count) rozet")
    }

    private func medal(_ badge: Badges.Badge, have: Bool) -> some View {
        Text(badge.mark)
            .font(Hand.font(badge.mark.count > 3 ? 11 : 14, bold: true))
            .foregroundStyle(have ? Ink.blue : Ink.faint)
            .minimumScaleFactor(0.6)
            .lineLimit(1)
            .frame(width: 38, height: 38)
            .background(Circle().fill(have ? Self.gold : Color.clear))
            .overlay(Circle().stroke(have ? Ink.pencil : Ink.faint.opacity(0.6), lineWidth: have ? 1.6 : 1))
    }
}

private struct TallyBox: View {
    let name: String
    let count: Int

    var body: some View {
        VStack(spacing: 0) {
            Text("\(count)").font(Hand.font(28, bold: true)).foregroundStyle(Ink.blue)
            Text(name).font(Hand.font(14)).foregroundStyle(Ink.faint)
        }
        .frame(maxWidth: .infinity)
    }
}

private struct SharedFile: Identifiable {
    let url: URL
    var id: URL { url }
}

/// The iPhone's share sheet (to Anki, Files, AirDrop...).
struct ShareSheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}

// MARK: Kelime kelime oku

/// The heard lines one by one, the Turkish of each word under it; a touch says the word aloud.
struct ReadView: View {
    @ObservedObject private var lessons = Lessons.shared
    @Environment(\.dismiss) private var dismiss
    /// The line shown; nil is the last one.
    @State private var index: Int?
    /// The word touched last: what it is is told under the line.
    @State private var touched: String?

    var body: some View {
        let lines = lessons.book.lines()
        NavigationStack {
            ScrollView {
                if lines.isEmpty {
                    Text("Oyun oynarken altyazılar buraya cümle cümle yazılır; her kelimenin Türkçesi altında durur.")
                        .font(Hand.font(18))
                        .foregroundStyle(Ink.faint)
                        .padding(.leading, 30)
                        .padding(.trailing, 20)
                        .padding(.top, 24)
                        .frame(maxWidth: .infinity, alignment: .leading)
                } else {
                    page(lines, at: min(index ?? lines.count - 1, lines.count - 1))
                }
            }
            .background(Paper())
            .navigationTitle("Kelime kelime oku")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Bitti") { dismiss() }
                }
            }
        }
    }

    /// The line's number and game, and where the meanings come from.
    @ViewBuilder
    private func heading(_ line: LessonBook.Line, at: Int, of count: Int) -> some View {
        HStack {
            Text("Cümle \(at + 1) / \(count)").font(Hand.font(15)).foregroundStyle(Ink.faint)
            Spacer()
            if !line.game.isEmpty { Text(line.game).font(Hand.font(15)).foregroundStyle(Ink.faint) }
        }
        let source = lessons.source
        if let said = LearnText.source(teacher: source != .phone, away: source == .teacherAway, teaching: lessons.teaching) {
            Text(said).font(Hand.font(14)).foregroundStyle(Ink.faint)
        }
    }

    /// Each word of the line with its meaning in the line under it.
    private func words(_ line: LessonBook.Line) -> some View {
        let tokens: [LessonBook.Token] = LessonBook.tokens(line.english)
        return FlowLayout(spacing: 10, lineSpacing: 14) {
            ForEach(tokens.indices, id: \.self) { index in
                word(tokens[index], in: line)
            }
        }
    }

    private func word(_ token: LessonBook.Token, in line: LessonBook.Line) -> some View {
        let meaning: String = token.key.flatMap { lessons.book.meaningIn(line, $0) } ?? " "
        return VStack(spacing: 2) {
            Text(token.text).font(Hand.font(24, bold: true)).foregroundStyle(Ink.blue)
            Text(meaning).font(Hand.font(14)).foregroundStyle(Ink.red)
        }
        .onTapGesture {
            touched = token.key
            lessons.speak(token.text)
        }
    }

    /// What the touched word is: its base, kind, meaning in the line and the teacher's note.
    @ViewBuilder
    private func touchedNote(_ line: LessonBook.Line) -> some View {
        if let touched {
            let said: String = LearnText.sense(touched, lessons.book.sense(line, touched), lessons.book.meaningIn(line, touched))
            Text(said).font(Hand.font(17, bold: true)).foregroundStyle(Ink.blue)
        }
    }

    /// This line first, then the ones a swipe away.
    private static func near(_ lines: [LessonBook.Line], _ at: Int) -> [LessonBook.Line] {
        var found: [LessonBook.Line] = []
        for step in [0, 1, -1, 2, -2, 3] {
            let index: Int = at + step
            if lines.indices.contains(index) { found.append(lines[index]) }
        }
        return found
    }

    private func page(_ lines: [LessonBook.Line], at: Int) -> some View {
        let line = lines[at]
        return VStack(alignment: .leading, spacing: 18) {
            heading(line, at: at, of: lines.count)
            words(line)
            Text(line.turkish).font(Hand.font(20, bold: true)).foregroundStyle(Ink.pencil)
            touchedNote(line)
            HStack(spacing: 8) {
                Chip(text: "‹ Önceki", chosen: false) { index = max(at - 1, 0) }
                    .opacity(at > 0 ? 1 : 0.4)
                Chip(text: "Sesli oku", chosen: false) { lessons.speak(line.english) }
                Chip(text: "Sonraki ›", chosen: false) { index = min(at + 1, lines.count - 1) }
                    .opacity(at < lines.count - 1 ? 1 : 0.4)
            }
            Hint(text: "Kelimeye dokununca sesli okunur ve ne olduğu yazılır. Sağa ya da sola kaydırarak da geçebilirsin.")
        }
        .padding(.leading, 30)
        .padding(.trailing, 20)
        .padding(.top, 16)
        .frame(maxWidth: .infinity, alignment: .leading)
        .contentShape(Rectangle())
        .gesture(DragGesture(minimumDistance: 30).onEnded { drag in
            if drag.translation.width < -60 { index = min(at + 1, lines.count - 1) }
            if drag.translation.width > 60 { index = max(at - 1, 0) }
        })
        .task(id: line.english) {
            touched = nil
            lessons.study(Self.near(lines, at))
        }
    }
}

// MARK: Kelime sına

/// The words asked in turns of exercises, as on the Android phone (see Drill): "What does this word mean?" with four
/// meanings, the same by ear, and matching five words with their Turkish. A word answered wrong comes back soon, a
/// known one rarely; right answers give points towards the day's goal and the streak.
struct QuizView: View {
    @ObservedObject private var lessons = Lessons.shared
    @Environment(\.dismiss) private var dismiss
    @State private var kind = Drill.Kind.card
    @State private var drills = 0
    @State private var quiz: LessonBook.Quiz?
    @State private var picked: Int?
    @State private var recent: [String] = []
    @State private var pairs: [LessonBook.Pair]?
    @State private var leftSide: [Int] = []
    @State private var rightSide: [Int] = []
    @State private var matched = Set<Int>()
    @State private var missed = Set<Int>()
    @State private var selected: Int?
    @State private var flash: Int?
    @State private var matchStart = Date()
    @State private var matchSeconds: Int?
    @State private var note = ""
    @State private var cheer = ""
    @State private var right = 0
    @State private var wrong = 0
    @State private var started = false
    /// Kısa pratik: five exercises, then the stop with Oyuna dön and Bir tur daha.
    @State private var round = PracticeRound()
    @State private var roundOver = false

    var body: some View {
        let tally = lessons.book.tally()
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    GoalBar(today: lessons.progress.today())
                    if !roundOver {
                        let waiting = (pairs != nil && matchSeconds == nil) || (quiz != nil && picked == nil)
                        Hint(text: "Soru \(round.shown(waiting: waiting))")
                    }
                    if !cheer.isEmpty {
                        Text(cheer).font(Hand.font(20, bold: true)).foregroundStyle(Ink.green)
                    }
                    if roundOver {
                        roundEnd
                    } else if let pairs {
                        matching(pairs)
                    } else if let quiz {
                        card(quiz)
                    } else if started {
                        Text("Sınav için en az 4 kelimenin anlamı gerekli.")
                            .font(Hand.font(18))
                            .foregroundStyle(Ink.faint)
                    }
                    Hint(text: "Bu sefer \(right) doğru, \(wrong) yanlış. Öğrenilen kelime: \(tally.learned) / \(tally.words)")
                        .padding(.top, 8)
                }
                .padding(.leading, 30)
                .padding(.trailing, 20)
                .padding(.top, 16)
                .padding(.bottom, 20)
            }
            .background(Paper())
            .navigationTitle("Kelime sına")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Bitti") { dismiss() }
                }
            }
            .onAppear {
                guard !started else { return }
                started = true
                next()
            }
            .alert("Serin başladı", isPresented: $lessons.offerReminder) {
                Button("Hatırlat") { EveningReminder.set(true) { _ in lessons.changed() } }
                Button("Gerek yok", role: .cancel) {}
            } message: {
                Text("Serini korumak için her akşam 8'de hatırlatayım mı? O günün hedefini bitirdiysen hiçbir şey demem. Öğren sayfasından istediğin zaman kapatabilirsin.")
            }
        }
    }

    /// Four meanings for a word, shown or, when listening, only said aloud until it is answered.
    private func card(_ quiz: LessonBook.Quiz) -> some View {
        let listening = kind == .listen && picked == nil
        return VStack(alignment: .leading, spacing: 16) {
            Heading(text: kind == .listen ? "Dinle: bu kelime ne demek?" : "Bu kelime ne demek?")
            if listening {
                Button {
                    lessons.speak(quiz.word)
                } label: {
                    Label("Dinle", systemImage: "speaker.wave.2.fill")
                        .font(Hand.font(30, bold: true))
                        .foregroundStyle(Ink.blue)
                }
                .buttonStyle(MarkerButtonStyle(on: false))
            } else {
                Text(quiz.word)
                    .font(Hand.font(40, bold: true))
                    .foregroundStyle(Ink.blue)
                    .onTapGesture { lessons.speak(quiz.word) }
                Text(quiz.line.english).font(Hand.font(16)).foregroundStyle(Ink.pencil)
            }
            ForEach(quiz.options.indices, id: \.self) { option in
                Button {
                    choose(option)
                } label: {
                    Text(quiz.options[option])
                        .font(Hand.font(20))
                        .foregroundStyle(Ink.pencil)
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .padding(14)
                        .background(RoundedRectangle(cornerRadius: 12).fill(color(of: option, in: quiz)))
                        .overlay(RoundedRectangle(cornerRadius: 12).stroke(Ink.faint.opacity(0.5)))
                }
                .buttonStyle(.plain)
            }
            if let picked {
                Text(picked == quiz.answer ? "Doğru!" : "Doğrusu: \(quiz.options[quiz.answer])")
                    .font(Hand.font(22, bold: true))
                    .foregroundStyle(picked == quiz.answer ? Ink.green : Ink.red)
                Text(quiz.line.turkish).font(Hand.font(16)).foregroundStyle(Ink.faint)
                // the teacher's word on it: its base, kind and note
                if let sense = lessons.book.sense(quiz.line, quiz.word) {
                    Text(LearnText.sense(quiz.word, sense, nil)).font(Hand.font(16, bold: true)).foregroundStyle(Ink.blue)
                }
                nextButton
            }
        }
        .task(id: "\(drills) \(quiz.word)") {
            guard kind == .listen else { return }
            try? await Task.sleep(nanoseconds: 350_000_000)
            if picked == nil { lessons.speak(quiz.word) }
        }
    }

    /// Five words on the left, their Turkish mixed on the right: a word, then its meaning.
    private func matching(_ pairs: [LessonBook.Pair]) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Hint(text: "Eşleştir: kelimeye, sonra Türkçesine dokun.")
                Spacer()
                if let matchSeconds {
                    Text("\(matchSeconds) sn").font(Hand.font(15)).foregroundStyle(Ink.faint)
                } else {
                    TimelineView(.periodic(from: matchStart, by: 1)) { time in
                        Text("\(Int(time.date.timeIntervalSince(matchStart))) sn").font(Hand.font(15)).foregroundStyle(Ink.faint)
                    }
                }
            }
            HStack(alignment: .top, spacing: 10) {
                VStack(spacing: 8) {
                    ForEach(leftSide, id: \.self) { n in
                        cell(pairs[n].word, bold: true,
                             fill: matched.contains(n) ? Ink.green.opacity(0.25) : selected == n ? Ink.blue.opacity(0.12) : Color.white.opacity(0.85),
                             ring: selected == n ? Ink.red : Ink.faint.opacity(0.5)) { pickWord(n) }
                    }
                }
                VStack(spacing: 8) {
                    ForEach(rightSide, id: \.self) { n in
                        cell(pairs[n].meaning, bold: false,
                             fill: matched.contains(n) ? Ink.green.opacity(0.25) : flash == n ? Ink.blush : Color.white.opacity(0.85),
                             ring: Ink.faint.opacity(0.5)) { pickMeaning(n, in: pairs) }
                    }
                }
            }
            if !note.isEmpty { Text(note).font(Hand.font(16)).foregroundStyle(Ink.red) }
            if let matchSeconds {
                Text("Bitti! \(matchSeconds) saniye, \(pairs.count - missed.count) / \(pairs.count) ilk seferde.")
                    .font(Hand.font(20, bold: true))
                    .foregroundStyle(Ink.green)
                nextButton
            }
        }
    }

    private func cell(_ text: String, bold: Bool, fill: Color, ring: Color, tap: @escaping () -> Void) -> some View {
        Button(action: tap) {
            Text(text)
                .font(Hand.font(18, bold: bold))
                .foregroundStyle(bold ? Ink.blue : Ink.pencil)
                .lineLimit(2)
                .minimumScaleFactor(0.7)
                .frame(maxWidth: .infinity, minHeight: 48)
                .padding(.horizontal, 6)
                .background(RoundedRectangle(cornerRadius: 10).fill(fill))
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(ring, lineWidth: ring == Ink.red ? 1.5 : 1))
        }
        .buttonStyle(.plain)
    }

    /// The stop after a round: how it went and today's goal, then the game or one more round.
    private var roundEnd: some View {
        let today = lessons.progress.today()
        return VStack(alignment: .leading, spacing: 14) {
            Text(round.summary()).font(Hand.font(26, bold: true)).foregroundStyle(Ink.blue)
            Text(today.right >= today.goal ? "Bugünkü hedef tamam: \(today.right) / \(today.goal) doğru."
                 : "Bugün \(today.right) / \(today.goal) doğru.")
                .font(Hand.font(18))
                .foregroundStyle(Ink.pencil)
            Button {
                dismiss()
                lessons.askGame = true
            } label: {
                Text("Oyuna dön").font(Hand.font(24, bold: true)).foregroundStyle(Ink.blue)
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
            .buttonStyle(MarkerButtonStyle(on: false))
            Button {
                round.again()
                roundOver = false
                next()
            } label: {
                Text("Bir tur daha").font(Hand.font(20)).foregroundStyle(Ink.blue)
                    .frame(maxWidth: .infinity, minHeight: 48)
            }
            .buttonStyle(.bordered)
        }
    }

    private var nextButton: some View {
        Button {
            next()
        } label: {
            Text("Sıradaki").font(Hand.font(26, bold: true)).foregroundStyle(Ink.blue)
        }
        .buttonStyle(MarkerButtonStyle(on: false))
    }

    private func color(of option: Int, in quiz: LessonBook.Quiz) -> Color {
        guard let picked else { return Color.white.opacity(0.85) }
        if option == quiz.answer { return Ink.green.opacity(0.25) }
        if option == picked { return Ink.blush }
        return Color.white.opacity(0.85)
    }

    private func choose(_ option: Int) {
        guard let quiz, picked == nil else { return }
        picked = option
        let ok = option == quiz.answer
        if ok { right += 1; round.rightAnswer() } else { wrong += 1 }
        round.finish()
        celebrate(lessons.answer(quiz.word, right: ok))
    }

    private func pickWord(_ n: Int) {
        guard !matched.contains(n), matchSeconds == nil else { return }
        selected = n
        note = ""
    }

    /// A meaning was touched: right for the chosen word, it is matched; wrong, that word counts as missed.
    private func pickMeaning(_ n: Int, in pairs: [LessonBook.Pair]) {
        guard !matched.contains(n), matchSeconds == nil else { return }
        guard let chosen = selected else {
            note = "Önce soldan bir kelime seç."
            return
        }
        note = ""
        if n == chosen {
            matched.insert(n)
            let firstTry = !missed.contains(n)
            if firstTry { right += 1; round.rightAnswer() }
            celebrate(lessons.answer(pairs[n].word, right: firstTry))
            selected = nil
            if matched.count == pairs.count {
                matchSeconds = Int(Date().timeIntervalSince(matchStart))
                round.finish()
            }
        } else {
            missed.insert(chosen)
            wrong += 1
            flash = n
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.6) { if flash == n { flash = nil } }
        }
    }

    /// The day's goal met just now is cheered for a few seconds.
    private func celebrate(_ said: String?) {
        guard let said else { return }
        cheer = said
        DispatchQueue.main.asyncAfter(deadline: .now() + 5) { if cheer == said { cheer = "" } }
    }

    private func next() {
        if round.over {
            roundOver = true
            quiz = nil
            pairs = nil
            picked = nil
            return
        }
        lessons.want(lessons.book.undefined(30))
        lessons.study(lessons.book.unchecked(TeachQueue.BATCH))
        var random = SystemRandomNumberGenerator()
        let found = lessons.book.pairs(&random)
        kind = Drill.kind(drills, canSpeak: lessons.canSpeak, canMatch: found != nil)
        drills += 1
        picked = nil
        quiz = nil
        pairs = nil
        note = ""
        if kind == .match, let found {
            leftSide = Array(found.indices).shuffled(using: &random)
            rightSide = Array(found.indices).shuffled(using: &random)
            matched = []
            missed = []
            selected = nil
            flash = nil
            matchStart = Date()
            matchSeconds = nil
            pairs = found
            return
        }
        quiz = lessons.book.quiz(&random, avoid: Set(recent))
        if let word = quiz?.word {
            recent.append(word)
            if recent.count > 3 { recent.removeFirst() }
        }
    }
}

/// The streak and today's right answers against the goal, as a bar at the top of the quiz.
private struct GoalBar: View {
    let today: LearnProgress.Today

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            HStack {
                Text("Seri: \(today.streak) gün")
                Spacer()
                Text("Bugün: \(today.right) / \(today.goal)")
            }
            .font(Hand.font(15))
            .foregroundStyle(Ink.faint)
            GeometryReader { size in
                ZStack(alignment: .leading) {
                    RoundedRectangle(cornerRadius: 4).fill(Color.white.opacity(0.7))
                    RoundedRectangle(cornerRadius: 4).fill(Ink.marker)
                        .frame(width: size.size.width * min(1, CGFloat(today.right) / CGFloat(max(1, today.goal))))
                    RoundedRectangle(cornerRadius: 4).stroke(Ink.pencil.opacity(0.6))
                }
            }
            .frame(height: 10)
        }
    }
}

// MARK: words under the last line

/// The words to learn of the line just heard, with their Turkish, under the English on the first page.
struct WordCards: View {
    let english: String
    @ObservedObject private var lessons = Lessons.shared

    var body: some View {
        let words = lessons.words(of: english)
        FlowLayout(spacing: 8, lineSpacing: 8) {
            ForEach(words, id: \.self) { word in
                VStack(alignment: .leading, spacing: 0) {
                    Text(word.word).font(Hand.font(17, bold: true)).foregroundStyle(Ink.blue)
                    Text(word.meaning ?? "…").font(Hand.font(14)).foregroundStyle(Ink.red)
                }
                .padding(.horizontal, 10)
                .padding(.vertical, 5)
                .background(RoundedRectangle(cornerRadius: 8).fill(Color.white.opacity(0.85)))
                .overlay(RoundedRectangle(cornerRadius: 8).stroke(Ink.faint.opacity(0.4)))
                .onTapGesture { lessons.speak(word.word) }
            }
        }
        .task(id: english) { lessons.wantWords(of: english) }
    }
}

/// Lays its views in rows, left to right, going to the next row when one is full (as words on a page).
struct FlowLayout: Layout {
    var spacing: CGFloat = 8
    var lineSpacing: CGFloat = 8

    init(spacing: CGFloat = 8, lineSpacing: CGFloat = 8) {
        self.spacing = spacing
        self.lineSpacing = lineSpacing
    }

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        arrange(width: proposal.width ?? .infinity, subviews: subviews).size
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        let places = arrange(width: bounds.width, subviews: subviews).places
        for (view, place) in zip(subviews, places) {
            view.place(at: CGPoint(x: bounds.minX + place.x, y: bounds.minY + place.y), proposal: .unspecified)
        }
    }

    private func arrange(width: CGFloat, subviews: Subviews) -> (places: [CGPoint], size: CGSize) {
        var places: [CGPoint] = []
        var x: CGFloat = 0
        var y: CGFloat = 0
        var rowHeight: CGFloat = 0
        var widest: CGFloat = 0
        for view in subviews {
            let size = view.sizeThatFits(.unspecified)
            if x > 0 && x + size.width > width {
                x = 0
                y += rowHeight + lineSpacing
                rowHeight = 0
            }
            places.append(CGPoint(x: x, y: y))
            x += size.width + spacing
            rowHeight = max(rowHeight, size.height)
            widest = max(widest, x - spacing)
        }
        return (places, CGSize(width: widest, height: subviews.isEmpty ? 0 : y + rowHeight))
    }
}
