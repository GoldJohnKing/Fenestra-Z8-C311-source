# sp_af 测试记录

这份文档记录 `sp_af.wlm`（单点 AF 拍摄对象侦测）的测试结果。2026-12-02 做了第一步：z8-qemu 非交互冒烟。界面交互核验和真机核验还没有做，对应位置留着待填。

先说最重要的结论。在 z8-qemu 里，`cold-retry3` 底座冷启动时装载插件的那一步固定超时，卡上的任何 WLM 都装不进去。原因在仿真环境的时序，与 `sp_af.wlm` 的内容无关。所以「空隙三字」和「18 条装载记录」这两项在 z8-qemu 里读不到，只能等真机。证据见「冷启动装载超时」一节。

## 名词

- 底座：刷进相机的 `cold-retry3` 固件，里面有 Fenestra 核心。核心在冷启动时读卡上的 `FENESTRA/`，把各 WLM 的原生组件装进内存。
- 空隙三字：内存地址 `0xA03D49D04`、`0xA03D49D08`、`0xA03D49D0C` 处的三个字。依次是标记字 `0x3146415A`、照片掩码 `0x5F0`、视频掩码 `0x6F0`。`sp_af` 的组件入口在装载时检查标记字，没有就写入这三个值。
- 装载记录：`sp_af` 装进底座时要写的 18 处字节，1 条 IMAGE（写进保留区槽位 `0x409B0000` 起 8464 字节）加 17 条 HOOK（各 4 字节，散在原厂代码里）。
- 虚拟秒：仿真器内部的时钟。固件看到的延迟都按虚拟秒计。

## 测试环境

| 项目 | 值 |
| --- | --- |
| 仿真器 | z8-qemu 的 QEMU 11.1.1，可执行文件 SHA-256 `0d388fde…`。启动用 `tools/run_native.py`，没有改这个文件 |
| 底座 MAIN | `inputs/cold-retry3-main.bin`，81807709 字节，SHA-256 `0e011426…`。启动时用 `--experimental-main-sha256` 选项指定这个校验值，工具启动前重算一遍 |
| EX 固件 | `EX.bi`，SHA-256 `8ce129fa…` |
| 会话方式 | 拍摄就绪模式：`--port 8793 --native-controls --card …`。代理没有按任何键 |
| 测试插件 | `build/sp-af-task7-fix-final/sp_af.wlm`，16459 字节，SHA-256 `b99351a7…` |
| 插件计划 | `build/sp-af-task7-fix-final/sp_af.fnc`，解码出 18 条记录，入口 `0x409B03E0` |

卡 A 是 shared.wlm 形态的 10 文件卡集：`build/shared-wlm-chain/final/FENESTRA/` 的 9 个 WLM 加 `sp_af.wlm`，都放在卡根目录的 `FENESTRA/`。这 9 个家族文件与上一轮九文件冒烟用的 `wlm-native-002-card.raw` 里的文件逐字节相同。卡 B 是 2026-11-26 整合包的 8 个发布件加 `sp_af.wlm`，8 个发布件与 `build/release-check/MANIFEST.json` 一致。两张卡都在写入前算过每个文件的哈希，写完再从卡里读回来核对，`fsck.exfat -n` 干净。卡 A 的回执在 `z8-qemu/.local/sp-af-card-001-receipt.json`。

卡的 `FENESTRA/` 目录由脚本直接写 exFAT 元数据生成（`inject_exfat.py`），没有挂载，没有 root。目录项格式与上一轮的卡逐字节相同，名字哈希的算法用相机固件自己建目录时留下的四个目录项核对过。

证据文件都在 `z8-qemu/.local/runs/` 下的各会话目录里：`result.json` 是工具自带的回执，`sp-af-evidence.json` 和 `sp-af-summary.json` 是本次加的内存读取结果，`plugin-trace.log` 是只读执行跟踪。

## 第一步结果（非交互冒烟，2026-12-02）

共 7 次会话，都从卡 A 启动，用的是同一份 `sp_af.wlm`。

| 核验项 | 结果 | 证据 |
| --- | --- | --- |
| 启动日志无异常 | 通过 | 7 次会话 `checks` 全部通过（每次 208 项），`error` 为空，QEMU 正常退出，`stderr.log` 没有 `Z8_UNKNOWN`，没有意外停机。日志行类别与上一轮 `wlm-native-002` 相同 |
| 到达拍摄就绪 | 通过 | 虚拟第 12.3 秒就绪，之后显示帧与传感器帧计数单调增长。`sp-af-native-001` 保持到第 27.4 秒，共 511 次采样 |
| 底座身份不变 | 通过 | `result.json` 的 `firmware_sha256` 等于 `cold-retry3` 的校验值，工具启动时重新算过 |
| 版本页不变 | 未核验 | 版本页是界面，z8-qemu 里没有读界面的脚本接口。镜像哈希不变，版本页文字来自镜像，按理不变，但要人看 |
| 冷启动装载 18 条记录 | 未通过，环境限制 | 虚拟第 27.4 秒读 18 处目标字节，0 条等于计划值，全部还是底座原字节。高别名地址读出来也一样。原因见下一节 |
| 空隙三字 | 未通过，环境限制 | 511 次采样里三个字一直是 0。可读的 984 MiB 内存里也找不到标记字 |
| 干净断电重启后保持 | 未通过，环境限制 | 同一张卡再启动一次（`sp-af-diag-001`），结果相同：启动干净，装载超时，三个字为 0 |
| 断电取电池 | 未做 | 已知限制，要插件装进去之后才有意义，留给真机 |
| 库切换 | 未做 | 同上 |
| 恢复出厂 | 未做 | 同上 |
| framing 并装无异常 | 部分通过 | 卡上有 `framing.wlm`，会话本身干净。但家族的记录也没有装进去（掩码 31 的组合计划里 64 条代码区 HOOK，0 条命中），所以并装只验证到会话层面 |
| 卡 B（2026-11-26 形态） | 未启动 | 卡已做好并核对。装载在读卡之前就超时，换卡形态不会有区别，所以没有再花时间启动 |
| 卡在会话后完好 | 通过 | 6 次会话之后 `fsck.exfat -n` 干净，`FENESTRA/` 的 10 个文件哈希不变。固件只新建了 `NIKON001.DSC` 和 `DCIM/NIKON/Z_8` |

## 冷启动装载超时

这一节解释上表的「环境限制」。结论先说：底座核心的装载任务在卡挂载完成之前就放弃了，差大约 80 毫秒。

读取方法：核心在内存里有一个状态结构，布局表 `fx_z8_menu_metadata` 就在固件镜像里（`0x401EE188`），按它算出各字段的偏移，会话结束时用 qtest 读出来。qtest 是 QEMU 的测试通道，`run_native.py` 本来就用它每次采样读界面状态，这里只是多读几处，不写任何内存。

读到的核心状态（`sp-af-diag-003`、`004`、`005` 三次一致）：

| 字段 | 值 | 含义 |
| --- | --- | --- |
| installed | 1 | 核心已装入 |
| installation | 3 | 装载失败 |
| phase | 5 | 失败 |
| error | 7 | `FX_TIMEOUT` |
| startup.phase | 3 | `FX_STARTUP_IO_ERROR` |
| modules | 0 | 没有装载任何模块 |

执行跟踪（`sp-af-diag-004`、`sp-af-diag-005`，只读插件 `libz8trace.so`）给出了时间线：

- 装载任务从虚拟第 0.069 秒开始，每 10 毫秒试一次，打开 `A:\FENESTRA` 和 `B:\FENESTRA`，各试 100 次，到第 1.14 秒结束。这与核心代码 `FX_COLD_BOOTSTRAP_ATTEMPTS 100`、每次延时 10 tick 一致。
- 这 200 次打开全部返回 `0x80001003`。原厂自己的目录打开在卡挂载后返回 0，找不到目录时返回 `0x80000010`。`0x80001003` 属于另一类错误，核心代码只把 `0x80000010` 当作「目录不存在」。再结合原厂自己在第 1.22 秒之前没有访问过卡上目录，判断这 100 次尝试时卡还没有挂好。
- 原厂固件第一次访问卡上目录在虚拟第 1.22 秒。它在装载任务放弃之后 80 毫秒。

整片内存搜索（`sp-af-diag-003`，984 个 1 MiB 块）里没有任何 WLM 文件头，也没有 `sp_af.wlm`、`shared.wlm` 等文件名，只有核心自己拼的路径串 `FENESTRA`。这证实装载任务在超时前没有读到过卡。

这个结果不针对 `sp_af`。家族的记录同样一条都没装进去。上一轮九文件卡集的会话 `wlm-native-002` 用的是同样的底座和启动方式。按这个机制推断，那次会话里的插件也不会装进去，这一点没有回到那次会话里取证。发布说明草稿里「用 cold-retry3 底座加九文件卡集跑了一次完整会话」这句话只对会话层面成立。

为什么真机上能装进去而仿真里不能，这里只能推断：真机的装载窗口够用是用户在真机上确认过的事实，而仿真里事件 AppFirstStartComplete 来得早（第 0.07 秒），卡挂载又慢（第 1.2 秒），两者的间隔在仿真里比真机大。这一点没有测量，标为推断。

对后续步骤的影响：z8-qemu 里装不进插件，所以依赖插件的核验项（开关生效、保持、库切换、恢复出厂、视频侧）在 z8-qemu 里做不了，第二步在 z8-qemu 里只剩版本页和看一眼 Fenestra 页显示什么。其余都留给真机。

## 已知限制

这四条按设计文档 5.2 到 5.4 节记录，不强求通过。本次都没有核验。

- 视频侧未验证。视频掩码位照常写入，视频模式下识别框是否出现、AF 框是否共存，没有核验。
- 断电取电池可能丢失改动。开关直接写掩码字，靠原厂设置块的保存机制带到下次开机。直接取电池没有保存机会。
- 库切换可能丢失改动。原厂按记录表重写记录位时标记字一起被清，下次冷启动写回默认值。
- 恢复出厂设置会把开关回到默认值。

## 未能自主核验的项

- 版本页、菜单导航、开关即时生效：都是界面交互。
- 工作台的 `build_identity`：要走 USB 调试接口，仿真里没有这条通路。
- 底座自己的装载日志：仿真里 MAIN 的 UART 没有输出，也没有 USB 通路，所以装载状态改用读内存里核心状态结构和执行跟踪来取证。
- 非默认掩码的保持：默认值下「保持」和「重新写回默认值」读出来一样，要改过开关才能区分。

## 第二步：交互核验（待用户确认）

z8-qemu 里插件装不进去（见上文），下面带「真机」的项只能在真机做。启动会话用 `sp_af_session.py`，脚本在 `.superpowers/sdd/2026-12-01-sp-af-wlm/task-9-scripts/`，会话期间 `sp-af-live.json` 每次采样更新一次三个字的值。

z8-qemu 里还能做的：

1. 版本页核对。打开设定菜单的固件版本页，确认版本显示与刷 `cold-retry3` 后一样。
2. 打开扳手菜单的 Fenestra 页，记下 Status 显示什么。预期是装载失败后的状态，记下完整错误码。

真机项（刷 `sp_af.wlm` 前先问要不要在 z8-qemu 里人工核验）：

3. 版本页核对。
4. 设定菜单 → Z8Mouldes 里有「单点AF拍摄对象侦测」页，11 行开关加状态行，状态行显示「照片 05F0 / 视频 06F0」。
5. 把「单点AF」设为开启，状态行立刻变成 05F1。照片模式单点 AF 下识别框出现，AF 框同时存在。设回关闭，识别框消失。记下生效的快慢。
6. 开关为 05F1 时正常关机、开机，页面仍是 05F1。
7. 库切换：切换拍摄菜单库，再打开页面，记录状态行。预期回到 05F0。
8. 恢复出厂：「重设所有设定」后重新冷启动，记录状态行。预期回到 05F0。
9. 断电取电池：改开关后直接取电池，装回开机，记录状态行。
10. 家族并装回归：打开画幅、ProRes、H.265、Log 色彩、照片工具、Cube LUT 各页，都能打开并响应。
11. 视频侧（预期未验证）：视频模式单点 AF 下识别框是否出现。

结果填写处：

| 项 | 结果 | 备注 |
| --- | --- | --- |
| 1 版本页（qemu） | 待填 | |
| 2 Fenestra 页状态（qemu） | 待填 | |
| 3 版本页（真机） | 待填 | |
| 4 菜单页存在 | 待填 | |
| 5 开关即时生效 | 待填 | |
| 6 干净重启保持 | 待填 | |
| 7 库切换 | 待填 | |
| 8 恢复出厂 | 待填 | |
| 9 断电取电池 | 待填 | |
| 10 家族并装 | 待填 | |
| 11 视频侧 | 待填 | |

## 复现

在 `z8-qemu/` 下执行，`R` 是源码目录。先做卡，再启动会话：

```sh
source .local/env.sh
.local/venv/bin/python $R/.superpowers/sdd/2026-12-01-sp-af-wlm/task-9-scripts/inject_exfat.py \
  --source $R/build/shared-wlm-chain/final/FENESTRA --source $R/build/sp-af-task7-fix-final/sp_af.wlm \
  --card .local/sp-af-card-001.raw --receipt .local/sp-af-card-001-receipt.json
.local/venv/bin/python $R/.superpowers/sdd/2026-12-01-sp-af-wlm/task-9-scripts/sp_af_session.py \
  --main $R/inputs/cold-retry3-main.bin \
  --main-sha256 0e0114267ef82caf78b7795a470192b434528ec0f4a8a6b031d1a003c4c63dfd \
  --card .local/sp-af-card-001.raw --output .local/runs/<新目录> --port 8793 --hold-virtual 15 \
  --plan $R/build/sp-af-task7-fix-final/sp_af.fnc --repo $R --label <标签> --state-probe
```

会话结束后核对卡：

```sh
.local/venv/bin/python $R/.superpowers/sdd/2026-12-01-sp-af-wlm/task-9-scripts/audit_card.py \
  --card .local/sp-af-card-001.raw --receipt .local/sp-af-card-001-receipt.json --output .local/runs/<新目录>/card-audit.json
```

`sp_af_session.py` 在启动就绪并保持 `--hold-virtual` 虚拟秒后自己结束会话。要做交互核验时把 `--hold-virtual` 和 `--seconds` 调大。
