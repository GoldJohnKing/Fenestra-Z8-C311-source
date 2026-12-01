# SP 单点侦测掩码地址登记

本文登记单点 AF 拍摄对象侦测（SP 移植）的模式掩码地址。后续任务从这里取值，不另行散写。三项地址与 SP 上游完全一致。

## 地址

| 项 | 地址 |
|---|---|
| 掩码基址（MASK_BASE） | 0xA03D49D04 |
| 照片掩码字 | 0xA03D49D08 |
| 视频掩码字 | 0xA03D49D0C |

照片掩码字在基址加 4，视频掩码字在基址加 8。两个字段各 4 字节，布局照 SP 原形。SP 代码字面量写作 0x0A03D49D04，与表中数值相同。

## 依据

### 一、SP 机制文档的搬移表与真机测试记录

vendor 快照 `vendor/SP-z8-spd-v36lite/docs/01-mechanism.md` 第 3 节给出掩码搬移表：旧基址 0x0A02A60668 改到 0x0A03D49D04，照片掩码 0x0A02A6066C 改到 0x0A03D49D08，视频掩码 0x0A02A60670 改到 0x0A03D49D0C。`vendor/SP-z8-spd-v36lite/docs/04-test-record.md` 的 Persistence evidence 一节记录：0xA03D49D08 写入 DEADBEEF，电池拔出冷启动后保持。

### 二、该地址是工厂记录表里的一个 0x20 字节记录位，不是块间空隙

stock 镜像（inputs/z8-c311-main.bin，VA = 文件偏移加 0x40160000）的 ROM 记录表条目 0x44DC3158 记录 {大小 0x20、0、地址 0xA03D49D04}。从这一位到 0xA03D49DA4 连着六个 0x20 字节记录。指针表 0x44DB7F40 与 0x44DB7F70 都把它列在这组记录的条目里，0x44DB7F98 处有计数 6。同组条目 0xA03D49CE4 在 ROM 表里记 0x240 字节，掩码位本身是 0x20 字节记录。设计文档第 5.1 节按同一口径登记。

### 三、已知限制

恢复出厂设置与 A/B 库切换可能按记录表重写该记录位，掩码可能丢失。SP 上游把 reset settings 与 bank switching 列为未测项，见 04-test-record.md 的 Not tested / open 一节。此限制与设计文档第 5.2 节（写入通路）和第 5.3 节（库跟随）的限制合并记录。

## 参考

设计文档：docs/superpowers/specs/2026-12-01-single-point-subject-detection-wlm-design.md。
