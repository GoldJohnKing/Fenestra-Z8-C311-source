# Log 色彩

**文件** `log_colour.wlm`，**入口** 设定菜单 → Z8Mouldes → Log 色彩 → Log / 色域。

配套 Nikon Z 8 C3.11 的 `cold-retry3`。`log_colour.wlm` 在 [2026-11-26 插件整合包](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/tag/wlm-2026.11.26-current) 的 ZIP 内，用 `SHA256SUMS.txt` 核对后复制到卡根目录的 `FENESTRA/`，再完整冷启动。[安装和停用](../z8-usage.zh-CN.md#安装插件)

## 机内设置与后期

1. 在视频拍摄菜单选择支持 Log 的录像类型，例如 H.265 10 位或 ProRes 422，再把色调设为 Log。
2. 在插件页选 N-Log、S-Log3 或 Log3G10，按需开启机内显示辅助。显示辅助只用于监看。
3. 剪辑时按拍摄选择指定输入曲线和色域，尤其是在剪辑软件自动识别结果与拍摄设置不一致时。

| 拍摄选择 | 剪辑软件的输入曲线 | 剪辑软件的输入色域 |
| --- | --- | --- |
| N-Log | Nikon N-Log | BT.2020 / Rec.2020 |
| S-Log3 | Sony S-Log3 | Sony S-Gamut3.Cine |
| Log3G10 | RED Log3G10 | REDWideGamutRGB |

这张表用于已编码的 H.265 和 ProRes 422 Log 片段。N-RAW 和 ProRes RAW 的输入由剪辑软件的 RAW 解码设置决定。

## 功能来源与移植

本插件使用 NikonFirmwarePatch v0.5.1 的对应功能实现，并适配为 Fenestra WLM。[对应源码](https://github.com/XinmiaoZhao/NikonFirmwarePatch/tree/25fefa1e17f321ee285bea77b3c54427f9912e4b)
