#!/bin/sh
# Builds the Android app with the Java and Gradle that are on this computer.
cd "$(dirname "$0")" || exit 1
export JAVA_HOME="C:/Program Files/Android/openjdk/jdk-21.0.8"
./gradlew --console=plain "$@"
