# Blue Archive Halo

这是客户端模组，服务器无需安装。统一维护分支覆盖 Fabric 26.x、1.21.1 和 1.20.1。Forge、NeoForge 的历史版本仍在各自分支。

**下载**：[GitHub Releases](https://github.com/2894638479/fabric-blue-archive-halo/releases) · [Modrinth](https://modrinth.com/mod/blue-archive-halo/versions) · [CurseForge](https://www.curseforge.com/minecraft/mc-mods/blue-archive-halo/files/all?page=1&pageSize=20&showAlphaFiles=show)

## 安装（Fabric）

**只看光环**：按下表选择对应游戏版本的一个客户端 jar，另装 Fabric API 和 Fabric Language Kotlin。无需 Mod Menu、KotlinMCUI 或其后端。仅安装本体时的验证基线为 Fabric Loader 0.19.3、Fabric Language Kotlin 1.13.12+kotlin.2.4.0。

**需要图形配置页**：再安装 Mod Menu、[KotlinMCUI](https://github.com/2894638479/KotlinMCUI) 和匹配游戏版本的 [KotlinMCUI 后端](https://github.com/2894638479/KotlinMCUI-backend)。只装 Mod Menu 不会提供配置页。

| Minecraft | Java | Halo 推荐 Alpha | 可选 Core / Backend（均为 1.0.0-alpha 系列） |
|---|---|---|---|
| 26.2 | 25 | 2.0.0-alpha.16 | 35.1 / 35.1 |
| 26.1.2 | 25 | 2.0.0-alpha.16 | 32 / 19 |
| 26.1 | 25 | 2.0.0-alpha.16 | 32 / 18 |
| 1.21.1 | 21 | 2.0.0-alpha.17 | 32 / 18 |
| 1.20.1 | 17 | 2.0.0-alpha.17 | 35.1 / 35.1 |

使用 35.1 图形配置页时，请同时升级 Core 和对应游戏版本的 Backend，并使用 Fabric Loader 0.19.5、Fabric Language Kotlin 1.14.1+kotlin.2.4.20 或更高兼容版本。若不使用图形配置页，可以同时移除这两个 UI 组件。各版本依赖见[目标表](gradle/targets.json)。

配置在游戏实例的 `config/blue-archive-halo-config.json`，退出游戏后可手动编辑。移除图形配置组件后，光环仍读取同一份配置。信标缓存另存于 `config/blue-archive-halo-beacon-cache.json`。

**信标缓存与合并**：默认开启 `clientCache`，用于在区块卸载后继续显示已缓存的信标。需要合并相邻信标时，在开启缓存的基础上打开 `combineBeacon`，并用 `combineRadius` 调节距离。只有高度相同、光柱结构一致的信标才会合并。

开发时默认 `runClient` 不带 UI，`runClient -PwithHaloUi` 加载完整配置组件。编译仍需解析 KotlinMCUI 和 Mod Menu 的 API。参见[跨版本渲染检查](docs/render-check.md)。

## 用分享码复制光环

在配置页展开一名玩家或一个信标等级，选 **分享整组**；只想复制其中一条，就展开该环，选 **分享单环**。两种分享都包含子环，不包含玩家名、其他组、信标坐标或全局设置。单环入口可以读取旧版分享码。

1. 在来源位置点 **复制分享码**。把完整字符串发给对方。
2. 在目标位置打开对应入口，点 **粘贴并预览**。只有点击该按钮时才读取剪贴板。单环码与整组码不能混用。
3. 核对替换范围及调整明细，再点 **确认替换**。取消不改设置。整组替换不是追加；需要备份时，先复制并另存目标的原分享码。

跨类型时会按组等比缩放，再按目标范围调整尺寸；玩家环无法从信标取色，预览会列出改为固定白色的环。超出主环或子环数量上限时整组不导入，不会裁掉多余的环。容量以实际 Bonus 开关为准。

## 开发和源码目录

26.x 和旧版 Fabric 1.21.1、1.20.1 已在同一分支构建、验证，可按版本选择候选包。`2.0.0-alpha.16` 只发布三个 26.x 目标，`2.0.0-alpha.17` 只发布 1.21.1 和 1.20.1。用 `python tools/halo.py list` 查看目标，`python tools/halo.py build fabric-1.21.1` 构建指定版本。详见[多版本维护](docs/versions.md)。下列目录是同一客户端的源码根，不是玩家需要另装的模块。

| 目录 | 负责什么 |
| --- | --- |
| `src/core/kotlin` | 和加载器无关的几何、颜色、旋转、单环配置模型；不要引入 MC、GUI 或具体平台类型 |
| `src/common` | 所有目标共享的配置、持久化、缓存模型、语言和贴图 |
| `src/families/<系列>/client` | 同一代 Fabric 的入口、Mixin、世界读取与渲染提交 |
| `src/families/fabric-legacy/hooks/<入口>` | 旧版 Fabric 的玩家渲染、管线、雾效与方块实体入口，组合见 [hooks.json](src/families/fabric-legacy/hooks.json) |
| `src/gui/kotlin` | 可选配置页、编辑器、Mod Menu 入口 |
| `src/gui-adapters/<API>` | KotlinMCUI 特有的入口、发现文件和少量控件差异 |
| `src/main/resources` | 共用模组元数据 |
| `src/adapters/<接口版本>` | 有版本差异的 Mixin、访问声明、渲染管线和 HUD 接口；26.1.2 复用 26.1 |
| `src/renderCheck` | 无窗口的几何回归检查，随构建执行 |
| `src/shareCheck` | `checkHaloSharing`：无游戏窗口的分享码回归检查，随构建执行 |
| `src/clientTest` | 独立的游戏测试模组和固定配置，只由 `checkHaloClient` 使用 |
| `builds/` | 旧版 Fabric 编译工程和独立的候选包发布工程 |
| `gradle/` | 目标表、Wrapper、实机检查任务和按需启用的发布逻辑 |
| `releases/`、`tools/` | 每版的发布清单和候选包校验工具 |

日常开发先跑 [渲染检查](docs/render-check.md)。准备发版时请按[发布说明](docs/release.md)操作。

## 其他加载器
[已废弃的forge仓库](https://github.com/2894638479/forge-blue-archive-halo)

Fabric 1.21.4、1.21.5、1.21.7、1.21.8、1.21.9、1.21.10、1.21.11 目前只用于构建和光环实机验证，支持文件配置，无图形配置页，不参与发布。NeoForge 1.21.1 和 Forge 1.20.1 的 2.0 代码仍在原分支中，尚未接入。部分旧分支使用 [Architectury Loom](https://github.com/architectury/architectury-loom)，这里使用 Fabric Loom。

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
