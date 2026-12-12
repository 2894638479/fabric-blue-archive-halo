# 构建与发布

## 决定这一版发什么

- 统一版本号取自 `gradle.properties` 的 `mod_version`。发新包时先选一个未发布的版本，再新增 `releases/<版本>.yml`，不要改写旧清单或复用已分发的版本号。
- 参考 [2.0.0-alpha.14.yml](../releases/2.0.0-alpha.14.yml)。`version` 必须与文件名和工程版本一致；`type` 为 `alpha`、`beta` 或 `release`；`targets` 选自[目标表](../gradle/targets.json)；`platforms` 选自 `modrinth`、`curseforge`、`github`；`changelog` 是面向玩家的更新说明。
- 例如只修 26.1.2 时，递增版本，只列 `targets: [fabric-26.1.2]`，不重发其他目标。平台也可只选 GitHub。旧版 1.21.1、1.20.1 尚未接入，不能仅通过改清单来发布。
- push 和 PR 运行脚本测试、所有登记目标的构建和几何检查，保存各自的 jar，不启动游戏或上传到发行平台。发版前另做[客户端检查和候选 jar 渲染验证](render-check.md)，覆盖不装 UI 和装齐 UI 两种环境。

## 本地演练（PowerShell）

使用 JDK 25、Python 3.12 和已提交且干净的源码。以下命令只在本地工作。输出目录必须为空；换目录可保留上次候选包。

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
python -m pip install -r tools/requirements-release.txt
if ($LASTEXITCODE) { throw '依赖安装失败' }
python -B -m unittest discover -s tools -v
if ($LASTEXITCODE) { throw '脚本测试失败' }
$version = '2.0.0-alpha.14'
$sha = git rev-parse HEAD
if ($LASTEXITCODE -or (git status --porcelain)) { throw '请先提交并检查工作区' }
$plan = python tools/release.py plan $version | ConvertFrom-Json
if ($LASTEXITCODE) { throw '清单无效' }
foreach ($target in $plan.targets) {
    .\gradlew.bat "-PhaloTarget=$target" build
    if ($LASTEXITCODE) { throw "$target 构建失败" }
}
$out = "build/candidate-$sha"
python tools/release.py bundle $version --sha $sha --input build/targets --output $out
if ($LASTEXITCODE) { throw '打包失败' }
python tools/release.py verify $version --sha $sha --input $out
if ($LASTEXITCODE) { throw '校验失败' }
```

候选目录只包含清单选中的主 jar、`changelog.md` 和 `release.json`。后者记录提交、目标、平台和各文件 SHA-256。校验检查文件集合、更新说明、模组 ID、版本、Minecraft 依赖、必需依赖范围及测试代码混入。哈希用于核对文件，不单独证明构建来源。本地包不会自动成为线上候选包。

## GitHub Actions：先准备，再确认

首次启用需先把新工作流及配套代码合入仓库默认分支。不要直接推送尚有旧版自动发布逻辑的历史分支。按所选平台配置 Actions 密钥 `MODRINTH_TOKEN`、`CURSEFORGE_TOKEN`，GitHub Release 需要允许对应 job 使用 `GITHUB_TOKEN` 写入。不要在用户或项目的 Gradle 属性里持久设置发布参数。

1. 打开 **Build and release → Run workflow**，选默认分支，`mode=candidate`，填不带 v 的 `version`，其余留空。只构建选中的目标，生成 `candidate-<版本>`，保存 30 天。此时不会打 tag 或对外发布。
2. 下载并检查候选包、提交 SHA、目标、平台和更新说明，记录运行详情 URL 中 `/actions/runs/` 后的数字 ID（不是运行序号）。需要手动验证时，检出同一提交，将压缩包解压后对目录运行上面的 `verify`。
3. **确认发布后**，在同一默认分支、同一提交再手动运行，选 `mode=publish`，填同一版本、`candidate_run_id` 和 `confirmation=v<版本>`。分支前进后需要重新准备和审核。工作流检查候选运行来源、状态、SHA 和 tag，绑定原始 artifact ID。每个上传任务都重新核对该候选包，不重新编译。
4. 每个目标和模组平台单独上传。若选 GitHub，等所选模组平台成功后才创建一个 `v<版本>` Release，指向对应提交，汇总主 jar 和校验清单；alpha、beta 标作预发布。只选 GitHub 时不需要模组平台密钥。

**部分失败时**：各平台写入不是原子操作。先查看失败任务对应的平台是否已经收到文件。确认未写入后，在同一次发布运行中仅重跑失败的 jobs，不要重新发起整次发布。超时但已收到、tag 已存在或 GitHub Release 不完整时先人工核对和补齐，不要覆盖、删 tag 或盲目重试。
