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
        versionCode = 1
        versionName = "1.0"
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
