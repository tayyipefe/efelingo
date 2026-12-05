// SPDX-License-Identifier: AGPL-3.0-only
// Based on CouchSubs by Sinan Yorulmaz (https://github.com/yorulmazsinan/couchsubs), modified on 2026-12-06
// The calls of tv/app/src/main/kotlin/com/efe/altyazitr/play/Consoles.kt that go into libchiaki (efelingo_play.c).
// Everything here blocks: never on the main thread.
import Darwin
import EfelingoCore
import Foundation

enum Chiaki {
    /// libchiaki is ready (once per run).
    static let available: Bool = efl_init() == 0

    /// Asks every address of the iPhone's /24 home network (and `also`, such as the saved address) whether it is a
    /// console. Without the multicast permission of a paid Apple account every address is asked on its own.
    static func discover(timeoutMs: Int = 2_000, also: String? = nil) -> [ConsoleInfo] {
        guard available else { return [] }
        var targets = localIPv4().map { Consoles.subnetAddresses(around: $0) } ?? []
        if let also, !targets.contains(also) { targets.append(also) }
        if targets.isEmpty { return [] }
        let copies = targets.map { strdup($0) }
        defer { copies.forEach { free($0) } }
        let pointers: [UnsafePointer<CChar>?] = copies.map { $0.map { UnsafePointer($0) } }
        let raw = pointers.withUnsafeBufferPointer { efl_discover($0.baseAddress, Int32($0.count), Int32(timeoutMs), Consoles.KINDS) }
        guard let raw else { return [] }
        defer { efl_free(raw) }
        return String(cString: raw).split(separator: "\n").compactMap { Consoles.parse(String($0)) }
    }

    /// Wakes the console from rest mode; false if the key is not a wake credential or the packet could not go.
    static func wake(_ console: RegisteredConsole) -> Bool {
        guard available, let credential = console.wakeCredential else { return false }
        return efl_wake(console.host, credential, console.ps5) == 0
    }

    /// Pairs with the console at `host` using the code on its "Cihaz Bağla" screen (blocks, up to ~30 s a try).
    static func register(host: String, accountId: [UInt8], pin: Int32, ps5: Bool = true) -> Result<RegisteredConsole, RegistrationError> {
        guard accountId.count == 8 else { return .failure(RegistrationError(failure: .other, detail: "account id")) }
        guard available else { return .failure(RegistrationError(failure: .other, detail: "no libchiaki")) }
        let target = ps5 ? Consoles.TARGET_PS5 : Consoles.TARGET_PS4
        return Consoles.registerWith(host: host, ps5: ps5, pause: { Thread.sleep(forTimeInterval: 0.5) }) {
            var result = efl_regist_result()
            accountId.withUnsafeBufferPointer { account in
                efl_register(host, account.baseAddress, UInt32(pin), target, false, &result)
            }
            var outcome = NativeOutcome()
            outcome.code = result.code
            outcome.reason = result.reason
            if let errors = result.errors {
                outcome.errors = String(cString: errors)
                efl_free(errors)
            }
            if result.code == 0 {
                outcome.nickname = withUnsafeBytes(of: result.nickname) { raw in
                    String(decoding: raw.prefix { $0 != 0 }, as: UTF8.self)
                }
                outcome.registKey = withUnsafeBytes(of: result.regist_key) { Array($0) }
                outcome.morning = withUnsafeBytes(of: result.morning) { Array($0) }
                outcome.serverMac = withUnsafeBytes(of: result.server_mac) { Array($0) }
            }
            return outcome
        }
    }

    /// The first private IPv4 address of the Wi-Fi (en0 first); mobile data and VPN are skipped.
    static func localIPv4() -> String? {
        var list: UnsafeMutablePointer<ifaddrs>?
        guard getifaddrs(&list) == 0, let first = list else { return nil }
        defer { freeifaddrs(list) }
        var found: [(name: String, address: String)] = []
        var pointer: UnsafeMutablePointer<ifaddrs>? = first
        while let entry = pointer {
            pointer = entry.pointee.ifa_next
            let flags = Int32(entry.pointee.ifa_flags)
            guard let address = entry.pointee.ifa_addr, address.pointee.sa_family == UInt8(AF_INET),
                  flags & IFF_UP != 0, flags & IFF_LOOPBACK == 0 else { continue }
            var host = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            if getnameinfo(address, socklen_t(address.pointee.sa_len), &host, socklen_t(host.count), nil, 0, NI_NUMERICHOST) == 0 {
                found.append((String(cString: entry.pointee.ifa_name), String(cString: host)))
            }
        }
        let usable = found.filter { Consoles.isPrivate($0.address) && !$0.name.hasPrefix("pdp_ip") && !$0.name.hasPrefix("utun") }
        return (usable.first { $0.name == "en0" } ?? usable.first)?.address
    }
}
