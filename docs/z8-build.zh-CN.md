# Z8 C3.11 本地构建

复建插件整合包（shared.wlm 形态）中的 10 个 WLM，按[整合包构建步骤](wlm-current-build.zh-CN.md)操作。

使用已发布的 WLM 时，可按[使用手册](z8-usage.zh-CN.md#准备底座)应用预编译补丁，或从固定源码重建精确的 `cold-retry3`。以下命令供开发者构建本地组件。先准备 Python 3.11+ 和 Linux x64 LLVM 19.1.5（官方 [LLVM 19.1.5](https://github.com/llvm/llvm-project/releases/tag/llvmorg-19.1.5) 发布包，其 `ld.lld` 依赖系统 libxml2），将 `clang`、`ld.lld`、`llvm-objcopy`、`llvm-nm` 加入 PATH，再用官方 C3.11 提取无 CRC MAIN。固件包和 MAIN 都会校验 SHA-256。[尼康原始文件](https://download.nikonimglib.com/archive8/wP5Vr003qbpC07ibhJ666rmRfF47/Z_8_0311.bin)

```sh
python -m pip install -r requirements-z8.txt
python fenestra_z8.py extract --firmware inputs/Z_8_0311.bin --external-project vendor/NikonFirmwarePatch-container --output inputs/z8-c311-main.bin
```

## 底座

底座有普通和 WLM 加载器两种配置。第一条命令编译并离线验证普通底座。后两条命令用 `--native-capsules` 构建通用原生 WLM 加载器底座，再离线验证产物。

```sh
python fenestra.py build --target z8-c311 --firmware inputs/z8-c311-main.bin --output build/local-core
python host/build_z8_core.py --firmware inputs/z8-c311-main.bin --native-capsules --output-dir build/local-native-core
python host/verify_z8_core.py --firmware inputs/z8-c311-main.bin --build build/local-native-core --output build/local-native-core/verification.json
```

如需离线研究普通底座的密文补丁封装，可用以下命令在本地生成。补丁生成步骤只操作文件。

```sh
python fenestra.py make-patch --target z8-c311 --firmware inputs/Z_8_0311.bin --external-project vendor/NikonFirmwarePatch-container --work build/local-package --output build/local-z8.fxpatch
```

## NikonFirmwarePatch v0.5.1 工具包

原生功能组件的构建需要 [NikonFirmwarePatch v0.5.1](https://github.com/XinmiaoZhao/NikonFirmwarePatch/releases/tag/v0.5.1) 的 `NikonFirmwarePatch-v0.5.1-toolkit.zip`，保存到本地 `inputs/`。下列脚本校验压缩包和所需成员的哈希，然后提取到本地 vendor 子目录。此工具包及预编译功能单元由 NikonFirmwarePatch 项目提供，按该项目的许可使用。

```sh
python scripts/prepare_z8_feature_toolkit.py inputs/NikonFirmwarePatch-v0.5.1-toolkit.zip
```

画幅、ProRes、H.265、Log 色彩和照片工具的原生组件，以及 Cube LUT 的照片拍摄菜单，都按[整合包构建步骤](wlm-current-build.zh-CN.md)用这个工具包构建和校验。

## 卡内 WAV 与竖拍 MOV

卡内 WAV 和竖拍 MOV 的构建脚本位于 `host/build_z8_card_wav.py` 与 `host/build_z8_portrait_video.py`。它们需要经过哈希校验的 cold-retry3 底座 MAIN。按 [cold-retry3 源码重编说明](z8-usage.zh-CN.md#从源码重新编译) 生成 `build/cold-retry3/core/z8-core.main`。

```powershell
$llvm = 'C:/path/to/LLVM/bin'
python -B host/build_z8_card_wav.py --stock inputs/z8-c311-main.bin --foundation build/cold-retry3/core/z8-core.main --llvm-bin $llvm --output build/local-card-wav
python -B host/build_z8_portrait_video.py --stock inputs/z8-c311-main.bin --foundation build/cold-retry3/core/z8-core.main --llvm-bin $llvm --output build/local-portrait-video
```

Cube LUT 与照片拍摄菜单的构建命令见[整合包构建步骤](wlm-current-build.zh-CN.md)。

## SP 单点 AF 拍摄对象侦测

`sp_af.wlm` 的原生组件从 [South-Bridge/z8-single-point-subject-detection](https://github.com/South-Bridge/z8-single-point-subject-detection/tree/v36-lite) `v36-lite` 标签的快照构建。脚本核对标签指向的提交 `f1f6ac97`，直接读取 Git 中保存的字节，避免 Windows 换行转换。按仓库锁文件逐一核对 16 个文件的长度和 SHA-256 后，才把 `data/`、`docs/`、`LICENSE` 与 `NOTICE` 安装到本地 vendor 子目录。已有快照时去掉 `--fetch`，脚本只按锁文件校验。SP 快照按该项目的 GPL-3.0 许可使用。

```sh
python scripts/prepare_sp_af_toolkit.py --fetch
```

快照目录不进 git，仓库只保存锁文件 `vendor/SP-z8-spd-v36lite.lock.json`。前端页和 `sp_af.wlm` 的构建命令见[整合包构建步骤](wlm-current-build.zh-CN.md)。构建器在 Linux 上默认用仓外 `tools/` 里的 LLVM 19.1.5，在 Windows 上默认用 Visual Studio 自带的 LLVM；任何平台都可以用环境变量 `FENESTRA_LLVM_BIN` 指定同一套 LLVM 的 `bin` 目录。当前产物是 v2（写入处理器换独占合并写），两版的差异与校验值见[sp_af 测试记录](plugins/sp_af-test-record.md)。

## Windows 调试工作台

```powershell
python -m pip install -r requirements-host.txt
.\Start-Z8-Debug.cmd
```

使用可见工作台连接，RTOS、内存和 Linux 操作都在“调用记录”页留下本地记录。可用 `python host/workbench_client.py --help` 查看同一个工作台的自动化入口。等待超时后用原请求 ID 查询结果，以免重复执行。Linux RAM 代理需要另外本地构建。

直接写相机卡的入口要求用户另行提供适配该核心身份和调用前置字节的可信配置。普通卡片复制可通过读卡器完成。

## 地址来源

平台源码引用的 154 个 Z8 原生绑定地址派生自以 Z9 C5.32 固件（SHA-256 `6380ded18395ce11cb327c766721274c85127d2cf1a1e887ee60e3d156810bdd`）为参照的静态对照分析。每条地址的证据记录位于 `src/platform/z8_c311_full/required-addresses.json`，构建时逐条校验。
