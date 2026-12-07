plugins {
    id("com.android.application")
}

// Google Play's upload key: made once by Play-Anahtari.ps1 outside this folder; Play-Derle.ps1 asks its password and
// hands it over in EFELINGO_PLAY_PASS only for that build. Neither the key nor the password is ever written here.
val uploadKey = file(providers.environmentVariable("EFELINGO_PLAY_KEYSTORE").orNull
    ?: (System.getProperty("user.home") + "/.efelingo/play-yukleme.jks"))
val uploadPassword: String? = providers.environmentVariable("EFELINGO_PLAY_PASS").orNull

android {
    namespace = "com.efe.altyazitr"
    compileSdk = 36
    defaultConfig {
        applicationId = "com.efe.altyazitr"
        minSdk = 26
        targetSdk = 36
        versionCode = 8
        versionName = "1.7"
    }
    signingConfigs {
        create("upload") {
            storeFile = uploadKey
            storePassword = uploadPassword
            keyAlias = "efelingo"
            keyPassword = uploadPassword
        }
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
        // Google Play: the phone build (same manifest, so no key service either), as a bundle signed with the upload
        // key; Google signs what reaches the phones. Without the key and its password the bundle stays unsigned.
        create("play") {
            isMinifyEnabled = false
            signingConfig = if (uploadKey.isFile && uploadPassword != null) signingConfigs.getByName("upload") else null
            ndk { abiFilters += listOf("arm64-v8a") }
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
        getByName("play") { manifest.srcFile("src/phone/AndroidManifest.xml") }
    }
    packaging { jniLibs { useLegacyPackaging = true } }   // a smaller file for the memory stick
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

/** AGPL-3.0: the app carries its licence and the notices of its parts (tv/LICENSE, tv/NOTICE) for the Lisanslar page. */
abstract class LegalTexts : DefaultTask() {
    @get:InputFiles @get:PathSensitive(PathSensitivity.NAME_ONLY) abstract val texts: ConfigurableFileCollection
    @get:OutputDirectory abstract val folder: DirectoryProperty

    @TaskAction fun copy() {
        val legal = folder.get().asFile.resolve("legal")
        legal.deleteRecursively()
        legal.mkdirs()
        texts.files.forEach { it.copyTo(legal.resolve(it.name)) }
    }
}

androidComponents {
    onVariants { variant ->
        val task = tasks.register<LegalTexts>("legalTexts" + variant.name.replaceFirstChar { it.uppercase() }) {
            texts.from(rootProject.file("LICENSE"), rootProject.file("NOTICE"))
        }
        variant.sources.assets?.addGeneratedSourceDirectory(task, LegalTexts::folder)
    }
}

dependencies {
    implementation("com.google.mlkit:text-recognition:16.0.1")
    implementation("com.google.mlkit:translate:17.0.3")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20240303")
}
