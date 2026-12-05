// SPDX-License-Identifier: AGPL-3.0-only
// The home network: JSON over plain HTTP to the television's Efelingo (port 8765), and "EFELINGO?" on UDP 8766 asked of
// every address of the /24 network (a free Apple account has no multicast permission, so nothing is broadcast).
// Plain sockets of the Network framework are used: App Transport Security does not stand between the iPhone and the TV.
import Darwin
import EfelingoCore
import Foundation
import Network

enum LocalLink {
    private final class Exchange {
        var received = Data()
        var failed = false
    }

    /// Sends JSON with POST and returns the answer; blocks, never on the main thread.
    static func post(host: String, port: Int, path: String, json: [String: Any], timeout: TimeInterval = 2.5) -> TvAnswer {
        guard let body = try? JSONSerialization.data(withJSONObject: json), let nwPort = NWEndpoint.Port(rawValue: UInt16(port)) else {
            return .unreachable
        }
        let head = "POST \(path) HTTP/1.1\r\nHost: \(host):\(port)\r\nContent-Type: application/json; charset=utf-8\r\n" +
            "Content-Length: \(body.count)\r\nConnection: close\r\n\r\n"
        let payload = Data(head.utf8) + body
        let connection = NWConnection(host: NWEndpoint.Host(host), port: nwPort, using: .tcp)
        let queue = DispatchQueue(label: "efelingo.link")
        let exchange = Exchange()
        let done = DispatchSemaphore(value: 0)
        func receive() {
            connection.receive(minimumIncompleteLength: 1, maximumLength: 65_536) { content, _, complete, error in
                if let content { exchange.received.append(content) }
                if complete || error != nil { done.signal() } else { receive() }
            }
        }
        connection.stateUpdateHandler = { state in
            switch state {
            case .ready:
                connection.send(content: payload, completion: .contentProcessed { error in
                    if error != nil {
                        exchange.failed = true
                        done.signal()
                    }
                })
                receive()
            case .failed, .waiting:
                exchange.failed = true
                done.signal()
            default:
                break
            }
        }
        connection.start(queue: queue)
        let finished = done.wait(timeout: .now() + timeout) == .success
        connection.cancel()
        let (failed, received) = queue.sync { (exchange.failed, exchange.received) }
        guard finished, !failed, let answer = parse(received) else { return .unreachable }
        if answer.status != 200 { return .refused(answer.status) }
        let object = (try? JSONSerialization.jsonObject(with: answer.body)) as? [String: Any]
        return .answered(object ?? [:])
    }

    /// Status and body of an HTTP/1.1 answer (a chunked body is joined).
    static func parse(_ data: Data) -> (status: Int, body: Data)? {
        guard let split = data.range(of: Data("\r\n\r\n".utf8)),
              let head = String(data: data[..<split.lowerBound], encoding: .utf8) else { return nil }
        let lines = head.components(separatedBy: "\r\n")
        let parts = lines.first?.split(separator: " ") ?? []
        guard parts.count >= 2, let status = Int(parts[1]) else { return nil }
        var body = Data(data[split.upperBound...])
        if lines.contains(where: { $0.lowercased().hasPrefix("transfer-encoding:") && $0.lowercased().contains("chunked") }) {
            body = dechunk(body)
        }
        return (status, body)
    }

    private static func dechunk(_ data: Data) -> Data {
        var out = Data()
        var rest = data[...]
        while let lineEnd = rest.range(of: Data("\r\n".utf8)) {
            let sizeText = String(data: rest[..<lineEnd.lowerBound], encoding: .ascii)?.split(separator: ";").first ?? ""
            guard let size = Int(sizeText.trimmingCharacters(in: .whitespaces), radix: 16), size > 0 else { break }
            let start = lineEnd.upperBound
            guard rest.distance(from: start, to: rest.endIndex) >= size else { break }
            let end = rest.index(start, offsetBy: size)
            out.append(rest[start..<end])
            rest = rest[end...].dropFirst(2)
        }
        return out
    }

    /// Every Efelingo in the home network that answers "EFELINGO?" (about waitMs).
    static func findOthers(waitMs: Int = 1_500) -> [Found] {
        guard let local = Chiaki.localIPv4() else { return [] }
        let targets = Consoles.subnetAddresses(around: local)
        let box = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP)
        guard box >= 0 else { return [] }
        defer { close(box) }
        var wait = timeval(tv_sec: 0, tv_usec: 200_000)
        setsockopt(box, SOL_SOCKET, SO_RCVTIMEO, &wait, socklen_t(MemoryLayout<timeval>.size))
        let word = Array(FIND_WORD.utf8)
        func ask() {
            for target in targets {
                var address = sockaddr_in()
                address.sin_len = UInt8(MemoryLayout<sockaddr_in>.size)
                address.sin_family = sa_family_t(AF_INET)
                address.sin_port = FIND_PORT.bigEndian
                guard inet_pton(AF_INET, target, &address.sin_addr) == 1 else { continue }
                _ = withUnsafePointer(to: &address) { pointer in
                    pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) {
                        sendto(box, word, word.count, 0, $0, socklen_t(MemoryLayout<sockaddr_in>.size))
                    }
                }
                usleep(2_000)
            }
        }
        var found: [String: Found] = [:]
        let end = Date().addingTimeInterval(Double(waitMs) / 1000)
        var asked = 0
        let bufferSize = 2048
        var buffer = [UInt8](repeating: 0, count: bufferSize)
        while Date() < end {
            if asked < 2 {
                ask()
                asked += 1
            }
            var from = sockaddr_in()
            var length = socklen_t(MemoryLayout<sockaddr_in>.size)
            let count = withUnsafeMutablePointer(to: &from) { pointer in
                pointer.withMemoryRebound(to: sockaddr.self, capacity: 1) { recvfrom(box, &buffer, bufferSize, 0, $0, &length) }
            }
            if count <= 0 { continue }
            var text = [CChar](repeating: 0, count: Int(INET_ADDRSTRLEN))
            inet_ntop(AF_INET, &from.sin_addr, &text, socklen_t(INET_ADDRSTRLEN))
            let address = String(cString: text)
            if let other = TvLink.found(Data(buffer[0..<count]), from: address) { found["\(address) \(other.kind)"] = other }
        }
        return Array(found.values)
    }
}
