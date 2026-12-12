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
| 26.1、26.1.2、26.2 | 在 `submitCustomGeometry` 回调里 `addVertex(pose, x, y, z).setColor(argb)` |

## 真实客户端（按需）

在有可用图形驱动的本地环境运行 `./gradlew checkHaloClient`（Windows：`.\gradlew.bat checkHaloClient`）。此任务不随 `build` 启动，也不使用开发存档。首次准备 Minecraft 资源可能比较慢。

测试 mod 由 `src/clientTest` 独立构建。Loom 在 `build/targets/<目标>/halo-client-test/runs/<随机目录>/` 创建测试实例，使用固定配置建世界、搭一层信标并放置青色玻璃，然后拍摄第一和第三人称截图。检查外环品红区域和头顶黄色光环，而非要求不同 GPU 输出逐像素相同。每次运行的日志和截图位于该实例的 `logs/`、`screenshots/`，需要留档请在 clean 之前复制出去。

不要把 `-PwithHaloUi` 与该任务一起用。Fabric Client GameTest 会取消原版 GLFW 回调注册，而当前 KotlinMCUI 后端需要接管已有回调。GUI 验证改用正常客户端 `runClient -PwithHaloUi`，修改后关闭页面，退出，再通过不带该参数的 `runClient` 检查设置是否生效。

## 编译和几何检查之外

- 每个加载器仍需构建并在游戏里验证 Mixin、渲染管线和深度。用同一份配置和存档，固定时间、视角、视距，分别检查玩家光环、染色信标及子环、缓存开关和远近切换。先看原版，再看光影下的渐变和遮挡。
- 每个目标的安装组合：只装必需依赖时确认渲染和配置读取；只加 Mod Menu 时不应出现无效的配置按钮；装齐 UI 后从两处进入配置页，编辑、保存、重启，再移除 UI 验证配置仍能读取。
