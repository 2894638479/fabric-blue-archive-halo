# 光环渲染回归

仓库根目录运行 `./gradlew checkHalo`（Windows：`.\gradlew.bat checkHalo`）。`check` 和 `build` 也会运行它。
检查直接编译生产代码的 `RingGeometry.kt`、`rotation.kt`，不用启动客户端；Gradle 配置阶段仍会解析插件和模组依赖。

只装了 Kotlin 编译器，或正在移植、Loom 尚不能配置时，在仓库根目录也能单独跑（PowerShell）：

```powershell
$r = 'src/core/kotlin/io/github/u2894638479/bahalo/render'
New-Item -ItemType Directory -Force build | Out-Null
kotlinc "$r/RingGeometry.kt" "$r/rotation.kt" src/renderCheck/kotlin/Main.kt -include-runtime -d build/render-check.jar
if ($LASTEXITCODE -eq 0) { java -jar build/render-check.jar }
```

## 配置与信标回归

`checkHaloSharing` 随 `check` 和 `build` 运行，不启动游戏。它通过 [BAH1 互操作样例](../src/shareCheck/resources/bah1-vectors.json) 和 `Bah1Check.kt` 验证协议、扩展与异常输入，通过 `ShareCheck.kt` 和
`PersistenceCheck.kt` 检查分享预览失效、玩家名单、文件读写及信标缓存。单独运行
`checkHalo` 或上面的几何脚本不会覆盖这些行为。

- 分享：粘贴并预览后，若目标列表、主环属性或嵌套子环有变动，旧预览不能覆盖新设置。
- 文件：首次启动缺少文件是正常情况。已有配置或信标缓存无法读取时，先在内存里使用默认值。
  下次保存前，原文件会备份为同目录的 `<文件名>.broken-*.bak`；备份失败则不覆盖原文件。
  如需找回旧设置，退出游戏后保留备份，在副本中修复 JSON，再替换对应配置。
- 缓存：`BeaconCacheMap` 负责区块完整性判断和分组，`BeaconCacheMaintenance` 负责从当前版本的
  客户端读取区块、信标与光柱状态。移植时检查负坐标、九宫格缺少非对角区块、同色不同高度、
  遮挡光柱后再移开方块，以及拆除信标。区块没有载入时不能判定信标已被拆除。

## 选择目标

用 `python tools/halo.py build fabric-1.20.1` 构建指定目标。所有版本执行相同的无窗口检查，产物在 `build/targets/<目标>/libs/`。两个 Gradle 工程及对应的客户端验证方式见[多版本维护](versions.md)。

根工程默认是 `fabric-26.2`。以下 PowerShell 命令只跑支持 `checkHaloClient` 的现代目标；旧版请用下面的生产包探针，不要把几何检查当成游戏截图。

```powershell
$targets = Get-Content -Raw gradle/targets.json | ConvertFrom-Json
foreach ($entry in $targets.PSObject.Properties) {
    if ($entry.Value.family -ne 'fabric-modern') { continue }
    $target = $entry.Name
    .\gradlew.bat "-PhaloTarget=$target" build checkHaloClient
    if ($LASTEXITCODE) { throw "$target 验证失败" }
}
```

## 2.0 渲染适配边界

`ringGeometry` 先按角度采样颜色，返回给提交回调的写入函数可以稍后执行。不要把采样移到提交后。
各系列使用自己的映射和入口。以下是 `renderRing.kt` 需要保留的差别；Forge / NeoForge 使用[原生探针](versions.md#隔离客户端回归)，而不是 Fabric 测试入口。缺少公开后端时可先[批量预检](versions.md#批量原生预检不需要-kotlinmcui)，在实际客户端测量每帧信标回调次数。另用 `--render cached` 与 `--render direct` 检查成品渲染组件的信标环与玩家环，不加载完整模组，不替代发布验收：

| 分支 | 顶点提交 |
| --- | --- |
| 1.20.1、1.20.4、1.20.6（含 Forge；NeoForge 从 1.20.4 起） | 立即写入，`vertex(matrix, x, y, z).color(argb).next()` |
| 1.21.1～1.21.4（含 NeoForge）、Forge 1.21.1、1.21.3、1.21.4 | 立即写入，`vertex(matrix, x, y, z).color(argb)`，没有 `next()` |
| Fabric、Forge、NeoForge 1.21.5～1.21.8 | 立即写入；无 Iris 用 `POSITION_COLOR` 三角带，安装 Iris 后按下文信标格式写四边形 |
| Fabric、Forge、NeoForge 1.21.9～1.21.11 | `OrderedRenderCommandQueue.submitCustom`，顶点格式与 1.21.5～1.21.8 的选择相同。在入队前确定颜色，在回调内使用队列保存的矩阵写顶点 |
| 26.1、26.1.1、26.1.2、26.2 | `submitCustomGeometry`，按原版信标的 `BLOCK` 格式提交独立四边形，补齐白色贴图 UV、光照和法线 |

光影截图检查优先使用原有颜色阈值。如果泛光把品红色冲淡，才在固定构图中分别检查左、右两侧的青色内环与品红外环，每块至少 500 个采样点。玩家头环的第一、第三人称要求不变；此补充规则不用于未开光影的场景。

26.x 默认直接使用 `BEACON_BEAM_TRANSLUCENT`，不修改共享管线或其数组。仅用同一个 snippet 构建新对象不会继承 Iris 的映射。固定测试配置会检查对象身份，日志应包含 `HALOTEST PIPELINE`。检查截图时还要确认中央原版光柱正常，不能只看环。

**1.21.9～1.21.11 的信标检查分两步。** 先在提取阶段过滤区块列表，后在 `submitBlockEntities` 尾部提交缓存。Fabric 提取入口为 Yarn 的 `fillBlockEntityRenderStates`；NeoForge 将原来的三参数方法改为转发，只有增加 `Frustum` 的四参数 `extractVisibleBlockEntities` 才调用 `SectionMesh.getRenderableBlockEntities`。升级时请核对打过 NeoForge 补丁的 `LevelRenderer`，不要只看方法名。三参数方法可以正常编译，但可选的注入会静默失效。

Fabric、Forge 与 NeoForge 在 1.21.5～1.21.11 共享绘制代码。加载器检测到 Iris（Forge 也检测 Oculus）时，复用原版信标管线、Halo 白色纹理和 `POSITION_COLOR_TEXTURE_LIGHT_NORMAL` 四边形。1.21.11 从 `RenderLayers.beaconBeam` 取层，此前从 `RenderLayer.getBeaconBeam` 取层。不引入光影模组类或必需依赖。共享代码不代表各加载器都有可用光影组合或已实装验证。

- 在上述光影兼容路径上，信标光环始终用半透明信标层。玩家每次绘制整组只选一次层：开启「深度写入」，且所有主环和子环都是固定不透明颜色、样式的最小和最大透明度系数都为 1 时，使用可写深度的原版不透明信标层。缓冲版本复用顶点消费者，队列版本保留选定的层，等实际派发时再获取消费者。
- 只要一个环需要透明度、颜色未知，或关闭「深度写入」，玩家整组仍走原版半透明层。不可把所有光环都交给不透明层，否则关掉光影后脉冲和渐隐也会变实心。不要改写共享管线、用名称相同的自定义管线替代原对象，或仅凭几何轮廓判定光影正确。
- 用 Complementary Reimagined r5.5.1 对比天空和灰墙：测试配置中不透明的黄色头环应在两种背景下均可见，品红外环应保留明暗变化。真实半透明配置在亮云前仍可能被冲淡；灰墙对照不能代替原始截图或把 REVIEW 改成 PASS。

上述共享管线及 Fabric 26.x 在没有 Iris / Oculus 时沿用原有自定义混合或写入掩码。检测到光影模组时（包括关掉光影的情况），仅在上述条件下选择不同的原版层，不强制修改混合参数或配置文件。26.x 的管线选择不变。

## 截图判定与离线复查

`checkHaloPixels` 会在 `check` 和 `build` 时运行合成图回归。未开启光影保持原有阈值。开启光影时，要求两张图的左右两侧都有品红外环；只在第三人称的固定头环区域左右两侧寻找黄色，允许辉光使其变浅，但不把白云或中央光柱算进去。更换站位、视角或 FOV 时应重新校准。未通过的光影组仍为 REVIEW。

使用 JDK 25 可复查一对已有截图，不改写原始报告（参数顺序：第一人称、第三人称；26.x 无光影用 `vanilla`，旧版固定场景用 `legacy`）：

```powershell
java src/clientTest/java/test/HaloPixels.java shader 0000_beacon.png 0001_player.png
java src/clientTest/java/test/HaloPixels.java legacy 0000_beacon.png 0001_player.png
# 仅用于旧版 Iris + Sodium 关闭光影对照
java src/clientTest/java/test/HaloPixels.java legacy-iris 0000_beacon.png 0001_player.png
```

## 测试客户端的鼠标和声音

- 隐藏控制台和使用独立 Windows 桌面都不能单独保证鼠标、音频隔离。同会话的非输入桌面也可能影响用户鼠标，即使日志有光标拦截记录。无人值守的游戏验证请使用独立 Windows 会话或虚拟机；不能切换到用户桌面、操作全局光标或修改系统音量。以下保护只用于自动化测试，不适用于手动 `runClient`。
- 测试模组的必需 Mixin 在原版设置光标位置和捕获模式之前取消调用（旧版 `method_15984`，26.x `grabOrReleaseMouse`）。遇到该调用时，日志中有 `HALOTEST CURSOR suppressed`。GameTest 有时本来就不请求捕获。不要把此 Mixin 放入正式模组。
- 生产测试默认使用独立 Linux 显示，Windows 上通过 WSL2 运行。单独执行 Loom 的 `checkHaloClient` 或 `runClient` **不具备**此隔离，不要在正在使用的桌面做无人值守测试。
- 测试子进程使用 `ALSOFT_DRIVERS=null`，临时实例的主音量和音乐音量为零。实测时核对 `run.log` 中 OpenAL 设备为 `No Output`，并检查 Windows 鼠标限制范围不缩小。若任一项异常，不要继续批量启动。
- 生产验证会在启动 Java 前检查测试 jar 的保护配置。旧的 `--prepared` 缓存如缺少保护，请去掉该参数重新准备，不能绕过检查。

## 真实客户端（按需）

Loom 已在运行时加载独立 Core，`-PhaloHeadless` 请传**独立后端**，不是组合包。在有可用图形驱动的本地环境运行 `./gradlew -PhaloHeadless=<绝对路径> checkHaloClient`（Windows：`.\gradlew.bat -PhaloHeadless=<绝对路径> checkHaloClient`）。此任务不随 `build` 启动，也不使用开发存档。首次准备 Minecraft 资源可能比较慢。

测试 mod 由 `src/clientTest` 和版本适配器的 `clientTest` 独立构建。直接读取已经渲染的主帧缓冲，避免 26.1.x 配合 Sodium 时 GameTest 额外重绘引起地形 uniform 未更新。Loom 在 `build/targets/<目标>/halo-client-test/runs/<随机目录>/` 创建测试实例，使用固定配置建世界、搭一层信标并放置青色玻璃，然后拍摄第一和第三人称截图。检查外环品红区域和头顶黄色光环，而非要求不同 GPU 输出逐像素相同。每次运行的日志和截图位于该实例的 `logs/`、`screenshots/`，需要留档请在 clean 之前复制出去。

GameTest 使用匹配的 Headless，不要同时传 `-PwithHaloUi`：该测试会取消游戏内后端需要的 GLFW 回调。手动检查配置页用正常客户端 `runClient -PwithHaloUi`，退出后可换用 `runClient -PhaloHeadless=<绝对路径>` 检查同一配置。

## 统一生产验证（默认隔离）

使用 Python 3.12（`pip install -r tools/requirements-release.txt`）和 JDK 25 构建待测目标，准备 Loom 资源与依赖。先看 `--plan`。验证只读候选文件，使用独立世界和测试身份，不触发发布。

### 隔离运行环境

- 默认 `--runtime isolated`。Windows 需要 WSL2（默认 Ubuntu，`--wsl-distro` 可选其他发行版，工程和缓存位于默认挂载的本地盘）；Linux x64 可直接运行。来宾需要 Python 3、bash、Xvfb、xauth、xkbcomp、iproute2、util-linux、Mesa 软件 OpenGL 和对应游戏的 Linux JDK。支持的目录布局为 `/usr/lib/jvm/java-{17,21,25}-openjdk-amd64/bin/java`，分别用于 1.20.1 / 1.20.4、1.20.6 / 1.21.x 和 26.x。若使用自行解包的 Ubuntu 软件包，可用 `--linux-root /绝对前缀` 指向来宾内含 usr/bin、usr/lib 的目录（需要支持 overlayfs）；不写系统目录。
- 单个用例使用新的用户、挂载、网络命名空间，私有 X11 套接字和 Xvfb；不继承 WSLg 显示、音频、用户 HOME，不联网启动游戏。不允许非特权 `unshare -Urnm` 或工具缺失时测试失败，**不会回退到桌面**。这不是恶意模组安全沙箱，只运行可信文件。
- 首次准备可按客户端清单从 Mojang 获取缺失的 Linux 库，校验 SHA-1，缓存到 `build/production-test/linux-libs`；`--offline` 禁止下载。即便指定 `--prepared`，仍会检查驱动和客户端版本。来宾复验所有模组哈希，保存 `isolated.json`、日志、截图和配置到对应实例，退出清理 Linux 临时副本。
- 此路径使用 Mesa llvmpipe，不代表实际显卡和光影兼容性。手工在专用 Windows 会话使用硬件时，显式传 `--runtime windows`，仅此模式使用 `--java17`、`--java21`、旧版独立脚本的 `--java`。该模式会启动原生游戏窗口，不能依靠隐藏控制台隔离鼠标。
- 日常开发可用 `build --affected` 和 `verify --affected`。默认按工作区相对 HEAD 的修改（含未跟踪文件）选取；也可以给出基准提交。共用适配器或渲染 hook 时选择所有实际使用者；共用代码或无法判断的路径走全量。只改说明文档不启动游戏。此选项不能缩小候选检查。

```powershell
# 只看计划，不启动 Gradle 或游戏
python tools/halo.py verify --all --plan
$headless = 'D:\halo-deps\KotlinMCUI-bundle-1.0.0-alpha.35.1+headless+fabric.jar' # 也可用同版本的独立后端

# 检查本地 build/targets/<目标>/libs/ 下的正式包，不会重建或替换待测 jar
python tools/halo.py verify fabric-26.2 --mode full
python tools/halo.py verify --headless $headless --all

# 已解包候选：必须同时指定预期完整提交 SHA；不会回退到本地 jar
python tools/halo.py verify --headless $headless fabric-26.2 --candidate $dir --sha $sha
# 仅用于实际包含这两个旧版的候选包；--all 表示整个目标表，不是候选子集
python tools/halo.py verify --headless $headless fabric-1.21.1 fabric-1.20.1 --candidate $dir --sha $sha

# 旧版：按目标读取旧配置，并增加 Iris 关闭、开启两种检查
python tools/halo.py verify --headless $headless fabric-1.21.1 fabric-1.20.1 --candidate $dir --sha $sha `
  --baseline 'D:\halo-baseline' `
  --deps 'D:\halo-graphics' --pack 'D:\shaderpacks\pack.zip'

# 只给指定现代目标加光影对照，各目标使用独立的 Iris / Sodium 目录
python tools/halo.py verify --headless $headless fabric-26.2 fabric-26.1.2 --mode bare --graphics-for fabric-26.2 `
  --deps 'D:\halo-graphics' --pack 'D:\shaderpacks\pack.zip'
```

- **准备**：先为对应目标准备 Loom 缓存、游戏资源和 UI 依赖。26.x 自动调用 `prepareHaloProduction` 创建独立测试模组；`--offline` 限制 Gradle 离线解析，使用 `--prepared` 复用时会在启动前核对游戏版本、依赖版本、测试 jar 和所有测试输入（共享与对应适配器的 Java 源码、打包资源、驱动构建脚本）的 SHA-256 清单。旧缓存或文件增删、内容变更会中止该目标；去掉 `--prepared` 重新准备即可。运行时另行复制的配置不参与这份清单。旧版使用本地 intermediary 映射和 `javac` 构建探针。缺少原版依赖时，可用 `--libraries '<启动器的 libraries 目录>'` 补充，仍校验 Mojang SHA-1。仅 Windows 原生模式的旧版游戏 JVM 分别用 `--java17`、`--java21` 指定，不影响 PATH 上的 JDK 25 编译器。
- **依赖**：全部目标都需要根 `gradle.properties` 锁定的 KotlinMCUI Core、Loader 和 Fabric Language Kotlin。图形用例用目标表里的游戏后端与 Mod Menu；用 `./gradlew -PhaloTarget=fabric-26.2 -PwithHaloUi prepareHaloProduction downloadAssets` 缓存依赖。旧版用 `./gradlew -p builds/fabric-legacy -PhaloTarget=fabric-1.20.1 -PwithHaloUi build downloadAssets`。其余用例用 `--headless <绝对路径>` 指定 [Fabric Headless 组合包](https://modrinth.com/mod/kotlinmcui-backend/version/JPRZeBtD)或[独立后端](https://modrinth.com/mod/kotlinmcui-backend/version/7L9L99N5)。按根 `gradle.properties` 中的 SHA-256 识别两种发行物：组合包只加载内嵌 Core，独立后端另配 Gradle 缓存的 Core。缺包报 BLOCKED，哈希不符拒绝启动该用例。
- **范围**：默认选 26.2，可列多个目标或 `--all`。默认跑 `bare`、`menu`，有已登记游戏内后端时加跑 `full`。只检查图形后端时可以单独指定 `--mode full`。旧版还可用 `--mode direct` 关闭信标缓存。不同用例不会同时安装两种后端。
- **光影**：`--iris-off` 增加关闭光影的 Iris 对照，`--pack` 自动包含本体和关闭光影两组对照，可传多个 zip。默认对所有选中目标生效；可重复用 `--graphics-for` 限定。将自己信任的 Iris 和 Sodium jar 放在 `<deps>/fabric-26.2/` 等对应目录。单目标也接受直接放在 `<deps>`。第一人称、第三人称以及旧版光影的灰墙对照截图前，测试驱动逐次确认 Iris 状态和实际生效的光影包全名（包括扩展名）。关闭光影时也要逐次确认处于关闭状态。三个加载器共用 [HaloGraphics](../src/clientTest/java/test/HaloGraphics.java)，这段反射代码不进入正式模组。若回退、载入另一包、查询失败、日志缺失或次序错误，一律判为失败，而非颜色复核。旧版开启光影时使用共享的光影颜色检查，调色使阈值未通过时标作 REVIEW；原版和关闭光影的 Iris 对照仍须满足底座、光柱和内环检查。Sodium 会提亮铁块，只有关闭光影的 Iris 对照允许额外按底座两侧的中性灰覆盖和原有暗纹识别；白色背景、缺半侧不算。
- **旧配置回归**：统一命令的 `--baseline <目录>` 下按目标建子目录，如 `fabric-1.20.1/`。各放入对应游戏旧版在同一测试场景生成的 `blue-archive-halo-config.json` 和 `blue-archive-halo-beacon-cache.json`；不要使用玩家实例。按目标复制到临时实例，检查载入、保存及两个 JSON 的内容，记录原件哈希。不能和 26.x 或 `--mode direct` 混用。
- **证据**：`build/production-test/matrix/<时间戳>/report.html` 汇总每个目标、配置、截图和日志，点击表格跳转；`results.json` 记录机器可读结果和被测文件 SHA-256。退出码 0 = 全通过，1 = 有失败、阻塞或缺项，2 = 仅有待复核项及通过项。矩阵中“—”表示没有该项证据。保留原始实例，勿将测试模组、光影或其他第三方资源打包发布。

| 组合 | 26.x | 1.21.1、1.20.1 |
| --- | --- | --- |
| Headless（bare / vanilla） | GameTest 进入世界，校验渲染管线、信标与玩家截图 | 客户端探针进入世界，校验信标与玩家截图 |
| Headless + Mod Menu（menu） | 标题界面确认 Mod Menu 不启用配置按钮、不能打开页面 | 在游戏内验证入口不可用，同时检查光环 |
| 完整 UI（full） | 正常客户端在标题界面打开配置页、检查 HUD 隐藏、截图、关闭并验证 HUD 恢复 | 游戏内打开、截图、关闭，验证 HUD 恢复和光环 |
| 光影 | 用 Headless 和 GameTest 验证实际光影开关与颜色覆盖 | 用 Headless 和旧版探针验证 |

完整 UI 用例在配置页打开一段时间后检查 HUD 是否保持隐藏，并对比测试配置文件的修改时间：打开时不应提前写盘，关闭后必须保存并恢复先前的 HUD 状态。26.x 在自己的临时 `options.txt` 里跳过首次无障碍引导，不修改玩家的设置。探针在原版关闭方法返回后再判定结果；即使客户端退出码是 0，若缺少完成标记也不通过。

自动矩阵只覆盖入口和页面生命周期。验证 SPI 35 时，还需在可丢弃的世界里实际点开 **Mod Menu → Blue Archive Halo** 和 **Mod Menu → KotlinMCUI-backend → Blue Archive Halo** 两个入口。各自切换透明度或拖动玩家环半径，第三人称下检查预览与暂停，确认打开期间没有提前写盘。关闭后应返回对应的父页面，重新读盘再打开应保留编辑结果；分别从 HUD 显示和隐藏状态进入，关闭后均应恢复原值。此检查不代替分享、跨进程重启等专项测试。

## 候选包渲染检查（Fabric 26.x）

这是针对 **实际发布 jar** 的自动测试，独立于 Loom 的开发客户端。用 Fabric 安装器清单、Mojang 原版客户端和依赖库启动 KnotClient，`fabric.development=false`。候选 jar、Fabric API、Fabric Language Kotlin、Core 和 Headless 从新实例的 `mods` 加载。另有两个专用于自动化的 jar（Fabric Client GameTest API 和本项目的测试驱动），不随产品发布。它并非玩家启动器登录测试；不读取账号、令牌、旧实例或存档。离线测试中用户属性和 Realms 请求可能报认证错误，不作为渲染结论。

**准备**：需要 JDK 25、Python 3.12、`tools/requirements-release.txt`、可用的 GPU 和本机已经准备好的 Gradle/Loom 缓存。按[发布说明](release.md)取得候选目录、对应提交 SHA 和同版本源码。每个目标先执行 `prepareHaloProduction`；若缺少游戏资源，另跑同目标的 `downloadAssets`。工具仅使用本地依赖，不会自动下载安装光影或修改现有实例。

```powershell
$env:PYTHONUTF8 = '1'
$target = 'fabric-26.2'
$sha = git rev-parse HEAD  # 如测试之前的候选，明确传入当时审核的完整提交 SHA
$dir = "build/candidate-$sha"
.\gradlew.bat "-PhaloTarget=$target" prepareHaloProduction
if ($LASTEXITCODE) { throw '准备失败' }
python -B tools/halo_production.py --headless $headless $dir --sha $sha --target $target
```

**光影矩阵**：把来自可信来源、与游戏版本对应的 Iris、Sodium 两个 Fabric jar 放在专用文件夹（默认 `build/production-test/deps`，也可传 `--deps`）。按模组 ID 识别，重复或缺失不运行光影检查。以下示例只读已有 zip，按实际路径调整：

```powershell
$packs = 'D:\path\to\shaderpacks'
python -B tools/halo_production.py --headless $headless $dir --sha $sha --target $target `
  --pack "$packs\ComplementaryReimagined_r5.5.1.zip" `
  --pack "$packs\BSL_v10.0.zip" `
  --pack "$packs\photon_v1.2a.zip"
```

- 不传光影参数只跑纯 Fabric。只传 `--iris-off` 增加有 Iris 但关闭光影的对照组。传入任意 `--pack` 会先运行两个对照组，再为每个 zip 启动独立实例。只复制 zip，使用默认预设，不继承玩家的同名配置。请在可用图形桌面上依次运行；客户端可能显示窗口，测试不向用户桌面注入键鼠。
- 每个实例限定一个待测光影包；在游戏内校验开发模式已关、候选 jar 来源和 SHA-256、已加载 Core 和 Headless，未加载 Mod Menu、Iris 和 Sodium 装载组合、Iris 实际光影开关。光影回退、缺少完成标记、截图不齐或异常退出不能通过。若确认已开光影但调色导致阈值未通过，标作 REVIEW 而非直接定性为渲染错误。
- 输出在 `build/production-test/<目标>/<时间戳>/`。打开 `report.html` 并排查看每组两张截图，原始计数见各实例 `run.log` 的 `HALOTEST PIXELS`。退出码 0 表示自动检查通过，1 表示失败或缺少前提（BLOCKED），2 表示需复核。可用 `python -B tools/halo_report.py <时间戳目录>` 重新生成页面。不要把整个实例或第三方 jar、光影包上传到 Release。
- 将首轮人工认可的截图连同 `case.json` 保留作基准，后续只对比同版本、同光影及预设，不直接对比不同光影的 RGB。当前阈值只验证品红外环和第三人称黄色玩家环，不保证渐变、遮挡、运动和远距离正确。

### 需要普通客户端手工复核时

在独立的**可丢弃超平坦世界**开启命令，使用同一候选、同一套必要依赖，移除测试驱动。复制 `src/clientTest/config/blue-archive-halo-config.json` 到该实例的 `config/`，把 `players` 下的 `HaloTest` 换成实际玩家名。以下指令会改变世界，**不要在日常存档执行**：

```text
/gamemode creative
/time set noon
/weather clear
/setblock 0 210 25 minecraft:glass
/fill -1 195 -1 1 195 1 minecraft:iron_block
/setblock 0 196 0 minecraft:beacon
/setblock 0 197 0 minecraft:cyan_stained_glass
/tp @s 0.5 211 25.5 180 14
```

等信标激活后保持站位与视距不变，按下列顺序观察，异常时截图即可：

1. **R01** 第一人称：青色内环和品红脉冲外环是否完整，有无整环消失、突兀截断或异常闪烁。
2. **R02** F5 后视：头顶黄色光环是否出现，左右移动时是否跟随。静态问题用 F2；抖动问题录几秒即可。
3. **R03** 放置遮挡物，切换光影开关并重载，观察是否有异常穿透、残影、渐变丢失。可用同一视角复测对照组。

反馈只需「目标 / 光影及预设 / 场景编号 / 现象」，例如「26.2 / BSL 默认 / R01 / 开光影后外环消失，关掉恢复」。保留原图和日志供定位，不需要自行分析日志。

## Fabric 1.20.4、1.20.6、1.21.2～1.21.11：Headless 验证

游戏使用 Java 17（1.20.4）或 Java 21（1.20.6 和 1.21.x），使用本地 Loom 缓存。准备兼容的 Headless 后端后，探针在独立目录创建世界，检查信标和第三人称玩家光环。截图应保留中央光柱、青色内环、紫色外环及玩家头顶黄色光环。仅跑默认组合不能证明光影兼容。

```powershell
# 新目标先验证本地生产 jar，不引用未包含这些目标的已发布候选包。
foreach ($mc in '1.20.4', '1.20.6', '1.21.2', '1.21.3') {
  python tools/halo.py build "fabric-$mc"
  .\gradlew.bat -p builds/fabric-legacy "-PhaloTarget=fabric-$mc" downloadAssets
  python tools/halo.py verify --headless $headless "fabric-$mc" --mode bare --mode direct
}

# 另行准备对应版本的 Iris、Sodium 和光影包后再加入光影对照。
python tools/halo.py verify --headless $headless fabric-1.21.4 --mode bare --mode direct `
  --deps 'D:\halo-graphics' --pack 'D:\shaderpacks\pack.zip'

python tools/halo.py build fabric-1.21.5
.\gradlew.bat -p builds/fabric-legacy -PhaloTarget=fabric-1.21.5 downloadAssets
python tools/halo.py verify --headless $headless fabric-1.21.5 --mode bare --mode direct
```

`bare` 用默认测试配置覆盖缓存绘制；`direct` 同样用 Headless，但只在独立测试目录里将 `special.clientCache` 设为 `false`，覆盖原版方块实体渲染入口。两者都检查玩家和信标截图。移植时建议同时跑两种，不能只凭缓存路径通过就认定原版入口也正常。不要与旧配置回归的 `--baseline` 合用。

探针发出建造指令后，先连续三刻确认客户端收到脚下的玻璃、完整的 3×3 铁块底座、青色玻璃和已激活的原版信标。清除测试实例内的建场指令回显（不隐藏 HUD），重建一次地形（`HALOPROBE TERRAIN REBUILD`），再连续三刻确认场景仍在、信标区块可绘制且上传完毕后截图。重建前不等待即将被替换的旧上传队列；实测 1.21.7 的旧队列可能一直不空。日志中的 `HALOPROBE WAIT` 表示场景仍在准备，`HALOPROBE SCENE READY` 之后才进入成像检查。等待有时限，不会反复截图直到像素达标。超时与缺环都按失败处理。

旧版探针开启光影时，拍完原始第一、第三人称后，在一次性测试世界中把玩家和相机水平平移 8 格，保持高度、朝向和光影不变，在同一区块的灰色混凝土墙前再拍 `0002_backdrop.png`。在报告里并排对照玩家头顶的黄色环，或比较日志中 `HALOTEST PIXELS` 的 `playerHead=左/右` 和 `HALOPROBE BACKDROP head=左/右`。若只在天空背景发白，应记录云层遮挡或光影调色对可见性的影响；若墙前仍瞧不见，应排查绘制路径。对照图不覆盖原图、不改像素阈值，不能把 REVIEW 转成 PASS。三次截图时都要核验 Iris 开关。

旧版探针在第一人称图里还要求看到铁块底座、中央青色光柱和青色内环的左右两侧（`HALOPROBE SCENE PIXELS`）。只剩悬空的环和光柱不能通过。该检查只适用于固定测试配置与视角，不用于 26.x 或光影截图。1.21.9、1.21.10、1.21.11 要分别检查缓存模式和直绘模式，尤其注意是否把入队后已经弹出的矩阵误用于绘制。

1.21.11 的 `RenderSetup` 和雾效入口与 1.21.10 不同。修改共享队列时，至少对这两个版本做一次相同场景的对照。上述固定近景不验证视距末端的雾效，也不验证区块卸载后的缓存显示。

远景补测（不是默认通过条件）：用 `bare` 的场景和 5 区块视距，先在近处确认信标已缓存。切到旁观模式，执行 `tp @s 0.5 241 160.5 180 12`，确认客户端区块管理器已卸载 (0, 0)，且 (0, 10) 已载入。在同一机位对比 `extraFarPlane` 为 0 和 256 的画面，分别记录远处的双环和中央光柱。不要只用环的可见性判断雾效；还要看光柱是否从雾中显现。

旧版探针按目标表的 Yarn 版本取 Loom 的 intermediary jar，从已核对 SHA-1 的客户端读取存档数据版本。Fabric 安装清单和游戏清单中同名的普通依赖只使用 Fabric 提供的版本，避免同时加载两份 ASM；带分类器的原生库仍需保留。

## Fabric 1.20.1 / 1.21.1：生产环境验证

在仓库根目录运行验证器，传入目标对应的 remap jar（非 sources/dev）。它只从本机缓存加载，使用独立世界与测试配置，**不需要用户存档或账号**。不要把生成的实例、测试模组或第三方库用于发布。

1. 按统一验证要求准备隔离运行环境、对应版本的 Java、游戏资源和后端。
2. 默认用例规则同上。检查 Core 注册表中恰有一个 Halo 入口，调用 Mod Menu 注册后的 `getConfigScreen`，而不是自行构造工厂。Mod Menu 16+ 还检查 `hasConfigScreen` 和当前后端能力一致；旧版只验证是否能创建屏幕，不保证隐藏按钮。入口注册报错不能算 Headless 通过。
3. 在缓存缺少原版库时可指定 `--libraries` 指向启动器的 libraries 目录，按 Mojang SHA-1 校验。非默认 Gradle 缓存用 `--cache` 指向 caches 目录。
4. 默认使用仓库内的固定测试配置。用 `--baseline` 指向旧版**相同测试场景**保存了配置和信标缓存两个 JSON 的 config 目录，可追加读取与保存兼容检查。仅复制测试文件，对比 JSON 内容（忽略旧配置的 special.bonus，保存后不得再出现），不改写基准。

```powershell
$jar = 'build/targets/fabric-1.21.1/libs/blue-archive-halo-2.0.0-alpha.19+1.21.1+fabric.jar'
python -B tools/legacy_production.py --headless $headless 1.21.1 $jar
```

报告位于 `build/production-test/legacy-<版本>/<时间戳>/report.html`。测试驱动使用 Fabric 的 intermediary 名称、客户端 tick 和原版截图 API，不向桌面发送键鼠。它校验加载来源、光环颜色覆盖和 Mod Menu 工厂开关；`full` 还会核对 HUD 隐藏、关闭恢复和配置保存时机。此检查不等于验证过每个控件，仍需看配置页截图。旧版光影通过上面的统一命令验证；不包含非 Fabric 加载器。

## 编译和几何检查之外

- 每个加载器仍需构建并在游戏里验证 Mixin、渲染管线和深度。用同一份配置和存档，固定时间、视角、视距，分别检查玩家光环、染色信标及子环、缓存开关和远近切换。先看原版，再看光影下的渐变和遮挡。
- 各目标验证 Headless 渲染、文件配置和 Headless + Mod Menu 下不创建游戏页面。图形后端从两处进入同一配置页，编辑、保存、重启；再切换为 Headless 检查旧配置。缺少任一后端必须说明未测范围。
