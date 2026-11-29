# 复建 2026-11-26 插件整合包

使用本仓库源码、Python 3.11+ 和 Linux x64 LLVM 19.1.5（官方 [LLVM 19.1.5](https://github.com/llvm/llvm-project/releases/tag/llvmorg-19.1.5) 发布包 `LLVM-19.1.5-Linux-X64.tar.xz`；其 `ld.lld` 依赖系统 libxml2）。先安装依赖再构建：

```sh
python3 -m pip install -r requirements-z8.txt
```

准备以下本地输入。

- 官方 `Z_8_0311.bin`（[尼康原始文件](https://download.nikonimglib.com/archive8/wP5Vr003qbpC07ibhJ666rmRfF47/Z_8_0311.bin)）。按[提取步骤](z8-build.zh-CN.md)生成原厂 MAIN `inputs/z8-c311-main.bin`，SHA-256 为 `2b43a31c9de838f84b12416de4348a7004e65be07f853ec56ec2b10f3a8e3853`。
- `cold-retry3` MAIN，SHA-256 为 `0e0114267ef82caf78b7795a470192b434528ec0f4a8a6b031d1a003c4c63dfd`。按[底座补丁说明](z8-usage.zh-CN.md#应用预编译补丁)下载 `cold-retry3.fxpatch` 并应用到官方固件生成 `inputs/Z_8_0311-cold-retry3.bin`（`result_sha256` 应为 `0a9cdd079ab09136982a7bbcb2f3c0ffbe64a12f79cff27d5d5a5da833d7ee43`），再用下列命令提取 foundation MAIN：

  ```sh
  python3 -B fenestra_z8.py extract-foundation --firmware inputs/Z_8_0311-cold-retry3.bin --external-project vendor/NikonFirmwarePatch-container --output inputs/cold-retry3-main.bin
  ```

- 已发布的 [Photo Tools r10-c1](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/download/wlm-2026.11.20-r10-c1/photo_tools.wlm)，放到 `inputs/r10-c1/photo_tools.wlm`。构建器核对 SHA-256 后读取保留的捕获窗口和菜单数据。
- [NikonFirmwarePatch v0.5.1 工具包](https://github.com/XinmiaoZhao/NikonFirmwarePatch/releases/tag/v0.5.1) 的 `NikonFirmwarePatch-v0.5.1-toolkit.zip`，放到 `inputs/`。其中的预编译功能单元和源码分别受上游许可约束。

在源码目录用 bash 执行。将 `llvm`、`foundation` 改为本机路径，每次构建使用新输出目录。

```sh
set -e
llvm=/path/to/LLVM-19.1.5-Linux-X64/bin
foundation=inputs/cold-retry3-main.bin
stock=inputs/z8-c311-main.bin
photo=inputs/r10-c1/photo_tools.wlm
work=build/current-wlm
export FENESTRA_V051_CLANG=$llvm/clang

python3 -B scripts/prepare_z8_feature_toolkit.py inputs/NikonFirmwarePatch-v0.5.1-toolkit.zip
python3 -B host/build_z8_card_wav.py --stock $stock --foundation $foundation --llvm-bin $llvm --output "$work/wav"
python3 -B host/build_z8_portrait_video.py --stock $stock --foundation $foundation --llvm-bin $llvm --output "$work/portrait"
python3 -B host/build_z8_photo_menu.py --stock $stock --foundation $foundation --photo-tools $photo --llvm-bin $llvm --output "$work/cube"

python3 -B nativepacks/wlm_controls/build.py --component all --llvm $llvm --out "$work/controls"
python3 -B nativepacks/wlm_controls/build.py --component locale --llvm $llvm --out "$work/controls/locale"
python3 -B host/build_wlm_native_components.py --stock $stock --foundation $foundation --photo $photo --controls "$work/controls" --out "$work/catalog" --no-coalesce-records --peer-wlms "$work/cube/cube_lut.wlm" "$work/portrait/portrait_video.wlm" "$work/wav/card_wav.wlm"
python3 -B host/package_wlm_native_components.py --catalog "$work/catalog" --out "$work/components"

ids='framing prores h265 log_colour photo_tools'
for id in $ids; do
    src=examples/$id/module.c
    [ $id = photo_tools ] && src=modules/photo_tools/r10/module.c
    python3 -B host/build_sdk_module.py $src --id $id --required 0x3f0000 --target z8-c311 --optimize s --llvm-bin $llvm --output-dir "$work/frontend-set/frontends/$id" > /dev/null
done
python3 -B - "$work" <<'EOF'
import json, sys
from pathlib import Path
work = Path(sys.argv[1])
ids = ['framing', 'prores', 'h265', 'log_colour', 'photo_tools']
fronts = [json.loads((work / 'frontend-set/frontends' / i / 'module.json').read_text())['modules'][0] for i in ids]
(work / 'frontend-set/artifact-catalog.json').write_text(json.dumps({'frontends': fronts}, indent=2) + '\n')
EOF
python3 -B host/package_z8_wlm_plugins.py --components "$work/components" --frontends "$work/frontend-set" --output "$work/unmerged"

for id in $ids; do
    python3 -B host/repack_wlm_records.py "$work/unmerged/FENESTRA/$id.wlm" "$work/final/FENESTRA/$id.wlm" > /dev/null
done
python3 -B host/repack_wlm_records.py "$work/wav/card_wav.wlm" "$work/final/FENESTRA/card_wav.wlm" > /dev/null
cp "$work/cube/cube_lut.wlm" "$work/portrait/portrait_video.wlm" "$work/final/FENESTRA/"
(cd "$work/final/FENESTRA" && sha256sum *.wlm)
```

构建出的 `catalog/catalog.json` 顶层带 `shared_sites` 段，记录共享点位登记与审计结果，可用 `host/verify_shared_sites.py` 独立复验。

`build_wlm_native_components.py` 还会强制核对 peer 清单：`--peer-wlms` 传入的每个 WLM 的插件名集合和记录覆盖区间，必须与 `host/data/peer-destinations-v051.json` 完全一致，否则构建失败。更新独立插件后，对同一命令加 `--update-peer-manifest` 重跑一次，构建器会用传入的 peer 重写该清单；把重写后的清单与插件改动放进同一提交。清单比较的是覆盖区间（相邻与重叠记录合并后的字节范围），它对编译宿主和发布前的记录重打包都稳定；发布件的整文件身份仍以 `SHA256SUMS.txt` 为准。

对照发布 ZIP 内的 `SHA256SUMS.txt` 校验 8 个输出：全部原生组件与发布逐字节一致；每个 WLM 的 frontend 内嵌 ELF 头的 `e_shoff`（节头表起点）字段随编译宿主平台而不同（Linux 19.1.5 为 `0x1d60`，发布工件为 `0x1ca8`），机器码逐字节一致，装载器不校验该字段。逐字节复现发布工件需 Windows x64 LLVM 19.1.5。整组发布使用上述打包后的记录合并步骤。查看[功能和安装说明](releases/wlm-current-20261126.md)。
