# BF1 按键召唤战争巨兽（Summon the Behemoth）

离线玩《战地1》征服模式时，按 **T** 叫出这张图自带的战争巨兽：装甲列车、L30 飞艇、无畏舰、Char 2C 超重型坦克。

- 巨兽给**按键的人所在的那一队**，不用等落后
- 冷却 **30 秒**，每局 **3 次**（两队合计）
- 不新建资产，不往资源包里加东西，**不用跑 Complete Bundles**
- 原版“落后一方自动得到巨兽”会关掉，只能自己按键叫
- 离线版 + BF1BOT 环境实测通过：亚眠、格拉巴山、法欧堡、苏瓦松（征服）

同系列：[BF1-Deployable-MG](https://github.com/luochenggongcn/BF1-Deployable-MG)（机枪）、[BF1-Deployable-FK96](https://github.com/luochenggongcn/BF1-Deployable-FK96)（野战炮）、[BF1-Deployable-BL9](https://github.com/luochenggongcn/BF1-Deployable-BL9)（攻城炮）。

> **English summary**
> Press **T** in Conquest to call in the map's own behemoth for your team (30 s cooldown, 3 per round).
> In `Gameplay/GameModes/Conquest/Conquest`, a `PlayerInputTriggerEntityData` and two `TeamFilterEntityData`
> replace the stock "losing team" inputs of the two behemoth gates, and the behemoth spawners' `MaxCount`
> goes from 1 to -1. No new assets and no bundle edits. `apply_summon.py` does all of it through
> FrostyMcpPlugin. Offline use only.

## 哪些地图能用

这张图的征服模式原本有什么巨兽，按 T 就出什么。

| 巨兽 | 进游戏确认过 | 按地图数据应该可以，没有逐张测 |
|---|---|---|
| 装甲列车 | 亚眠 | 西奈沙漠、阿尔贡森林、苏伊士、庞然暗影、武普库夫山口、加利西亚、勃鲁西洛夫关口 |
| L30 飞艇 | 格拉巴山 | 流血宴厅、圣康坦的伤痕 |
| 无畏舰 | 法欧堡 | 帝国边境 |
| Char 2C | 苏瓦松 | 决裂 |
| 第一队无畏舰，第二队飞艇 | — | 阿尔比恩 |
| 无畏舰，可能只有一队能叫 | — | 海丽丝岬、泽布吕赫 |

**按了不会有反应：** 没有巨兽的地图、统治模式、还没部署或已经阵亡的时候。行动模式不受这个改动影响。

## 需要的东西

| 东西 | 说明 |
|---|---|
| 《战地1》PC 版 | 能用 `-dataPath "ModData/Editor"` 加载 Frosty 生成的 ModData |
| Frosty Editor 1.0.6.3 | BF1 配置 |
| FrostyMcpPlugin + Python 3 + `pip install mcp` | 用脚本时才需要；也可以照下文在 Frosty 里手动改 |

## 用脚本安装

先备份你的项目，再用 Frosty 打开它：

```powershell
$env:FROSTY_MCP_SERVER = "<FrostyMcpPlugin 目录>\MCP_Server\mcp_frosty.py"
```

看一下 `Conquest` 是不是原版（只读，不改东西）：

```powershell
python apply_summon.py check
```

显示 `4/4 stock behemoth inputs, key trigger absent` 就可以改：

```powershell
python apply_summon.py apply
```

最后 Ctrl+S → 工具栏 **Launch** → 用 `-dataPath "ModData/Editor"` 启动游戏。

脚本中途报错就不要保存，重新打开项目再来。想改按键、冷却、次数，改脚本开头的 `KEY`、`COOLDOWN`、`MAX_SUMMONS`。

**怎么退回：** 在 Frosty 里把下面 8 个资产（`Conquest` 和 7 个生成器）右键 Revert，保存后重新 Launch。

## 原理

原版征服自己就会刷巨兽，车辆、轨道、航线和动画都在地图里，所以只要换掉“什么时候刷”：

```text
原版：比分落后够多 ─────────────→ 本队闸门 → 地图自带的巨兽生成逻辑
现在：按 T → 判断按键的人在哪队 → 本队闸门 → 地图自带的巨兽生成逻辑
                                    │
                                    ├─ 两道闸门一起关上（原版就有）
                                    ├─ 次数 +1
                                    └─ 30 秒后次数不到 3 → 两道闸门重新打开
```

## 具体改了什么

### 1. `Gameplay/GameModes/Conquest/Conquest`

**新增 6 个组件：**

| 代号 | 类型 | 设置 | Realm | Flags 最高字节 |
|---|---|---|---|---|
| 触发器 | `PlayerInputTriggerEntityData` | `EntryInputActions = 0x24D8217C`（T），`EnabledFromStart = True`，`SendTriggerEvents = True`，`HoldDownTime = 0` | **ClientAndServer** | `0x07` |
| 过滤 1 | `TeamFilterEntityData` | `Team = Team1` | Server | `0x05` |
| 过滤 2 | `TeamFilterEntityData` | `Team = Team2` | Server | `0x05` |
| 计数 | `IntEntityData` | `DefaultValue = 0`，`IncDecValue = 1` | Server | `0x05` |
| 冷却 | `DelayEntityData` | `Delay = 30` | Server | `0x04` |
| 上限 | `CompareIntEntityData` | `B = 3` | Server | `0x15` |

**删除 4 条原版事件连线**（落后方自动得到巨兽）。编号是组件 GUID 的最后四位：

| 从 | 事件 | 到 |
|---|---|---|
| CompareBool `0034` | OnTrue | 闸门 `004d` |
| CompareBool `0033` | OnTrue | 闸门 `004b` |
| CompareInt `0042` | A<B | 闸门 `004d` |
| CompareInt `0042` | A>B | 闸门 `004b` |

**新增 13 条事件连线**（`EventConnectionTargetType_Server`）。闸门 `004d` 是第一队，`004b` 是第二队：

| 从 | 事件 | 到 | 事件 |
|---|---|---|---|
| 频道 `008d` | `0xd5f7df86` RoundStarted | 触发器 | `0x8ba423e4` Enable |
| 频道 `008d` | `0xd5f7df86` RoundStarted | 计数 | `0x0db4b330` Reset |
| 触发器 | `0x75c0d0dc` OnTrigger | 过滤 1、过滤 2 | `0x00597302` In |
| 过滤 1 | `0xd647e388` 通过 | 闸门 `004d` | `0x00597302` In |
| 过滤 2 | `0xd647e388` 通过 | 闸门 `004b` | `0x00597302` In |
| 两道闸门 | `0x0b87df4b` Out | 计数 | `0x67881204` +1 |
| 两道闸门 | `0x0b87df4b` Out | 冷却 | `0x00597302` In |
| 冷却 | `0x0b87df4b` Out | 上限 | `0x00597302` In |
| 上限 | `0x0b87bd1a` A<B | 两道闸门 | `0x7c83beb1` Open |

**新增 1 条属性连线：** 计数 `Value` → 上限 `A`（Server）。

### 2. 七个巨兽生成器

原版每局只能刷 1 次。把 `VehicleSpawnReferenceObjectData` 的 `MaxCount` 从 `1` 改成 `-1`（不限），次数交给上面的计数器管。装甲列车本来就不限，不用改。

```
Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_Zeppelin
Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_ZeppelinNoCine
Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_Dreadnaught
Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_Dreadnaught_ImmediateSpawn
Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_Dreadnaught_NoSurroundingArea
Xpack1/Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_SuperHeavyTank
Xpack1/Gameplay/VehicleSpawnerPrefabs/SpawnerPrefab_SuperHeavyTank_Conquest
```

飞艇预制件里有好几个生成点，只改飞艇本体那一个，残骸碎块的不要动。要改的实例 GUID 都在 `apply_summon.py` 的 `SPAWNERS` 里。

## 换按键

改触发器的 `EntryInputActions`：

| 键 | 数值 | 说明 |
|---|---|---|
| **T** | `0x24D8217C` | 默认。武器灯键，带灯的枪会顺便开关灯 |
| E | `0x5DCB783A` | 测试时用过，能触发，但会和开门、救人冲突 |
| F1–F8 | — | **不要用**，原因见下 |

## 踩过的坑

| 做法 | 结果 |
|---|---|
| 用 F8 | 按了没反应。F1–F8 是“切换座位”，步行时应该不会产生这个输入。换成 E 之后火车就刷出来了 |
| 触发器设成 `Realm_Server` | 当时没反应。原版士兵身上的按键触发器都是 `ClientAndServer`，就照着改了。没有单独验证过这一项的影响 |
| 把触发器加进士兵预制体，再用频道传给 Conquest | 每个机器人都多一个触发器，那几次测试游戏闪退，已放弃。触发器只放在 `Conquest` 里就够 |
| 用“巨兽被击毁”的消息来重置冷却 | 没有采用。`Conquest` 用到的 62 个资源包里有 12 个没有这条消息，怕部分地图闪退，所以改用 30 秒计时 |

## 已知限制和没确认的事

- 实测时都在**第一队**。第二队按同样的方式接线，还没有实测记录。
- 第 4 次按键被拦住、新一局重新计数，是按逻辑设计的，还没有实测记录。
- 巨兽还活着时再按，按原版逻辑会撤掉旧的、换一台新的，也算 1 次。**你在里面的时候别按。**
- 第二艘飞艇坠毁时可能没有残骸。
- 没有巨兽登场的过场镜头，只有横幅提示。
- `apply_summon.py` 写出来的接线和实测成功的项目逐条比对过，完全一致；由脚本直接生成的项目没有另外进游戏测。
- 机器人按到 T 键对应的动作时会不会触发召唤，没有单独查过。

## 致谢与许可

- B站 UP 主 [**bili_19547018715**](https://www.bilibili.com/video/BV1GQ1yzLEXg)

说明文档和 `apply_summon.py` 以 MIT 许可发布（见 `LICENSE`）。游戏资源版权归 EA / DICE 所有。

**仅限离线单机使用，请勿用于任何联网对战。**
