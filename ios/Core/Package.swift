// swift-tools-version:5.9
// SPDX-License-Identifier: AGPL-3.0-only
// The logic of the iPhone app that needs no Apple screen or camera framework: it is tested on a Linux machine.
import PackageDescription

let package = Package(
    name: "EfelingoCore",
    platforms: [.iOS(.v16), .macOS(.v13)],
    products: [.library(name: "EfelingoCore", targets: ["EfelingoCore"])],
    targets: [
        .target(name: "EfelingoCore", path: "Sources/EfelingoCore"),
        .testTarget(name: "EfelingoCoreTests", dependencies: ["EfelingoCore"], path: "Tests/EfelingoCoreTests"),
    ]
)
