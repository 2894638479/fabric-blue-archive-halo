# 多版本维护

在同一条长期分支维护 2.0。旧分支和旧工作树只用来查历史或对照旧包，构建、检查和 CI 都不读取它们。不同版本产物是独立 jar，不是需要叠装的模块。

## 怎么构建

仓库根目录，使用 JDK 25 和 Python 3.12。构建入口只依赖 Python 标准库和仓库内的 Gradle Wrapper；运行完整工具测试还需安装 `tools/requirements-release.txt`。

```text
python tools/halo.py list
python tools/halo.py check
python tools/halo.py build fabric-26.2
python tools/halo.py build fabric-1.21.5
python tools/halo.py build fabric-1.20.1
python tools/halo.py verify --all --plan
```

`check` 不启动 Gradle。它会核对目标、映射、适配器、GUI 发现文件，并拒绝同一目标中重复的源码路径和非 GUI 源码对可选 UI 的直接导入。`build` 先做这些检查，再调用对应工程，执行几何、像素分类、分享与持久化回归，并核对最终 jar 的版本、依赖和 UI 入口。缓存完整时可加 `--offline`。这些步骤都不启动 Minecraft。

| 目标 | 工程 / 映射 | 渲染适配器 | KotlinMCUI | 当前范围 |
| --- | --- | --- | --- | --- |
| fabric-26.2 | 根工程 / modern | 26.2 | alpha.35.1 | 基准，可列入候选 |
| fabric-26.1.2、fabric-26.1 | 根工程 / modern | 共用 26.1 | alpha32 | 可列入候选 |
| fabric-1.21.11 | builds/fabric-legacy / Yarn | 1.21.11 + queued-setup | 无，仅配置文件 | 构建和本体验证，不发布 |
| fabric-1.21.9、fabric-1.21.10 | builds/fabric-legacy / Yarn | 1.21.9 + queued | 无，仅配置文件 | 构建和本体验证，不发布 |
| fabric-1.21.7、fabric-1.21.8 | builds/fabric-legacy / Yarn | 1.21.5 + pipeline-fog | 无，仅配置文件 | 构建和本体验证，不发布 |
| fabric-1.21.5 | builds/fabric-legacy / Yarn | 1.21.5 + pipeline | 无，仅配置文件 | 构建和本体验证，不发布 |
| fabric-1.21.4 | builds/fabric-legacy / Yarn | 1.21.1 + state | 无，仅配置文件 | 仅可列入 renderOnly Alpha |
| fabric-1.21.1 | builds/fabric-legacy / Yarn | 1.21.1 + entity | alpha32 | 可列入候选 |
| fabric-1.20.1 | builds/fabric-legacy / Yarn | 1.20.1 + entity-120 | alpha34 | 可列入候选 |

产物：`build/targets/<目标>/libs/*+fabric.jar`，不要用 sources 或开发 jar 做生产验证。直接使用 Gradle 时，根工程默认 26.2，旧版工程默认 1.21.1。例如：

```text
./gradlew -PhaloTarget=fabric-26.1.2 checkHaloClient
./gradlew -p builds/fabric-legacy -PhaloTarget=fabric-1.20.1 build
./gradlew -p builds/fabric-legacy -PhaloTarget=fabric-1.21.1 -PwithHaloUi runClient
```

## 改动放在哪里

- 旧版 Fabric 的 `adapter` 选择访问声明和版本专属源码。`renderHook` 对应 [hooks.json](../src/families/fabric-legacy/hooks.json) 中的一组源码目录，Gradle 和检查工具读取同一张表。每个目录只放有差异的代码，不能有同路径的类或资源。
- `entity` / `state` / `queued` 负责玩家入口，`argb` 共享 1.21.x 信标颜色、缓存和顶点格式，`phase` / `pipeline` 选择旧渲染层或独立管线。1.21.4 的着色器键和头部朝向字段单放在 `state-1214`。
- `world` 提供 1.21.5 及更早版本的区块列表和雾效入口。从 1.21.7 起，`world-1217` 提供区块列表；1.21.7 至 1.21.10 的雾效入口在 `fog-1217`，1.21.11 改用适配器中的新签名。
- 1.21.x 的 `buffered` 和 `queued` 二选一。前者直接写顶点，在 `AFTER_ENTITIES` 画缓存信标；后者在 `updateRenderState` 读取信标，在 `renderBlockEntities` 末尾统一提交缓存信标，执行队列时使用回调提供的矩阵。`pipeline-buffered` 只提供旧管线入口的 Mixin 清单；队列版另外声明 `QueuedWorldMixin`。
- 1.21.9、1.21.10、1.21.11 的玩家、信标渲染器都在 `queued` 中，共用 `pipeline` 中的管线设置、缓存和顶点格式。创建渲染层时，前两者使用 `layer-multiphase`（也供 1.21.5、1.21.7、1.21.8 使用），1.21.11 使用适配器中的 `RenderSetup`。
- 纯几何、颜色和分享协议放 `src/core`；缓存模型、文件和玩家设置放 `src/common`。共用代码只改一处，同步加 `src/renderCheck` 或 `src/shareCheck` 回归用例。
- Fabric 的两代 Loom 插件、映射和 Java 编译目标不同，分两个工程加载。两者统一应用 [halo-fabric.gradle](../gradle/halo-fabric.gradle)。同一代入口和渲染调用放 `src/families/<family>/client`；只在 API 不同时写 `src/adapters/<adapter>`。同一个类不要同时放两层。
- 共享设置页放 `src/gui`。游戏侧的屏幕类型、HUD 和玩家名由各系列的 `ClientBridge.kt` 提供。KotlinMCUI 的入口、发现文件和剪贴板等差异放 `src/gui-adapters/<uiAdapter>`。升级 UI 不需要复制渲染适配器。alpha.32 的 `local.dispose` 会在帧清理时提前执行，改用 Fabric 的屏幕移除事件保存及还原 HUD；alpha.34 和 alpha.35.1 共用页面生命周期。升级时必须验证两者的打开、保存和关闭时机。
- 统一模组版本和 UI Core 对应关系在根 `gradle.properties`；每个游戏目标的版本、映射和依赖在 [targets.json](../gradle/targets.json)。`uiAdapter` 选择源码，`uiCore` 选择 `kotlinmcui_<键>` 版本，未填写时与 `uiAdapter` 同名。26.2 和 1.20.1 复用 alpha34 入口，同时使用 Core 和各自游戏后端 alpha.35.1。`uiLoader` 和 `uiFabricKotlin` 只在装齐 UI 的环境生效，不提高本体的最低依赖。

## 增加一个版本

1. 先在目标表增加 `fabric-<MC 版本>`，设 `releaseReady: false`。先复用同系列最近的 `adapter`，填写相应的 Fabric API 和映射。旧版必须标出与 MC 对应的 `yarn` 和 `renderHook`。先核对实际方法描述符，不能只按版本号猜。
2. 没有兼容的 UI 时设 `uiAdapter: null`，不要填 `uiCore`、`modMenu`、`backend`、`uiLoader` 或 `uiFabricKotlin`。这会完全排除 GUI 源码、依赖和元数据，只保留文件配置。它与已有五个目标的“包内支持 UI，但玩家可不安装 UI”不同。
3. 跑 `check` 和目标的 `build`。只在实际签名、Mixin、访问声明或顶点提交变化时新增适配器。接通 UI 后补齐匹配的 `uiAdapter`、`modMenu` 和 `backend`，必要时另设完整 UI 开发运行时的 Loader 和 Fabric Language Kotlin。
4. 用 `python tools/halo.py verify <目标>`，按[渲染验证](render-check.md)检查本体、可选 UI 和适用的光影组合。26.x 用客户端测试模组；旧版用 remap 后的 jar 和独立探针。缺少资源、未运行或仅编译都不算实机通过。
5. 旧版按下节校对 remap。确认产物与实机验证通过后才将目标设为 `releaseReady: true`。已接入 UI 的目标还须验证可选 UI；未接入 UI 的旧版目标只能在 Alpha 清单中显式列入 `renderOnly`，列表显示 `alpha-render-only`。push / PR 构建所有登记目标；[发布](release.md)只选本次清单里的目标，仍需审核候选包和人工确认。

## 历史 Fabric 版本的调查顺序

优先维护五个已有 UI 的目标，历史版本先验证本体。已接入版本见上表；后续条目仅基于本地 Yarn 客户端签名，不表示整组已支持。不把未检查的版本（如 1.21.6）自动归组。

| 代表版本 | 核对过相同入口的版本 | 移植时先查 |
| --- | --- | --- |
| 1.21.4（已接入） | — | `LivingEntityRenderer.render` 传入渲染状态；仍用 `VertexConsumerProvider`、`ShaderProgramKeys` 和 `getTickDelta` |
| 1.21.5（已接入） | 1.21.7、1.21.8（已接入） | `RenderPipeline` 配合 `POSITION_COLOR` 与 `TRIANGLE_STRIP`，不修改原版信标管线；1.21.7、1.21.8 使用 `AbstractChunkRenderData` 和 `FogRenderer` |
| 1.21.9（已接入） | 1.21.10（已接入） | 玩家渲染改传 `OrderedRenderCommandQueue` 和 `CameraRenderState`；[Fabric 移除了旧世界渲染事件](https://fabricmc.net/2025/09/23/1219.html)，改在方块实体命令分发前提交缓存信标 |
| 1.21.11（已接入） | — | `RenderLayer.of` 改用 `RenderSetup`；`FogRenderer.applyFog` 少了布尔参数，转换后的方块视距从局部变量槽 9 改为 8 |

Forge / NeoForge 单独评估加载器入口和验证方式，不复制核心代码。


## 核对访问声明

构建、组装候选包和发布前复核都检查 jar 内的 MC 版本与映射命名空间。26.x 的 `bahalo.accesswidener` 使用 `official`，直接与所选适配器的源文件逐行比对。旧版源文件为 `named`，生产 jar 必须为 `intermediary`。1.20.1 和 1.21.1 的 `renderBeam` 映射后同名但 JVM 参数签名不同。1.21.1 和 1.21.4 即使共用声明，也分别锁定映射指纹。

新增旧版目标、变更 `yarn` 或修改访问声明时：

1. 先让对应的 Loom 工程解析目标表锁定的 Yarn v2 依赖。新目标在 `releaseReady: false` 且尚无指纹时可先构建。已有目标如果检查失败，不要清空旧指纹来放行。
2. 运行 `python tools/widener.py fabric-1.20.1`（替换为相应目标）。工具从 Gradle 缓存里的 Yarn 映射独立推导类、字段、方法及完整描述符，不读取候选 jar。输出的 `widenerSha256` 绑定 Yarn 版本、源规则与预期 remap 规则，不含注释和空白。
3. 审核映射和源规则差异后，将新值写入目标表的 `widenerSha256`，重跑该目标的 `build` 和生产验证。候选复核只读取已审核的指纹、源文件和 jar，不需要下载映射。不要拿待验 jar 生成预期值。
