# Forge 适配顺序

范围：仅评估 [targets.json](../gradle/targets.json) 中已维护的 Minecraft 版本。下表按 [Forge 官方下载索引](https://files.minecraftforge.net/net/minecraftforge/forge/) 和 [promotions_slim.json](https://files.minecraftforge.net/net/minecraftforge/forge/promotions_slim.json) 核对（2026-12-27）。版本号是当次调研值，优先列 recommended，* 表示只有 latest。**1.20.1 已发布；1.20.4、1.20.6、1.21.1、1.21.3～1.21.11 及 [26.x](versions.md#java-25-原生环境预检) 已接入开发构建和[原生预检](versions.md#批量原生预检不需要-kotlinmcui)，不是安装支持声明。** 不自动跟随 latest。

| 优先级 | MC → Forge 调研版本 | 可复用部分 | 必须先验证的部分 |
| --- | --- | --- | --- |
| 已发 | 1.20.1 → 47.4.6（项目锁定） | Java 17、entity-120、现有 Forge 入口 | 保持已发布依赖和测试基线，不随其他目标改锁 |
| 已构建 | [1.21.1 → 52.1.22](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.1.html) | entity、ARGB 信标、玩家实体，已有同版本 NeoForge 对照 | Forge Java 21 构建、JavaFML 构造器、Mixin 命名空间、事件及生产启动参数 |
| 已构建 | [1.20.6 → 50.2.17](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.20.6.html)；1.20.4 → 49.2.13 | entity-120、RGB 浮点数组、缓冲提交 | 1.20.6 用 Java 21、1.20.4 用 Java 17；逐版确认区块类、矩阵栈和渲染常量，不能套用 1.20.1 SRG 签名 |
| 已构建 | [1.21.3 → 53.1.16](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.3.html)；[1.21.4 → 54.1.22](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.4.html) | state | 无渲染阶段事件。核对 LivingEntityRenderState 重载和带 Frustum 的区块实体方法，用 `--check-pass` 实测每帧仅提交一次 |
| 已构建 | [1.21.5 → 55.1.18](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.5.html)；[1.21.6 → 56.0.9](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.6.html)*；[1.21.7 → 57.0.3](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.7.html)*；[1.21.8 → 58.1.26](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.8.html) | pipeline、pipeline-fog | 区块实体回调、管线注册、雾效签名；从 1.21.6 起切换 SectionMesh、EventBus 7 和截图接口 |
| 已构建 | [1.21.9 → 59.0.5](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.9.html)*；[1.21.10 → 60.1.18](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.10.html)；[1.21.11 → 61.2.6](https://files.minecraftforge.net/net/minecraftforge/forge/index_1.21.11.html) | queued、queued-setup | 修复 Forge 和 Yarn 的桶方法同名冲突；在正式客户端验证提取过滤和队列提交均只注入一次 |
| 已构建 | [26.1 → 62.0.9](https://files.minecraftforge.net/net/minecraftforge/forge/index_26.1.html)*；[26.1.1 → 63.0.2](https://files.minecraftforge.net/net/minecraftforge/forge/index_26.1.1.html)*；[26.1.2 → 64.1.8](https://files.minecraftforge.net/net/minecraftforge/forge/index_26.1.2.html)；[26.2 → 65.1.10](https://files.minecraftforge.net/net/minecraftforge/forge/index_26.2.html) | 26.x 共享渲染、官方类名、Java 25 测试世界 | ForgeGradle 7、ForgeBootstrap 和静态总线；按补丁检查纹理构造器，实测纹理读取和每帧提交 |
| 暂不排期 | 1.21.2 | 有共用 state 代码 | 两个官方索引均未列对应 Forge 版本，不借 1.21.1 或 1.21.3 的版本号 |

## 每批的验收条件

1. 从安装器和 Maven 产物核对实际 Java、加载器和映射。先用一版编译，检查最终 jar 中的入口、依赖与注入签名，再扩展同族，不复制渲染代码。
2. 只给已编译验证的目标登记 `releaseReady: false`。用独立实例和私有显示器校验加载器、底座、光柱与每帧回调；另用 `--render cached` 和 `--render direct` 检查双环、玩家光环和第一人称隐藏。组件预检不代表完整 Halo 实装通过。
3. 检查 [KotlinMCUI 后端公开版本](https://modrinth.com/mod/kotlinmcui-backend/versions) 对 MC、加载器及运行时的精确覆盖。没有匹配包时不发版，不给 Halo 新增 KFF/KLF 硬依赖来掩盖缺口。
4. 以原生 Halo 包实测缓存、直绘、双视角、两种 UI 入口、编辑预览和 HUD 恢复；有光影组合的目标另测关闭/开启。候选包仍按[发布流程](release.md)按哈希复验。
