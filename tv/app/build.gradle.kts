plugins {
    id("com.android.application")
}

android {
    namespace = "com.efe.altyazitr"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.efe.altyazitr"
        minSdk = 26
        targetSdk = 36
        versionCode = 2
        versionName = "1.1"
    }
    buildTypes {
        debug {
            ndk { abiFilters += listOf("x86_64", "arm64-v8a") }
        }
        release {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
            ndk { abiFilters += listOf("armeabi-v7a", "arm64-v8a") }
        }
        // for a phone: asks for less (src/phone), as phones refuse a program that wants to see the keys
        create("phone") {
            isMinifyEnabled = false
            signingConfig = signingConfigs.getByName("debug")
            ndk { abiFilters += listOf("arm64-v8a") }
            // only a phone carries the PS5 link (chiaki-ng); see src/main/cpp/CMakeLists.txt. Only our library is
            // built: chiaki-ng's own old Android app (chiaki-jni) is a CMake target too, and needs oboe.
            externalNativeBuild {
                cmake {
                    arguments += listOf("-DEFELINGO_PLAY=ON")
                    targets += listOf("efelingo-play")
                }
            }
        }
    }
    ndkVersion = "27.0.12077973"
    externalNativeBuild {
        cmake {
            path = file("src/main/cpp/CMakeLists.txt")
            version = "3.31.6"
        }
    }
    sourceSets {
        getByName("main") { assets.directories.add(rootProject.file("../pc/packs").path) }
    }
    packaging { jniLibs { useLegacyPackaging = true } }   // a smaller file for the memory stick
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation("com.google.mlkit:text-recognition:16.0.1")
    implementation("com.google.mlkit:translate:17.0.3")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
