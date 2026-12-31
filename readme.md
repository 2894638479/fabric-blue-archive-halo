# Blue Archive Halo

这是客户端模组，服务器无需安装。2.0 已发布的组合是 **Fabric 26.2 / 1.20.1、Forge 1.20.1、NeoForge 1.21.1**。请按下表选择与游戏版本、加载器相符的依赖。

[多版本维护表](docs/versions.md)还列出了其他开发构建，包括 Forge 和 NeoForge 的 26.1～26.2。**能构建不代表可以安装**：没有匹配的公开 KotlinMCUI 包时，不要跨版本套用其他组合包。

**下载**：[GitHub Releases](https://github.com/2894638479/fabric-blue-archive-halo/releases) · [Modrinth](https://modrinth.com/mod/blue-archive-halo/versions) · [CurseForge](https://www.curseforge.com/minecraft/mc-mods/blue-archive-halo/files/all?page=1&pageSize=20&showAlphaFiles=show)

## 安装（alpha.20：Forge 1.20.1 / NeoForge 1.21.1）

本次新增两个客户端包，不替换 Fabric 版。先选择与你的加载器和 Minecraft 匹配的 Halo jar，再按下表**只选一行**安装 KotlinMCUI 1.0.0-alpha.35.1 及该行前置。无需 Fabric API、Fabric Language Kotlin 或 Mod Menu。

| 游戏与加载器 | 用途 | 组合包（已含 Core） | 还需安装 |
|---|---|---|---|
| Forge 1.20.1 · 47.4.6 · Java 17 | 游戏内配置 | [KFF 图形](https://modrinth.com/mod/kotlinmcui-backend/version/hGmU7Bbz) | [KFF 4.12.0](https://modrinth.com/mod/kotlin-for-forge/version/Zsh14XeQ) |
| Forge 1.20.1 | 游戏内配置 | [KLF 图形](https://modrinth.com/mod/kotlinmcui-backend/version/vYGrZGpq) | [KLF 2.15.0 kff-compat](https://modrinth.com/mod/kotlin-lang-forge/version/65n5joUb) + [Preloading Tricks 4.0.1](https://modrinth.com/mod/preloading-tricks/version/IaZWHLw3) |
| Forge 1.20.1 | 只看光环、手改 JSON | [Headless](https://modrinth.com/mod/kotlinmcui-backend/version/8OGpAcjZ) | 同上，KLF + Preloading Tricks，不能只用 KFF 代替 |
| NeoForge 1.21.1 · 21.1.219 · Java 21 | 游戏内配置 | [KFF 图形](https://modrinth.com/mod/kotlinmcui-backend/version/zT4mzWun) | [KFF 5.12.0](https://modrinth.com/mod/kotlin-for-forge/version/uhJhCT7X) |
| NeoForge 1.21.1 | 只看光环、手改 JSON | [Headless](https://modrinth.com/mod/kotlinmcui-backend/version/ImKgGdHo) | 无，无需 KFF / KLF |

**启动器已装 [独立 Core 35.1](https://modrinth.com/mod/kotlinmcui/version/ESe79wA4)？** 保留 Core，把组合包换成同一行的独立后端，其余前置不变：Forge [图形 KFF](https://modrinth.com/mod/kotlinmcui-backend/version/5Ao36eIO) / [图形 KLF](https://modrinth.com/mod/kotlinmcui-backend/version/n5jN4A6M) / [Headless](https://modrinth.com/mod/kotlinmcui-backend/version/jxYhSF9B)，NeoForge [图形 KFF](https://modrinth.com/mod/kotlinmcui-backend/version/eX7G8Tfk) / [Headless](https://modrinth.com/mod/kotlinmcui-backend/version/7cVVqaIE)。不要重复安装 Core、混装后端或为了 Halo 同时安装 KFF 和 KLF。

如果启动器为 Preloading Tricks 自动选中 Fabric API，请检查加载器并手动安装上表文件；Forge 不需要 Fabric API。

图形后端可从模组配置或 KotlinMCUI 列表进入；Headless 没有游戏内配置按钮。升级前请备份 config 目录，2.0 沿用同一份配置，可识别的 1.x 配置会先备份，再写入默认配置，不会自动转换旧环。

## 安装（Fabric alpha.19：26.2 / 1.20.1）

26.2 使用 Java 25，1.20.1 使用 Java 17。**从 alpha.19 开始，KotlinMCUI 是必需依赖。**使用 Fabric Loader 0.19.5、Fabric Language Kotlin 1.14.1+kotlin.2.4.20 或更高兼容版本，安装 Fabric API 和对应版本的 Halo，再**二选一**：

- **只看光环、手改 JSON**：安装 [Fabric Headless 35.1 组合包](https://modrinth.com/mod/kotlinmcui-backend/version/JPRZeBtD)。不需要 Mod Menu，没有游戏内配置页。
- **在游戏内配置**：安装对应的图形组合包（[26.2](https://modrinth.com/mod/kotlinmcui-backend/version/z5pjJJyS) / [1.20.1](https://modrinth.com/mod/kotlinmcui-backend/version/ziSW9T3r)）和 Mod Menu。可从 Halo 或 KotlinMCUI 入口打开配置页。

组合包已含 Core。若启动器已自动安装或你已有 [独立 Core 35.1](https://modrinth.com/mod/kotlinmcui/version/ESe79wA4)，改用[独立 Headless](https://modrinth.com/mod/kotlinmcui-backend/version/7L9L99N5) 或对应版本的独立图形后端。不要重复装 Core，也不要同时装两个后端。切换时保留配置文件。

目前 Fabric Headless 35.1 在 Modrinth 标注了 1.20.1 和 26.2。其他构建目标不等于已发布支持，详见[版本表](docs/versions.md)和[渲染检查](docs/render-check.md)。

不再需要开启 Bonus。每名玩家最多 3 条主环，信标上限为等级 + 3。已有 2.0 配置沿用原文件。

## 旧版安装（仅限 Fabric alpha.16 ～ alpha.18）

**只看光环**：按下表选择对应游戏版本的一个客户端 jar，另装 Fabric API 和 Fabric Language Kotlin。无需 Mod Menu、KotlinMCUI 或其后端。仅安装本体时的验证基线为 Fabric Loader 0.19.3、Fabric Language Kotlin 1.13.12+kotlin.2.4.0。

**需要图形配置页**：先确认下表中对应版本支持 UI，再安装 Mod Menu、[KotlinMCUI](https://github.com/2894638479/KotlinMCUI) 和匹配游戏版本的 [KotlinMCUI 后端](https://github.com/2894638479/KotlinMCUI-backend)。只装 Mod Menu 不会提供配置页。

| Minecraft | Java | Halo 旧版 Alpha | 可选 Core / Backend（均为 1.0.0-alpha 系列） |
|---|---|---|---|
| 26.2 | 25 | 2.0.0-alpha.16 | 35.1 / 35.1 |
| 26.1.2 | 25 | 2.0.0-alpha.16 | 32 / 19 |
| 26.1 | 25 | 2.0.0-alpha.16 | 32 / 18 |
| 1.21.4 | 21 | 2.0.0-alpha.18 | **仅 JSON，无配置页** |
| 1.21.1 | 21 | 2.0.0-alpha.18 | 32 / 18 |
| 1.20.1 | 17 | 2.0.0-alpha.18 | 35.1 / 35.1 |

使用 35.1 图形配置页时，请同时升级 Core 和对应游戏版本的 Backend，并使用 Fabric Loader 0.19.5、Fabric Language Kotlin 1.14.1+kotlin.2.4.20 或更高兼容版本。若不使用图形配置页，可以同时移除这两个 UI 组件。以上可选依赖规则不适用于 alpha.19 及更新版本。

## 配置文件

配置在游戏实例的 `config/blue-archive-halo-config.json`，退出游戏后可手动编辑。切换为 Headless 后，光环仍读取同一份配置。信标缓存另存于 `config/blue-archive-halo-beacon-cache.json`。

### 文件配置与回退

**1.21.4 的 alpha.18 只读写 JSON**，安装 UI 组件也不会出现配置页、预览或分享按钮。仍需要旧版界面可以继续使用 1.2.2。

从 1.x 升级到 alpha.18 或更新版本时，首次读取可识别的旧配置会先把原件保存为同目录下的 `blue-archive-halo-config.json.v1-<编号>.bak`，确认备份与原件一致后，再把 **2.0 默认配置** 写到原文件名。旧环不会自动转换，备份失败不覆盖原件。已有 2.0 配置不走此重置流程。请先自行备份；回退时退出游戏、另存 2.0 配置、把所需的 1.x 备份复制为原文件名，再换回旧版。此保护不追溯已被早期版本覆盖的文件。

没有配置文件时可自行创建。以下示例开启信标光环，关闭玩家头环；已有配置请只修改 `special` 中的相应字段，不要用整段覆盖：

```json
{
  "special": {
    "enableBeaconHalos": true,
    "enablePlayerHalos": false
  }
}
```

要自定义光环样式，参考[包含信标与玩家光环的完整示例](src/clientTest/config/blue-archive-halo-config.json)。将 `players` 中的 `HaloTest` 替换为自己的游戏名；`levels` 中的 `"1"` 代表一级信标。退出游戏后修改，保存为 UTF-8，再启动。

**信标缓存与合并**：默认开启 `clientCache`，用于在区块卸载后继续显示已缓存的信标。需要合并相邻信标时，在开启缓存的基础上打开 `combineBeacon`，并用 `combineRadius` 调节距离。只有高度相同、光柱结构一致的信标才会合并。

## 用分享码复制光环（仅图形配置页）

在配置页展开一名玩家或一个信标等级，选 **分享整组**；只想复制其中一条，就展开该环，选 **分享单环**。两种分享都包含子环，不包含玩家名、其他组、信标坐标或全局设置。

本分支使用 [BAH1 分享码](docs/BAH1.md)，仅接受以 `BAH1.` 开头的新码。玩家单环、整组分别为 `PS`、`PG`，信标单环、整组分别为 `BS`、`BG`。**与 alpha.19 / alpha.20 的无前缀分享码不互通**。已有磁盘配置不受影响，更新后重新复制即可。若只保留了旧码，请先在旧版导入并保存。

1. 在来源位置点 **复制分享码**。把完整字符串发给对方。
2. 在目标位置打开对应入口，点 **粘贴并预览**。只有点击该按钮时才读取剪贴板。单环码与整组码不能混用。
3. 核对替换范围及调整明细，再点 **确认替换**。取消不改设置。整组替换不是追加；需要备份时，先复制并另存目标的原分享码。

跨类型时会按组等比缩放，再按目标范围调整尺寸；玩家环无法从信标取色，预览会列出改为固定白色的环。超出主环或子环数量上限时整组不导入，不会裁掉多余的环。alpha.19 不再需要 Bonus 开关：每名玩家最多 3 条主环，每个信标等级最多「等级 + 3」条主环。初始环数不变，旧配置里的 `special.bonus` 会被忽略，下次保存时移除。

## 开发和源码目录

可以按游戏版本选择候选包。`2.0.0-alpha.16` 只发布三个 26.x 目标，`2.0.0-alpha.18` 选择 1.21.4、1.21.1、1.20.1，分别声明各自的 UI 支持。用 `python tools/halo.py list` 查看目标，`python tools/halo.py build fabric-1.21.1` 构建指定版本。详见[多版本维护](docs/versions.md)。下列目录是同一客户端的源码根，不是玩家需要另装的模块。

| 目录 | 负责什么 |
| --- | --- |
| `src/core/kotlin` | 和加载器无关的几何、颜色、旋转、单环配置模型；不要引入 MC、GUI 或具体平台类型 |
| `src/common` | 所有目标共享的配置、持久化、缓存模型、语言和贴图 |
| `src/families/<系列>/client` | 同一代加载器共享的 Mixin、世界读取与渲染提交；26.x 的 Fabric 专属入口在 client/fabric |
| `src/families/fabric-legacy/hooks/<入口>` | 旧版 Fabric、Forge 和 NeoForge 共享的玩家渲染、管线、雾效与方块实体入口，组合见 [hooks.json](src/families/fabric-legacy/hooks.json) |
| `src/loaders` | 加载器专属入口、配置目录、NeoForge 渲染阶段和 Fabric Mod Menu 集成 |
| `src/gui` | 共享配置页、编辑器与 KotlinMCUI 入口声明 |
| `src/main/resources` | 共用模组元数据 |
| `src/adapters/<接口版本>` | 有版本差异的 Mixin、访问声明、渲染管线和 HUD 接口；26.1.1、26.1.2 复用 26.1 |
| `src/renderCheck` | 无窗口的几何回归检查，随构建执行 |
| `src/shareCheck` | `checkHaloSharing`：无游戏窗口的分享码回归检查，随构建执行 |
| `src/clientTest` | 独立的游戏测试模组和固定配置，只由 `checkHaloClient` 使用 |
| `builds/` | 旧版 Fabric、Forge、NeoForge 编译工程和独立的候选包发布工程 |
| `gradle/` | 目标表、Wrapper、实机检查任务和按需启用的发布逻辑 |
| `releases/`、`tools/` | 每版的发布清单和候选包校验工具 |

日常开发先跑 [渲染检查](docs/render-check.md)。准备发版时请按[发布说明](docs/release.md)操作。

## 其他加载器
[已废弃的forge仓库](https://github.com/2894638479/forge-blue-archive-halo)

Forge 和 NeoForge 从 alpha.20 起在本仓库发布，[版本表](docs/versions.md)区分可安装的组合与仅作开发测试的目标。两者均使用原生 JavaFML，Halo 本身不指定 KFF 或 KLF；运行库按所选 KotlinMCUI 后端的要求安装，不要混用 Fabric 的依赖包。

## 光影适配
如果看不到环，先尝试在特殊设置中增加 `Extra Far Plane`、关闭光影的边界雾（Border Fog），或提高光环的不透明度。不同光影对信标透明度和雾效的处理不同。
### 光影问题自查
请做如下步骤后再来反馈光影问题：
- 把 **视野距离** 调到最大，看光环是否出现
  - 如调大后就出现了，说明可能是 **迷雾/Fog** 导致视距外的部分无法显示
  - 如：complementary，需要把 **光影设置-大气-雾气-边界迷雾** 关闭
  - 如：make up，需要把 **光影设置-高级设置-雾-启用雾** 关闭
  - 如：rethinking voxels，需要把 **光影设置-Atmosphere-Fog-Border Fog** 关闭
  - 也可以通过Distant Horizons等模组直接扩大视野距离
- 观察光影是否能渲染出 **原版光柱外层的半透明皮**
  - 如果显示不出，是光影自身问题所致，只能牺牲一些样式
  - 如：bliss，把 **基本不透明度** 调到最大或者把光环样式调为 **不透明** 即可显示
  - 如：photon，同上
- 如果都显示不出，请在issue中反馈，虽然反馈了大概率也是光影自身问题，我不一定能修好

# 显示规则：
### 等级
光环样式会随信标等级变化，可以使用彩色玻璃染色。等级不一定等于光环数。
### 等级衰减
光环大小和圈数会随信标等阶增加，为控制实际显示圈数，等级会减去信标往上连续的 **无色透明玻璃/板** 个数。

### 染色
从前述的最后一个透明玻璃往上，每格 **信标光柱的颜色** ，依次从外环到内环染色。

不使用玻璃本身的颜色而是光柱的颜色，是为了防止颜色变化过于突兀。
