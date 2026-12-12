# 构建与发布

## 日常开发

- push、PR、手动运行但留空 `version_tag`：只运行 `build`（含 `checkHalo`），并保存主 jar 和源码 jar。没有发布任务、写权限或平台密钥。
- 发布之前在有图形环境的机器上运行 [客户端回归](render-check.md)，用同一份配置确认无 UI 和完整 UI 两种环境。自动构建没有启动游戏。
- 版本号取自 `gradle.properties`。正式发布新包前先更新 `mod_version`，不要复用已经分发的版本。

## 手动发布

GitHub 的手动入口需要默认分支存在同路径、带 `workflow_dispatch` 的 `.github/workflows/build.yml`。首次启用时先在默认分支登记该入口，再把对应流程放到要发布的版本分支。**旧分支尚未迁移时不要直接推送**：它们可能还在 push 时发布。不要把带旧发布逻辑的分支用作新的手动入口。

1. 仓库配置 `MODRINTH_TOKEN` 和 `CURSEFORGE_TOKEN`，允许发布 job 使用 GitHub 提供的 `GITHUB_TOKEN` 写 Releases。
2. Actions → **Build and release** → **Run workflow**。在分支选择器选版本分支。Fabric 分支名为 MC 版本；其他加载器沿用 `MC版本-加载器`。
3. 只有确实准备发布时，才填写 `version_tag`：`mod_version-minecraft_version-loader`，例如 `2.0.0-alpha.14-26.2-fabric`。它是确认值，**不需要提前创建 tag**。
4. 构建成功后发布 job 会核对分支、版本和远程 tag；查询失败、tag 已存在或密钥不全时停止。它下载本次构建的两个 jar，不重新编译，GitHub Release 指向触发时的提交 SHA。发布目的地为 Modrinth、CurseForge 和 GitHub。
5. 检查三个平台的文件、依赖项和版本标签。三方上传不是原子操作；若部分成功，先核对各平台现状，勿直接重跑或删除已有 tag。

普通 Gradle 命令不加载上传插件，也不查询远程 tag。发布参数只用于手动工作流，不能把 `-PpublishTag` 写入持久配置。
