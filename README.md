# PianoEffect 钢琴特效

一个 Windows 桌面特效覆盖层：在任意应用里按下配置的按键，屏幕底部（默认）就会升起一条
向上滚动的对应颜色长条，按键上方伴随呼吸闪光、扩散圆环与上升火花；松开按键特效结束。
**应用无任何音效，也不会拦截按键**——按键始终正常传递给当前程序。

## 功能特性

- 透明、置顶、**鼠标完全穿透**的覆盖窗口（不挡鼠标、不抢焦点、不出现在任务栏）
- 监听按键、按键从左到右的顺序、每个按键的颜色，全部由 `config.json` 决定
- **窗口尺寸由配置决定**：宽度 = 按键数 × `key_width` + (按键数+1) × `key_gap`，高度 = `effect_area_height`
- 按下 → 长条从底部向上滚动生长，条内有向上流动的亮条纹，顶部带光晕
- 按住 → 按键上方持续闪光（呼吸光晕 + 扩散圆环 + 上升火花粒子）
- 松开 → 长条脱离底部，整体继续向上飞出窗口，**完全离开窗口后才销毁**（快速连按的长条互不影响）
- 托盘图标右键「退出」，或在控制台按 `Ctrl+C`
- **配置热重载**：保存 `config.json` 后自动生效，无需重启
- **拖动窗口**：按住 `drag_key`（默认 F2）显示窗口描边，在窗口内按住左键拖动即可移动位置

## 环境要求

- Windows 10 / 11
- Python 3.9+

## 安装与运行

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py                  # 使用同目录下的 config.json
.\.venv\Scripts\python.exe main.py -c 其他配置.json  # 指定配置文件
```

安装依赖后，也可以直接**双击 `启动钢琴特效.bat`**。脚本优先使用项目目录下的 `.venv`，其次尝试 `py -3` 和 `python`。启动后可通过托盘图标右键 → 退出。若启动失败，可查看同目录下的 `piano_effect_run.log`。

修改 `config.json` 保存后**自动热重载**（约 0.3 秒内生效，无需重启）；拖动移动的位置不会写回配置，如需固定可把坐标填入 `position`。

## 演示脚本

不想真弹琴可以跑演示脚本，它会模拟按一遍配置里的按键（会向前台窗口注入真实按键）：

```bash
python scripts/demo_press.py
python scripts/demo_press.py --keys a s d f --hold 1.5 --gap 0.4
```

## 配置说明（config.json）

| 字段 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `effect_area_height` | int | 380 | 特效区高度（像素），即窗口高度 |
| `key_width` | int | 52 | 每个按键槽位宽度（10–300 像素），决定窗口总宽 |
| `key_gap` | int | 8 | 槽位间距（像素） |
| `bar_speed` | float | 320 | 长条上升/流动/飞出速度（像素/秒），同时决定松开后在屏时长 |
| `bar_width_ratio` | float | 0.7 | 长条宽度占槽位宽度的比例（0.2~1） |
| `corner_radius` | float | 10 | 长条圆角半径 |
| `stripe_height` | float | 20 | 向上滚动条纹的高度 |
| `background_opacity` | float | 0.12 | 背景面板不透明度（0~1，0 为完全透明） |
| `key_hint_height` | int | 16 | 底部按键提示条高度 |
| `show_key_hints` | bool | true | 是否显示底部按键提示条 |
| `show_key_labels` | bool | true | 提示条上是否显示键名 |
| `flash.enabled` | bool | true | 按键上方的闪光特效开关 |
| `flash.radius` | float | 44 | 闪光半径（像素） |
| `flash.pulse_speed` | float | 2.0 | 闪光呼吸频率（次/秒） |
| `flash.sparks` | bool | true | 是否有上升火花粒子 |
| `flash.spark_rate` | float | 36 | 每秒生成的火花数量（按住时） |
| `position` | str/obj | `"bottom_center"` | 窗口位置，见下文 |
| `monitor` | int | 0 | 显示器编号（0 = 主屏） |
| `drag_key` | str | `"F2"` | 拖动模式按键：按住时窗口显示描边并可用鼠标拖动；留空或 `null` 关闭；不能与 `keys` 重复 |
| `drag_outline_color` | str | `"#FFFFFF"` | 拖动模式下窗口描边颜色 |
| `keys` | array | — | 监听按键列表，见下文 |

### keys 数组

数组**顺序即屏幕上从左到右的顺序**，`key` 是监听的按键，`color` 是该键的特效颜色
（推荐 `#RRGGBB` / `#RRGGBBAA`，也支持 `red` 这类颜色名）：

```json
"keys": [
  { "key": "a", "color": "#FF5D73" },
  { "key": "s", "color": "#FF9F45" }
]
```

省略 `color` 时会自动从内置彩虹色板中按顺序取色。

### position 可选值

`bottom_left` / `bottom_center` / `bottom_right` / `top_left` / `top_center` / `top_right`，
或直接给像素坐标：`{"x": 100, "y": 200}`。

### 按键名称对照

| 类别 | 写法 |
| --- | --- |
| 字母/数字 | `a`~`z`、`0`~`9`（单字符） |
| 功能键 | `f1` ~ `f24` |
| 常用键 | `space` `enter` `esc` `tab` `backspace` `delete` `insert` `home` `end` `pageup` `pagedown` |
| 方向键 | `up` `down` `left` `right` |
| 修饰键 | `shift` `ctrl` `alt`（左/右：`lshift` `rshift` `lctrl` `rctrl` `lalt` `ralt`） |
| 其他 | `capslock` `numlock` `scrolllock` `printscreen` `pause` `lwin` `rwin` |
| 标点 | `,` `.` `/` `;` `'` `[` `]` `\` `-` `=` `` ` ``（也可写 `comma` `period` 等名称） |
| 小键盘 | `num0`~`num9`、`numadd` `numsub` `nummul` `numdiv` `numdec` |

## 实现原理

- **鼠标穿透**：窗口设置 `WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE` 扩展样式，
  鼠标事件全部穿过窗口落到下层程序，窗口本身不可交互、不抢焦点。
- **全局按键监听**：`SetWindowsHookEx(WH_KEYBOARD_LL)` 低级键盘钩子（后台线程），只匹配
  配置中的按键，且始终调用 `CallNextHookEx` 把事件继续传下去，不影响正常输入。
- **渲染**：PySide6 (Qt6) 无框半透明窗口 + QPainter 逐帧绘制，约 60fps，空闲时不重绘。

## 常见问题

- **按了键没有特效？** 如果目标程序以管理员身份运行，而本程序不是，钩子收不到它的按键；
  用管理员身份重新运行本程序即可。
- **怎么退出？** 托盘图标右键 → 退出；或回到启动它的控制台按 `Ctrl+C`。
- **全屏独占游戏里看不到？** 独占全屏会盖住普通置顶窗口，用无边框窗口化即可显示。
- **多显示器？** 用 `monitor` 选择显示器（0 = 主屏），或用 `position` 的 `{"x","y"}` 精确指定。
- **会弹出声音吗？** 不会，本应用不包含任何音效。

## 项目结构

```
PianoEffect/
├── main.py                 # 入口：加载配置、创建窗口/托盘/键盘监听
├── config.json             # 配置文件（监听按键、顺序、颜色、特效参数）
├── 启动钢琴特效.bat         # 双击启动（无控制台窗口）
├── requirements.txt        # 依赖 (PySide6)
├── piano_effect/
│   ├── config.py           # 配置加载与校验（缺文件时自动生成默认配置）
│   ├── keys.py             # 按键名 <-> Windows 虚拟键码映射
│   ├── listener.py         # WH_KEYBOARD_LL 全局键盘钩子
│   └── overlay.py          # 透明穿透窗口与特效渲染
└── scripts/
    └── demo_press.py       # 模拟按键的演示脚本
```
