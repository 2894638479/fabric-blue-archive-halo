# 多版本维护

在同一条长期分支维护 2.0。旧分支和旧工作树只用来查历史或对照旧包，构建、检查和 CI 都不读取它们。不同版本产物是独立 jar，不是需要叠装的模块。

## 怎么构建

各构建工程和 [CI 预下载工程](../gradle/ci-kotlin)共用 [Kotlin 插件版本和解析规则](../gradle/halo-kotlin-plugins.gradle)。CI 在矩阵开始前预下载 Kotlin 编译器、序列化插件、Fabric Language Kotlin 及其传递依赖、Fabric / Architectury Loom 插件和 Forge 1.x 配置期的 Installertools。只取构建依赖和依赖元数据，不应用 Loom，不下载游戏或资源。

- [Fabric 构建](../gradle/halo-fabric.gradle)把 Mod Menu 限定在 Terraformers 仓库；在 Mojang 库仓库中排除 `org.jetbrains.kotlin`、`org.jetbrains.kotlinx` 和 `org.jetbrains:annotations`，让它们使用正常的 Maven 元数据。否则 Loom 可能先通过 Mojang 仓库的备用地址向 Central 逐个探测裸 JAR，即便只读缓存已经有了 POM 和文件。Actions 的临时构建环境还移除该仓库的备用 JAR 地址，避免对只有 POM 的父模块请求不存在的 JAR。正常 Central 仓库照常使用；不改本地仓库地址，以免使既有离线缓存失效。
- 预下载工程从 Fabric Language Kotlin 的依赖图读取序列化 JVM 版本，补齐同版本的多平台元数据；并从 JitPack 预取已固定版本的 KotlinMCUI Core，解析编译时所需的 API 变体及其 SLF4J 依赖。不下载图形或 Headless 后端，不改 Halo 的依赖版本。
- Forge / NeoForge 1.x 与预下载工程共用 [Loom 版本和仓库](../gradle/halo-architectury.gradle)。各版本独立解析，避免依赖仲裁丢掉旧版。升级 Loom 时要复查所需的 `kotlin-metadata-jvm` 和 `annotations` 版本。加载器分发包与对应的 `net.neoforged:neoform`、`de.oceanlabs.mcp:mcp_config` 映射包不向 Central 查询，以免对无关仓库的限流阻止正常解析。
- Architectury Loom 的插件依赖和 CI 预下载都把 `net.minecraftforge` 及 `de.oceanlabs.mcp:mcinjector` 限定在 Forge 仓库。仅在 Central 中排除 `DiffPatch` 等模块不够：插件门户也可能把请求转发到 Central。预下载从 `dev.architectury.loom` 的插件标记 POM 开始解析，避免只缓存实现 JAR、全新 Gradle 用户目录仍需请求标记。
- 预下载工程按 CI 构建计划和 `gradle/targets.json` 选择加载器。Forge 1.x 按目标分别解析 `fmlloader` 及其传递依赖，使用 Gradle 的 `java-base` 提供标准 JVM 变体和 Maven BOM 规则，不取 Forge 安装包或 userdev。Forge / NeoForge 1.x 的 FML、JarJar、ModLauncher 等走加载器仓库；Loom 动态查找的 `dev.architectury:mixin-patched` 只查 Architectury 仓库，防止无关仓库的版本列表请求被限流。
- 有 Forge 1.x 任务时，额外预取该系列共用的少量独立库。userdev 直接指定的版本可能不同于 `fmlloader` 选中的版本，例如 JLine 3.25.1。每项单独解析且不递归，不拉取 JNA 原生库，也不改变模组依赖。
- Forge / NeoForge 1.x 还按系列预取 `binarypatcher` 的运行库（如 XZ、javaxdelta），过滤工具本体。升级加载器时，对照缓存中 userdev 的 `config.json` 核查 `binpatcher.version`、`libraries`、`modules` 和 `extraDependencies`。这些只是 CI 缓存提示；若有遗漏，游戏工程仍按实际依赖解析。
- NeoForge 按各自的 `loaderVersion` 选择 `neoforge-dependencies` 的 API 变体（含 MixinExtras），传递依赖按运行时解析（含 at-modlauncher）。不取 NeoForge 本体、NeoForm、游戏或原生库。
- 若本批包含 NeoForge 26.x，另取 [ModDevGradle 的固定版本](../builds/neoforge-modern/gradle.properties)，只作为依赖数据，不应用插件。构建仍使用插件门户和 NeoForge 仓库，其 `gradle-idea-ext` 依赖不向 Central 查询。可用 `bash gradlew -p gradle/ci-kotlin warmLoomMetadata` 复测缓存；不设 `HALO_CI_TARGETS` 默认覆盖全表。预取失败仍走正常解析，不放宽现有重试条件。
- 预下载工程中的 `libraryMetadata` 记录已维护版本的客户端库所引用的 Maven 父 POM 和导入的 BOM。每个版本单独取 `@pom`，不取游戏库 JAR。这里不会给任何模组加依赖或锁定版本。新增版本不依赖此清单；若日志里出现来自 Central 的父 POM 或 BOM 限流，核对客户端库的 POM 后补充缓存提示。
- 构建矩阵最多并行 12 个目标，只共享本次运行的 Gradle `modules-2` 只读缓存，排除锁和清理记录。预下载失败则各目标照常在线解析。候选组装仅下载加载器版本产物，发布任务不预下载插件。

仅 GitHub Actions 的在线 `build` 可重试。任务执行前的 Kotlin 插件解析失败等 10 秒。明确的 Maven Central 下载 HTTP 429 随机等 20～45 秒，适用于配置期，或单一 Java / Kotlin 编译任务在开始编译前解析对应 `compileClasspath` 或 `clientCompileClasspath` 失败的情况。保留原日志，合计最多以 `--info` 重试一次。不重试编译错误、测试失败、上传或发布。

仓库根目录，使用 JDK 25 和 Python 3.12。构建入口只依赖 Python 标准库和仓库内的 Gradle Wrapper；运行完整工具测试还需安装 `tools/requirements-release.txt`。

```text
python tools/halo.py list
python tools/halo.py status
python tools/halo.py check
python tools/halo.py build fabric-26.2
python tools/halo.py build forge-26.2 forge-26.1.2 forge-26.1.1 forge-26.1
python tools/halo.py build neoforge-26.2 neoforge-26.1.2 neoforge-26.1.1 neoforge-26.1
python tools/halo.py build fabric-1.21.5
python tools/halo.py build fabric-1.20.1
python tools/halo.py build neoforge-1.21.11 neoforge-1.21.10 neoforge-1.21.9
python tools/halo.py build neoforge-1.21.8 neoforge-1.21.7 neoforge-1.21.6 neoforge-1.21.5
python tools/halo.py build neoforge-1.21.4 neoforge-1.21.3 neoforge-1.21.2 neoforge-1.21.1
python tools/halo.py build neoforge-1.20.6 neoforge-1.20.4
python tools/halo.py build forge-1.21.11 forge-1.21.10 forge-1.21.9
python tools/halo.py build forge-1.21.8 forge-1.21.7 forge-1.21.6 forge-1.21.5
python tools/halo.py build forge-1.21.4 forge-1.21.3
python tools/halo.py build forge-1.21.1 forge-1.20.6 forge-1.20.4 forge-1.20.1
python tools/halo.py build --all --plan
python tools/halo.py build --affected
python tools/halo.py verify --affected HEAD~1 --plan
python tools/halo.py verify --all --plan
```

`check` 不启动 Gradle。它会核对目标、映射、适配器、GUI 发现文件，并拒绝同一目标中重复的源码路径和非 GUI 源码对 UI 库的直接导入。`build` 先做这些检查，再调用对应工程，核对最终 jar 的版本、依赖和 UI 入口。Fabric 构建还会执行几何、像素分类、分享与持久化回归。缓存完整时可加 `--offline`。这些步骤都不启动 Minecraft。

| 目标 | 工程 / 映射 | 渲染适配器 | 游戏内后端 | 当前范围 |
| --- | --- | --- | --- | --- |
| fabric-26.2 | 根工程 / modern | 26.2 | alpha.35.1 | 基准，可列入候选 |
| fabric-26.1.2、fabric-26.1.1、fabric-26.1 | 根工程 / modern | 共用 26.1 | 待适配 | 开发实装 |
| fabric-1.21.11 | builds/fabric-legacy / Yarn | 1.21.11 + queued-setup | 待适配 | 开发实装 |
| fabric-1.21.9、fabric-1.21.10 | builds/fabric-legacy / Yarn | 1.21.9 + queued | 待适配 | 开发实装 |
| fabric-1.21.6、fabric-1.21.7、fabric-1.21.8 | builds/fabric-legacy / Yarn | 1.21.5 + pipeline-fog | 待适配 | 开发实装 |
| fabric-1.21.5 | builds/fabric-legacy / Yarn | 1.21.5 + pipeline | 待适配 | 开发实装 |
| fabric-1.21.2、fabric-1.21.3、fabric-1.21.4 | builds/fabric-legacy / Yarn | 1.21.1 + state | 待适配 | 开发实装 |
| fabric-1.21.1 | builds/fabric-legacy / Yarn | 1.21.1 + entity | 待适配 | 开发实装 |
| fabric-1.20.4、fabric-1.20.6 | builds/fabric-legacy / Yarn | 1.20.1 + entity-120 | 待适配 | 开发实装 |
| fabric-1.20.1 | builds/fabric-legacy / Yarn | 1.20.1 + entity-120 | alpha.35.1 | 可列入候选 |
| neoforge-26.2 | builds/neoforge-modern / official | 26.2 | 待适配 | 组件预检 |
| neoforge-26.1.2、neoforge-26.1.1、neoforge-26.1 | builds/neoforge-modern / official | 共用 26.1 | 待适配 | 组件预检 |
| neoforge-1.21.11 | builds/neoforge / Yarn | 1.21.11 + queued-setup | 待适配 | 组件预检 |
| neoforge-1.21.9、neoforge-1.21.10 | builds/neoforge / Yarn | 1.21.9 + queued | 待适配 | 组件预检 |
| neoforge-1.21.6、neoforge-1.21.7、neoforge-1.21.8 | builds/neoforge / Yarn | 1.21.5 + pipeline-fog | 待适配 | 组件预检 |
| neoforge-1.21.5 | builds/neoforge / Yarn | 1.21.5 + pipeline | 待适配 | 组件预检 |
| neoforge-1.21.2、neoforge-1.21.3、neoforge-1.21.4 | builds/neoforge / Yarn | 1.21.1 + state | 待适配 | 组件预检 |
| neoforge-1.21.1 | builds/neoforge / Yarn | 1.21.1 + entity | KFF | 可列候选（Modrinth / GitHub） |
| neoforge-1.20.6 | builds/neoforge / Yarn | 1.20.1 + entity-120 | 待适配 | 组件预检 |
| neoforge-1.20.4 | builds/neoforge / Yarn | 1.20.1 + entity-120 | 待适配 | 组件预检 |
| forge-26.2 | builds/forge-modern / official | 26.2 | 待适配 | 组件预检 |
| forge-26.1.2、forge-26.1.1、forge-26.1 | builds/forge-modern / official | 共用 26.1 | 待适配 | 组件预检 |
| forge-1.21.11 | builds/forge / Yarn | 1.21.11 + queued-setup | 待适配 | 组件预检 |
| forge-1.21.10、forge-1.21.9 | builds/forge / Yarn | 1.21.9 + queued | 待适配 | 组件预检 |
| forge-1.21.8、forge-1.21.7、forge-1.21.6 | builds/forge / Yarn | 1.21.5 + pipeline-fog | 待适配 | 组件预检 |
| forge-1.21.5 | builds/forge / Yarn | 1.21.5 + pipeline | 待适配 | 组件预检 |
| forge-1.21.4、forge-1.21.3 | builds/forge / Yarn | 1.21.1 + state | 待适配 | 组件预检 |
| forge-1.21.1 | builds/forge / Yarn | 1.21.1 + entity | 待适配 | 组件预检 |
| forge-1.20.6、forge-1.20.4 | builds/forge / Yarn | 1.20.1 + entity-120 | 待适配 | 组件预检 |
| forge-1.20.1 | builds/forge / Yarn | 1.20.1 + entity-120 | KFF / KLF | 可列候选（Modrinth / GitHub） |

**维护范围和安装范围不同。** 当前 18 个 MC 版本，52 个开发目标（18 Fabric、17 Forge、17 NeoForge）。只有表中可列候选的 4 项开放发布，其余均未开放，不能据此混装其他版本的后端。

- Fabric 的“开发实装”指完整 Halo 与公开 35.1 Headless 组合包。包内声明允许 MC `>=1.20.1`，可用于隔离回归；不等于发布平台已逐版标注兼容，也不表示有图形后端。光影可见性另看每个场景的报告。
- Forge / NeoForge 的“组件预检”只覆盖[真实加载器中的回调和绘制](#批量原生预检不需要-kotlinmcui)，不是加载了完整 Halo 的实装。没有匹配的公开依赖时不要尝试安装。Forge 没有 1.21.2 的对应发行条目；NeoForge 1.20.1 没有独立目标。

`backend` 列只表示游戏内图形后端。对 Fabric，根 `gradle.properties` 的 `kotlinmcui_headless_minecraft` 是已核对公开 Core 与 Headless 发行元数据、实测通过的 MC 精确版本清单，不是加载器的宽泛版本范围。升级时重新核对独立后端、组合包两个 SHA-256，并将 `kotlinmcui_headless_reviewed_core` 设为本次核对的 Core 版本；未重新核对的 MC 从清单移除并关闭 `releaseReady`。

产物：`build/targets/<目标>/libs/*+<加载器>.jar`，不要用 sources 或开发 jar 做生产验证。直接使用 Gradle 时，根工程默认 26.2，旧版工程默认 1.21.1。例如：

```text
./gradlew -PhaloTarget=fabric-26.1.2 -PhaloHeadless=/path/to/KotlinMCUI-backend-1.0.0-alpha.35.1+headless+fabric.jar checkHaloClient
./gradlew -p builds/fabric-legacy -PhaloTarget=fabric-1.20.1 build
./gradlew -p builds/fabric-legacy -PhaloTarget=fabric-1.20.1 -PwithHaloUi runClient
```

`python tools/halo.py coverage` 联网检查 Modrinth 对当前 Core 的公开版本标注（`--json` 附各文件版本 ID）。按加载器和 MC 精确匹配 Core、Headless 独立及组合包，分列匹配的图形包。仅用于发现待审版本，不验证文件内容、运行环境或 CurseForge，也不更改发布开关。

## Forge 与 NeoForge（原生 JavaFML）

### Forge 与 NeoForge 26.x

三种加载器都用 JDK 25 和官方名，共用 `src/families/fabric-modern/client` 中的渲染、缓存和 UI 桥接。`client/fabric` 仅供 Fabric 编译，两个 JavaFML 入口的 `stages/modern` 只注册信标渲染器，缓存统一在 `LevelRendererMixin` 提交一次。没有匹配的公开依赖及实装验收前，原生 26.x 目标不得进入候选包。

| MC | Forge | NeoForge | 区块实体提交参数 | RenderSetup 构造器 |
| --- | --- | --- | --- | --- |
| 26.2 | 65.1.10 | 26.2.0.95 | SubmitNodeCollector | 无 bufferSize |
| 26.1.2 | 64.1.8 | 26.1.2.130 | SubmitNodeStorage | 带 bufferSize，Forge 另有采样器 Map |
| 26.1.1 | 63.0.2 | 26.1.1.15-beta | 同上 | 同上 |
| 26.1 | 62.0.9 | 26.1.0.19-beta | 同上 | 同上 |

- [Forge](../builds/forge-modern/build.gradle) 使用 ForgeGradle 7.0.42，Mavenizer 首次生成游戏依赖需要额外时间和内存（反编译堆上限 4G）。[NeoForge](../builds/neoforge-modern/build.gradle) 使用 ModDevGradle 2.0.151 和 FML 11，直接打二进制补丁。两者[共用构建逻辑](../gradle/halo-fml-modern.gradle)，从相应适配器的 official access widener 生成并打包同一份 `META-INF/accesstransformer.cfg`。
- Forge 26.x 即使已有成品，Mavenizer 仍可能需要刷新启动器清单。若 `--offline` 失败且日志同时指向 `downloadLauncherManifest` 和 `Offline mode is enabled`，联网后只重跑对应目标（如 `python tools/halo.py build forge-26.2`），无需清空整个 Gradle 缓存。离线测试客户端与离线构建是两件事。
- `RenderSetupMixin` 在构造完成时读取实际的 `textures`，不再复制不同加载器的参数列表。用 `python tools/halo.py build` 而不是只运行 Gradle：[校验器](../tools/fml_modern.py) 对照两个加载器各自打过补丁的游戏字节码，检查唯一的构造器、纹理字段、玩家和信标重载、雾效调用点。

#### Java 25 原生环境预检

用官方安装器为每个确切版本准备独立的客户端目录，包含 `versions/<profile>/<profile>.json` 和 `libraries/`。另需相应 Fabric Loom 客户端、资源索引和 Linux 原生库缓存。只读安装资料，不用启动器账号、存档或 mods。运行于隔离的 Linux/Xvfb，Windows 经 WSL；无桌面回退。

```text
python tools/fml_smoke.py forge-26.2 preflight --check-pass --instance <Forge独立客户端目录> --offline
python tools/fml_smoke.py neoforge-26.2 preflight --check-pass --instance <NeoForge独立客户端目录> --offline
```

- Forge 的 profile 为 `<mc>-forge-<版本>`，使用 ForgeBootstrap、client 与 universal、`-XX:+UseCompactObjectHeaders`，ModList 与注册渲染器的总线为静态接口。NeoForge 的 profile 为 `neoforge-<版本>`，使用 FML 11 的 `net.neoforged.fml.startup.Client`、`minecraft-client-patched` 与 NeoForge universal。不要交叉复用参数。
- 测试世界写入 `Version.Id` 和 `data/minecraft/world_gen_settings.dat`。26.1 与 26.2 的屏幕、HUD 和截图差异在 [View](../tools/fml-test/official) 中处理。
- 单项 `fml_smoke.py ... preflight` **不安装 Halo 或 KotlinMCUI**。默认验证 Java 25、静音、鼠标保护、信标底座与光柱、两种视角及截图。加 `--check-pass` 时需先构建，探针直接使用该 jar 的 `RenderSetupMixin` 和 `LevelRendererMixin`，核对纹理可用、每帧恰好提交一次；替代绘制的[计数器](../tools/fml-test/dispatch)不随成品分发。
- 预检禁止传入 `--mod` 和候选包。日志与原图在 `build/production-test/preflight/`，其中的原版场景与回调计数不能当成 Halo 渲染、光影、配置或发布证据。有对应依赖后再用 `headless`、`direct`、`edit` 等模式或 `halo.py verify --native` 验收；没有原生配置文件时 `--all` 跳过，显式点名则报错。

### Forge 与 NeoForge 1.x

NeoForge 1.20.4、1.20.6、1.21.x 沿用同一 MC 版本的 Fabric Yarn 映射和共享渲染代码。除 `renderHook` 外，`levelStage` 从 [stages](../src/loaders/neoforge/stages) 选择一个信标缓存渲染入口：

| MC | NeoForge / FML | levelStage | 重点检查 |
| --- | --- | --- | --- |
| 1.20.4 | 20.4.253 / 2 | enum | Java 17、FML 2 宿主、原生方法名、RGB 浮点数组 |
| 1.20.6 | 20.6.144 / 3 | enum | 原生方法名、RGB 浮点数组、直接传入部分刻 |
| 1.21.1 | 21.1.219 / 4 | enum | `renderLevel`、玩家实体 |
| 1.21.2 | 21.2.1-beta / 4 | enum | 共享 state 渲染适配器 |
| 1.21.3 | 21.3.100 / 5 | enum | 同 1.21.2 |
| 1.21.4 | 21.4.161 / 6 | enum | `renderBlockEntities`、`LivingEntityRenderState` 重载 |
| 1.21.5 | 21.5.101 / 7 | enum | `CompiledSection`、新信标参数、管线访问规则 |
| 1.21.6 | 21.6.20-beta / 9 | typed | `SectionMesh`、新 `fog.FogRenderer.setupFog` 签名 |
| 1.21.7 | 21.7.25-beta / 9 | typed | 同 1.21.6 |
| 1.21.8 | 21.8.57 / 9 | typed | 同 1.21.6 |
| 1.21.9 | 21.9.16-beta / 10 | queued | 带视锥的四参数提取方法、`submitBlockEntities`、玩家 `submit` 重载 |
| 1.21.10 | 21.10.64 / 10 | queued | 同 1.21.9 |
| 1.21.11 | 21.11.48 / 10 | queued | `RenderSetup`、去掉布尔参数的雾效方法 |

- `enum` 过滤 `Stage.AFTER_ENTITIES`，`typed` 订阅 `RenderLevelStageEvent.AfterEntities`，两者和 Forge 使用 `loaders/fml/buffered` 直接提交缓存。
- `queued` 只注册信标渲染器，缓存由共享的 `QueuedWorldMixin` 在原版队列分发前提交一次，不再注册第二个世界渲染事件。信标去重的目标方法由各加载器单独指定，详见[渲染检查](render-check.md)。
- [FML 2 宿主](../src/loaders/neoforge/host/fml2)沿用 NeoForge 的依赖与 Mixin 表，但按 [1.20.4 元数据规范](https://docs.neoforged.net/docs/1.20.4/gettingstarted/modfiles/)打包为 `META-INF/mods.toml`。不套用 1.20.6 的映射补丁。此版 `@Mod` 没有 `dist`，入口先用 `FMLEnvironment.dist` 限定客户端，使用 `TickEvent.ClientTickEvent` 的 END 阶段和 `ConfigScreenHandler.ConfigScreenFactory`。
- [后续宿主](../src/loaders/neoforge/host/current)统一使用 `@Mod` 的 `dist` 限定、`ClientTickEvent.Post` 和 `IConfigScreenFactory`。两者共用客户端初始化与 UI 注册时机。`--affected` 按宿主和渲染入口分别选取目标。

#### NeoForge 1.x 生产环境

1.20.4 使用 Java 17，此后 1.x 使用 Java 21。启动器、启动参数和游戏分包也可能独立变化。使用各版本安装器生成的 `versions/neoforge-<版本>/` 与 `libraries/`。探针从版本清单读取准确的参数，不沿用相邻版本：

| MC | 启动器 | 启动目标与游戏包 |
| --- | --- | --- |
| 1.20.4、1.20.6、1.21.1～1.21.3 | BootstrapLauncher | `forgeclient`，模块路径及拆分包 |
| 1.21.4～1.21.8 | BootstrapLauncher | `neoforgeclient`，模块路径及拆分包 |
| 1.21.9 | FML 10 Client | 无 `--launchTarget` 和模块路径，仍用拆分包 |
| 1.21.10、1.21.11 | FML 10 Client | 无 `--launchTarget` 和模块路径，改为 `minecraft-client-patched` |

1.20.4 和 1.20.6 的配置页工厂接收 Minecraft 实例而不是 ModContainer。1.21.9～1.21.11 与 Forge 共用每帧提交及区块过滤探针。更早版本检查实际事件订阅和渲染器注册。

KotlinMCUI 35.1 的 NeoForge Headless 包仅支持 1.21.1，不跨版本复用。其余目标即使预检通过，也不算 Halo 实装验收。1.21.2、1.21.6、1.21.7、1.21.9 使用 NeoForge 的 beta 构建，不放宽发布校验。

Forge 和 NeoForge 使用原生 JavaFML 入口，Halo 不以 KFF 或 KLF 作为语言加载器。Forge 47.4.6 在构造函数接收 `FMLJavaModLoadingContext`，NeoForge 21.1.219 接收 `IEventBus`。保留原模组 ID `blue_archive_halo`、资源和配置前缀 `blue-archive-halo`。配置页走原生扩展点和 KotlinMCUI 35.1 的 `META-INF/kotlinmcui/entries`。Headless 不注册原生配置按钮。

**运行时不是可省略的。** Halo 需要 KotlinMCUI Core 35.1 和可见的 Kotlin 标准库、协程、序列化 Core/JSON。按所选后端安装它需要的运行环境，不要为 Halo 额外混装 KFF 和 KLF。以下为本地实装样本，不是下载清单或发布承诺。每个加载器使用同一个 Halo 生产 jar 切换组合；两个加载器之间不能混用 jar。

| 客户端 | KotlinMCUI 35.1 图形组合包 | KotlinMCUI 35.1 Headless 组合包 |
| --- | --- | --- |
| Forge 1.20.1 / Java 17 | [KFF 后端](https://modrinth.com/mod/kotlinmcui-backend/version/hGmU7Bbz) + KFF 4.12.0；KLF 后端 + KLF 2.15.0 原生包，或 KLF 2.15.0 的 kff-compat 包 + Preloading Tricks 4.0.1 | [KLF 后端](https://modrinth.com/mod/kotlinmcui-backend/version/8OGpAcjZ) + KLF 2.15.0 原生包，或 KLF 2.15.0 的 kff-compat 包 + Preloading Tricks 4.0.1；另测本地 KFF 版 + KFF 4.13.0 |
| NeoForge 1.21.1 / Java 21 | [KFF 后端](https://modrinth.com/mod/kotlinmcui-backend/version/zT4mzWun) + KFF 5.12.0 | [JavaFML 后端](https://modrinth.com/mod/kotlinmcui-backend/version/ImKgGdHo)，使用组合包自带的运行库，无 KFF/KLF |

`gradle/halo-fml.gradle` 使用 Architectury Loom + Yarn，`src/loaders/fml` 提供公共回调。渲染复用 `families/fabric-legacy`，信标缓存按上表选择事件或队列。Forge 的 phase 渲染目标与 NeoForge 1.20.4、1.20.6 共用渲染常量访问规则，只有 Forge 嵌套 MixinExtras。NeoForge 1.20.6 使用 [1.20.6 映射补丁](https://maven.architectury.dev/dev/architectury/yarn-mappings-patch-neoforge/)，误用 1.21 补丁会出现 renderHotbar 映射冲突。`tools/fml.py` 检查 jar 中的原生入口、声明、依赖、类引用、嵌套 jar、Mixin 命名空间和信标访问转换规则。

#### Forge 生产环境

| MC | Forge | Java | 正式客户端 | 信标缓存提交 |
| --- | --- | --- | --- | --- |
| 1.20.1 | 47.4.6 | 17 | BootstrapLauncher / SRG / CompiledChunk | 原矩阵栈 |
| 1.20.4 | 49.2.13 | 17 | ForgeBootstrap / SRG / CompiledSection | 原矩阵栈 |
| 1.20.6 | 50.2.17 | 21 | ForgeBootstrap / 官方名 / CompiledSection | 新矩阵栈、RGB 浮点数组 |
| 1.21.1 | 52.1.22 | 21 | ForgeBootstrap / 官方名 / CompiledSection | 新矩阵栈、ARGB 整数 |
| 1.21.3 / 1.21.4 | 53.1.16 / 54.1.22 | 21 | ForgeBootstrap / 官方名 / CompiledSection | 直接使用区块实体阶段的栈和相机 |
| 1.21.5 | 55.1.18 | 21 | ForgeBootstrap / 官方名 / CompiledSection | 同 1.21.4，改用渲染管线 |
| 1.21.6 / 1.21.7 / 1.21.8 | 56.0.9 / 57.0.3 / 58.1.26 | 21 | ForgeBootstrap / 官方名 / SectionMesh | 同 1.21.5，改用新版雾效 |
| 1.21.9 / 1.21.10 / 1.21.11 | 59.0.5 / 60.1.18 / 61.2.6 | 21 | ForgeBootstrap / 官方名 / SectionMesh | 提取区块实体时过滤，提交时入队 |

- [版本表](../gradle/targets.json)中的 `forgeBootstrap` 指正式客户端成员命名，不是编译期 Yarn 名称。49、50、52～65 的安装目录名均为 `<mc>-forge-<版本>`，启动参数为 `--launchTarget forge_client`，补丁客户端和 universal 都在类路径上；47 的旧模块路径和分包流程不变。
- `forgePack` 记录目标的资源包与数据包格式。Halo 和预检探针共用，启动前对照经过校验的原版客户端 `version.json`。1.20.1 保留 `pack_format: 15`，1.20.4～1.21.8 另带 `supported_formats`，自 1.21.9 改用 `min_format` 和 `max_format`。不要删去 `pack.mcmeta`：26.x 会停在加载警告，Quick Play 还可能报战利品修改器未就绪。
- 50/52 的开发包虽为 `universal-srg`，正式客户端却使用官方方法名。当前 Loom 已能直接输出匹配的 class、Mixin 选择器和访问规则，禁止再二次重映射。检查成品，不根据开发包名猜测。
- Forge 50/52 的补丁在实体渲染后把相机旋转矩阵传入两个矩阵参数，不能把它重新乘进信标矩阵。和原版的区块实体渲染一样使用独立栈，只在共用回调中做一次相机平移。47/49 继续使用事件提供的栈。
- 53～58 不再提供 `RenderLevelStageEvent`，改用 [pass](../src/loaders/forge/stages/pass)；它与 [event](../src/loaders/forge/stages/event) 互斥。Forge 把 `renderBlockEntities` 改为带视锥参数、返回轮廓标志的重载。只在该方法头部提交一次缓存，不能跟随区块列表循环提交。玩家注入目标改为 `LivingEntityRenderer.render(LivingEntityRenderState, …)`。
- 59～61 与 NeoForge 共用[四参数提取入口](../src/loaders/fml/queued)。实际循环在带视锥的 `extractVisibleBlockEntities` 中；`QueuedWorldMixin` 在 `submitBlockEntities` 结尾提交缓存，不注册第二个世界事件。Forge 给桶添加的 `getFluid()` 与 Yarn 同名；仅这三个目标用[单方法补丁](../src/loaders/forge/stages/queued/yarn.tiny)将原版方法映射为 `getContent()`，不关闭映射冲突检查。
- Forge 56 起使用 [EventBus 7](../src/loaders/forge/bus/typed)，1.x 的渲染器注册走模组事件组，玩家入场仅观察不取消，客户端 tick 仅监听 Post。此前使用 [经典总线](../src/loaders/forge/bus/classic)。注入阶段和事件总线独立选择。识别 Iris / Oculus 只查询已加载的模组 ID，不新增依赖，也不代表对应版本有可用光影组合。
- [原生探针](../tools/fml_smoke.py)在 49/50/52～61 上先校验安装清单与库摘要，再用 [javap 检查器](../tools/forge_client.py)对照被安装器实际打过补丁的客户端，验证阶段、区块过滤、玩家、信标和雾效目标。需要 JDK 中的 javap。安装版本不符或关键重载变化应报错，不切换到别的加载器。
- 所有 ForgeBootstrap 目标（49 及以上）的测试探针等待标题页加载完成，再通过游戏自身的单人世界入口打开测试存档。1.20.4、1.20.6 和 1.21.5 均出现过 Quick Play 在战利品修改器就绪前启动集成服务器的问题。Forge 47 和 NeoForge 保留快速启动；该处理不打入 Halo 成品。
- Forge 47 和 49 的隔离探针在本地集成服务器线程上用测试玩家本人的指令源搭建场景，不连续发送聊天包，避免 1.20.1 将同一刻的连续指令判为乱序并断开。仍需客户端实际收到场景并通过画面检查。

```text
python tools/halo.py build forge-1.21.1
python tools/fml_smoke.py forge-1.21.1 preflight --check-pass --instance <独立客户端目录> --offline
python tools/halo.py build forge-1.21.4
python tools/fml_smoke.py forge-1.21.4 preflight --check-pass --instance <独立客户端目录> --offline
python tools/halo.py build forge-1.21.11
python tools/fml_smoke.py forge-1.21.11 preflight --check-pass --instance <独立客户端目录> --offline
```

单项 `preflight` 默认只检查原版场景。加 `--check-pass` 后，探针会先检查本地开发 jar，再原样取出实际的信标回调代码。计数器在世界渲染方法的头尾独立计数，每帧必须恰好触发一次，至少观测 16 帧。

- **事件入口**（Forge 1.20.1～1.21.1、NeoForge 1.20.4～1.21.8）：将实际加载器提供的上下文或事件总线交给成品中的 `BeaconStageKt`，按需带入 `ForgeEventsKt` 或 `TickProgressKt`。构造渲染器时必须能观测到注册结果。测试替身只画原版光柱，信标缓存的最终绘制替换成计数器。此类预检把构建缓存内与编译器同版本的 Kotlin 标准库放上测试类路径，检查其散列；不加载 KFF、KLF 或 KotlinMCUI，不写入发布包。
- **注入入口**（`pass`、`queued`）：从已校验的开发 jar 中原样抽出对应 Java 注入类。`queued` 还检查 Linux 临时目录中最终变换后的 `LevelRenderer`，信标过滤必须在区块实体提取阶段出现恰好一次。只检查方法声明不能证明 MixinExtras 已完成注入。在 60/61 的独立实例中，仅靠安装清单里的 MixinExtras 仍会漏掉过滤，Yarn 版继续通过 JarJar 声明并嵌套，不要求玩家单独安装。

单项原版场景与计数探针不验证光环像素或配置页，不可用于发布。要测实际光环绘制，请用下面的 `--render`。正式验收必须提供当前目标的依赖和 Halo，见下文。

### 批量原生预检（不需要 KotlinMCUI）

用 `preflight` 批量执行上面的原生预检。和 `verify` 一样需要安装 `tools/requirements-release.txt`，仅使用隔离环境。先列出计划，再构建对应版本，最后指定自己信任的安装目录。下面以一个有多个 Forge profile、一个有多个 NeoForge profile 的安装目录为例：

```text
python tools/halo.py preflight --affected HEAD~1 --plan
python tools/halo.py build forge-26.2 neoforge-26.2
python tools/halo.py preflight forge-26.2 neoforge-26.2 --instance <Forge目录> --instance <NeoForge目录> --offline
python tools/halo.py preflight forge-26.2 neoforge-26.2 --instance <Forge目录> --instance <NeoForge目录> --render cached --offline
python tools/halo.py preflight forge-26.2 neoforge-26.2 --instance <Forge目录> --instance <NeoForge目录> --render direct --offline
python tools/halo.py preflight --all --plan
python tools/halo.py preflight-report
```

- 点名目标、`--affected [基准]` 和 `--all` 三选一。后两者只选支持预检的版本，不会把其他版本算作通过。点名不支持的版本则报错。未提供 `--instance` 的 `--plan` 仅列出需要的 profile，不搜索本机目录。
- 可重复传 `--instance`。按安装清单路径精确匹配，每个选中目标必须在且只在一个目录中找到，缺失或有歧义时不启动任何客户端。可加 `--linux-root` 和 `--wsl-distro`。
- 所有已登记原生目标默认检查原版场景及每帧回调，并按入口检查渲染器注册、区块过滤或纹理读取。对应的本地开发 jar 缺失或无效会失败，不会自动降级。只检查原版场景时显式加 `--vanilla`，此时不用构建 Halo，也不需要 Kotlin 标准库。
- 要看实际绘制，另跑 `--render cached`（信标缓存）与 `--render direct`（关闭缓存）。这两种**渲染组件测试**与每帧计数分开，不能与 `--vanilla` 混用。均要求底座、原版光柱、品红外环、青色内环通过像素检查，并要求第三人称出现黄色玩家环，第一人称不出现。不会在不满足条件时换图或退回仅测启动。
- [组件选择器](../tools/fml_render.py)先检查本地成品，按渲染注册、客户端 tick 和 Mixin 的引用关系提取所需类，保留原始字节码、访问规则、Mixin 配置和白色纹理。测试探针调用成品的渲染注册和缓存维护，使用构建缓存里固定版本的 Kotlin 标准库与序列化库，记录来源 jar 的 SHA-256，并逐项比对探针内容。不会加载 Halo 的模组入口、KotlinMCUI 或伪造后端，不能验证完整安装链、菜单入口或光影。
- 信标平台横跨四个区块，客户端确认相机落脚点、九块铁、玻璃和有效光柱连续 3 刻就绪后，使用原版流程重建一次可见性与网格。重建前不等待旧的全局渲染队列清空（NeoForge 1.21.7 曾在这里超时）。只有重建后场景仍完整、地形上传连续 3 刻完成才拍照。仍按原阈值检查截图；不依据像素重拍，也不能用服务端指令成功代替画面。
- 逐个启动并记录结果，单项运行失败仍检查其余目标，最终返回非零。报告在 `build/production-test/preflight/batches/<时间>/report.html`，附截图、日志与 `summary.json`。FML 分包直接复制到 Linux 临时目录并核对摘要，报告中不再为每项测试保留整份游戏。**预检不写入 `status` 或候选验收记录。** 完整安装、光影与 UI 仍须通过下一节的实装回归。
- 运行 `python tools/halo.py preflight-report` 离线生成 预检对照页 `build/production-test/preflight/compare.html` 和同目录的 `compare.json`，不启动客户端。每个原生目标并列显示回调、缓存和直绘，点击截图可打开原图。仅原版场景的 `--vanilla` 不参与比较。
- 每列按批次时间选最新记录，失败、未完成或过期不会退回旧的通过记录。回调比对当前分发代码，组件另核对本地 jar 的 SHA-256、探针、缓存开关、日志和截图；更换来源 jar 后需重新运行对应的组件预检。报告只供排查，不检查本地源码是否已经重建。

### 隔离客户端回归

先构建对应目标。准备可信的安装器客户端目录（含 `versions/<profile>/<profile>.json` 与完整的 `libraries`）、本机 Loom 客户端和资源缓存、Linux JDK、Xvfb。使用 WSL2 时按需加 `--linux-root` 和 `--wsl-distro`，缓存完整可加 `--offline`。仅在 Linux 私有显示和空音频设备上运行，绝不回退到用户桌面。测试工具只读取已安装的版本与库，不使用启动器账号、存档、选项或 mods。用 `--mod` 逐个指定可信的后端、运行库和可选光影模组。临时测试模组不引入 Kotlin，也不随 Halo 分发。

| 模式 | 所需后端 | 额外检查 |
| --- | --- | --- |
| `headless` | Headless | 玩家环、信标环、原版光柱、无配置按钮、配置读写 |
| `direct` | Headless | 启动前就关闭客户端缓存，检查直绘并确认保存后仍是关闭 |
| `full` | 图形 | 从原生模组配置扩展打开，检查保存时机和 HUD 恢复 |
| `edit` | 图形 | 包含 full；再打开 KotlinMCUI 的列表，点击 Halo，切换客户端缓存、预览，返回列表后读盘并重新进入，确认修改保留 |
| `iris-off` | Headless | 安装光影模组，确认两张场景截图时光影均未启用 |
| `shader` | Headless | 同上，另传 `--pack`；截图时两次核对实际启用状态和包名，不接受启动后回退。像素未过阈值记为 REVIEW |

```text
python tools/fml_smoke.py forge-1.20.1 edit --instance <Forge客户端目录> --mod <Forge图形组合包.jar> --mod <对应运行库.jar>
python tools/fml_smoke.py neoforge-1.21.1 direct --instance <NeoForge客户端目录> --mod <NeoForge-Headless组合包.jar>
python tools/fml_smoke.py neoforge-1.21.1 shader --instance <NeoForge客户端目录> --mod <NeoForge-Headless组合包.jar> --mod <Iris.jar> --mod <Sodium.jar> --pack <光影包.zip>
python tools/halo.py status
```

- `edit` 通过测试客户端注册的 GLFW 回调操作控件，不移动系统鼠标。使用默认英文、960×540、GUI 缩放 2 的固定实例；布局改变时需复核坐标。检查的是两种配置入口和一个实际设置的保存，不代表所有控件都已验收。
- 光影回归使用 BSL v10.0。Forge 使用 [Oculus 1.8.0](https://modrinth.com/mod/oculus/version/iQ1SwGc3) + [Embeddium 0.3.31](https://modrinth.com/mod/embeddium/version/UTbfe5d1)，NeoForge 使用 [Iris 1.8.12](https://modrinth.com/mod/iris/version/t3ruzodq) + [Sodium 0.6.13](https://modrinth.com/mod/sodium/version/Pb3OXVqC)。光影 API 仅在测试模组中使用。
- `build/production-test/fml/report.html` 包含截图、日志和安装信息。每个用例保存 `case.json`、`isolated.json` 和实际安装文件。重新生成报告：`python tools/halo_report.py build/production-test/fml`。
- `status` 按目标和 Halo 文件哈希汇总原生与 Fabric 结果，各后端、光影包和模式分别保留最近一次检查。原生用例文件缺失或哈希不符时不能标为 PASS。`status --modrinth` 仍只校验 Fabric 依赖文件。原生候选在统一命令或 fml_smoke.py 追加 `--candidate <目录> --sha <完整提交>`，再按[原生发布检查](release.md)运行 `native_qa.py`。实装通过不会自动开放发布。

## 三加载器统一实装

`halo.py verify` 使用各自的探针，不把 Fabric 后端复制到 FML。将本机路径写入不提交的 `build/native.json`；相对路径以 JSON 所在目录为准。只填可信实例和 jar，使用真实文件名，以下文件名仅为占位：

```json
{
  "forge-1.20.1": {
    "instance": "instances/forge",
    "bare": ["forge-headless-bundle.jar", "klf.jar", "preloading.jar"],
    "split": ["core.jar", "forge-headless.jar", "klf.jar", "preloading.jar"],
    "edit": [["forge-kff-bundle.jar", "kff4.jar"], ["forge-klf-bundle.jar", "klf.jar", "preloading.jar"]],
    "graphics": ["oculus.jar", "embeddium.jar"]
  },
  "neoforge-1.21.1": {
    "instance": "instances/neo",
    "bare": ["neo-headless-bundle.jar"],
    "split": ["core.jar", "neo-headless.jar"],
    "edit": [["neo-kff-bundle.jar", "kff5.jar"]],
    "graphics": ["iris.jar", "sodium.jar"]
  }
}
```

```text
python tools/halo.py verify fabric-1.20.1 forge-1.20.1 neoforge-1.21.1 --native build/native.json --mode direct --headless <Fabric-Headless.jar> --plan
python tools/halo.py verify --native build/native.json --candidate <候选目录> --sha <完整提交> --pack <BSL.zip> --pack <Complementary.zip>
```

- 去掉 `--plan` 才启动。原生目标只走独立 Linux/Xvfb；可附加 `--linux-root`、`--wsl-distro`、`--offline`。每个用例重新建实例，不自动扫描已有 mods。未点名时，候选默认检查清单内所有目标；无候选则检查 `--native` 中的目标，不传此选项仍默认 Fabric 26.2。
- 原生目标默认跑 `bare`（组合包及可选的独立 `split`）、`direct`（组合包关闭缓存）、`full`（逐组跑 `edit`，未配置则不默认跑）。`--mode` 可缩小范围；`menu` 仅适用于 Fabric。用 `--iris-off` 或 `--pack` 时在组合包上追加 `graphics`，自动加关闭光影的对照。只想单测某种原生组合仍可使用 `fml_smoke.py`。
- 显式选择的原生目标和候选必须有相应配置，不能自动略过；日常 `--affected`、`--all` 会打印缺少原生配置的 SKIP。报告见 `build/production-test/matrix/<批次>/report.html` 和 `results.json`。原生结果和单独探针共享 `status`、`native_qa.py` 检查，不能用少量用例替代完整发布检查。


## 改动放在哪里

- 旧版 Fabric 的 `adapter` 选择访问声明和版本专属源码。`renderHook` 对应 [hooks.json](../src/families/fabric-legacy/hooks.json) 中的一组源码目录，Gradle 和检查工具读取同一张表。每个目录只放有差异的代码，不能有同路径的类或资源。
- 1.20.1、1.20.4 和 1.20.6 共用 `entity-120`。1.20.6 开始渲染事件中的矩阵栈可空，维度类型键从 `dimensionEntry` 获取；沿用原缓存键，不能用世界 ID 直接替换维度类型 ID。1.20.4 使用 Java 17，1.20.6 使用 Java 21，不能从适配器名推算游戏 JVM。
- `entity` / `state` / `queued` 负责玩家入口，`argb` 共享 1.21.x 信标颜色、缓存和顶点格式，`phase` / `pipeline` 选择旧渲染层或独立管线。1.21.2～1.21.4 的着色器键和头部朝向字段单放在 `state-1214`。
- `world` 提供 1.21.5 及更早版本的区块列表和雾效入口。从 1.21.6 起，`world-1217` 提供区块列表；1.21.6 至 1.21.10 的雾效入口在 `fog-1217`，1.21.11 改用适配器中的新签名。
- 1.21.x 的 `buffered` 和 `queued` 二选一。前者直接写顶点，在 `AFTER_ENTITIES` 画缓存信标；后者在 `updateRenderState` 读取信标，在 `renderBlockEntities` 末尾统一提交缓存信标，执行队列时使用回调提供的矩阵。`pipeline-buffered` 只提供旧管线入口的 Mixin 清单；队列版另外声明 `QueuedWorldMixin`。
- 1.21.9、1.21.10、1.21.11 的玩家、信标渲染器都在 `queued` 中，共用 `pipeline` 中的管线设置、缓存和顶点格式。创建渲染层时，前两者使用 `layer-multiphase`（也供 1.21.5、1.21.6、1.21.7、1.21.8 使用），1.21.11 使用适配器中的 `RenderSetup`。
- 纯几何、颜色和分享协议放 `src/core`；缓存模型、文件和玩家设置放 `src/common`。共用代码只改一处，同步加 `src/renderCheck` 或 `src/shareCheck` 回归用例。
- Fabric 的两代 Loom 插件、映射和 Java 编译目标不同，分两个工程加载。两者统一应用 [halo-fabric.gradle](../gradle/halo-fabric.gradle)。同一代入口和渲染调用放 `src/families/<family>/client`；只在 API 不同时写 `src/adapters/<adapter>`。同一个类不要同时放两层。
- `src/gui` 是唯一 UI 源码根，两个入口调用同一 `ConfigPage()`，退出时保存并还原 HUD。屏幕类型、HUD 和玩家名由各系列的 `ClientBridge.kt` 提供。Mod Menu 16+ 在延迟注册时按 Core 的游戏屏幕工厂决定是否提供按钮；旧版会保留首次注册的工厂，点击时再判断能否创建屏幕。两条路径都不检查具体后端。
- 全局 `kotlinmcui_version` 固定一个公开的 Core；升级只改根 `gradle.properties` 和这一套 UI。Alpha 不根据 SPI 推断消费端兼容性。每个目标锁定编译所需的 Mod Menu API；`backend` 仅指定实装测试用的游戏内后端，不能用旧的 18 / 19 代替。构建不解析后端。
- `EditorSessions` 管理配置页的打开和关闭。所有入口关闭时保存一次；只有游戏屏幕会话会隐藏 HUD、启用世界内预览。多个游戏页面交叠时，最后一个关闭才恢复原 HUD，保存失败时也恢复。Mod Menu 直接创建游戏屏幕，Core 入口按当前 `screenFactory` 能力选择，不依赖后端 ID。这是宿主分离，不代表 Window / Web 已实装通过；有独立后端后仍需验证其会话和线程模型。

## 汇总实装证据

`python tools/halo.py status` 只读现有产物和测试数据，不构建、不启动游戏，也不访问远端。输出 `build/production-test/status.html` 和 `status.json`。发布前用 `python tools/halo.py status --candidate <候选目录> --sha <完整提交>` 在对应版本的工作树核对候选，单独生成 `status-<提交>.html` 和 JSON，只列清单中的目标。

- 产物列检查正式 jar 的内容和元数据，不代表已按当前源码重建。缺失或校验失败的包不继承历史实测。日常修改先 `build --affected`，再 `verify --affected`。
- 汇总 `verify` 在 `build/production-test/matrix/<日期-时间-微秒>` 下生成的批次及单独的 `fml` 用例。目标、MC、文件名、SHA-256 必须都与所选 jar 对应。按运行环境、模式和光影包名分别取最新记录；失败、缺依赖和待复核都不会被旧的成功覆盖。移除截图、日志或实例内 jar 后，相关成功记录会降为 `REVIEW`。查看具体环境、依赖和图像请点结果链接。
- 展开「渲染对照」，在同一行查看本体、直绘、关闭光影和不同光影包的实装结果。可以切换第三人称、信标、灰墙对照或只显示有未通过记录的行。每张图都来自该栏最近一次检查；新检查缺图时不会借用旧图。运行环境分行展示，包名相同时留意包的 SHA-256 前缀。Fabric 光影包缺失、摘要不符，或 1.x 光影缺少灰墙截图时，原来的 PASS 也会变成 REVIEW。
- 发布资格来自目标表和依赖审核，不因本地测试自动放行；报告不查询商店发布状态。只测过软件渲染不代表已测过真实显卡。

显式加 `--modrinth <独立Headless.jar> <组合包.jar>` 可联网核对 Modrinth 版本标注。先检查两个本地文件是否与仓库的 SHA-256 一致，再对独立后端、组合包和组合包内的 Core 分别按 SHA-512 查询公开元数据。只发送摘要，不上传文件；不会更改目标表或发布。结果另存为 `status-modrinth.html` 和 JSON。版本标注不齐全不等于渲染不兼容。

## 增加一个版本

1. 先在目标表增加 `fabric-<MC 版本>`，设 `releaseReady: false`。先复用同系列最近的 `adapter`，填写相应的 Fabric API 和映射。旧版必须标出与 MC 对应的 `yarn` 和 `renderHook`。先核对实际方法描述符，不能只按版本号猜。
2. 指定该游戏版本的 `modMenu`。没有匹配的游戏内后端时省略 `backend`，不排除 UI 源码或入口。游戏内后端可用后按对应版本填写该字段并补测配置页。
3. 跑 `check` 和目标的 `build`。只在实际签名、Mixin、访问声明或顶点提交变化时新增适配器。
4. 参照[渲染验证](render-check.md)，用实际 jar 分别验证游戏内配置、Headless 渲染及光影。未发布的后端记作待验证，不伪造依赖，不将编译当成实机通过。
5. 旧版按下节校对 remap。已核对公开依赖、通过 Headless 生产验证且审核同意后，可单独开放 `releaseReady`，不要求已有游戏内图形后端。push / PR 构建所有登记目标；[发布](release.md)只选清单里的目标，仍需审核候选包。

## 历史 Fabric 版本的调查顺序

优先维护有匹配后端的目标。已接入版本见上表；后续条目仅基于本地 Yarn 客户端签名，不表示整组已支持。不把未检查的版本按相邻版本号自动归组。`world-1217`、`fog-1217` 的名字来自最早移植的版本；1.21.6 经 Yarn 签名核对也使用这两个入口。

| 代表版本 | 核对过相同入口的版本 | 移植时先查 |
| --- | --- | --- |
| 1.21.2（已接入） | 1.21.3、1.21.4（已接入） | `LivingEntityRenderer.render` 传入渲染状态；仍用 `VertexConsumerProvider`、`ShaderProgramKeys` 和 `getTickDelta` |
| 1.21.5（已接入） | 1.21.6、1.21.7、1.21.8（已接入） | `RenderPipeline` 配合 `POSITION_COLOR` 与 `TRIANGLE_STRIP`，安装 Iris 时改为[原版信标四边形](render-check.md)，不修改共享管线；1.21.6、1.21.7、1.21.8 使用 `AbstractChunkRenderData` 和 `FogRenderer` |
| 1.21.9（已接入） | 1.21.10（已接入） | 玩家渲染改传 `OrderedRenderCommandQueue` 和 `CameraRenderState`；[Fabric 移除了旧世界渲染事件](https://fabricmc.net/2025/09/23/1219.html)，改在方块实体命令分发前提交缓存信标 |
| 1.21.11（已接入） | — | `RenderLayer.of` 改用 `RenderSetup`；`FogRenderer.applyFog` 少了布尔参数，转换后的方块视距从局部变量槽 9 改为 8 |

Forge / NeoForge 优先复用相同 MC 的渲染适配器，单独评估加载器事件、映射补丁及验证方式，不复制核心代码。参见 [Forge 下一批评估](forge-matrix.md)。


## 核对访问声明

构建、组装候选包和发布前复核都检查 jar 内的 MC 版本与映射命名空间。Fabric 26.x 的 `bahalo.accesswidener` 使用 `official`，直接与所选适配器的源文件逐行比对。旧版源文件为 `named`，生产 jar 必须为 `intermediary`。1.20.1 和 1.21.1 的 `renderBeam` 映射后同名但 JVM 参数签名不同。1.21.1～1.21.4 即使共用声明，也分别锁定映射指纹。

新增旧版目标、变更 `yarn` 或修改访问声明时：

1. 先让对应的 Loom 工程解析目标表锁定的 Yarn v2 依赖。新目标在 `releaseReady: false` 且尚无指纹时可先构建。已有目标如果检查失败，不要清空旧指纹来放行。
2. 运行 `python tools/widener.py fabric-1.20.1`（替换为相应目标）。工具从 Gradle 缓存里的 Yarn 映射独立推导类、字段、方法及完整描述符，不读取候选 jar。输出的 `widenerSha256` 绑定 Yarn 版本、源规则与预期 remap 规则，不含注释和空白。
3. 审核映射和源规则差异后，将新值写入目标表的 `widenerSha256`，重跑该目标的 `build` 和生产验证。候选复核只读取已审核的指纹、源文件和 jar，不需要下载映射。不要拿待验 jar 生成预期值。
