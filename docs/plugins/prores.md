# ProRes 品质

**文件** `prores.wlm`，**入口** 设定菜单 → Z8Mouldes → ProRes 品质 → 品质。

配套 Nikon Z 8 C3.11 的 `cold-retry3`。`prores.wlm` 在 [2026-11-26 插件整合包](https://github.com/PIPA12344/Fenestra-Z8-C311-source/releases/tag/wlm-2026.11.26-current) 的 ZIP 内，用 `SHA256SUMS.txt` 核对后复制到卡根目录的 `FENESTRA/`，再完整冷启动。[安装和停用](../z8-usage.zh-CN.md#安装插件)

## 选择 ProRes 档位

先把视频文件类型设为 **ProRes 422**，部分菜单中入口仍显示 **ProRes 422 HQ**。停止录制后在插件页选 HQ（默认）、标准（422）、LT 或 Proxy。档位影响 ProRes 422 的压缩和文件大小，沿用原有画幅和帧率。需要核对录制结果时，四档 MOV 编码标识依次为 `apch`、`apcn`、`apcs`、`apco`。

## 功能来源与移植

本插件使用 NikonFirmwarePatch v0.5.1 的对应功能实现，并适配为 Fenestra WLM。[对应源码](https://github.com/XinmiaoZhao/NikonFirmwarePatch/tree/25fefa1e17f321ee285bea77b3c54427f9912e4b)
