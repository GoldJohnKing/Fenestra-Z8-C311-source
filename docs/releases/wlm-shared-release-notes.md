# Z8 C3.11 插件整合包（shared.wlm）

> 本文是下一次发布的说明草稿。发布名称与日期由发布时确定，定稿时改名并更新下载链接与校验数值。

适用于已装 **Fenestra `cold-retry3`** 底座的 Nikon Z 8 C3.11。工作台显示的核心构建身份应为 `f06231d84970cda74ff6afcdb2aad7d03f6fe0bc4a3ec76c15a9cfd40654579a`。ZIP 只需下载一次，解压后有 10 个 WLM：`shared.wlm` 依赖库、五个功能 WLM 和四个独立插件，另有安装说明和校验清单。

## 本次新增

新增第四个独立插件 `sp_af.wlm`（[单点 AF 拍摄对象侦测](../plugins/sp_af.md)）：单点 AF 下也显示拍摄对象识别框，AF 对焦框与识别框共存。开关在 Z8Mouldes 页，按 AF 区域模式逐行设置，照片和视频共用同一个开关，默认值与原厂行为一致。已知限制：视频侧未验证；断电取电池可能丢失改动；库切换和恢复出厂设置会把开关回到默认值。

## 本次修复

并入 2026-11-28 发布的 photo_tools 裁切关机修复（[提交 944ad47](https://github.com/PIPA12344/Fenestra-Z8-C311-source/commit/944ad47d0ff64f6e4f0ab65bbe2c9b1c742289f9)，对应 [issue #2](https://github.com/PIPA12344/Fenestra-Z8-C311-source/issues/2)）。问题表现为：photo_tools 的自定义照片裁切留在相机设置里时，拔卡或不加载插件开机后黑屏、重启循环。修复分两层：

1. `nativepacks/wlm_controls/backend.c` 在 `FX_NATIVE_PACK_STOP` 正常关机时，暂存自定义照片图像区域 `0x07000603` 并重置为原厂 FX（0）。正常关机完成后，拔卡或不加载插件开机时使用 FX。热恢复时，待钩子重新就绪，在首个 `FX_NATIVE_PACK_GUI_POLL` 自动恢复暂存裁切（仅在当前仍为 FX 时恢复，避免覆盖用户已改的值）。这一层随 `photo_tools.wlm` 的组件提供，已刷 `cold-retry3` 的机身直接生效，无需重刷固件；「停用或移除 `photo_tools.wlm` 前先把图像区域切回 FX」的手动步骤，在正常关机路径上由此自动化。
2. `src/platform/z8_c311_full/menu.c` 和 `host/build_z8_core.py` 新增早期启动合法值钳位源码，覆盖活动设置及 A 到 D 拍摄菜单库。这部分属于未来底座核心源码，下次刷入新底座才生效；本包只发布 WLM，现行底座不含该兜底，突然断电或关机未完成后的冷启动保护仍要等下一版底座。

插件页 `4:3 / 2.39:1 / 65:24` 行的提示改为「照片菜单→影像区域，未加载回FX」。旧版已陷入黑屏循环时，先切到视频模式开机，进入照片拍摄菜单把图像区域改回 FX；仍无法恢复时，用设定菜单的「重设所有设定」清除此值，恢复后再更新本包。

| 插件 | 功能 |
| --- | --- |
| `shared.wlm` | 依赖库，非功能插件。为五个功能 WLM 携带共享的原生组件，自身不提供菜单或功能。 |
| `framing.wlm` | N-RAW 12 位 3:2 Open Gate、N-RAW 画质和反挤压。移植 v0.5.1 的 4.1K 取景与对焦及 EVF 回放修复。 |
| `prores.wlm` | ProRes 422 HQ、422、LT、Proxy 四档。 |
| `h265.wlm` | H.265 五档目标码率，按视频菜单库保存。 |
| `log_colour.wlm` | N-Log、S-Log3、Log3G10 曲线、色彩与监看。 |
| `photo_tools.wlm` | 高速 RAW、像素位移、照片裁切与 10 位 SDR HEIF。保留 r10-c1 的 NEF 兼容改动，并入 2026-11-28 的裁切关机修复。 |
| `card_wav.wlm` | 从启动卡根目录的 `CUSTOM_SOUND/` 选择自定义 WAV 快门声。 |
| `portrait_video.wlm` | 按录像开始时的握持方向写入视频旋转信息。 |
| `cube_lut.wlm` | 在照片拍摄菜单选择 Cube LUT。支持 S、CL、CH 档的后屏、EVF 和 JPEG。C15、C30、C60、C120 及 HEIF/HIF 使用原厂色彩流程。 |
| `sp_af.wlm` | 单点 AF 拍摄对象侦测：单点 AF 下也显示拍摄对象识别框，AF 对焦框与识别框共存。Z8Mouldes 页按 AF 区域模式逐行开关，照片和视频共用同一个开关。视频侧未验证。 |

## 安装规则

- `shared.wlm` 是依赖库，须与至少一个功能 WLM 同装。单独放入 `shared.wlm` 时组合失败，`card_wav`、`portrait_video`、`cube_lut`、`sp_af` 四个独立插件也会一并失效。
- `shared` 与 `framing`、`prores`、`h265`、`log_colour`、`photo_tools` 六件共用同一批组件，须来自同一整合包，并在同一次冷启动前一起放入或替换。四个独立插件可单独更新，`sp_af` 是本次新增。

## 停用规则

- 五个功能 WLM 全部停用或移除时，须把 `shared.wlm` 一并停用或移除。只停功能而留 `shared.wlm` 在卡上，组合会失败，四个独立插件也会失效。
- 有功能 WLM 在场时，不得单独停用或移除 `shared.wlm`。此时组合不报错，功能与 quality 记录照常应用，但 locale、menu、movie 的补丁缺席，MOV 站点保持原厂，界面表现为功能残缺而非干净失败。这是已接受的限制，处置为本文规则加特性测试钉死行为。

## 整包替换

1. 正常关机，等写卡灯熄灭，再取出启动卡。先把卡根目录 `FENESTRA/` 备份到电脑。仍用旧版的自定义照片裁切时，更新前先把照片图像区域切回 FX。
2. 将 ZIP 内 `FENESTRA/` 中的 10 个 `.wlm` 按原名复制到启动卡的 `FENESTRA/`。如果有意禁用其中某个插件，更新后保留它的 `.wlm.disabled` 后缀，同一插件只留一个副本。`shared` 与 `framing`、`prores`、`h265`、`log_colour`、`photo_tools` 共用同一批组件，这六个成员须在同一次冷启动前一并替换。要停用整个五家族，把 `shared.wlm` 与五个功能文件一起停用或移除。
3. 将旧的 `lut_preview.wlm`、独立调试用的 `jpeg_lut.wlm` 及其 `.disabled` 版本移出 `FENESTRA/`，使用本包的 `cube_lut.wlm`。原有 `.cube`、`LUTS/`、`CUSTOM_SOUND/`、其他配置与照片留在原位。若要停用或卸载 `photo_tools.wlm`，建议先在原厂照片菜单把图像区域切回 FX，并等一次正常关机完成。正常关机路径上本次修复会自动把自定义裁切停回 FX；突然断电或关机未完成后的开机保护，要等下一版底座固件（见[本次修复](#本次修复)）。
4. 将卡装回相机，断开 USB、取下电池，装回电池后开机。已装匹配底座的机身只需更新卡上的 WLM。

## 验证

六件重打包后的组合结果与 2026-11-28 发布件在全部 31 种功能组合上逐字节一致：9 个组件与发布件逐字节相同，`shared.locale`、`shared.menu`、`shared.movie` 从五个功能 WLM 移入 `shared.wlm`，`shared.quality` 仍内嵌于 `prores.wlm` 与 `h265.wlm`，每个掩码的组合输入相同。基线钉值换代到 2026-11-28：`tests/test_wlm_shared_baseline.py` 的两层钉值分别钉装箱清单与重打包卡集，记录合并在 catalog 期完成（构建器默认行为，2026-11-28 发布件即此形态），两层数值在此形态下重合。卡上五家族的共享组件副本从 17 份降到 5 份。三个独立插件是本地上代构建产物，与 2026-11-28 发布件不逐字节相同，也不参与 31 种功能组合，差异见[复建步骤](../wlm-current-build.zh-CN.md)。

重打包六件经 `verify_wlm_native` 核对：31 种功能组合全部通过，生产 C 组合器与 Python 参考实现的输出逐字节一致。z8-qemu 全系统仿真用 `cold-retry3` 底座加九文件卡集跑了一次完整会话：虚拟第 12.3 秒达到拍摄就绪，显示与传感器帧计数单调增长，12 次按键输入按计划送达，停机干净，自动检查 235 项零失败，仿真的底座固件 SHA 与 `cold-retry3` 底座校验值一致。这句话只对设备模型和会话层面成立，那次会话没有核验插件装载：后续查证发现 z8-qemu 里底座的冷启动装载固定超时，卡上的 WLM 装不进去，见[sp_af 测试记录](../plugins/sp_af-test-record.md)。会话截取的画面帧已留存，待用户人工判读；发布仍由用户门控。

`sp_af.wlm` 是本次新增的第四个独立插件，不在 2026-11-28 发布件内，也不参与 31 种功能组合。主机侧核验（`scripts/verify_wlm_release.py`，无相机）：2026-11-26 卡集形态加入 `sp_af.wlm` 后通过，生产 C 组合器输出 919 条原生记录、712 页、0 重叠页（2026-11-26 发布件为 901 条，`sp_af` 增加 1 条 IMAGE 记录加 17 条 HOOK），全部前像对 `cold-retry3` 底座核对通过，冷启动扫描的两种放置策略都通过，内存池没有失败分配；本包的 shared.wlm 形态卡集加入 `sp_af.wlm` 后同样通过，`sp_af` 作为独立插件只做身份与重叠核对，不改变该组合的计划（仍等于掩码 31 的基线值）。`tests/test_sp_af_release.py` 对这两种形态各核对一次。`sp_af` 的 z8-qemu 冒烟已做：装载在仿真里固定超时，依赖插件的项都留给真机，见[sp_af 测试记录](../plugins/sp_af-test-record.md)。真机核验还没有做，发布前补记。

前端内嵌 ELF 头的 `e_shoff`（节头表起点）字段随编译宿主平台而不同（Linux 19.1.5 与 Windows 发布工件相差 1 至 2 字节，如 framing 为 `0x1d60` 对 `0x1ca8`），包头正文摘要随之不同，机器码逐字节一致，装载器不校验该字段。逐字节复现发布工件需 Windows x64 LLVM 19.1.5。

五个核心功能包基于 [NikonFirmwarePatch v0.5.1](https://github.com/XinmiaoZhao/NikonFirmwarePatch/releases/tag/v0.5.1) 移植。看 [复建步骤](../wlm-current-build.zh-CN.md) 和 [许可与来源](../../README.md#来源与许可)。
