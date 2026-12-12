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

## 选择目标

默认是 `fabric-26.2`。可向 `build`、`checkHaloClient`、`runClient` 传入 `-PhaloTarget=fabric-26.1.2` 等参数，具体值取自 [targets.json](../gradle/targets.json) 的键。每个目标只编译一套适配器，构建产物在 `build/targets/<目标>/libs/`。增加小版本时先尝试复用现有适配器，只有接口确实改变时才增加对应目录。

在同一个工作目录按顺序跑完所有已登记目标（PowerShell）：

```powershell
$targets = Get-Content -Raw gradle/targets.json | ConvertFrom-Json
foreach ($target in $targets.PSObject.Properties.Name) {
    .\gradlew.bat "-PhaloTarget=$target" build checkHaloClient
    if ($LASTEXITCODE) { throw "$target 验证失败" }
}
```

## 2.0 分支移植边界

`ringGeometry` 先按角度采样颜色，返回给提交回调的写入函数可以稍后执行。不要把采样移到提交后。
各分支使用其自身的映射和入口；以下是移植时 `renderRing.kt` 需要保留的差别，不代表其他分支已合入：

| 分支 | 顶点提交 |
| --- | --- |
| 1.20.1、1.20.1-forge | 立即写入，`vertex(matrix, x, y, z).color(argb).next()` |
| 1.21.1、1.21.1-neoforge | 立即写入，`vertex(matrix, x, y, z).color(argb)`，没有 `next()` |
| 26.1、26.1.2、26.2 | `submitCustomGeometry`，按原版信标的 `BLOCK` 格式提交独立四边形，补齐白色贴图 UV、光照和法线 |

26.x 默认直接使用 `BEACON_BEAM_TRANSLUCENT`，不修改共享管线或其数组。仅用同一个 snippet 构建新对象不会继承 Iris 的映射。固定测试配置会检查对象身份，日志应包含 `HALOTEST PIPELINE`。检查截图时还要确认中央原版光柱正常，不能只看环。

26.x 未安装 Iris 时，用户关闭「透明」或「深度写入」仍可使用原有自定义混合或写入掩码。装有 Iris 时（包括关闭光影的情况）优先保留原版映射，不应用这两个自定义覆盖，也不修改配置文件。测试时请区分「光影调色导致颜色阈值未通过」与「光环彻底消失」。

## 截图判定与离线复查

`checkHaloPixels` 会在 `check` 和 `build` 时运行合成图回归。未开启光影保持原有阈值。开启光影时，要求两张图的左右两侧都有品红外环；只在第三人称的固定头环区域左右两侧寻找黄色，允许辉光使其变浅，但不把白云或中央光柱算进去。更换站位、视角或 FOV 时应重新校准。未通过的光影组仍为 REVIEW。

使用 JDK 25 可复查一对已有截图，不改写原始报告（参数顺序：第一人称、第三人称；无光影用 `vanilla`）：

```powershell
java src/clientTest/java/test/HaloPixels.java shader 0000_beacon.png 0001_player.png
```

## 真实客户端（按需）

在有可用图形驱动的本地环境运行 `./gradlew checkHaloClient`（Windows：`.\gradlew.bat checkHaloClient`）。此任务不随 `build` 启动，也不使用开发存档。首次准备 Minecraft 资源可能比较慢。

测试 mod 由 `src/clientTest` 和版本适配器的 `clientTest` 独立构建。直接读取已经渲染的主帧缓冲，避免 26.1.x 配合 Sodium 时 GameTest 额外重绘引起地形 uniform 未更新。Loom 在 `build/targets/<目标>/halo-client-test/runs/<随机目录>/` 创建测试实例，使用固定配置建世界、搭一层信标并放置青色玻璃，然后拍摄第一和第三人称截图。检查外环品红区域和头顶黄色光环，而非要求不同 GPU 输出逐像素相同。每次运行的日志和截图位于该实例的 `logs/`、`screenshots/`，需要留档请在 clean 之前复制出去。

不要把 `-PwithHaloUi` 与该任务一起用。Fabric Client GameTest 会取消原版 GLFW 回调注册，而当前 KotlinMCUI 后端需要接管已有回调。GUI 验证改用正常客户端 `runClient -PwithHaloUi`，修改后关闭页面，退出，再通过不带该参数的 `runClient` 检查设置是否生效。

## 候选包渲染检查（Windows x64，Fabric 26.x）

这是针对 **实际发布 jar** 的自动测试，独立于 Loom 的开发客户端。用 Fabric 安装器清单、Mojang 原版客户端和依赖库启动 KnotClient，`fabric.development=false`。候选 jar、Fabric API 和 Fabric Language Kotlin 从新实例的 `mods` 加载。另有两个专用于自动化的 jar（Fabric Client GameTest API 和本项目的测试驱动），不随产品发布。它并非玩家启动器登录测试；不读取账号、令牌、旧实例或存档。离线测试中用户属性和 Realms 请求可能报认证错误，不作为渲染结论。

**准备**：需要 JDK 25、Python 3.12、`tools/requirements-release.txt`、可用的 GPU 和本机已经准备好的 Gradle/Loom 缓存。按[发布说明](release.md)取得候选目录、对应提交 SHA 和同版本源码。每个目标先执行 `prepareHaloProduction`；若缺少游戏资源，另跑同目标的 `downloadAssets`。工具仅使用本地依赖，不会自动下载安装光影或修改现有实例。

```powershell
$env:PYTHONUTF8 = '1'
$target = 'fabric-26.2'
$sha = git rev-parse HEAD  # 如测试之前的候选，明确传入当时审核的完整提交 SHA
$dir = "build/candidate-$sha"
.\gradlew.bat "-PhaloTarget=$target" prepareHaloProduction
if ($LASTEXITCODE) { throw '准备失败' }
python -B tools/halo_production.py $dir --sha $sha --target $target
```

**光影矩阵**：把来自可信来源、与游戏版本对应的 Iris、Sodium 两个 Fabric jar 放在专用文件夹（默认 `build/production-test/deps`，也可传 `--deps`）。按模组 ID 识别，重复或缺失不运行光影检查。以下示例只读已有 zip，按实际路径调整：

```powershell
$packs = 'D:\path\to\shaderpacks'
python -B tools/halo_production.py $dir --sha $sha --target $target `
  --pack "$packs\ComplementaryReimagined_r5.5.1.zip" `
  --pack "$packs\BSL_v10.0.zip" `
  --pack "$packs\photon_v1.2a.zip"
```

- 不传光影参数只跑纯 Fabric。只传 `--iris-off` 增加有 Iris 但关闭光影的对照组。传入任意 `--pack` 会先运行两个对照组，再为每个 zip 启动独立实例。只复制 zip，使用默认预设，不继承玩家的同名配置。请在可用图形桌面上依次运行；客户端可能显示窗口，测试不向用户桌面注入键鼠。
- 每个实例限定一个待测光影包；在游戏内校验开发模式已关、候选 jar 来源和 SHA-256、可选 UI 未加载、Iris 和 Sodium 装载组合、Iris 实际光影开关。光影回退、缺少完成标记、截图不齐或异常退出不能通过。若确认已开光影但调色导致阈值未通过，标作 REVIEW 而非直接定性为渲染错误。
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

## Fabric 1.20.1 / 1.21.1：可选 UI 生产环境验证

在 `maintenance/unified` 中运行验证器，传入对应维护分支构建的正式 jar（非 sources/dev）。它只从本机缓存加载，使用独立世界与测试配置，**不需要用户存档或账号**。不要把生成的实例、测试模组或第三方库用于发布。

1. 需要 Windows x64、Python 3.11+、PATH 中的 JDK 21+ 编译器和本地 Loom 缓存（先在对应分支构建默认版及 `-PwithHaloUi` 版，准备游戏资源）。`--java` 指定游戏 JVM，例如 1.20.1 用 Java 17，1.21.1 用 Java 21。
2. 默认验证 `bare`（本体与通用前置）、`menu`（另装 Mod Menu，无配置页）、`full`（装齐 UI，创建并打开页面）。可重复传 `--mode` 只跑指定组合。`bare` 和 `menu` 使用 Fabric Loader 0.19.3 和 Fabric Language Kotlin 1.13.12+kotlin.2.4.0。1.21.1 的 `full` 保留相同运行环境及 Core alpha.32 / 后端 alpha.18。1.20.1 的 `full` 使用 Loader 0.19.5、Fabric Language Kotlin 1.14.1+kotlin.2.4.20 和 Core alpha.34 / 后端 alpha.21，另检查新注册表中恰有一个光环入口。完整依赖见 `tools/legacy_production.py`。
3. 在缓存缺少原版库时可指定 `--libraries` 指向启动器的 libraries 目录，按 Mojang SHA-1 校验。非默认 Gradle 缓存用 `--cache` 指向 caches 目录。
4. 默认使用仓库内的固定测试配置。用 `--baseline` 指向旧版**相同测试场景**保存了配置和信标缓存两个 JSON 的 config 目录，可追加读取与保存兼容检查。仅复制测试文件，对比 JSON 内容，不改写基准。

```powershell
$jar = 'build/legacy-src/fabric-1.21.1/build/libs/blue-archive-halo-2.0.0-alpha.14+1.21.1+fabric.jar'
python -B tools/legacy_production.py 1.21.1 $jar --java "$env:JAVA_HOME/bin/java.exe"
```

报告位于 `build/production-test/legacy-<版本>/<时间戳>/report.html`。测试驱动使用 Fabric 的 intermediary 名称、客户端 tick 和原版截图 API，不向桌面发送键鼠。它校验加载来源、光环颜色覆盖和 Mod Menu 工厂开关；`full` 还会调用原版关闭方法并检查 HUD 是否恢复，1.20.1 新版 UI 另检查页面打开时已隐藏 HUD。此检查不等于验证过每个控件，仍需看配置页截图。不包含旧版光影或非 Fabric 加载器。

## 编译和几何检查之外

- 每个加载器仍需构建并在游戏里验证 Mixin、渲染管线和深度。用同一份配置和存档，固定时间、视角、视距，分别检查玩家光环、染色信标及子环、缓存开关和远近切换。先看原版，再看光影下的渐变和遮挡。
- 每个目标的安装组合：只装必需依赖时确认渲染和配置读取；只加 Mod Menu 时不应出现无效的配置按钮；装齐 UI 后从两处进入配置页，编辑、保存、重启，再移除 UI 验证配置仍能读取。
