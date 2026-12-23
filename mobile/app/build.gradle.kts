plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}
abstract class BundlePhysics : Exec() {
    @get:OutputDirectory
    abstract val assetsDirectory: DirectoryProperty
}

val repo = rootProject.layout.projectDirectory.dir("..")
val bundlePhysics by tasks.registering(BundlePhysics::class) {
    workingDir(repo.asFile)
    inputs.files(listOf("physics.tsx", "physics.css", "math-spatial.tsx", "exam-408.tsx", "exam-408.css", "mobile-physics.tsx", "chat-markdown.ts",
        "kinematics.tsx", "kinematics.css", "api.ts", "drawing.tsx", "drawing.css").map { repo.file("frontend/$it") })
    inputs.files(repo.file("scripts/build-mobile-physics.mjs"), repo.file("package-lock.json"), repo.file("package.json"))
    assetsDirectory.set(layout.buildDirectory.dir("generated/physicsAssets"))
    doFirst {
        commandLine("node", "scripts/build-mobile-physics.mjs", assetsDirectory.get().dir("physics").asFile.absolutePath)
    }
}

val bundlePreview by tasks.registering(BundlePhysics::class) {
    workingDir(repo.asFile)
    inputs.files(listOf("file-preview.ts", "preview-page.ts").map { repo.file("frontend/$it") })
    inputs.file(repo.file("node_modules/pdfjs-dist/build/pdf.worker.min.mjs"))
    inputs.file(repo.file("preview.html"))
    inputs.file(repo.file("scripts/preview-pdf-assets.mjs"))
    inputs.files(repo.file("scripts/build-mobile-preview.mjs"), repo.file("package-lock.json"))
    assetsDirectory.set(layout.buildDirectory.dir("generated/previewAssets"))
    doFirst {
        commandLine("node", "scripts/build-mobile-preview.mjs", assetsDirectory.get().dir("preview").asFile.absolutePath)
    }
}
val bundlePhysicsRuntime by tasks.registering(BundlePhysics::class) {
    workingDir(repo.asFile)
    inputs.files(fileTree(repo.dir("backend")) {
        include("contracts.py", "pack_*.py", "physics_*.py", "study_math_*.py", "study_408_*.py", "study_drawing.py")
    })
    inputs.file(repo.file("scripts/bundle-mobile-physics-runtime.mjs"))
    inputs.file(repo.file("package-lock.json"))
    inputs.file(project.file("src/main/assets/physics-runtime/bridge.py"))
    assetsDirectory.set(layout.buildDirectory.dir("generated/physicsRuntimeAssets"))
    val wheelCache = rootProject.layout.buildDirectory.dir("pyodide-wheels")
    localState.register(wheelCache)
    doFirst {
        commandLine("node", "scripts/bundle-mobile-physics-runtime.mjs",
            assetsDirectory.get().dir("physics-runtime").asFile.absolutePath, wheelCache.get().asFile.absolutePath)
    }
}

android {
    namespace = "com.yume.study"
    compileSdk = 35

    defaultConfig {
        applicationId = "com.yume.study"
        minSdk = 26
        targetSdk = 35
        versionCode = 6
        versionName = "0.2.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        create("deviceTest") {
            initWith(getByName("debug"))
            applicationIdSuffix = ".devtest"
            matchingFallbacks += "debug"
        }
    }

    testBuildType = "deviceTest"

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    sourceSets["main"].assets.srcDir("../../modules")
}

androidComponents.onVariants { variant ->
    variant.sources.assets?.addGeneratedSourceDirectory(bundlePhysics, BundlePhysics::assetsDirectory)
    variant.sources.assets?.addGeneratedSourceDirectory(bundlePreview, BundlePhysics::assetsDirectory)
    variant.sources.assets?.addGeneratedSourceDirectory(bundlePhysicsRuntime, BundlePhysics::assetsDirectory)
}

kotlin {
    jvmToolchain(17)
}

dependencies {
    val composeBom = platform("androidx.compose:compose-bom:2024.12.01")
    implementation(composeBom)
    implementation("com.yume:yumeCore:0.2.0")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
    implementation("org.jsoup:jsoup:1.21.2")
    implementation("org.nanohttpd:nanohttpd:2.3.1")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.1")
    implementation("androidx.activity:activity-compose:1.10.0")
    implementation("androidx.compose.ui:ui")
    implementation("androidx.compose.ui:ui-graphics")
    implementation("androidx.compose.ui:ui-tooling-preview")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.lifecycle:lifecycle-runtime-ktx:2.8.7")
    androidTestImplementation("androidx.test:runner:1.6.2")
    androidTestImplementation("androidx.test.ext:junit:1.2.1")
    debugImplementation("androidx.compose.ui:ui-tooling")
}
