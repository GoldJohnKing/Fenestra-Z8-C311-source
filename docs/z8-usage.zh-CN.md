# Fenestra Z8 C3.11 使用手册

这份手册对应插件整合包的 9 个 WLM：`shared.wlm` 依赖库、五个功能插件和三个独立插件。相机需为 Nikon Z 8，配套底座为 **`cold-retry3`**。可下载整合包 ZIP 和预编译差分补丁，底座文件在本地生成。Fenestra 仍处于实验阶段，WonderLantern/Fenestra 已提示潜在变砖风险。[插件整合包](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/tag/wlm-2026.11.26-current) · [Fenestra 项目说明](https://github.com/WonderLantern/Fenestra)

## 准备底座

相机已经运行 `cold-retry3` 时，直接跳到[安装插件](#安装插件)。工作台返回的 `build_identity` 可用来确认底座，预期值为 `f06231d84970cda74ff6afcdb2aad7d03f6fe0bc4a3ec76c15a9cfd40654579a`。

两种方法都使用 99,051,117 字节的官方 `Z_8_0311.bin`，输入 SHA-256 为 `d67413c2ede6b9ce8887175f20700bd9fbad2a973a4820968c45503d15d80d96`。[尼康原始文件](https://download.nikonimglib.com/archive8/wP5Vr003qbpC07ibhJ666rmRfF47/Z_8_0311.bin) · [尼康备用下载](https://download.nikonimglib.com/archive8/ulkCY0035nUW07Elwhy66zV8P546/Z_8_0311.bin)

### 应用预编译补丁

Linux、macOS 和 Windows 可用 Python 3.11+ 的标准库应用补丁。下载 `cold-retry3.fxpatch`，其 SHA-256 为 `395b05e5db84c464e6cb44b178623cf5d237cd9aef5d8ed9ad0b8cfc244758a1`。[下载补丁](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/download/wlm-2026.11.10-r10/cold-retry3.fxpatch)

1. 获取固定标签的源码，在电脑本地磁盘上解压或克隆。[下载源码 ZIP](https://github.com/PIPA12344/Fenestra-Z8-C311-source/archive/refs/tags/cold-retry3-source.zip)

   ```sh
   git clone --depth 1 --branch cold-retry3-source https://github.com/PIPA12344/Fenestra-Z8-C311-source.git Fenestra-cold-retry3
   cd Fenestra-cold-retry3
   ```

2. 把官方 `Z_8_0311.bin` 和 `cold-retry3.fxpatch` 放到源码根目录，也就是 `patcher.py` 所在目录。在 Linux 或 macOS 终端运行下列命令。Windows PowerShell 用 `py -3` 代替 `python3`。

   ```sh
   python3 -B patcher.py --firmware Z_8_0311.bin --patch cold-retry3.fxpatch --output Z_8_0311-cold-retry3.bin
   ```

3. 脚本检查完整输入和输出的 SHA-256，并打印 `result_sha256`。确认它等于 `0a9cdd079ab09136982a7bbcb2f3c0ffbe64a12f79cff27d5d5a5da833d7ee43`。输出路径必须是新文件。将本地成品复制到相机更新卡时，把**卡上的成品**命名为 `Z_8_0311.bin`。

补丁流程已在 Windows 和 WSL Linux 验证，生成文件与固定源码重建的 `cold-retry3` 逐字节一致。应用过程使用 Python 标准库，macOS 步骤尚未实机验证。

### 从源码重新编译

完整重编需要 Windows x64、Python 3.11+ 和 Windows x64 LLVM **19.1.5**。[LLVM 19.1.5](https://github.com/llvm/llvm-project/releases/tag/llvmorg-19.1.5)

在 PowerShell 中准备本地环境。

```powershell
git clone --branch cold-retry3-source --single-branch https://github.com/PIPA12344/Fenestra-Z8-C311-source.git Fenestra-cold-retry3
cd Fenestra-cold-retry3
py -3 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-z8.txt
New-Item -ItemType Directory -Path inputs -Force
```

将下载的文件放到 `inputs/Z_8_0311.bin`。把 `$llvm` 改成 LLVM 19.1.5 的实际 `bin` 路径，运行以下命令。

```powershell
$llvm = 'C:\Program Files\LLVM\bin'
# build_cold_retry3.py 只存在于 cold-retry3-source 标签的检出里，先完成上一步的 clone 再执行。
& $py -B scripts/build_cold_retry3.py --firmware inputs/Z_8_0311.bin --llvm-bin $llvm
Get-FileHash -Algorithm SHA256 -LiteralPath build/cold-retry3/Z_8_0311.bin
```

脚本会检查原始文件、编译并校验核心，再封装成本地底座 `build/cold-retry3/Z_8_0311.bin`。成品 SHA-256 应为 `0a9cdd079ab09136982a7bbcb2f3c0ffbe64a12f79cff27d5d5a5da833d7ee43`。重新构建可用 `--output-dir build/cold-retry3-check` 指定新目录。[固定源码](https://github.com/PIPA12344/Fenestra-Z8-C311-source/tree/cold-retry3-source)

选择在机身上使用实验底座时，通过「设定菜单 → 固件版本」的更新入口使用本地成品，按机内提示操作。

## 安装插件

1. 从 [2026-11-26 插件整合包](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/tag/wlm-2026.11.26-current) 下载 ZIP，解压后用其中的 `SHA256SUMS.txt` 核对文件。把要用的 `.wlm` 按原名复制到启动卡根目录的 `FENESTRA/`。`shared.wlm` 是依赖库，须与至少一个功能插件同装，单独放入会使组合失败并连带三个独立插件。`shared` 与 `framing`、`prores`、`h265`、`log_colour`、`photo_tools` 共用同一批组件，这六个成员须来自同一整合包，并在同一次冷启动前一起放入。有意禁用某个插件时，保留它的 `.wlm.disabled` 后缀，同一插件只留一个副本。
2. 正常关机并等卡访问灯熄灭，再复制文件。两个卡槽都有 `FENESTRA/` 目录时，底座优先选 CFexpress/XQD 卡槽 A。只用 SD 时，在卡槽 B 的卡上建目录。
3. 换好卡后做一次完整冷启动。关机、等访问灯熄灭、断开 USB，再取下电池片刻，装回后开机。普通的快速关开可能恢复原来的内存状态，冷启动才会重新读取卡上的插件。
4. 在扳手设定菜单打开 **Fenestra**。`Status` 显示 `Ready` 时可按 `Activate`，变成 `Active` 后，从设定菜单并列的 **Z8Mouldes** 打开插件页。希望启动后自动激活时，在 Fenestra 里把 `Auto activate` 设为 `On`。

目录示例，卡内 WAV 音频、Cube LUT 文件和 WLM 分开存放。

```text
存储卡根目录/
├─ FENESTRA/
│  ├─ shared.wlm
│  ├─ framing.wlm
│  ├─ card_wav.wlm
│  ├─ Portrait.cube
│  └─ LUTS/
│     └─ Film/
│        └─ Warm.cube
└─ CUSTOM_SOUND/
   └─ shutter.wav
```

`Portrait.cube` 和 `Warm.cube` 是自备 LUT 的文件名示例。前者直接放在 `FENESTRA/`，机内出现在「根目录 LUT」；后者放在 `FENESTRA/LUTS/<分类>/`，机内按分类显示，菜单读取一层分类。分类名和去掉扩展名的文件名各可用 1 至 26 个英文字母、数字、连字符或下划线，`.cube` 扩展名大小写均可。支持每轴 2 至 33 个采样点的 3D CUBE 文件，单个文件最大 2 MiB。选择列表一次最多显示 20 个条目，可用「上一页」「下一页」翻页。

`Auto activate` 关闭时，`Ready` 表示插件页面还等着手动激活。底座已经在冷启动时装入启用的原生组件，所以部分尼康原厂菜单项在 `Ready` 时就可能出现。

### 更新、停用和移除

- 更新时用同名新文件替换旧文件，再完整冷启动。备份放在 `FENESTRA/` 外。每个 ID 只保留一个版本，`prores.wlm` 和 `prores.wlm.disabled` 也只留其一。停用或移除 `photo_tools.wlm` 前，建议先把原厂照片菜单的图像区域切回 FX，并等一次正常关机完成。
- 本整合包的 `photo_tools` 带裁切关机修复：正常关机时自动把自定义照片裁切停回 FX，热恢复时再自动恢复；这层保护随 WLM 在现行 `cold-retry3` 底座生效，无需重刷固件。突然断电或关机未完成后的开机保护属于未来底座核心，下次刷入新底座才生效。详见[发布说明](releases/wlm-shared-release-notes.md)。
- 在 **Fenestra → Modules** 关闭插件，或在关机后用读卡器把扩展名改为 `.wlm.disabled`。要移除则把该文件移出目录。冷启动后按卡上的新状态装载。
- 五个功能插件全部停用或移除时，把 `shared.wlm` 一并停用或移除。只停功能而留 `shared.wlm` 在卡上，组合会失败，`card_wav`、`portrait_video`、`cube_lut` 三个独立插件也会一并失效。
- 有功能插件在场时，不要单独停用或移除 `shared.wlm`。此时组合不报错，功能记录照常应用，但共享的菜单、语言和 MOV 站点补丁缺席，界面表现为功能残缺而非干净失败，这是已接受的限制。详见[发布说明](releases/wlm-shared-release-notes.md)。
- 录像、合并和写卡结束后再关机、换卡或修改插件。切换视频档位也应在停止录制后进行。

## 插件怎么用

| 插件 | 功能与使用说明 |
| --- | --- |
| `shared.wlm` | 依赖库，非功能插件 · 为五个功能插件携带共享的原生组件，须与至少一个功能插件同装，[安装与停用规则](releases/wlm-shared-release-notes.md) |
| `framing.wlm` | [画幅与 N-RAW](plugins/framing.md) · N-RAW 3:2 开放画幅、N-RAW 品质与变形镜头还原 |
| `prores.wlm` | [ProRes 品质](plugins/prores.md) · ProRes 422 的 HQ、标准、LT 和 Proxy |
| `h265.wlm` | [H.265 码率](plugins/h265.md) · 选择五档目标码率 |
| `log_colour.wlm` | [Log 色彩](plugins/log_colour.md) · 选择 Log 曲线和色域，按对应输入处理素材 |
| `photo_tools.wlm` | [照片工具](plugins/photo_tools.md) · 高速 RAW、像素位移合并、照片裁切与 10 位 SDR HEIF · 正常关机时自动把自定义裁切停回 FX，[裁切关机修复](releases/wlm-shared-release-notes.md) |
| `card_wav.wlm` | [卡内 WAV 快门声](plugins/card_wav.md) · 使用存储卡上的 WAV 作为快门声 |
| `portrait_video.wlm` | [竖拍自动旋转](plugins/portrait_video.md) · 按开录时的机身方向写入视频旋转信息 |
| `cube_lut.wlm` | [Cube LUT](releases/wlm-current-20261126.md) · 在照片拍摄菜单选取卡内 LUT，用于 S、CL、CH 档的后屏、取景器和 JPEG |

## 使用 Windows 调试工作台

1. 在仓库根目录用带 Tk 的 Python 3.11+ 安装主机依赖并启动窗口。

   ```powershell
   python -m pip install -r requirements-host.txt
   .\Start-Z8-Debug.cmd
   ```

2. 机内进入 **Fenestra**，激活后把 **USB Debug** 设为 `On`。插上数据线，点击工作台的「连接 Z8」。工作台可刷新状态、检查构建身份、运行 RTOS 命令、读取寄存器和内存。
3. 自动化也走同一个可见工作台。可以先运行 `python host/workbench_client.py workbench_status` 检查本地窗口，已连接相机时，可运行 `python host/workbench_client.py refresh --id z8-status-001`，在输出中核对 `build_identity`。每个操作使用独立的请求 ID。命令等待超时后用 `python host/workbench_client.py result --id z8-status-001` 查询同一请求。「调用记录」保存在本地。
4. 准备拍摄时断开工作台连接并拔下 USB。日常安装插件可用读卡器，工作台直接写卡需要匹配底座的本地原生调用配置。

## 已知问题

- **高速 RAW 解码。** 照片工具的高速 RAW 路径在机内生成 NEF 时写入原厂格式的 MakerNote `0x008C`，Capture One 兼容性已由用户实拍确认。FX C120 的原尺寸 NEF 在 Adobe DNG Converter 仍有解码限制。[照片工具的兼容性说明](plugins/photo_tools.md#raw-解码兼容性)
- **快速关开机可能卡死。** 如果快速关机再开机后机身卡死，把电源开关拨到 OFF，等存储卡访问灯熄灭后取下电池，片刻后装回，再开机完成冷启动。

## 常见情况

| 看到什么 | 怎么检查 |
| --- | --- |
| `Ready`，插件页面还没出现 | 在 Fenestra 按 `Activate`，再回到设定菜单打开 `Z8Mouldes`。 |
| `Active`，`Activate` 变灰 | 已激活，可直接使用插件。 |
| 替换文件后还是旧行为 | 核对启动卡和文件名，移走同名旧版或禁用副本，等写卡结束后做一次完整冷启动。 |
| 原厂菜单项出现，但 `Z8Mouldes` 还没展开 | 原生菜单项随冷启动装入，插件页在激活后显示。 |
| 选项显示「功能未准备完成」或「录制中，已锁定」 | 先停录、等文件写完，再核对底座、插件启用状态及对应的录像类型。 |
| `Card error` 或插件显示 `Invalid` | 记下完整错误码，检查卡槽、`FENESTRA/`、SHA-256 和同名文件。使用同一整合包的插件组合。 |

## 功能来源与移植

部分 WLM 基于其他项目的功能实现移植开发。**画幅 / N-RAW、ProRes 品质、H.265 码率、Log 色彩、照片工具**使用 NikonFirmwarePatch **v0.5.1** 的对应功能实现，本项目将它们适配为 Fenestra WLM，并接入本项目的模块界面和加载方式。[NikonFirmwarePatch 固定源码](https://github.com/XinmiaoZhao/NikonFirmwarePatch/tree/25fefa1e17f321ee285bea77b3c54427f9912e4b)

**卡内 WAV** 将 z8-card-wav **v0.1.1** 适配为 WLM，其快门声实现源自 s3lemming 的 Z9 卡内 WAV 方案。独立组件按各自的许可分发。[z8-card-wav v0.1.1](https://github.com/PIPA12344/z8-card-wav/releases/tag/v0.1.1) · [Z9 实现](https://github.com/s3lemming/z9-firmware-patch/tree/88a6f3e5195d7f38792dc8eddeb1526fde4096dc) · [来源与许可记录](../vendor/NikonFirmwarePatch-container/z8cardwav/NOTICE)

开发者可继续阅读[本地构建](z8-build.zh-CN.md)、[Z8 SDK](z8-sdk.md)和[模块开发](module-development.md)。
