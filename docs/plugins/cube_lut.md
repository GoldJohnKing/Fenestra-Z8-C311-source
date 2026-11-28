# 照片菜单 Cube LUT

**文件** `cube_lut.wlm`，**选曲入口** 照片拍摄菜单 → 选择 LUT。

配套 Nikon Z 8 C3.11 的 `cold-retry3` 底座。`cube_lut.wlm` 在 [2026-11-26 插件整合包](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/tag/wlm-2026.11.26-current) 的 ZIP 内，用 `SHA256SUMS.txt` 核对后复制到卡根目录的 `FENESTRA/`，再完整冷启动。[安装和停用](../z8-usage.zh-CN.md#安装插件)

本插件取代旧的独立 `lut_preview.wlm` 与 `jpeg_lut.wlm`。从旧版迁移时把这两个旧文件移出 `FENESTRA/`，原有的 `.cube`、`LUTS/` 和其他照片留在原位。

## 哪些档位使用 LUT

| 拍摄档位 | 后屏与电子取景器 | 机内 JPEG |
| --- | --- | --- |
| 单张 S、低速连拍 CL、高速连拍 CH | 所选 LUT | 所选 LUT |
| 高速画面捕捉 C15、C30、C60、C120 | 原厂画面 | 原厂色彩 |
| HEIF/HIF | 原厂色彩流程 | 原厂色彩流程 |

从高速画面捕捉切回 S、CL 或 CH 后，取景画面和拍摄的 JPEG 恢复之前选中的 LUT。

## 存储卡怎么放

```text
FENESTRA/
├─ cube_lut.wlm
├─ Portrait.cube
└─ LUTS/
   └─ Film/
      └─ Warm.cube
```

`Portrait.cube` 和 `Warm.cube` 是自备 LUT 的文件名示例。前者在机内的「根目录 LUT」中，后者在「Film」分类中。菜单读取一层分类。分类名和去掉扩展名的文件名各可用 1 至 26 个英文字母、数字、连字符或下划线。`.cube` 扩展名可用大小写。支持每轴 2 至 33 个采样点的 3D CUBE 文件，每个文件最大 2 MiB。

## 机内操作

1. 把 WLM 和 LUT 放到启动卡后完整冷启动。更新整合包时替换同名文件。
2. 打开 **照片拍摄菜单 → 选择 LUT**，用方向键右键或 OK 进入「根目录 LUT」或分类，选中要使用的文件。一次最多显示 20 个条目，可用「上一页」和「下一页」翻页。
3. 看到「已载入」后回到取景画面拍摄。要恢复原色，在分类列表选择「无LUT」。插件将当前选择保存在这张卡上。

JPEG 主图处理路径覆盖 FX L（8256 × 5504）和 DX S（2688 × 1792），并同步处理内嵌预览。要停用整个 WLM 时，在 Fenestra 的 Modules 里关闭，再完整冷启动。

## 功能来源与移植

本插件由 LUT 预览与 JPEG LUT 功能整合而成，取景预览和 JPEG 管线源自 [NikonFirmwarePatch v0.5.1](https://github.com/XinmiaoZhao/NikonFirmwarePatch/releases/tag/v0.5.1) 的对应功能单元。[r2 版 LUT 预览说明](https://github.com/PIPA12344/Fenestra-Z8-C311-source/blob/wlm-2026.11.23-lut-preview-r2/docs/plugins/lut_preview.md) · [整合包发布说明](../releases/wlm-current-20261126.md)
