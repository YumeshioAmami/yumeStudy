# yumeStudy Android

## 构建

安装 JDK 17 和 Android SDK 35。将 yumeCore 0.2.0 的 Maven 发布包解压到本目录的 `build/yumeCore-maven/`，解压后的目录应包含 `com/yume/`。也可在 Gradle 命令中用 `-PyumeCoreMavenDir=绝对路径` 指定已有 Maven 仓库。

构建前在仓库根目录用 Node.js 22.12 或更新版本运行 `npm ci`，以便打包两端共用的物理图解组件。在本目录运行 `.\gradlew.bat :app:assembleDebug`。APK 输出到 `app/build/outputs/apk/debug/app-debug.apk`，使用 `adb install -r app/build/outputs/apk/debug/app-debug.apk` 安装。

首次构建 Android 时会下载高中物理离线运行时所需的 Pyodide 依赖轮子，并校验 Pyodide 锁文件中的 SHA-256。轮子缓存于 `build/pyodide-wheels/`，与运行时及物理源码一起打进 APK。

手机端在设置 → 模型连接中填写 OpenAI 兼容接口地址和模型名称；设置 → yumeCore 生态可允许配对、选择发现的设备或填写设备地址，配对后手动双向同步学习数据和附件。笔记和主题知识库资料由手机端本地存储，再按共享模块及附件引用同步。

[手机端前端设计](../docs/14.手机端前端设计.md)
