# 构建与发布

## 决定这一版发什么

- 统一版本号取自 `gradle.properties` 的 `mod_version`。发新包时先选一个未发布的版本，再新增 `releases/<版本>.yml`，不要改写旧清单或复用已分发的版本号。
- 参考 [2.0.0-alpha.17.yml](../releases/2.0.0-alpha.17.yml)。`version` 必须与文件名和工程版本一致；`type` 为 `alpha`、`beta` 或 `release`；`targets` 选自[目标表](../gradle/targets.json)；`platforms` 选自 `modrinth`、`curseforge`、`github`；`changelog` 是面向玩家的更新说明。
- 可只发 `targets: [fabric-1.20.1]`，也可跨系列，如 `targets: [fabric-26.2, fabric-1.20.1]`。原生加载器使用独立依赖审核，见下文。平台也可只选 GitHub。
- 目标必须显式标为 `releaseReady: true` 且在本次 Core 和加载器对应的[Headless 公开依赖审核清单](versions.md)中。无需游戏内图形后端；有该后端时也不跳过 Headless 检查。旧版 Fabric 还必须锁定 Yarn 和[访问声明指纹](versions.md#核对访问声明)。构建成功不表示可以发布。
- 所有包要求 KotlinMCUI Core，Fabric 的 Mod Menu 可选，后端由 Core 约束。商店和 JAR 一致。更新说明必须列出可用的实际后端，不要声称未验证的 Headless 已可用。
- 不再生成 JSON-only 包或接受 `renderOnly`。历史候选请在相应 tag 的工作树里核验。
- push 和 PR 运行脚本测试、所有登记目标的[源码布局、构建、几何、分享与产物检查](versions.md)，保存各自的 jar，不启动游戏或上传到发行平台。发版前另做[客户端检查和候选 jar 渲染验证](render-check.md)，Fabric 至少覆盖 Headless 不装和加装 Mod Menu 两种环境，有游戏内后端时补测完整配置页。另检查文件配置、缓存和直绘、Iris 关闭与开启光影，不能用通过编译代替实机检查。

## 本地演练（PowerShell）

使用 JDK 25、Python 3.12 和已提交且干净的源码。以下命令只在本地工作。输出目录必须为空；换目录可保留上次候选包。

```powershell
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
python -m pip install -r tools/requirements-release.txt
if ($LASTEXITCODE) { throw '依赖安装失败' }
python -B -m unittest discover -s tools -v
if ($LASTEXITCODE) { throw '脚本测试失败' }
$version = '2.0.0-alpha.19' # 示例，先创建当前版本清单
$sha = git rev-parse HEAD
if ($LASTEXITCODE -or (git status --porcelain)) { throw '请先提交并检查工作区' }
$plan = python tools/release.py plan $version | ConvertFrom-Json
if ($LASTEXITCODE) { throw '清单无效' }
foreach ($target in $plan.targets) {
    python tools/halo.py build $target
    if ($LASTEXITCODE) { throw "$target 构建失败" }
}
$out = "build/candidate-$sha"
python tools/release.py bundle $version --sha $sha --input build/targets --output $out
if ($LASTEXITCODE) { throw '打包失败' }
python tools/release.py verify $version --sha $sha --input $out
if ($LASTEXITCODE) { throw '校验失败' }
```

候选目录只包含清单选中的主 jar、`changelog.md` 和 `release.json`。后者记录提交、目标、平台和各文件 SHA-256。校验检查文件集合、更新说明、模组 ID、版本、Minecraft 版本、必需依赖集合、Core 版本、两个 UI 入口、Mixin、映射命名空间、访问声明和测试代码混入。哈希用于核对文件，不单独证明构建来源。本地包不会自动成为线上候选包。

## 原生客户端发布检查（Forge / NeoForge）

[alpha.20](../releases/2.0.0-alpha.20.yml) 示例只含两种原生客户端；也允许与 Fabric 混合。目标的 `nativeReview` 固定加载器、MC、加载器版本、Core、已审商店、Headless 独立/组合包的 SHA-256 和每个支持的图形组合包 SHA-256，不读 Fabric 清单。新增审核需核对公开文件、独立后端与组合包内 Core 及运行库，在版本表登记审核后才可列入候选。清单选中的每个商店须对所有原生目标开放；未列入清单的商店无法用补发流程增加。商店只声明 KotlinMCUI，KFF/KLF 由具体后端决定。

下载 Actions 候选到空目录，切到对应提交。可以用[三加载器统一实装](versions.md#三加载器统一实装)的 `halo.py verify --native` 批量跑完整候选，再运行下方的 status 和 native_qa.py；也可单独逐项执行。按[原生客户端准备说明](versions.md)准备每个加载器和实际公开的依赖。每次启动都传 `--candidate <目录> --sha <完整提交>`，不从本地构建回退。例如：

```text
python tools/fml_smoke.py neoforge-1.21.1 headless --instance <实例> --mod <Headless组合包> --candidate <目录> --sha <提交>
python tools/fml_smoke.py forge-1.20.1 edit --instance <实例> --mod <图形组合包> --mod <KFF> --candidate <目录> --sha <提交>
python tools/halo.py status --candidate <目录> --sha <提交>
python tools/native_qa.py --candidate <目录> --sha <提交>
```

每个原生 jar 至少测两次 `headless`（组合包、独立 Core + 独立后端）、组合包的 `direct`、`iris-off`、`shader --pack <光影.zip>`，每个图形组合包测一次 `edit`。所有模式按需重复传 `--mod` 提供运行库、光影模组；`full` 不能代替编辑保存。Fabric 仍按下方 `halo.py verify` 测试。

最后一条命令检查候选、按产物 SHA 匹配的最新实装记录、截图/日志/配置/光影文件、加载器版本和公开安装链。只按这些 KotlinMCUI、Core 和运行库 jar 的 SHA-512 查询 Modrinth，不上传本地文件。失败或证据缺失不能发布。复核截图后，把输出的 `native_qa=` 后的摘要填入 publish 工作流。该字段是对特定提交、候选文件及检查清单的人工确认，不是签名，Actions 不远程重放本地游戏；它会在预约前拒绝遗漏或串包。仅 Fabric 的候选留空。

## GitHub Actions：先准备，再确认

首次启用需先把新工作流及配套代码合入仓库默认分支。不要直接推送尚有旧版自动发布逻辑的历史分支。按所选平台配置 Actions 密钥 `MODRINTH_TOKEN`、`CURSEFORGE_TOKEN`，发布 job 需要 `deployments: write` 记录上传状态，只有 GitHub Release 另需 `contents: write`。不要在用户或项目的 Gradle 属性里持久设置发布参数。

1. 打开 **Build and release → Run workflow**，选默认分支，`mode=candidate`，填不带 v 的 `version`，其余留空。只构建选中的目标。若选择了模组平台，还会逐个目标和平台运行 Gradle `--dry-run`，核对上传文件、加载器、版本与任务配置，不传商店密钥。通过后生成 `candidate-<版本>`，保存 30 天。此时不会打 tag 或对外发布。
2. 下载并检查候选包、提交 SHA、目标、平台和更新说明，记录运行详情 URL 中 `/actions/runs/` 后的数字 ID（不是运行序号）。检出同一提交，将压缩包解压后对目录运行上面的 `verify`，然后按[渲染检查](render-check.md)对清单中的 Fabric 目标运行 `halo.py verify … --candidate <目录> --sha <完整提交>`。商店任务演练不验证平台凭据、远端项目状态或实机渲染。
3. **确认发布后**，在同一默认分支、同一提交再手动运行，选 `mode=publish`，填同一版本、`candidate_run_id` 和 `confirmation=v<版本>`。`channels` 默认 `all`，也可只填清单内的部分平台，例如 `modrinth,github`。有原生目标时还需上述 native_qa 确认。只需要所选商店的密钥。候选仍保留全部已批准的平台，不能藉此增加目标、改变文件或改写清单。
4. 工作流核对来源、状态、SHA、artifact ID；每个 job 都重新下载和校验原始候选包，不重新编译。商店通过独立的 `builds/publish` 工程按平台、按目标上传，不加载 Loom；`releaseDir` 相对仓库根目录解析。GitHub 独立创建一个 `v<版本>` Release，指向对应提交，汇总主 jar 和校验清单；alpha、beta 标作预发布。GitHub 成功不代表各商店均已成功。

## 分批发布和中断恢复

例如等待一个商店的公开依赖就绪时，先发布 `modrinth,github`，之后对同一候选再发 `curseforge`。每次上传前核对所选平台的依赖文件和版本范围，不能用其他平台可下载代替。可先本地查看计划（不检查远端上传记录）：

```text
python tools/release.py plan 2.0.0-alpha.19 --channels modrinth,github
python tools/release.py plan 2.0.0-alpha.19 --channels curseforge
```

- **适用边界**：仅对采用此流程的新发布有效，旧流程没有上传记录。常规 publish 要求原候选未过期、默认分支停在原提交、原 run ID 和 artifact ID 不变。分支前进后，完全未分发时重新准备、审核候选；已发布 GitHub 的版本可以走下方独立补发流程，不能用新候选冒充原包。
- 同版本工作流串行。上传前写入 [GitHub Deployment](https://docs.github.com/en/rest/deployments/deployments)，环境为 `halo-v<版本>`，任务为 `halo:<商店>:<目标>` 或 `halo:github`。成功后写入 [success 状态](https://docs.github.com/en/rest/deployments/statuses)。再次运行只补缺项，已成功的跳过。不删除记录、不移动 tag。存在无记录的 tag 或指向不同提交的 tag 时停止。
- 只有预约、没有成功记录（包括取消、上传超时、写回失败）时，**不会自动重传**。先看失败日志里的 deployment ID，对照平台上的项目、游戏版本、文件名和 SHA-256。确定已完整收到，人工给对应 deployment 追加 `state=success`、`auto_inactive=false`；确定完全未收到，追加 `state=error`、`description=verified-absent:<该 deployment 数字 ID>`，再对同一候选补发。无法确认或 Release 不完整时停止人工核对，不得用一般失败状态代替确认。其他已核对的平台可单独继续。

## 默认分支前进或候选过期后补发商店

仅限**已成功发布到 GitHub 且有原始部署记录**的版本。GitHub Release 的附件不作为唯一信任依据。先在候选仍可下载时，核对成功的手动 candidate run、提交和 artifact ID，下载该 ID 的原包，校验压缩包摘要、运行上述 `release.py verify`，将每个 jar 和 `release.json` 与 GitHub 附件逐字节对照。核对原 tag、Release ID、正文和部署记录后，单独提交 [版本校验记录](../releases/verified/2.0.0-alpha.19.json)：两个 SHA-256 分别取自**原候选**的 `release.json`、`changelog.md` 原始字节。不要用当前在线附件反推缺失的记录。

1. 选择 **Supplement a published release**、默认分支，填写不带 v 的版本、一个商店和一个目标，例如 `2.0.0-alpha.19` / `curseforge` / `fabric-26.2`。**确认栏留空**只做只读预检和 Gradle 演练，不提供商店密钥，不预约上传。
2. 日志应为 `Pending` 或 `Already published`。预检检查原提交中的配置、清单、访问规则、GitHub Release 全套文件、标签与部署记录。只从历史提交读取数据，用当前工具重新验包，不执行旧脚本、不重新构建、不移动 tag。
3. `Pending` 不代表商店依赖已就绪。**单独确认该商店的依赖均公开支持目标版本**、检查预检结果后，才可在同一工作流输入完整 `v版本:商店:目标`。每次仅处理一项；上传前再次校验，沿用同版本锁、原候选身份和防重记录。已成功则跳过；结果不明按上节核对。任何校验不通过先停下，不放宽正常发布的同提交要求。

本地只读检查需要完整 Git 历史、已登录的 `gh` 和环境变量 `GITHUB_REPOSITORY=2894638479/fabric-blue-archive-halo`。运行 `python tools/supplement.py preview 2.0.0-alpha.19 curseforge fabric-26.2`；结果保存在 `build/restore`，再次演练前移走该目录。此命令不调用 Gradle 或商店。
