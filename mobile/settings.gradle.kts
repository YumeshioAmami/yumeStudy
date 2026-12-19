pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        exclusiveContent {
            forRepository {
                maven {
                    url = uri(providers.gradleProperty("yumeCoreMavenDir").orElse("build/yumeCore-maven").get())
                }
            }
            filter { includeGroup("com.yume") }
        }
        google()
        mavenCentral()
    }
}

rootProject.name = "yumeStudy-mobile"
include(":app")
