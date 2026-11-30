# Z8 C3.11 插件整合包（shared.wlm）

> 本文是下一次发布的说明草稿。发布名称与日期由发布时确定，定稿时改名并更新下载链接与校验数值。

适用于已装 **Fenestra `cold-retry3`** 底座的 Nikon Z 8 C3.11。工作台显示的核心构建身份应为 `f06231d84970cda74ff6afcdb2aad7d03f6fe0bc4a3ec76c15a9cfd40654579a`。ZIP 只需下载一次，解压后有 9 个 WLM：`shared.wlm` 依赖库、五个功能 WLM 和三个独立插件，另有安装说明和校验清单。

| 插件 | 功能 |
| --- | --- |
| `shared.wlm` | 依赖库，非功能插件。为五个功能 WLM 携带共享的原生组件，自身不提供菜单或功能。 |
| `framing.wlm` | N-RAW 12 位 3:2 Open Gate、N-RAW 画质和反挤压。移植 v0.5.1 的 4.1K 取景与对焦及 EVF 回放修复。 |
| `prores.wlm` | ProRes 422 HQ、422、LT、Proxy 四档。 |
| `h265.wlm` | H.265 五档目标码率，按视频菜单库保存。 |
| `log_colour.wlm` | N-Log、S-Log3、Log3G10 曲线、色彩与监看。 |
| `photo_tools.wlm` | 高速 RAW、像素位移、照片裁切与 10 位 SDR HEIF。保留 r10-c1 的 NEF 兼容改动。 |
| `card_wav.wlm` | 从启动卡根目录的 `CUSTOM_SOUND/` 选择自定义 WAV 快门声。 |
| `portrait_video.wlm` | 按录像开始时的握持方向写入视频旋转信息。 |
| `cube_lut.wlm` | 在照片拍摄菜单选择 Cube LUT。支持 S、CL、CH 档的后屏、EVF 和 JPEG。C15、C30、C60、C120 及 HEIF/HIF 使用原厂色彩流程。 |

## 安装规则

- `shared.wlm` 是依赖库，须与至少一个功能 WLM 同装。单独放入 `shared.wlm` 时组合失败，`card_wav`、`portrait_video`、`cube_lut` 三个独立插件也会一并失效。
- `shared` 与 `framing`、`prores`、`h265`、`log_colour`、`photo_tools` 六件共用同一批组件，须来自同一整合包，并在同一次冷启动前一起放入或替换。三个独立插件不受本次改动影响，可单独更新。

## 停用规则

- 五个功能 WLM 全部停用或移除时，须把 `shared.wlm` 一并停用或移除。只停功能而留 `shared.wlm` 在卡上，组合会失败，三个独立插件也会失效。
- 有功能 WLM 在场时，不得单独停用或移除 `shared.wlm`。此时组合不报错，功能与 quality 记录照常应用，但 locale、menu、movie 的补丁缺席，MOV 站点保持原厂，界面表现为功能残缺而非干净失败。这是已接受的限制，处置为本文规则加特性测试钉死行为。

## 整包替换

1. 正常关机，等写卡灯熄灭，再取出启动卡。先把卡根目录 `FENESTRA/` 备份到电脑。
2. 将 ZIP 内 `FENESTRA/` 中的 9 个 `.wlm` 按原名复制到启动卡的 `FENESTRA/`。如果有意禁用其中某个插件，更新后保留它的 `.wlm.disabled` 后缀，同一插件只留一个副本。`shared` 与 `framing`、`prores`、`h265`、`log_colour`、`photo_tools` 共用同一批组件，这六个成员须在同一次冷启动前一并替换。要停用整个五家族，把 `shared.wlm` 与五个功能文件一起停用或移除。
3. 将旧的 `lut_preview.wlm`、独立调试用的 `jpeg_lut.wlm` 及其 `.disabled` 版本移出 `FENESTRA/`，使用本包的 `cube_lut.wlm`。原有 `.cube`、`LUTS/`、`CUSTOM_SOUND/`、其他配置与照片留在原位。若要停用或卸载 `photo_tools.wlm`，先在原厂照片菜单把图像区域切回 FX。
4. 将卡装回相机，断开 USB、取下电池，装回电池后开机。已装匹配底座的机身只需更新卡上的 WLM。

## 验证

六件重打包后的组合结果与 2026-11-26 发布件在全部 31 种功能组合上逐字节一致：9 个组件字节不变，`shared.locale`、`shared.menu`、`shared.movie` 从五个功能 WLM 移入 `shared.wlm`，`shared.quality` 仍内嵌于 `prores.wlm` 与 `h265.wlm`。组合计划经生产 C 组合器与 Python 参考实现双重核对。发布前整组还须通过 z8-qemu 离线冷启动扫描与拍摄就绪冒烟。卡上五家族的共享组件副本从 17 份降到 6 份。

前端内嵌 ELF 头的 `e_shoff`（节头表起点）字段随编译宿主平台而不同（Linux 19.1.5 与 Windows 发布工件相差 1 至 2 字节，如 framing 为 `0x1d60` 对 `0x1ca8`），包头正文摘要随之不同，机器码逐字节一致，装载器不校验该字段。逐字节复现发布工件需 Windows x64 LLVM 19.1.5。

五个核心功能包基于 [NikonFirmwarePatch v0.5.1](https://github.com/XinmiaoZhao/NikonFirmwarePatch/releases/tag/v0.5.1) 移植。看 [复建步骤](../wlm-current-build.zh-CN.md) 和 [许可与来源](../../README.md#来源与许可)。
