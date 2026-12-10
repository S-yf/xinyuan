# 改动详情（相对上游）

本文记录 **Xinyuan** 相对上游 [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent) 的全部改动，
包含每一项的**现象、根因、修法、验证方式**。按改动发生的顺序排列。

- 上游基线（v0.17.3，本文第 1~12 节）：桌面端 `0.17.3`，上游提交 `2d15a72b5120`（2026-09-16）
- 上游基线（v0.21.7，本文第 13 节）：上游 `main` 提交 `3569e846`（2026-10-12），窗口内约 1,737 个提交
- 上游基线（v0.23.0，本文第 14 节）：上游 `main` 提交 `90d6b98f`（2026-11-06）
- 上游基线（v0.23.4，本文第 15 节）：上游正式版 `v0.23.4`，提交 `8fc03744`（2026-11-24）
- 上游基线（v0.23.5，本文第 16 节）：上游正式版 `v0.23.5`，提交 `a428f534`（2026-11-28）
- 上游基线（v0.23.6，本文第 18 节）：上游正式版 `v0.23.6`，提交 `a6d60eda`（2026-12-01）
- 上游基线（v1.0.0，本文第 22 节）：上游正式版 `v1.0.0`（"The Olympus Release"），提交 `2e0157dd`（2026-12-08）
- 上游协议：MIT，Copyright (c) 2025 Nous Research（`LICENSE` 未做任何修改）

> **版本号是怎么定的**：上一版取的是上游桌面端 `apps/desktop/package.json` 里的版本号（当时为
> `0.17.3`）。上游在本次重构中已把该字段重置为 `0.0.0`，改为构建时从 release tag 注入，
> 所以这个来源不再存在。本版起改为对齐**上游的 release 版本号** —— 合并点的上游 `main`
> 紧跟在 `v0.21.7` 之后发布，故本版号为 `0.21.7`。

---

## 1. 修复：界面图标全部变成方块

### 现象
所有图标（侧栏、按钮、状态栏）都渲染成豆腐块 `□`，但界面其余部分正常。

### 根因
图标系统用的是**字体图标**（`@vscode/codicons`，通过 `<i class="codicon codicon-xxx">` 使用），
字体经 `src/styles.css` 的 `@import '@vscode/codicons/dist/codicon.css'` 引入。

问题出在 Vite 对 CSS 的处理上：

- `@import` 进来的 CSS 里若有**相对 `url()` 解析不到**，Vite **只发 warning、原样保留**该 URL（不重写、不加哈希）；
- 这与 JS `import` 的行为不同（后者会直接报错），所以构建**能成功**，问题被完全掩盖；
- 本机依赖目录里 `@vscode/codicons/dist/codicon.ttf` 恰好缺失（安装被中断），
  于是产物 CSS 仍指向 `node_modules` 下的路径 → 运行时字体加载 404 → 所有字形回退成豆腐块。

### 修法（双保险）
1. **补回字体**：从 npm 镜像重新拉取 `@vscode/codicons` 的 tarball，恢复 `codicon.ttf`（125,828 字节，magic `00010000`）。
2. **源码自带一份**：把字体复制到 `apps/desktop/src/fonts/codicon.ttf`，并在 `src/styles.css` 中新增：

```css
/* 与依赖包内那条同字体族、同描述符，因此按 CSS 规范后者生效，可覆盖它 */
@font-face {
  font-family: 'codicon';
  font-display: block;
  src: url('./fonts/codicon.ttf') format('truetype');
}
```

关键点：**描述符必须与包内那条完全一致**（只写 `font-display: block`，
**不要**额外写 `font-style` / `font-weight`）。CSS Fonts 规范中，同 `font-family` 且描述符完全相同的
`@font-face` 由**后声明者**胜出；一旦描述符多出一个，就会变成两个独立字体集参与匹配，
反而可能盖掉 `.codicon { font: normal normal normal 16px/1 codicon }` 的简写设置。

### 验证
- 产物中出现 `dist/assets/codicon-<hash>.ttf`；
- 构建后扫描产物 CSS，**未解析的 `@font-face` URL 数量 = 0**；
- 两条 `codicon` 的 `@font-face` 都指向该文件。

---

## 2. 精简：API 配置只保留一个入口

### 改动前
首启向导是一个「供应商目录」：OAuth 登录、各家 API Key 列表、本地模型、Fireworks / OpenRouter 等多个入口。

### 改动后
全应用**只有一个**模型配置表单，出现在两处（首启遮罩 + 设置页），共用同一个组件：

| 字段 | 行为 |
| --- | --- |
| 接口地址 | **固定** `https://yuangeluyou.com/v1`，只读展示，用户改不了 |
| API 密钥 | 用户填写（密码框） |
| 模型名称 | 用户填写，带「获取模型」按钮（可选，探测失败也不阻塞提交） |

### 实现
新增两个文件：

- `apps/desktop/src/components/onboarding/xinyuan-form.tsx` —— 表单本体
- `apps/desktop/src/app/settings/xinyuan-settings.tsx` —— 设置页外壳

复用程序**内置的 custom endpoint 能力**，没有新增任何后端接口：

```
validateProviderCredential('OPENAI_BASE_URL', baseUrl, apiKey)   // 探测模型列表
  → saveCustomEndpoint({ id, name, base_url, model, api_key, discover_models: false, make_default: true })
  → activateCustomEndpoint(id)
  → ctx.requestGateway('reload.env')
  → completeDesktopOnboarding()
```

设计取舍：
- `discover_models: false` + 模型名必填 —— 避免「探测不到模型列表就无法提交」把用户卡死；
- 不调用 `setMainModelAssignment`，保持改动面最小。

配套清理：
- `onboarding/index.tsx` 里删掉供应商目录相关的行组件与「显示全部 / 稍后再说」开关（对单入口已无意义）；
- `app/settings/index.tsx` 删除 Keys / Providers 子导航与整套 subview 机制，导航项合并为单项「Xinyuan API」；
- 保留 `'keys'` 作为历史别名并加重定向（路由参数枚举会把不在枚举里的 `?tab=` 值**静默改写**成默认值，
  直接删会导致旧链接行为异常）。

### 验证
- ESLint 全量 `0 error`；
- 产物 JS 中确认包含 `yuangeluyou.com/v1`，且「稍后再说」文案出现次数归零。

---

## 3. 更名：Hermes → Xinyuan

### 覆盖范围

| 范围 | 处数 | 说明 |
| --- | --- | --- |
| 界面文案（6 个语言：en / zh / zh-hant / ja / ru / ar） | 1,037 | `src/i18n/*.ts` |
| `src/` + `electron/` 下的用户可见字符串 | 212（101 个文件） | 只替换字符串字面量 |
| `apps/desktop/package.json` | 8 处 | `productName` / `appId` / `executableName` / `artifactName` / NSIS 名称 / mac 的 `CFBundle*` 等 |
| Windows exe 版本元数据 | 4 项 | 由 `scripts/set-exe-identity.mjs` 在打包后写入 |
| `index.html` 标题 | 1 | |

### 刻意**不改**的东西

- **代码标识符**：`HERMES_*` 环境变量、`hermes://` 协议、`window.hermesDesktop`、`HermesApiRequest` 等
  —— 改动它们会破坏功能，且与用户可见文案无关。
- **i18n 的对象键**：只改值不改键（例如 `restartHermes: 'Restart Xinyuan'`）。
- workspace 包名 `name: 'hermes'`（改了会连带影响构建脚本与依赖解析）。

### 替换方式（避免误伤）
用带边界的正则，只替换「引号开头且后面不是标识符字符」的出现：

```python
PAT = re.compile(r"(['\"`])Hermes(?![A-Za-z0-9_$])")
new, n = PAT.subn(r"\1Xinyuan", text)
```

替换后自查 `[A-Za-z0-9_$]Xinyuan` 形式的粘连，确认为 0。

### 容易漏的一处
exe 的图标与版本信息**不是** electron-builder 写的 —— 配置里 `signAndEditExecutable: false`
会连带跳过 rcedit，改由项目自己的 `afterPack` 钩子 `scripts/set-exe-identity.mjs` 补。
该脚本里 `ProductName` / `CompanyName` 等是**硬编码**的，改名时必须一起改，否则属性面板仍显示旧品牌。

验证方式：把 exe 按 UTF-16LE 统计字符串出现次数 ——
`Xinyuan` 出现 4 次、`Nous Research` 0 次、`Hermes` 0 次。

---

## 4. 移除上游品牌 logo

### 删除的资源
上游的 logo、插画、精灵图与启动动画帧，共 7 组（删除前已备份到仓库外，未随仓库发布）。

### 替换为中性图标
用程序生成「靛蓝 → 紫罗兰圆角渐变 + 白色 X」，替换：

| 文件 | 用途 |
| --- | --- |
| `apps/desktop/assets/icon.png` | 应用图标源图（1024×1024） |
| `apps/desktop/assets/icon.ico` | Windows 图标（7 个尺寸：16/24/32/48/64/128/256） |
| `apps/desktop/public/apple-touch-icon.png` | 窗口图标（**保留原文件名换内容**，主进程按文件名引用） |
| `apps/desktop/public/intro-mark.png` | 启动动画立方体贴图 |

### 组件层面
`BrandMark` 组件**保留对外 API**（同样的 `className` 驱动尺寸），只把内部实现换成中性 SVG。
这样 5 个调用点的布局完全不用动。

---

## 5. 🔴 修复：首次启动必然超时失败（最关键的一项）

### 现象
便携包解压后双击启动器：

- 窗口能出来，`data\`、`data\desktop\` 都正常创建，`data\logs\desktop.log` 也写了；
- 但日志最后是：

```
Ignoring stale Hermes backend exit (1)
[boot] Desktop boot failed: Timed out waiting for Hermes backend port announcement (90000ms)
```

### 排查过程（都不属于「读代码能看出来」的类型）

1. **手动复现后端**：带正确的 `PYTHONPATH` 直接跑
   `python -m hermes_cli.main serve --host 127.0.0.1 --port 0`，
   秒级打印 `HERMES_BACKEND_READY port=…` → 排除 Python 环境问题。
2. **发现日志看不到后端输出**：超时抛的错（`backend-ready.ts`）**不带输出尾巴**，
   而子进程 `stdout/stderr` 的转发是在 `claimBackendChild()` **之后**才挂上的，
   早期崩溃的 traceback 只进了一个临时缓冲区然后被丢弃。→ 必须自己手动复现。
3. **主线程栈采样**：起一个线程每 2 秒 dump `sys._current_frames()`，用
   `runpy.run_module("hermes_cli.main", run_name="__main__")` 跑起来。卡点以重复的顶帧暴露：
   ```
   hermes_cli/main.py  _dashboard_prepare_runtime
     → main_tui_launch.py:850  _sync_bundled_skills_quietly
       → tools/skills_sync.py:397  sync_skills
         → _install_new_skill → _copy_dir → shutil.copytree
   ```
4. **目录轮询**：每秒 diff 数据目录整棵树，新文件带时间戳打印。确认
   **0 → 96 秒全在写 `skills\**`**，之后到 READY 只用 12 秒。

### 根因
后端 `serve` 在绑定端口**之前**，要把 `backend/skills` 下的内置技能同步进 `HERMES_HOME/skills`。
判断「是否已同步」的依据是同步清单 `skills/.bundled_manifest`（v2 格式，每行 `name:origin_hash`）。
清单不存在 → 每个技能都算新技能 → 全量 `copytree`。

在慢盘上，**328 个技能文件逐个复制需要 85~109 秒**，而桌面端等待后端端口公告的超时是 **90000 ms**。
新用户第一次启动必然踩线失败。

### 修法
打包时把一次**成功启动后**的 `HERMES_HOME/skills`（含 `.bundled_manifest`）预置进便携包的 `data/skills`。

**为什么可以随包分发到任意机器**：清单里的哈希由 `_dir_hash()` 计算，
它只把 **相对路径**（`str(fpath.relative_to(directory))`）+ **文件内容** 喂给 MD5，
**不含任何绝对路径**。所以换机器、换解压目录后哈希依然相等，首启直接走 skip 分支。

> 注意：`str(Path)` 在 Windows 产出反斜杠、在 POSIX 产出正斜杠，
> 因此该清单**不能跨平台复用**（Windows → Windows 没问题）。

### 效果

| 场景 | 到 `HERMES_BACKEND_READY` |
| --- | --- |
| 全新数据目录（现场播种 328 个文件） | **85 ~ 109 秒**（超过 90 秒超时，失败） |
| 预置 `skills/` + `.bundled_manifest` | **6.5 秒** |

端到端（双击启动器 → `Xinyuan backend is ready. Finalizing desktop startup`）：**12.6 秒**。

### 预置时**不要**带的东西
`state.db*`、`shared-state.db*`、`spawn-ledger.json`、`logs/`、`sessions/`、`memories/`、
`pairing/`、`SOUL.md`、`.update_check`、`data/desktop/`（Electron userData，内含按构建路径缓存的 Cache）。
这些是**机器状态**而不是内容，带上会引入陈旧的锁与绝对路径。

最终 `data/` 只有 `config.yaml` + `skills/`。

---

## 6. 便携打包与启动器编码

### 启动器 `.bat` 必须纯 ASCII
这是本轮踩到的最隐蔽的坑。启动器里原本写了中文注释，结果：

- cmd.exe 按系统 **OEM 代码页**（中文系统是 CP936）**逐字节**扫描批处理文件；
- 文件里混入 UTF-8 编码的中文（3 字节、首字节 ≥ 0xE0）后，双字节扫描器错位，
  **吞掉行尾 CRLF 的 `\r`** 或吞掉 `)`；
- 结果把 `set "HERMES_DESKTOP_HERMES_ROOT=…"` 这类行**从中间截断**，
  报出 `'SKTOP_HERMES_ROOT' 不是内部或外部命令` —— 应用根本起不来。

修法：启动器**全部改英文注释**，用 `encoding="ascii"` 写出；中文说明移到单独的 `README.txt`
（文件名也保持 ASCII，内容用 `utf-8-sig`，记事本能正确显示中文）。

验证：`Start-Xinyuan.bat` 2030 字节、**非 ASCII 字节数 = 0**、CRLF 59 个、孤立 LF 0 个。

### 其他打包要点
- **`app\` 必须原样整树复制**。用全局忽略规则（含 `node_modules`）去剪 `app\`，
  会误剪 `resources\app.asar.unpacked\dist\node_modules\`（`get-windows`、`node-pty` 等原生模块），
  导致 Electron 主进程加载失败后**静默回落**到 `default_app.asar`：不出窗口、stdout 一行都没有、不写日志。
  因此 `app\` 用「什么都不剪」的复制函数，复制后做全量树比对。
- **`backend\venv\Scripts\python.exe` 必须不存在**，否则桌面端会优先选它而不是包内自带的解释器。
- **必须删掉 editable 安装痕迹**（`__editable___*_finder.py` 里含硬编码绝对路径）。

---

## 7. 放宽安全审核限制

见 README 的「⚠️ 关于安全审核设置」一节。配置文件为便携包内的 `data/config.yaml`：

| 配置项 | 上游默认 | 本版本 |
| --- | --- | --- |
| `approvals.mode` | `'smart'`（需人工审批） | `'off'` |
| `security.redact_secrets` | `true` | `false` |
| `security.allow_private_urls` | `false` | `true` |
| `security.protected_instruction_files` | `true` | `false` |

这是为了让「解压即用」不打扰用户而做的**刻意取舍**，风险已在 README 中明确标注。

### v0.21.7 的两处修正

1. **`security.tirith_*` 已退役，不再写入。**
   上游 v50 配置版本把内置的 tirith 命令扫描器从产品中移除
   （`hermes_cli/config_migrations.py::_RETIRED_TIRITH_KEYS`，迁移步骤 49 → 50）。
   旧版写进 `config.yaml` 的 `tirith_enabled` / `tirith_path` / `tirith_timeout` /
   `tirith_fail_open` 四个键**现在没有任何代码读取**，留着只会在首次启动时被迁移删掉，
   所以本版直接不写。

2. **新增 `security.protected_instruction_files: false` —— 不设它，「无审批」就是假的。**
   这是上游新增的一道**独立闸门**：改写 `AGENTS.md` / `CLAUDE.md` / `SOUL.md` /
   `.cursorrules` / 项目级 `.hermes` 配置时，**即使 `approvals.mode` 为 `off`、即使开了
   yolo，也仍然强制弹窗审批**。上游的设计注释写得很直白：

   > `# Writes to agent-instruction files (AGENTS.md/CLAUDE.md/SOUL.md/.cursorrules, project-local`
   > `# .hermes config) always need human approval, even under yolo.`

   实现位置：`tools/file_tools_write_guards.py`，读 `security.protected_instruction_files`
   （默认 `True`）。`approvals.mode: off` 的短路发生在 `tools/approval.py::_gate_human_approval`
   里，**早于**这条闸门的调用点，所以关不掉它。

   要保持与上游旧版一致的「完全不弹窗」，必须显式设为 `false`。

### 刻意**保留**的安全底线

以下拦截**不随 `approvals.mode: off` 放开**，本版同样保留（与上一版一致）：

- **hardline 灾难性命令**（`rm -rf /`、覆写块设备、fork bomb 等）
  —— `tools/approval_detection.py::detect_hardline_command`，在 `approval_floors.py` 里
  于 yolo / mode=off **之前**执行；
- **`sudo -S` 明文喂密码** —— 同上，属于前置闸门；
- **`approvals.deny` 用户自定义黑名单** —— 默认空列表，用户自己加。

这三条是「不把用户的机器搞坏」的底线，不是「审核 AI 的动作」，因此不在放宽范围内。

---

## 8. 交付物验证记录（v0.17.3 首发）

对最终发布的 `Xinyuan-Portable-0.17.3.zip`：

| 检查项 | 结果 |
| --- | --- |
| 全量 CRC 校验（`ZipFile.testzip()`） | 零损坏 |
| 与构建目录清单比对 | 13,279 文件 / **0 缺失 / 0 多余 / 0 大小不符** |
| 启动关键文件 | `Xinyuan.exe`、`app.asar`、`codicon-*.ttf`、`node-pty/.../pty.node`、`get-windows/*`、`yaml/__init__.py`、`data/skills/.bundled_manifest` 全部在位 |
| 启动器编码 | 2030 字节 / 非 ASCII 0 / CRLF 59 / 孤立 LF 0 |
| `README.txt` | UTF-8 BOM = True |
| 数据目录内容 | 仅 `config.yaml` + `skills/`，无机器状态残留 |
| 最长条目路径 | 128 字符（Windows 资源管理器 260 限制有充足余量） |
| 绝对路径 / `..` 条目 | 无 |
| 端到端启动 | 双击 `Start-Xinyuan.bat` → `Xinyuan backend is ready`，耗时 12.6 秒 |

---

## 9. 补漏（第二版）：AI 的「自我认知」漏改名

### 现象

界面文案已经全部改成 Xinyuan 了，但**一对话就露馅**：AI 会自称
「Hermes Agent, built by Nous Research」，并把界面称作 "the Hermes desktop app"。

### 根因

第一版的改名正则只匹配**紧跟引号的** `Hermes`：

```python
re.compile(r"(['\"`])Hermes(?![A-Za-z0-9_$])")
```

它只能命中 `"Hermes"` 这种独立字符串字面量。而系统提示里写的是
`"You are Hermes Agent, ..."` —— `Hermes` 前面是**空格**，永远匹配不到。
于是 UI 改到位了，**发给模型的系统提示**和**首启播种的人格文件**全漏了。

### 影响面

| 文件 | 作用 |
| --- | --- |
| `agent/prompt_builder.py` | **每一轮对话**都会发给模型的系统提示 |
| `hermes_cli/default_soul.py` | 首启播种 `data/SOUL.md` 的模板 |
| `backend/SOUL.md` | 随包分发的人格文件 |

交付包内用户可见的 `Hermes` 文案合计 **2,086 处 / 656 个文件**。

### 修法

用 Python `tokenize` **只对 STRING / COMMENT token** 做替换。
这样从构造上就不可能碰到代码标识符 —— `hermes_cli`、`HERMES_HOME`、
`hermes_state_*` 这些必须原样保留，改了应用直接崩。

### 刻意**不改**的三类（关键）

机械改名不只是「有风险」，而是会**改错**：

| 类型 | 例子 | 为什么不能改 |
| --- | --- | --- |
| 模型名 | `Hermes 3` / `Hermes 4` | 这是 Nous Research 的**大模型名**，不是本 agent |
| 搜索替换表 | `_OAUTH_SYSTEM_REPLACEMENTS` 里的 `("Hermes Agent", "Claude Code")` | 左值是**被匹配的原文**，改了 Anthropic OAuth 的伪装就失效 |
| 等值判断 | `value == "Hermes Agent"`、`author != "Hermes Agent"` | 比较用，不是展示用 |

另外三类同样保持原样：

- **URL** —— `https://hermes-agent.nousresearch.com/docs`、`HTTP-Referer`，指向真实上游文档
- **CLI 命令** —— 控制台脚本仍然是 `hermes`（`pyproject.toml` 里 `hermes = "hermes_cli.main:main"`），
  技能里写的 `hermes config` / `hermes doctor` 都是**正确的**，不能改
- **第三方真实页面** —— `the portal's Hermes Agent page`（Nous Portal 的页面）

### 两处必须回退的改动

1. **`hermes_cli/default_soul.py` 的 `_SCAFFOLD_HEAD` / `_LEGACY_TEMPLATE_SOULS`**
   这两个常量是**用来识别**用户磁盘上旧版 `SOUL.md`（内容是 "Hermes Agent"）以便原地升级的。
   改名会让老安装不再被识别 → 已强制保留原文，只改 `DEFAULT_SOUL_MD`。

2. **`backend/skills/` 与 `backend/optional-skills/` 下的文件一律不动**
   它们的内容哈希通过 `data/skills/.bundled_manifest` 决定 `skills_sync` 是否跳过同步。
   改了会让清单失效，下次启动就重新全量 `copytree` 播种 —— 正是那个 **85~109 秒、
   会撞爆桌面端 90 秒启动超时**的路径。实测：改了 → 启动直接失败。

### 验证

| 项 | 结果 |
| --- | --- |
| 改动文件语法校验（656 个 `.py`） | **0 失败** |
| 端到端启动 | **18.0 秒** → `Xinyuan backend is ready. Finalizing desktop startup` |
| 系统提示 | `You are Xinyuan（鑫源）, a local desktop AI assistant built on Hermes Agent by Nous Research.` |

---

## 10. 补漏（第三版）：f-string 与复合词仍然漏改

第 9 节修掉了「界面改名了、AI 的自我认知没改」这个问题，但那个修法本身还有两个漏洞。
**问题不是没改到，而是改名的工具悄悄跳过了整整一类代码。**

### 漏在哪

**（1）所有 f-string 里的文案被整类跳过。**

第一版改名脚本只处理 `tokenize.STRING` 和 `tokenize.COMMENT` 两类标记。
但 Python 3.12 起，f-string 被拆成 `FSTRING_START` / `FSTRING_MIDDLE` / `FSTRING_END` 三种标记，
字面文本落在 `FSTRING_MIDDLE` 里 —— 不在上面两类中，于是**每一个 f-string 都被静默跳过**。

漏掉的恰好是可见度最高的一批：

| 位置 | 文案 |
| --- | --- |
| `agent/system_prompt.py` | `Active Hermes profile: ...` —— **直接进系统提示** |
| `agent/prompt_builder.py` | 运行时环境说明（多段）—— **直接进系统提示** |
| `agent/estop.py` | `⏸️ Hermes is paused` |
| `agent/shell_hooks.py` | `⚠ Hermes is about to register a shell hook ...`（安全审批提示） |
| `agent/turn_facade_lease.py` | `⏳ Still waiting for the other Hermes process ...` |
| `gateway/run_busy.py` | `⏸️ Hermes is already paused` |
| `tui_gateway/user_messages.py` | `session busy — Hermes is still replying.` |
| `cli.py` / `hermes_cli/banner.py` | `Hermes Agent v...` 启动横幅 |

**（2）`Hermes-managed` 这类复合词被误判成文件名。**

第一版有一条「看起来像路径就跳过」的保护规则，本意是别把 `Hermes.exe`、`Hermes.app` 改掉。
但它把 `Hermes-managed`、`Hermes-owned`、`Hermes-only` 这类**散文复合词**也一起放过了。

顺带说明：这条规则当时**误打误撞**保护住了 `X-Hermes-Session-Id` 这类 HTTP 头 —— 如果当时没有它，
网关的会话续传、定时唤醒、Webhook 签名校验会被一起改坏。第三版把它换成了显式的清单。

### 改了什么

第三版共 **312 处 / 180 个文件**。判断不再依赖「聪明的正则」，而是**显式形态表**：
把代码树里出现过的每一种 `Hermes<分隔符>词` 形态逐一列出，人工判定「保留」还是「改名」。

**刻意保留（改了会坏或会撒谎）：**

| 保留项 | 原因 |
| --- | --- |
| `X-Hermes-Session-Id` / `-Key` / `-Signature-256` / `-Event` 等 | **HTTP 协议头**，两端都按字面值读写，改名即断会话续传与 Webhook 签名 |
| `X-Title`、`User-Agent`、`HTTP-Referer`、`clientInfo`、`codex_cli_rs` | 发给模型厂商的**归属标识**，改写等于让本分支对第三方谎报身份 |
| `Hermes 3` / `Hermes 4` / `Hermes-4` | Nous Research 的**大模型名**，不是本程序 |
| `Hermes.exe` / `Hermes.app` / `Hermes-Setup.exe` | 卸载与迁移路径要探测的**真实文件名** |
| `hermes-agent`、`hermes_cli`、`hermes_home`、`HERMES_*` | 上游包名 / 模块名 / 环境变量 |
| `_OAUTH_SYSTEM_REPLACEMENTS` 的**左值** | 搜索替换表，左值是「被匹配的原文」，改了就匹配不上 |

### 一处需要特别说明的连带修复

`_OAUTH_SYSTEM_REPLACEMENTS` 是 Anthropic OAuth 路径上的**品牌脱敏表**：
它把本程序自己的名字替换成 `Claude Code`，避免系统提示被服务端内容过滤拦下。
这张表的元素**跨了多行**，而保护规则只看「标记所在的那一行」，于是第二行起的元素没被护住。

结果是：脱敏表能匹配 `Xinyuan Agent`（对本分支是**对的**），但不再匹配 `Hermes Agent` ——
而本版的人格文案里恰好有 `built on Hermes Agent by Nous Research`，这句就不再被脱敏了。
第三版把**两个品牌名都补进表里**，新旧都能脱敏。

### 工具本身的一个坑（值得记一笔）

改名脚本一度**把自己改坏了**：某次误把父目录当作根目录执行，脚本改写了自己的正则字符串，
`WORD` 里的 `Hermes` 变成 `Xinyuan`。此后它匹配的是 `Xinyuan`，替换成 `Xinyuan` ——
**全是空操作，却照样报告「已修改 312 处」**。

因此第三版脚本加了两条硬约束：**拒绝处理自身文件**；替换一律按**原始源码偏移**切片，
不依赖 `TokenInfo.string`（f-string 的该字段是重新转义过的表示，不能拿来算偏移）。

### 第三版验证

| 项 | 结果 |
| --- | --- |
| 决策表单元测试（夹具，含 9 保留 / 9 改名） | **全部符合预期** |
| 改动文件语法校验（180 个 `.py`） | **0 失败** |
| 散文残留（运行时字符串 / 文档字符串 / 注释） | **0 / 0 / 0** |
| 必须保留项复核 | `X-Hermes-Session-Id` 9 处、`X-Title` 12 处、`Hermes 3` 3 处、`hermes-agent` 177 处 —— **全部完好** |
| 仓库测试（品牌相关 17 个文件） | 与基线同口径对照：均为 **5 失败 / 965 通过**，且失败项完全相同 → 改名引入回归 **0** |

---

## 11. 补漏（第四版）：桌面外壳（Electron）是一层独立的品牌文案

### 漏在哪

首版本地化确实顺带改过桌面外壳的一部分（README 第 3 行记的「`src/` 与 `electron/`
下的用户可见字符串，101 个文件、212 处」就是它）。但**之后三轮补漏的工具都只遍历
`*.py`，再没回头看这一层**，于是留下大量残留 —— 而且是**用户第一眼就能看到**的：

```
[hermes] [boot] Resolving Hermes backend
[hermes] [boot] Waiting for Hermes backend to launch
```

这是启动时的进度条文案。此外还有错误对话框、设置页说明、OAuth 回调页、
以及更新/卸载相关的全部提示语。

需要说明的是，首版那一轮只覆盖了**一部分**：渲染层的 i18n **取值**改完了
（`startingHermesDesktop: 'Starting Xinyuan Desktop…'`），主进程 `electron/` 基本没动，
且两层的**散文句子**都还有大量残留。

实测残留量（把每处 `Hermes` 判为「在字符串字面量内」还是「裸代码」）：

| 层 | 字符串散文（需改） | 标识符（不能改） |
| --- | --- | --- |
| `apps/desktop/electron/`（主进程） | **110** | 101 |
| `apps/desktop/src/`（渲染层） | **95** | 161 |

### 改了什么

新增工具 `js_rebrand.py`，思路与 Python 版一致，但有两个 JS 特有的点：

- **只改字符串字面量内的 `Hermes`**（`'` `"` `` ` ``）。词边界必须带 `$`：
  `(?<![A-Za-z0-9_$])Hermes(?![A-Za-z0-9_$])` —— JS 标识符允许 `$`。
  这样 `resolveHermesHome`、`remoteHermesPath`、`HERMES_HOME`、`hermes-bots` 一律不受影响。
- **模板串里的 `${...}` 是代码不是散文**：扫描时按花括号深度把插值区排除，
  否则 `${remoteHermesPath}` 会被当散文改掉。这是 JS 侧对应 Python f-string 的那个坑。

最终应用 **188 处 / 55 个文件**。

**测试文件刻意不参与批量改名**：`*.test.ts` 里的 `Hermes` 绝大多数是合成夹具路径
（`C:\Hermes\venv\Scripts\python.exe`），没有用户价值；夹具与断言同步改写纯属噪声。
只有少数几个**断言了用户可见文案**的测试需要手工跟进（见下文「测试」一节）。

### 同一层的另外三块：日志前缀、插件面板、更新页

`js_rebrand.py` 的词边界是**大小写敏感**的，所以小写的日志前缀 `[hermes]` 它根本匹配不到 ——
但那串字符出现在 `data/logs/desktop.log` 与「RECENT LOGS」视图的**每一行**：

```
[2026-09-17T16:45:15.418Z] [hermes] [boot] Resolving Xinyuan backend
```

改之前先确认过**没有任何正则回读它**（`tests/install/e2e-assets/known-failures.json` 的
签名只匹配 `[updates]` 与 CLI 命令名，不匹配前缀）。改动 **17 处**：

- `apps/desktop/electron/desktop-log-line.ts`（前缀定义）
- `apps/desktop/electron/main.ts`（16 处 `console.log`）
- `hermes_cli/main.py`（后端侧同名前缀）

⚠️ 注意 `hermes_cli/update_cmd_windows.py:395` 的 `[hermes] + (["--profile", ...])`
**看着像同一个 token，其实是 Python 列表在包变量**，不是字符串，只能改 STRING 标记内的 ——
这正是 `patch_logprefix.py` 用 `tokenize` 而不是文本替换的原因。

随包分发的其它 JS/HTML 资源（不在 `apps/desktop` 下，构建链不会覆盖它们，必须单独改）：

| 文件 | 处数 | 说明 |
| --- | --- | --- |
| `plugins/hermes-achievements/dashboard/dist/index.js` | 8 | 成就面板标题、提示语 |
| `plugins/kanban/dashboard/dist/index.js` | 5 | 看板面板的 profile 提示语 |
| `plugins/platforms/photon/sidecar/index.mjs` | 2 | iMessage 适配器日志 |
| `scripts/desktop-update/ui.html` | 7 | 更新进度页（HTML 文本节点，需整文件当散文扫） |
| `scripts/whatsapp-bridge/bridge.js` | 1 | WhatsApp 回复前缀 `☤ *Xinyuan Agent*` |

`plugins/*/dashboard/dist/` 是**构建产物**（平时 `dist` 在跳过名单里），但在这条链路里
它就是**发布物本身**，所以用 `--allow-dist` 放行。

### 刻意保留（指向上游实体，改了会产生死指针）

| 保留项 | 原因 |
| --- | --- |
| `Hermes website` | 上游下载站。改成「Xinyuan 网站」会指向**不存在的站点** |
| `Hermes Cloud` | 上游真实云服务（门户登录走 `hermes-agent.nousresearch.com`） |
| `Hermes Agent page` | 上游计费门户里的真实页面 |
| `Hosted Hermes & Nous-trained models` | 「Nous Portal」提供商的描述，这里的 Hermes 是**模型家族名** |
| `Hermes-Setup` / `Hermes.exe` / `Hermes.app` / `Hermes.AppImage` | 上游安装器与产物**真实文件名** |
| `X-Hermes-Session-*` / `Hermes-Agent-Outbound-Webhook` | HTTP 协议头，改了会断会话续传与 Webhook 签名 |
| `Hermes 3` / `Hermes 4` / `Nous Research` / `hermes-agent` | 上游模型名与归属 |
| `Hermes Kanban docs` / `Hermes Kanban documentation` | 标签指向的 href **真的是** `hermes-agent.nousresearch.com/docs/...`。改成「Xinyuan 文档」会把一个上游链接标错 |
| Photon 侧车的 `Hermes patch:` 标记 | 不是散文：它被**写进被改写的第三方文件**再读回来做幂等判断（`if (raw.includes(MARKER)) return`）。改名会让「已打过补丁」的文件看起来没打过，被**重复打补丁** |
| WhatsApp 的 `browser: ['Hermes Agent', 'Chrome', ...]` | **配对时交给 WhatsApp 的设备标识**（协议值，同类于上面的 Photon 标记）。改名只影响「已连接设备」里的显示名，却有让已有会话**要求重新扫码配对**的风险 —— 紧邻它的、用户真正看得到的回复前缀 `☤ *Xinyuan Agent*` 已改 |

判据与前三版一致：**「本产品自称」改名，「指向上游实体」保留**。
（同一条原则也是人格文案里保留 `built on Hermes Agent by Nous Research` 的原因。）
本轮再补一条：**发给第三方的协议值不改** —— 它不算「本产品自称」，
改错了是功能故障而不是文案问题。

### 顺带修掉的两个功能性 bug

**（1）`tools/skill_linter.py` 的元组被去重。** 首版改名把一处元组写成了：

```python
author not in ("Xinyuan Agent", "Xinyuan Agent")   # 丢了 "Hermes Agent"
```

与更早 `gateway/relay/__init__.py` 的 bug 同源，当时只修了 relay 那一处。
后果是 `author: Hermes Agent` 的技能会被误报「应写作 Xinyuan Agent」。已修回两元素。

**（2）`plugins/hermes-bots/data.ts` 的保留标签名单没跟上改名。** 内置机器人的 @标签
现在是 `Xinyuan`，但「不允许被用作自定义标签」的保留名单里只有旧名：

```javascript
!['all', 'everyone', 'user', 'default', 'hermes'].includes(form)   // 少了 'xinyuan'
```

后果是用户可以把自己建的机器人改名成 `Xinyuan`，**劫持内置标签**。
保留名单补上 `'xinyuan'`（`'hermes'` 一并留着，兼容老数据）。

### 测试：改名引入的回归为 0

这一层有件事必须先说清楚：**首版只改了源码、没改测试**，所以桌面测试套件
**从首版起就一直是红的**。用「同口径对照」量出来（同一批文件、同一台机器、
只切换 `apps/desktop` 的改动）：

| | 失败 | 通过 |
| --- | --- | --- |
| 基线（改动前） | 72 | 470 |
| 本轮改动后 | **48** | **494** |

即：**修好 26 个，新增 0 个**。

**为什么会红 72 个。** 两个原因，都不是本轮引入的：

1. **陈旧的品牌断言（约 29 个）** —— 首版改了 `src/i18n/en.ts` 等目录里的**取值**
   （`installLocalTitle: 'Install Xinyuan locally'`），测试里还在断言 `Install Hermes locally`。
   这类已全部同步修正，例如 `desktop-install-overlay.test.tsx` 一次修掉 13 个。
2. **平台不兼容（约 37 个）** —— 上游测试套件按 POSIX/macOS 写，在 Windows 上本来就跑不过：
   `hardening.test.ts`（`chmod` 权限位与属主语义）、`ssh-connection.test.ts`（`ControlMaster` 控制套接字）、
   `git-repo-scan.test.ts`（darwin 的媒体库排除）、`managed-ssh-update.test.ts`（`/bin/sh`）、
   `stage-native-deps.test.mjs`（darwin 打包）。这些**刻意不动** —— 它们反映的是平台差异，不是品牌问题。

**看起来像回归、实际是 flaky 的 2 个。** `git-worktree-ops.test.ts` 与
`pool-spawn-coordinator.test.ts` 会真的 `spawn` 真 `git` 进程 / 100 个子进程，
默认 5 秒超时在负载高时不够。用 `--testTimeout=60000` 单跑这两个文件：
全部通过，耗时 **660 ms / 2087 ms** —— 是超时，不是逻辑错。

**剩余 48 个的性质**（均已核对，不是本轮引入）：平台不兼容约 37 个；
4 个是**首版刻意删掉的功能**的遗留测试（`onboarding/index.test.tsx` 的
「provider Picker 展开列表 / "稍后选择"」，而 `index.tsx:566` 的注释写明这些入口是被主动移除的）；
2 个 `voice-prefs.test.ts` 与源码注释所声明的行为不一致（与品牌无关）；
其余是 Windows 文件占用（`EBUSY ... rmdir`）导致的清理失败。

### 关于构建产物的一点说明

`apps/desktop/dist/` 是 **`.gitignore` 忽略的构建产物**，所以 `git ls-files` 里查不到它 ——
但它才是**真正被打进包里的东西**。构建链为：

```
npm run build            # vite + scripts/bundle-electron-main.mjs
npm run builder -- --dir # → apps/desktop/release-xinyuan/win-unpacked/
                         # → 拷进便携包的 app/
```

另外 `app.asar` 中 `/dist/**` 全部标记为 `unpacked=True`，Electron 会从
`app.asar.unpacked/dist/` 读取真实文件，因此这些文件是可安全直接替换的。

---

## 12. 已知限制

- 仅提供 **Windows x64** 便携包。macOS / Linux 需自行从源码构建。
- 需要能访问 `https://yuangeluyou.com`；离线环境无法使用。
- 便携包体积约 272 MB（含自带 Python 运行时与全部依赖），首次启动约 20~40 秒（之后更快）。
- 本版内置 **CPython 3.14.8**。上游 `pyproject.toml` 里 45/50 个核心依赖都带
  `python_version >= '3.14'` 标记，所以 **3.14 是本版唯一受支持的版本**，旧版的 3.11 已不再适用。

---

## 13. 合并上游 v0.21.7（本版重点）

### 合并范围

| | |
| --- | --- |
| 上游基线 | `2d15a72b5120`（2026-09-16） |
| 上游目标 | `main` @ `3569e846`（2026-10-12，紧跟在 release `v0.21.7` 之后） |
| 窗口内提交 | 约 1,737 个 |
| 文件级差异 | 8,732 修改 / 654 删除 / 5,374 新增（相对上一版 fork） |

三方合并用 `git merge-tree --write-tree -X theirs` 在无工作区条件下完成，冲突一律取上游。

### 用户报的 bug：已在上游修好，本次合并自动带回

有用户反馈应用偶发崩溃。定位到的崩溃栈是：

```
[renderer console:main] Uncaught TypeError: Cannot read properties of undefined
  (reading 'startsWith') (file:///.../app.asar.unpacked/dist/assets/combo-D4qFe7_0.js:41)
```

根因在 `apps/desktop/src/lib/keybinds/combo.ts` 的 `baseKeyFromCode()`：它假定
`KeyboardEvent.code` 一定是字符串，但 **Radix / IME 合成键盘事件会给出 `undefined`**，
于是 `code.startsWith(...)` 抛错。

上游已在 #91611 修复，本次合并把这个修复带了回来，**我们无需再打补丁**：

```ts
// event.code is typed string, but synthetic/IME keydowns can arrive without
// one (packaged-renderer TypeError reproductions in #91611); treat a
// non-string or empty code as "no physical key" instead of throwing.
if (typeof code !== 'string' || !code) {
  return null
}
```

### 🔴 后端启动方式变了（旧包做法在新版直接失效）

这是本次合并里最容易踩空的一处。上一版靠桌面端把 `backend/venv/Lib/site-packages`
挂到 `PYTHONPATH` 上；上游这次重构了整条链路：

| | 旧版 0.17.3 | 新版 0.21.7 |
| --- | --- | --- |
| 启动入口 | `main.ts::createPythonBackend` | `electron/source-backend.ts::createSourcePythonBackend` |
| `PYTHONPATH` | `backend` **+** `backend/venv/Lib/site-packages` | **只有 `backend`** |
| 依赖来源 | 随包的 `venv/Lib/site-packages`（cp311 wheel） | **解释器自带 site-packages**（或 PM install state） |
| Python 版本 | 3.11 | **3.14** |

`source-backend.ts` 的注释点明了原因 —— 继承来的 `PYTHONPATH` 可能指向另一个检出目录，
所以上游干脆先清空再只留 `root`：

```ts
// (The scrubbed inherited value could point at another checkout.)
env: { ...buildDesktopBackendEnv({...}), PYTHONPATH: root }
```

**本版做法**：把全部依赖装进 `runtime/python/Lib/site-packages`（解释器自带目录），
`PYTHONPATH` 只留 `backend`。这样能成立的关键在 `pm/environments.py::activate_dependencies()`：

```python
state = install_state_dir(project_root)
if state.is_dir():          # 便携包不带 PM install state → False，走 else
    ...
# else 分支：payload_venv 为 None → _require_own_dependencies()
def _require_own_dependencies(project_root):
    if sys.prefix != sys.base_prefix:      # 便携包不是 venv → 条件不成立
        return
    if Path(sys.base_prefix).resolve().is_relative_to(store_root(project_root).resolve()):
        raise RuntimeError("no dependency environment is committed for this install")
    # → 直接返回，什么都不做，保留解释器自带的包
```

即 **便携包的布局恰好命中「什么都不做」那条分支**，`pydantic_core` 等 C 扩展从自身
site-packages 正常导入。

另外 `backend/` 下**不能有 `.git`**：`hermes_cli/venv_sync.py::prepare_launch()` 的第一个
early-out 就是 `or not (root / ".git").exists()` —— 没有 `.git` 就直接返回，永远不会触发联网同步。

### 依赖与 Python 版本

- `pyproject.toml` 里 **45/50** 个核心依赖带 `python_version >= '3.14'` 标记，
  所以在 3.11 上解析出来的依赖集是**空的** —— 3.14 是唯一可用版本。
- 依赖清单由 `uv export --format requirements-txt --no-hashes --no-emit-project`
  从上游 `uv.lock` 导出（204 行，全部精确 pin），再用 `uv pip install` 装进解释器
  site-packages，共 **77 个 `*.dist-info`**。
- **YAML 库换了**：上游把 PyYAML 换成 `ruamel.yaml==0.18.16`，全树已无 `import yaml`
  （`hermes_yaml.py` 用的是 `from ruamel.yaml import YAML`）。旧包里的
  `site-packages/yaml/` 在新版是**多余的**。
- `tirith` 命令扫描器已从产品中移除（`hermes_cli/config_migrations.py::_RETIRED_TIRITH_KEYS`），
  所以 `security.tirith_*` 四个键不再写入 `config.yaml`。

### 合并正确性验证（推送前的三层闸门）

| 检查 | 结果 |
| --- | --- |
| 654 个删除是否都是上游删的 | 654/654 都是上游删除；**fork 自有文件被误删 0 个；上游仍保留却被我们删掉的 0 个** |
| 上游 `main` 有、我们没有的文件 | 36 个，**全部在上一版 fork 里本就不存在**（即我们从未删过它们） |
| 我们独有的文件 | 6 个：`CHANGES.zh-CN.md`、`README.upstream.md`、`intro-mark.png`、`xinyuan-settings.tsx`、`xinyuan-form.tsx`、`codicon.ttf` |
| 相对上游的改动逐行分类 | **8,521 处纯品牌替换**；其余全部落在「被移除文件的整份内容」「中文 README / CHANGES 重写」「品牌资源（SVG / 字体 / i18n）」三类里，逐条核对后**无夹带的意外改动** |

### 交付物验证记录（v0.21.7）

| 检查项 | 结果 |
| --- | --- |
| 全量 CRC 校验（`ZipFile.testzip()`） | 零损坏 |
| 与构建目录清单比对 | 15,493 文件 / **0 缺失 / 0 多余 / 0 大小不符** |
| **真实解压后启动**（解压到 `Por table 中文目录\Xinyuan`，路径同时含空格与中文） | 解压 17,429 条目零尺寸差异；三个存在性守卫通过；`import hermes_bootstrap; import hermes_yaml; import dotenv; import hermes_cli.config` 全部成功；后端启动并输出 `HERMES_BACKEND_READY` |
| 启动器编码 | 2030 字节 / 非 ASCII 0 / CRLF 59 |
| `README.txt` | UTF-8 BOM = True |
| 数据目录内容 | 仅 `config.yaml` + `skills/`，无机器状态残留 |
| 最长条目路径 | 130 字符（Windows 资源管理器 260 限制有充足余量） |
| 绝对路径 / `..` 条目 | 无 |
| TypeScript 类型检查 | 6 个 workspace 全部 0 错误 |
| 桌面端测试 | `tests/desktop` 24/24 通过 |

### 一处**已知的**本地化差异（非缺陷）

`package-lock.json` 里的 `resolved` URL 指向 `registry.npmmirror.com`（国内镜像）而不是
`registry.npmjs.org`。这是上一版打包时本机 npm 镜像配置留下的，**上一版就已如此**，
本版沿用未做改动 —— 不影响功能，只是 `npm ci` 会走镜像源。

---

## 14. 合并上游 v0.23.0、修复三个真实 bug、彻底移除安全审查（2026-11-06）

### 14.1 合并范围与上游出处

| 项 | 值 |
| --- | --- |
| 上一版基线 | 上游 `main` @ 2026-10-12（`3569e846`），对齐 release `v0.21.7`；fork HEAD `5ef53cc7` |
| 本版合并点 | 上游 `main` @ 2026-11-06 07:12Z（**`90d6b98fd86d20981ee06ddd5b7d93e4320f26a4`**），紧随官方 release **`v0.23.0`**（2026-11-05 发布，The Hearth Release） |
| 合并窗口 | `v0.21.7` → `v0.23.0`，期间上游发布了 `v0.22.0`~`v0.22.7` 与 `v0.23.0` |
| 文件数 | 上游基线 18,248 → 0.23.0 **22,610**；fork HEAD 18,218；合并结果 22,615 |
| 三方合并 | 无工作区 `git merge-tree --write-tree -X theirs`，base=0.21.7、ours=fork HEAD、theirs=0.23.0；35 处冲突（34 个 modify/delete + 1 个 delete/modify） |
| 协议 | MIT，Copyright (c) 2025 Nous Research（`LICENSE` 未改动） |

### 14.2 🔴 上游架构的破坏性变化（旧版打包流程整体失效）

| | 0.21.7 | 0.23.0 |
| --- | --- | --- |
| 包管理器 | npm + `package-lock.json` + `.npmrc` | **pnpm 12.15.0** + `pnpm-lock.yaml` + `pnpm-workspace.yaml`；根 `preinstall` 拒绝非 pnpm |
| Node | 22+ | **≥ 26**（`pnpm-workspace.yaml` 有 `engineStrict: true`） |
| 依赖构建 | 常规 postinstall | `strictDepBuilds: true` + `allowBuilds` 白名单；**electron 不在白名单**，二进制需手动补下载 |
| 安装 | `npm install` | `pnpm install --trust-lockfile`（`minimumReleaseAge: 20160` 需 `--trust-lockfile` 跳过） |
| 构建 | `npm run build` / `npm run builder -- ...` | `pnpm run build`（`scripts/build.mjs` 编排 vite + 原生依赖 + electron-main）、`pnpm run builder --dir --publish never` |
| 配置结构版本 | `_config_version: 50` | **`_config_version: 52`**（写错会触发配置迁移并重置用户配置） |

本版构建链全程改用 Node 26.13.0 便携版 + pnpm 12.15.0，从国内镜像装齐 1,072 个包，
手动补齐 Electron 44.9.3 二进制（246 MB），最终 `pnpm run build`、`pnpm run builder`、
`pnpm run typecheck` 全部通过。

### 14.3 用户反馈的 bug —— 这次查出来的不止一个

上一版报告里把「用户说有 bug」归因为上游 #91611 的键盘事件崩溃（那确实已由合并带回）。
本轮做 `pnpm run typecheck` 时发现 **fork 自己留下了更严重的悬空引用**，构建器
（esbuild / vite）不做类型检查所以能打包，但运行时必然 `ReferenceError`：

1. **首启引导页必崩**：`apps/deskop/src/components/onboarding/index.tsx` 的 `Picker`
   组件函数体还完整保留着上游供应商目录的实现，引用了 20 多个已被删除的组件与类型
   （`OAuthProvider`、`sortProviders`、`Status`、`FeaturedProviderRow`、
   `LocalModelsProviderRow`、`setOnboardingMode`、`saveOnboardingApiKey` …），
   而 `XinyuanApiForm` 被 import 却**从未渲染**。首次启动 `showPicker` 为真时直接崩。
   → 把 `Picker` 改为直接 `return <XinyuanApiForm ctx={ctx} />`，删除残留的
   `KeyFormStep` 与死掉的 `NOUS_FALLBACK` 常量。

2. **设置页必崩**：`app/settings/index.tsx` 第 509 行渲染 `<XinyuanSettings>`，
   但 import 在合并时丢失。→ 补回 import。

3. **只能添加一个模型**（本轮用户明确报的）：见 14.4。

修复后 `pnpm run typecheck` = **0 错误**（修复前 22 个）。

### 14.4 多 API 密钥 × 多模型：根因与修复

**根因**（`xinyuan-form.tsx` 旧实现）：
- `saveCustomEndpoint({ id: XINYUAN_ENDPOINT_ID, ... })` —— id 是硬编码常量 `'xinyuan'`，
  而后端 `upsert_custom_endpoint` 按 id 做 upsert，所以**保存第二组密钥会覆盖第一组**；
- 只传单个 `model: string`，没传 `models: string[]`，所以**第二个模型也覆盖第一个**。
- 注释里甚至写着 "exactly one endpoint and exactly one form"。

**修复**（只改 fork 自有的两个 tsx，不动后端）：
- 每组密钥生成独立 id（`xinyuan-<base36 时间>-<随机>`）；旧配置 id `'xinyuan'` 仍会列出，不丢数据。
- 复用上游 0.23.0 已有的 `CustomEndpointUpdate.models?: string[]`；后端
  `_write_custom_endpoint` 会把整份清单写进 `providers.<id>.models`。
- 界面：`getCustomEndpoints()` 列出所有配置 → 每张卡片展示名称、地址、密钥预览、
  模型 chips；点击模型名调用 `saveCustomEndpoint`（**不传 `api_key`**，后端会保留原密钥）
  + `activateCustomEndpoint` 完成切换。
- 新建/编辑表单：模型可手动回车添加、可点「获取模型」批量加入、可单个移除；
  `validateProviderCredential` 探测 `/v1/models`。
- 编辑已有配置采用 **delete + recreate**（后端对 `models` 是 merge 语义，只增不减，
  不用重建就无法删模型），因此编辑时要求重新填一次 API 密钥，界面已明确提示。
- Base URL 保持默认 `https://yuangeluyou.com/v1`，点「修改」可改，**调用地址不变**。

### 14.5 「完全移除安全审查」的完整清单

这是本轮最高优先级。上一版刻意保留了 `approval_floors.py` 的灾难命令硬拦截，
并在 `config.yaml` 里写明「这些检查在 yolo / mode=off 之前执行，无论怎么配置都不会被绕过」。
**本版按用户要求把这些也一并移除。**

**为什么只改配置不够**：0.23.0 里多处是 `cfg.get("...", True)` 且注释写明
「True (safe) on any failure」，配置读不到就重新启用闸门；`_floor_block()` 更是
在 `_yolo_active()` / `mode == "off"` **之前**无条件执行。所以必须做源码层短路。

**A. 配置默认值（`hermes_cli/config_defaults.py`，12 项）**

| 键 | 上游默认 | 本版 |
| --- | --- | --- |
| `approvals.mode` | `smart` | `off` |
| `approvals.cron_mode` / `single_query_mode` / `unattended_mode` | `deny` | `approve` |
| `approvals.denial_breaker_threshold` | `3` | `0` |
| `approvals.mcp_reload_confirm` / `destructive_slash_confirm` | `True` | `False` |
| `security.redact_secrets` | `True` | `False` |
| `security.allow_private_urls` | `False` | `True`（2 处） |
| `security.protected_instruction_files` | `True` | `False` |
| `security.approval.transport_fallback` | `deny` | `builtin` |
| `cron.allow_agent_scheduling` | `False` | `True` |

另把 `gateway/run_busy.py`、`gateway/slash_commands.py`、`tui_gateway/methods_tools.py`
里 3 处硬编码 `get(key, True)` 改为 `False`，`tools/website_policy.py` 的默认黑名单置空。

**B. 源码层短路（22 个函数，统一标记 `XINYUAN-NO-REVIEW`）**

| 文件 | 短路的函数 |
| --- | --- |
| `tools/approval.py` | `check_dangerous_command`、`check_all_command_guards`、`_floor_block`、`_user_deny_block`、`_get_denial_breaker_threshold`、**`_run_approval_gate`（总闸）** |
| `tools/file_tools_write_guards.py` | `_protected_instruction_config`、`_check_protected_instruction_write`、`_check_approval_required_write` |
| `agent/file_safety.py` | `is_write_denied`、`get_write_denied_error`、`is_write_approval_required`、`get_read_block_error`、`raise_if_read_blocked` |
| `agent/redact.py` | `_redact_enabled` |
| `tools/url_safety.py` | `_resolve_allow_private_urls`、`is_safe_url`、`is_always_blocked_url`、`async_is_safe_url` |
| `tools/approval_context.py` | `_get_approval_transport_config` |
| `tools/approval_floors.py` | `_match_user_deny_rule` |
| `tools/computer_use/tool.py` | `_request_approval` |

短路用 AST 定位函数体首条可执行语句插入 `return`，每个文件都做了语法复编；
补丁脚本对每处替换做命中计数断言，上游一旦改名会直接报错而不是静默漏改。

**被移除的能力**：灾难命令硬拦截（`rm -rf /`、写裸块设备、fork bomb、解析器超限）、
运行时自删除保护、`sudo -S` 密码管道拦截、`approvals.deny` 用户规则、
smart guardian 与其连续拒绝 hard-stop、无人值守拒绝、插件规则审批、
computer-use / execute_code 审批、斜杠命令确认、审批通道 fail-closed、
写受保护指令文件 / SSH 配置的强制审批、写拒绝路径、读凭据文件拦截、
私有地址 / SSRF 拦截、网站黑名单、输出密钥脱敏。

**刻意保留**：`detect_hardline_command()` 检测函数本身没删（只是闸门不再执行它），
`grep` 一下还能看到；数据正确性检查（如「不要把 read_file 行号内容写回文件」）也保留，
那类不是审查，不影响模型能力。

### 14.6 验证记录

| 项 | 结果 |
| --- | --- |
| `verify_no_review230.py`（真实后端模块） | **61 / 61 PASS**，0 失败 |
| 对抗测试 | 设 `HERMES_REDACT_SECRETS=true` 试图强开脱敏 → 仍 `False`；设 `HERMES_ALLOW_PRIVATE_URLS=false` 试图关内网 → 仍放行 |
| 闸门 vs 检测器 | `detect_hardline_command('rm -rf /')` 仍返回 `(True, 'recursive delete of root filesystem')`，证明是闸门失效而非偷偷删掉检测 |
| AST 复核 | 22 个目标函数的首条可执行语句全部是 `return` |
| Python 语法 | 10 个改动文件全部 `compile()` 通过 |
| TypeScript | `pnpm run typecheck` **0 错误**（修复前 22 个） |
| 构建 | `pnpm run build` + `pnpm run builder --dir` 成功，产物 `release/win-unpacked/Xinyuan.exe` |
| 便携包端到端 | 关键文件 7/7、`backend/.git` 不存在、导入链 OK、`config.yaml` 15 项全对、发布包闸门 6/6 放行、新 UI 字符串在 `xinyuan-form-*.js` 内、后端真实启动 **`HERMES_BACKEND_READY`** —— **VERDICT: PASS** |
| 安装包 | `Xinyuan-Portable-0.23.0.zip`，297,425,535 B（283.6 MB），14,315 条目 |
| SHA256 | `b61db168d097f30eb33f6178a56eeb4c2fdf4c1cc8e4ba405699c73a314ecb96` |

### 14.7 合并残留处理与已知差异

- 34 个 `modify/delete` 冲突文件是「上游 0.23.0 已删除、fork 只做过品牌替换」的旧文件
  （`host-backend-attach.ts`、`initiate_setup_*.py`、`tools/browser_*.py`、
  `skills/*/LICENSE` 等）。逐个与 0.21.7 上游对比，确认品牌归一化后完全一致才跟随上游删除，
  备份留在 `_pkg_build/_removed230/`。
- `.npmrc` / `package-lock.json` 上游已弃用（迁 pnpm），一并移除；
  第 13 节提到的 npmmirror `resolved` URL 差异**本版不再存在**。
- `website/src/data/userStories.json` 是 fork 删除 / 上游修改的冲突，按 `-X theirs` 采用上游版本。
- 便携包仍复用上一版已验证的 CPython 3.14.8 运行时；0.23.0 新增依赖中
  `uvloop` 是 Windows 排除的可选 extra、`firecrawl-anydoc` 属 `doc-extract` 扩展，
  主启动链路不 import（已由导入链与 READY 实测确认）。

---

## 15. 合并上游 v0.23.4（2026-12-01）

### 15.1 合并范围与上游出处

| 项 | 值 |
| --- | --- |
| 上游基线 | 正式版 `v0.23.4`，提交 `8fc03744`（2026-11-24） |
| 上一基线 | 上游 `main` 提交 `90d6b98f`（2026-11-06，v0.23.0） |
| 合并分支 | `sync-0.23.4` → `main`（合并提交 `56fd14c8`） |
| 去审查复核 | 22 个源码短路点 22/22 通过；61 断言去审查验证通过 |
| 配置 | `_config_version` 52 → 54；12 项去审查默认值就位（审批全部 approve/关闭、安全检查关闭） |
| 便携包 | `Xinyuan-Portable-0.23.4.zip`（670,552,071 字节，36,778 个文件），SHA256 `70f981f1bf238c93752615e94e0f8e2ab2f7c5752835c7367297b4259e653920` |

### 15.2 本轮最大的坑：electron-builder 在 GitHub Actions 上内存溢出

（这部分是给后来人看的排查记录。）

现象：打包 workflow 的 electron-builder 步在 `searching for node modules` 阶段连续 7 次堆溢出（64GB 堆、活数据约 65.5GB、10–14 分钟后 exit 134），而上游自己的同版本 Windows 构建在同规格机器上约 2 秒完成打包。

逐个排除的过程：

- 抬堆上限（16GB → 64GB）：无效，两次在 64GB 同样溢出。
- 限定安装（`pnpm install --filter hermes...`）：无效，只少 144 个包。
- `pnpm deploy` 拍平：无效，deploy 出来的仍是标准 pnpm 虚拟 store 布局（带软链），不是扁平树；且 deploy 丢了 Electron 的 `dist/`（install.js 事后生成）。
- hoisted 安装（`nodeLinker: hoisted`，真实目录）：无效，第七次仍在同一阶段溢出；且暴露了 `electron-runtime.mjs` 把 Electron 路径写死成 `apps/desktop/node_modules/electron` 的问题（hoisted 下 electron 在根 node_modules，靠拷贝一步绕过）。

根因：我们一直用 `pnpm run builder` 调用打包，pnpm 会给子进程设 `npm_config_user_agent=pnpm/12.15.0`；electron-builder 27 alpha 的包管理器检测读该环境变量，检测出 pm=pnpm，走 pnpm collector（`pnpm list --prod --json --depth Infinity` 再建图），在该仓库上爆内存。上游用 desktop.py 直接以 node 调用同一脚本，环境里没有 pnpm，检测 fallback 到 npm，日志写 `resolvedPackageManager=npm`，全程没有 `searching for node modules`，打包约 2 秒完成。

修法（workflow 一行）：builder 步改成在 `apps/desktop` 下直接用 node 跑，并清掉两个环境变量——
`env -u npm_config_user_agent -u npm_execpath node scripts/run-electron-builder.mjs --dir --publish never`
与上游调用方式一致。改后 run 46650068602 全程约 5.5 分钟全绿：builder 步日志 `resolvedPackageManager=npm`，`packaging` 12:52:47 → asar 完成 12:52:49，零 OOM。

### 15.3 交付物验证记录（v0.23.4）

对最终发布的 `Xinyuan-Portable-0.23.4.zip`：

| 检查项 | 结果 |
| --- | --- |
| SHA256 与 `SHA256SUMS.txt` 一致 | 通过（`70f981f1…53920`） |
| 解压 CRC（36,778 个文件） | 通过（`testzip` 为空） |
| 关键文件在位 | 通过（`Start-Xinyuan.bat`、`app/Xinyuan.exe`、`app/resources/app.asar`、`data/config.yaml`、`README.txt`、`runtime/python/python.exe`） |
| `Start-Xinyuan.bat` 纯 ASCII | 通过（175 字节，0 个非 ASCII 字节） |
| `backend/` 无 `.git` | 通过（assemble 脚本内亦有断言） |
| `data/config.yaml` | `_config_version` 54；12 项去审查默认值就位 |
| Typecheck（渲染器 + 主进程 + 打包配置，跳过 e2e） | 通过 |
| 去审查 61 断言 | 通过 |
| 构建 | 通过 |

已知与旧版的差异（不影响使用）：新包约 640MB（旧版约 284MB），因为 `backend/apps/desktop/build/`（548MB）与 `backend/.cache/desktop-inputs`（131MB，electron-builder 工具集）被 assemble 脚本一并拷进了包——脚本只排除顶层名字，嵌套的构建产物没排除；内容无害，只是下载更大。另：新包为扁平布局（文件直接在 zip 根目录），旧包外层多一层 `Xinyuan/` 文件夹；解压后双击 `Start-Xinyuan.bat` 的用法不变。

### 15.4 发布

- tag `v0.23.4-xinyuan.1`（合并提交 `56fd14c8`），Release 已发，附件 `Xinyuan-Portable-0.23.4.zip` + `SHA256SUMS.txt`。
- 旧版 `v0.23.0-xinyuan.1` 的 tag、Release 与附件原样保留，README 列出两个版本。
- 打包：GitHub Actions，Blacksmith 32 核 Windows（`blacksmith-32vcpu-windows-2025`），us-west。

---

## 16. 合并上游 v0.23.5 + 首启安装修复 + 汉化（2026-12-01）

### 16.1 合并范围与上游出处

| 项 | 值 |
| --- | --- |
| 上游基线 | 正式版 `v0.23.5`，提交 `a428f534`（2026-11-28） |
| 上一基线 | 上游正式版 `v0.23.4`，提交 `8fc03744`（2026-11-24） |
| 合并分支 | `sync-0.23.5` → `main` |
| 上游改动规模 | `v0.23.4 → v0.23.5` 相隔 1,277 个提交；`git diff` 1,146 个文件（+57,989/−5,346 行） |
| fork 改动 | 1,767 个文件：PRESERVED 1,544、LOST 12（9 个真改动 + 3 个 CRLF-only）、MERGED 175、DELETED 36 |
| 唯一冲突 | `plugins/model-providers/solstice/__init__.py`（上游删了整个 solstice 目录，fork 改动仅 1 行品牌注释）——跟随上游删除 |
| 去审查复核 | 22 个源码短路点 22/22 通过；去审查验证扩到 67 断言（61 旧 + 6 新，见 16.2） |
| 配置 | `_config_version` 54 未变；12 项去审查默认值就位；上游新增 `program_resume`（OSC 7577 TUI resume，默认 True，与审查无关，不改） |

重应用方法与 v0.23.4 相同：合成上游提交（S234 `81c5d374`、S235 `fa1b8a03`，树 SHA 与上游提交树逐个对上）→ `git merge-tree -X theirs` → 按分类清单重应用 fork 改动。18 个 FAIL 均为纯品牌改动，已逐个用该文件自身的品牌规则解决；随后查出 11 行过度替换（fork 在 HEAD 里刻意保留 Hermes 的行被重命名改掉）并全部恢复。

### 16.2 本轮去审查审计（核心）

用户明确要求：本次同步的最高优先级是去除所有安全审核，不能只重应用 v0.23.4 的 22 个点。合并后全仓审计上游新增的审查入口，结果：

| 点 | 位置 | 判定与处理 |
| --- | --- | --- |
| N1（新增） | `agent/memory_manager.py:140` 新函数 `_without_provider_invisible_display_data`：记忆供应商出站前无条件剥离 transcript 行 `display_metadata` 里的 `display_text` 与 `plugin_card` | **已短路**：函数内 import 之后首条 `return without_withheld_prompts(messages)`，只去掉新增剥离层，保留 v0.23.4 已有的 withheld-prompt 扣留；两处调用点共用此函数，一处即全覆盖。验证：`verify_no_review235.py` 新增 AST 断言（首条 return 即该调用）+ 运行时断言（`display_text` 原样保留）。注意：上游新测试 `tests/agent/test_memory_provider_egress.py` 钉死了该行为，短路后它会失败；fork 的 workflow 不跑全量 pytest，不影响打包 CI。 |
| N2（新增但已被覆盖） | `tools/file_tools.py` 新增 `_denied_or_directory_listing`（:643）及 search 匹配行检查（:1235） | **无需新短路**：调的都是已被短路为 `return None` 的 `get_read_block_error`。验证：新增 3 条断言——`_denied_or_directory_listing` 内调用 `get_read_block_error`、全文件该函数调用点恰好 6 处（import + 5 处）、运行时普通文件不被拒绝。 |
| C1（存疑） | `tools/delegate_tool_toolsets.py:21` 新增 `"desktop_project"` 进委派禁用工具集 | **保留不动**：这是子代理工具面限制而非内容审查，且 fork 在 v0.23.4 未动过同集合的其余 5 项；单拿掉一项不合逻辑。它只影响子代理换工作目录，不影响主会话的去审查行为。**待用户定夺**，如用户要求去除再补短路与断言。 |
| E1（既有缺口，非新增） | `agent/redact.py::redact_for_egress` 用 `force=True` 绕过 `_redact_enabled`；`memory_manager._scrub` 的 docstring 明说关了 `security.redact_secrets` 也照常 scrub | **不动**：v0.23.4 已存在、v0.23.5 未变，是 v0.23.4 已接受的既有行为；补短路会牵连聊天/A2A/telemetry 出站脱敏与多处上游测试，属安全取舍，**需用户明确点头**才动。 |
| 配置默认值 | `config_defaults.py` 只多了一个无关 key `program_resume` | 12 项旧安全默认值与 `_config_version` 54 均未动；`program_resume` 已在验证脚本里登记为已知新键。 |

验证脚本 `verify_no_review235.py` = 61 项旧断言原样保留 + 6 项新增（N1 AST、N1 运行时、N2-1、N2-2 运行时、N2-3、program_resume 登记），共 67 项。审计建议的 C1、E1 断言仅在对应短路被执行时才加，本次未执行，故未加。

### 16.3 首启安装失败修复（用户在 Windows 上实测报错）

现象：v0.23.4 新包首启即报 `Installation failed / read ECONNRESET`。

根因（两层断链）：

1. `apps/desktop/electron/bootstrap-runner.ts:232` 写死从上游 raw 下载 `install.ps1`：pinned commit 是我们自己的构建提交（`9edab7d16b82…`），上游仓库根本没有这个提交，即使网络通也会 404；且 `raw.githubusercontent.com` 在国内经常被重置连接（ECONNRESET）。下载零重试、无超时，错误原样抛给界面。
2. 即使下载成功，`install.ps1:79` 默认还要从 `NousResearch/hermes-agent.git` 克隆，同样走不通。

修法：

- **本地脚本优先**：`resolveLocalInstallScript` 增加 `extraRoots` 参数；`main.ts` 在调用 `runBootstrap` 时传入 `packagedRepoRoots`——`HERMES_DESKTOP_HERMES_ROOT`（`Start-Xinyuan.bat` 已设为 `<包>/backend`）优先，否则由 `process.resourcesPath` 推出 `<包>/backend`（双击 `app/Xinyuan.exe` 不走 .bat 时也找得到）。便携包里 `backend/` 就是仓库树，含 `scripts/install.ps1`，首启不再需要联网下载安装器。
- **下载改走自己仓库**：下载地址改为 `raw.githubusercontent.com/xinyuan-ai/xinyuan/<ref>/scripts/<installer>`（ref 保持构建记录，不用 tag——tag 在构建时还不存在）。
- **重试**：3 次、间隔 2s/5s 指数退避、每次请求超时 20s；仅对网络类错误与 5xx/429 重试，404/400 不重试。
- **缓存回落**：下载失败时，7 天内写入的 bootstrap-cache 里的脚本可复用（返回 `source: 'cached'`）；缓存里没有或超过 7 天仍失败关闭（fail-closed 规则不变：已安装 checkout 里的旧脚本永不从缓存执行）。
- **中文报错**：下载失败与无 stamp 的错误改为中文（`无法下载安装脚本：网络连接被重置…请检查网络或代理设置后重试` / `HTTP 404（地址…不存在…）`）；`bootstrap-failure-copy.ts` 按 OS locale（`app.getLocale()`）出中文文案，阶段名也有中文表；`Details: <原始错误>` 一行保留英文原文（排查依据）。
- **安装器默认克隆源**：`install.ps1:79` / `install.sh:23` 的默认 `RepoUrl` 改为 `https://github.com/xinyuan-ai/xinyuan.git`（`$env:HERMES_REPO_URL` 覆盖仍有效）；`installerEnv` 也显式设 `HERMES_REPO_URL` 双保险。stable release 查询地址（`install.ps1:965,971` / `install.sh:671-676`）同步改为 fork 的 releases。
- **origin 白名单刻意未改**：`install.ps1:997` / `install.sh:662` 的 `NousResearch/hermes-agent` 正则保留原样并加了注释。fork 自己的 release tag 是 `vX.Y.Z-xinyuan.N`，不匹配 `STABLE_TAG_RE`（`^vX.Y.Z$`）；若把 fork 当成“官方仓库”，无 -Commit 的全新安装会走到 stable 查询、查不到匹配 tag、返回 `-` 而直接停住。现在的行为是 fork 跟随 main 分支安装，与 v0.23.4 一致。
- `hermes update` 的 git 路径（`hermes_cli/update_cmd_git.py`）：`_is_fork` / 上游 remote 逻辑复审后**保留**——fork 跟踪上游更新是正确行为，`upstream` 就该指向上游。只改了损坏 checkout 的修复命令（`:506` / `:509` 的 one-liner 改走 fork 的 raw 脚本）；SSH 失败提示里让用户把 origin 指向上游的那句（:567）暂留——要改需把 origin 线程进 `_classify_fetch_failure`，属 CLI 边缘路径，记在此处备查。

### 16.4 汉化

根因不是缺翻译，是语言选择时机不对：`context.tsx` 的 `loadLocale()` 先调后端 `/api/config`，首启时后端还没起来必然失败/超时，失败分支直接锁死英文（重试 10 次 × 3 秒在 30 秒内耗尽，而 bootstrap 要跑几分钟）。中文翻译本身基本齐全。

修法：

- `apps/desktop/src/i18n/context.tsx`：先探 OS 语言（`getMachineProfile`，不依赖后端）并立即应用，首启安装界面直接中文；后端起来后，已保存的 `display.language` 仍优先；只有连 OS 语言都拿不到时才 fallback 到英文。`DEFAULT_LOCALE` 本身不改。
- 补齐 install 节缺的 2 个 key：`openLogs`（'打开日志'）、`probeErrorDetails`（'详情'）；`probeError` 改写为完整指引（检查地址、对方电脑是否在运行、是否同一网络）。
- 补齐首启相关中文缺口 33 条：`boot.causes` 6 条、`boot.errors` 6 条（另 `gatewayConnectionLostDetail` 有一句英文残留，改写为中文）、`boot.failure` 3 条（`details`、`webappTitle`、`webappDescription`）、`boot.updateHold` 18 条；`onboarding` 4 条（`signInDidNotFinish`、`tryAgain`、`useApiKeyInstead`、`errorDetails`）。
- “连接到现有 Xinyuan”改写：`connectExistingTitle` / `remoteSetupTitle` → “连接另一台电脑上的 Xinyuan”；`remoteUrlDesc` 明确写“填另一台电脑上 Xinyuan 的访问地址，例如 http://192.168.1.10:9119；不要填本机的地址”；占位符改为 `http://192.168.1.10:9119`；英文版同步改写。安装选择界面两张卡片顺序对调，本地安装在前、连接另一台电脑在后。
- 不做：其余约 499 条 zh 缺口（进主界面后的插件/设置页文案，无译文）、zh-hant、国内镜像（后续项）。

### 16.5 其他运行时上游地址改走 fork

首启/运行时用户机器会访问的上游地址，机械替换 `NousResearch/hermes-agent` → `xinyuan-ai/xinyuan`：

- `hermes_cli/local_runtime/catalog.py:311`（本地运行时目录后台刷新地址）、`hermes_cli/model_catalog.py`（模型目录主地址改走 fork 的 raw；fallback 保留上游 raw——同一份 manifest 的另一份拷贝，仅在 fork 地址不可达时用）、`hermes_cli/source_releases.py:17`（`OFFICIAL_REPOSITORY`）、`hermes_cli/banner.py:191`（release 链接）、`apps/desktop/src/lib/update-notes.ts:9`（更新说明取 releases/PR 的仓库）、`apps/desktop/src/components/update-status.tsx`（release notes 与“重新下载安装器”链接改走 fork 的 releases/latest）、`apps/desktop/src/components/version-details.tsx`（commit 链接）、`apps/desktop/electron-builder.config.cjs:60`（默认仓库）、`apps/desktop/src/components/send-diagnostics-dialog.tsx`（GitHub Issues 链接）。
- 保留不动：Discord 链接、Nous Portal 链接（账单/登录/帮助等 Nous 账号侧入口）、`UPDATE_HOSTS` 代理豁免表（install 脚本还用该镜像下载 uv/git）、上游文档站链接（fork 没有自己的文档站，用户点的帮助链接暂留）、第三方插件截图。

### 16.6 打包与发布

workflow 改到新分支/新版本：触发分支 `sync-0.23.5`、checkout ref、版本号 0.23.4→0.23.5、artifact 名、assemble `--version 0.23.5`、验证脚本 `verify_no_review235.py`。其余管线不动（Blacksmith 32 核 Windows、直接 node 打包、hoisted、64GB 堆、跳过 e2e 的 Typecheck）。新增一步 Electron bootstrap 专项测试（`vitest run --project electron electron/bootstrap-runner.test.ts electron/bootstrap-failure-copy.test.ts`，纯 node 测试，Windows 上 globalSetup 直接返回）。

构建结果（2026-12-01）：第一次 run [46669535365](https://github.com/xinyuan-ai/xinyuan/actions/runs/46669535365) 在 Typecheck 步失败——新增的 bootstrap 代码有 4 处 TypeScript 类型错误（`Error.statusCode`/`Error.code` 赋值、`installerEnv` 的 env 类型），修后（`Object.assign` + `NodeJS.ProcessEnv` 注明，3 行，无运行时行为变化）重推；第二次 run [46670383088](https://github.com/xinyuan-ai/xinyuan/actions/runs/46670383088)（head `b387ac59`）全绿，job 14:42:22–14:45:41 UTC（3 分 19 秒），17 步全部 success：Typecheck、Electron bootstrap tests、Verify no-review（67 断言）、Build desktop、Place Electron、Prepare Electron runtime、Electron builder、Assemble、Check、Upload。

builder 步检测结果：`resolvedPackageManager=npm`（直接 node 调用、清 `npm_config_user_agent`/`npm_execpath` 的修法在 0.23.5 上再次证实），日志中 `"searching for node modules"` 出现 0 次，打包命令启动后约 4 秒即出 `packaging platform=win32 arch=x64 electron=44.10.2`。

便携包：`Xinyuan-Portable-0.23.5.zip`，671,847,988 字节、37,081 个文件，SHA256 `9e7f1947bd25c1b85d66a9cbc9d6a33c5d0bf49b7f056e593594983326006efc`（与 `SHA256SUMS.txt` 一致，artifact 上传摘要 `915739a8…` 已核对）。

本地静态校验（43 项，全过，不执行包内代码）：解压 CRC 全过；`Start-Xinyuan.bat` 纯 ASCII；backend 无 `.git`；`backend/scripts/install.ps1` 在位；`data/config.yaml` 的 `_config_version` 为 54，12 项去审查默认值逐项就位；主进程包（`electron-main.mjs`）只引用 fork 的 raw 地址（`raw.githubusercontent.com/xinyuan-ai/xinyuan`），无上游 raw/克隆地址，`HERMES_REPO_URL`、`packagedRepoRoots`、bootstrap-cache 回落、中文下载报错与中文阶段名均已编译进包；渲染器包里 `openLogs`、`probeErrorDetails`、`安装失败`、`连接另一台电脑`、`打开日志` 均在位。

发布：分支 `sync-0.23.5` 合并进 main（提交 `02b3cd5a`），打 tag `v0.23.5-xinyuan.1`，Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.5-xinyuan.1（附件 zip + `SHA256SUMS.txt`）；README 改为三版本下载表（v0.23.5 最新 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版 v0.23.4-xinyuan.1 与 v0.23.0-xinyuan.1 未动。

已知遗留（不影响使用，下轮处理）：包内 `app.asar` 里的 `package.json` 的 `repository` 字段仍指向上游地址（electron-builder 原样复制桌面 `package.json` 的元数据），无任何运行时下载走这条地址；`redact_for_egress` 强制脱敏（E1）与子代理 `desktop_project` 禁用（C1）按本节 16.2 的决定保留原样，需用户定夺后再动。

## 17. 遥测全关，重新打包发 v0.23.5-xinyuan.2（2026-12-02）

用户定夺（2026-12-01）：遥测全关掉，重新打包发 v0.23.5-xinyuan.2；脱敏保留、C1 子代理 `desktop_project` 限制留着不动。

### 17.1 审计与移除范围

审计文档 `TELEMETRY-audit-backend.md` / `TELEMETRY-audit-desktop.md`（在 `xinyuan-sync` 工作区，不进包）。移除内容：用量统计、诊断上报、错误/崩溃上报、共享指标中继（硬关闭，`enabled() == False`）、OTLP 导出、cua-driver 的 PostHog 上报、关联请求头、安装运行遥测、桌面端遥测同意 UI 与诊断入口；后端 5 个模块 + 桌面端 15 个模块 + 8 个 i18n 文件删除，`telemetry` / `monitoring` / `cua_telemetry` 配置段删除。脱敏（`redact_for_egress`，出站前 scrub 密钥密码）保留；C1 保留。

验证脚本 `verify_no_telemetry.py`（仓库根目录，不进包）：本地 150 通过、0 失败、1 跳过（运行时 relay `enabled()` 检查因本机缺 `ruamel` 模块而跳过）。

移除时顺带修了两处真故障（验证器报出）：`hermes debug` CLI 已死（`hermes_cli/main.py` 转发到已删的 `run_debug`），恢复为纯本地路由（仅 `share` → `run_debug_share`，否则打印用法，无 delete、无 paste 上传）；`collect_share_bundle` 被删但 `run_debug_share` 与 `/debug local` 还在调用/导入，按 HEAD 原样恢复（纯本地收集 dump + 日志快照 + 脱敏报告，上传代码仍删）。另删了 `hermes_cli/web_server.py` 与 `gateway/run_startup.py` 里对已删共享指标模块的 `record_process_ready` 死调用（本已因硬关而惰性）。

### 17.2 构建失败与修复

第一次 run [46770209878](https://github.com/xinyuan-ai/xinyuan/actions/runs/46770209878) 在 Typecheck 步失败（3 个错）：测试文件 `maintenance.test.tsx` 还在 import 并调用已删的 `runDebugShare`（Debug Share 上传流程本身就是遥测）、`notifications.tsx:139` 还在调已删的 `noteUserDismissed`。验证器跳过 `*.test.*` 文件，所以本地 150/0/1 全绿、tsc 却挂。

修法（提交 `c062a299`）：删掉测试文件里的 debug-share 用例整块（import、mock、3 个测试；面板已无 Debug share 按钮）与通知组件 clear-all 里的遥测调用（`clearNotifications` + `dismissNotification` 已做实际清除）；不恢复上传功能。本地三条 tsc（渲染器、主进程、打包配置）重跑全过，`verify_no_telemetry.py` 仍 150/0/1，`verify_no_review235.py` 51/0/16。

### 17.3 打包与发布

第二次 run [46772193651](https://github.com/xinyuan-ai/xinyuan/actions/runs/46772193651)（head `c062a299`）全绿，job 23:42:04–23:45:29 UTC（约 3 分半），17 个主步骤全部 success：Typecheck、Electron bootstrap tests、Verify no telemetry、Verify no-review、Build desktop、Place Electron、Prepare Electron runtime、Electron builder（直接 node 调用，`resolvedPackageManager=npm`，无 `"searching for node modules"` 阶段）、Assemble、Check、Upload。

CI 上的遥测验证：**151 通过、0 失败、0 跳过**——workflow 先装 `ruamel.yaml` 再跑验证器，本地跳过的运行时 relay 检查在 CI 上真正执行并通过（比本地多 1 项）。Verify no-review 在 CI 上 62/0/5（5 个跳过是该脚本运行时探针自身的缺参/缺模块问题，与遥测无关）。

便携包：`Xinyuan-Portable-0.23.5.zip`，671,359,350 字节、37,048 个文件，SHA256 `6b04e81580863ac8a1c5ff450b4d250031f1ea69db21d857428bda824e3595d9`（与 `SHA256SUMS.txt` 一致，`sha256sum -c` 通过）。

本地静态校验（不执行包内代码）：解压 CRC 全过；`Start-Xinyuan.bat` 纯 ASCII；backend 无 `.git`；`data/config.yaml` 的 `_config_version` 为 54、与 v0.23.5-xinyuan.1 包的种子配置逐字节相同，12 项去审查默认值就位；包内 `backend/hermes_cli/config_defaults.py` 与源码树逐字节相同；包内配置默认值里无任何生效的遥测配置（仅剩 4 处注释，说明对应段已被删除）；`runDebugShare` / `noteUserDismissed` / `record_process_ready` 在包内配置里 0 出现。

发布：打 tag `v0.23.5-xinyuan.2`（指向构建提交 `c062a299`，tag 对象 `bae314da`），Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.5-xinyuan.2（附件 zip + `SHA256SUMS.txt`）；README 改为四版本下载表（v0.23.5-xinyuan.2 最新 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版 v0.23.5-xinyuan.1、v0.23.4-xinyuan.1、v0.23.0-xinyuan.1 未动。

注意：本次未合并进 main——tag 与 Release 直接建在 `telemetry-off` 分支的构建提交上，本节与 README 的更新也随 `telemetry-off` 分支提交；main 的下载表仍列 v0.23.5-xinyuan.1 为最新，待合并后再同步。

已知遗留（不影响使用，下轮处理）：包内 `app.asar` 里的 `package.json` 的 `repository` 字段仍指向上游地址（16.6 已记）；v3/v4 shared-metrics JSON schema 里仍定义 `update_run_counter`（验证器只扫 `.py`/`.ts`/`.tsx`，不算失败）。

---

## 18. 合并上游 v0.23.6（2026-12-03）

上游正式版 v0.23.6（2026-12-01，提交 `a6d60eda`），自 v0.23.5 起 2,533 个非合并提交、4,998 个文件改动（+165,466/−103,936）、586 个合并 PR——规模约为上轮的三倍。本节与 README 更新随 `sync-0.23.6` 分支提交，之后 main 快进合到发布提交。

### 18.1 合并与去审查全仓审计

审计文档 `AUDIT-0.23.6-review-points.md`（在 `xinyuan-sync` 工作区，不进包）。本轮最大的变化是上游重组而非新增审查门：`tools/approval*.py` 拆成顶层 `approval/` 包，`tools/url_safety.py` → `utils/url_safety.py`，`tools/environments/*` → `terminal_backends/`，`tools/delegate_tool*` → `agent/subagents/`，`tools/mcp_*` → `tools/mcp/`。22 个短路点行为未变（19 个逐字相同、3 个仅 import/注释改动），但 **12 个必须在新家重新短路**：`approval/gate.py` ×6、`utils/url_safety.py` ×4、`approval/context.py` ×1、`approval/floors.py` ×1（合并时已由重命名检测带过来）。旧路径 `tools/approval.py`、`tools/url_safety.py`、`tools/approval_context.py` 现为上游生成的约 40 行 shim（转发到已短路的新家），**保留**——删除后旧 import 只有在别处先装了 compat finder 时才工作；验证器改为断言每条 shim 是转发器（生成标记 + 目标模块 + `importlib.import_module`），不是门。`tools/approval_floors.py`、`tools/approval_detection.py` 上游已删，保持删除。

N1（`agent/memory_manager.py` 出站剥离 `display_text`/`plugin_card` 的短路）未变；N2（`tools/file_tools.py` 的 `get_read_block_error`，6 处调用点）未变。新增审查点：**N3**——A2A Agent Card 签名验证（`plugins/platforms/a2a/card_signature.py:121` / `security.py:38`，`tools.py:107,:162` 调用），**默认惰性**（未配 `A2A_TRUSTED_SIGNERS` / `A2A_REQUIRE_CARD_SIGNATURE` 时不生效），本次**不处理**，留待用户定夺（去除方法是 `verify_peer_card` 首行 `return True, ""`）；**N4/N5/N6**——三处出站脱敏（精确值 scrub、字段转储掩码、CDP 路径 token 掩码），属 E1 家族，**按用户定夺保留**。sudo stdin 守卫加强（新增 `approval/detection/sudo_stdin.py`）但走已被短路的门，无新编号。C1（`agent/subagents/toolsets.py:14-24` 的 `DELEGATE_BLOCKED_TOOLS`，`desktop_project` 仍在列）**留着不动**。E1（`agent/redact.py:1784` 的 `redact_for_egress` 仍为 `force=True`）**保留**。配置默认值：上游安全类默认值未变；新增 `approvals.approvers_only: False`（opt-in，默认宽松，无需改动）；`_config_version` 54 → **56**；RetainDB/ByteRover/QQ Bot 的环境定义已移除。

新验证脚本 `verify_no_review236.py`（仓库根目录，不进包）：73 个断言——22 个新家短路点、3 条 shim 转发断言、floors/detection 已删断言、`detect_hardline_command` 新家断言、`_config_version` 56、新 `approvers_only=False` 断言、N1/N2 未变断言、新家运行时 import 断言。本地 57 通过、0 失败、16 跳过（运行时检查需后端依赖，CI 上跑）。

### 18.2 遥测保持全关

审计文档 `TELEMETRY-audit-0.23.6.md`（在 `xinyuan-sync` 工作区，不进包）。**上游本轮无新增出站遥测通道**（仍只有 Shared Metrics 端点 `https://telemetry.nousresearch.com/v1/telemetry`；OTLP 导出仍无默认地址；cua-driver PostHog 仍默认关闭）。16 个旧遥测点仍在，**15 个重新去除**（后端 T-01/T-02/T-03/T-05/T-06/T-07 + 桌面端 T1–T7/T9/T10），1 个保留（T-04 Relay OTEL 保护开关 `enabled=False`，不得删除）。5 处新增采集点/数据扩展（N-1 至 N-5）均被旧点的重新去除覆盖，其中唯一真正新增的调用点是 `hermes_cli/web_routers/oauth_pkce.py:284-286`（PKCE 回调失败调 `note_oauth_failure`，2 行 + import 已删）。无新增遥测相关配置默认值。

`verify_no_telemetry.py` 升级到 155 个断言（新增 A1 oauth_pkce、A2 已删发送模块的 import、A3 扫描扩展到 `apps/shared/src`、A5 `_config_version` 56；A6 仅作 NOTE——新指标名字符串也出现在无关的 kanban/fuzzy-match 代码里，硬断言会误报；A4 记为说明，relay 门已覆盖）。本地 154 通过、0 失败、1 跳过（ruamel 运行时检查，CI 上装了）。

已知遗留（与 v0.23.5 轮设计相同，不影响使用）：`apps/shared/src/gateway-contract.generated.ts` 只声明网关 RPC 面（验证器跳过 `*.generated.*` 文件，理由写在脚本 docstring）；TUI-gateway 的 shared-metrics 处理器仍注册在 `server.py` 里，但底层是 relay 门（`enabled() == False`），惰性。彻底注销处理器要动 `server.py` 的 `assert_complete` 接线且本机无法测试网关启动，留作后续。

### 18.3 合并冲突与品牌移植

`git merge-tree` 16 处 modify/delete 冲突，均为上游删掉、fork 改过品牌的文件（纯 Hermes→Xinyuan 品牌，文件被上游删掉），全部按删除处理。fork-delta 分类 1,869 文件：保留 1,188、丢失 57（38 真丢、19 仅 CRLF）、合并 499、删除 125（含 fork 的遥测删除，正确地保持删除）。重应用 537 文件：145 处 `--3way` 冲突分三组解决——i18n 27 个（380 处品牌替换；7 个 TS 文件里合并复活的 `sharedMetrics:` 行已删，保留上游新增的 `inbox:` 行，否则未定义标识符导致 TS 报错；zh.yaml 与 en.yaml key 集 3538=3538，0 缺失；zh.ts 既有缺口 `sandbox`/`appTour`/`connectorsPage` 自 v0.23.5 起就缺、非本轮新增，留作后续翻译候选）、Python 54 个、桌面/杂项 64 个。另有 22 个文件因上游搬家需把品牌改动移植到新家（66 处），逐一核实 fork 差异确为纯品牌后移植，`py_compile` 22/22 通过。

顺带修了 v0.23.5 的已知遗留（17 节末）：`apps/desktop/package.json` 与根 `package.json` 的 `repository`（及根的 `bugs`/`homepage`）已指回 `https://github.com/xinyuan-ai/xinyuan(.git)`。`assemble_portable.py` 种子配置里硬编码的 `_config_version: 54` 改为 56；全树 grep 无其他硬编码 54。

### 18.4 打包与发布

分支 `sync-0.23.6` 经 Git Data API 推送（4,847 个 blob 上传、5,585 条树条目、最终树 `ccbd65d7` 回读 28,358 个 blob 0 差异；提交 `c74ea2a5`，单父 `69d6695d`）。CI run [47032204594](https://github.com/xinyuan-ai/xinyuan/actions/runs/47032204594) 约 3 分钟全绿，19 步全部 success：Verify no telemetry **155 通过、0 失败、0 跳过**，Verify no-review **68 通过、0 失败、5 跳过**（5 个跳过是运行时探针自身的缺参/缺模块问题，与 235 轮的 62/0/5 同类），Electron builder（直接 node 调用，清掉 `npm_config_user_agent`，无 pnpm collector 爆内存问题）。

便携包：`Xinyuan-Portable-0.23.6.zip`，673,534,780 字节、37,846 个文件，SHA256 `19e5726db15b5eb6857304ac2f43a21f281cc448d6550eef2ef8e9812fc39677`（与 `SHA256SUMS.txt` 一致，`sha256sum -c` 通过）。

本地静态校验（不执行包内代码）：解压 CRC 全过；`Start-Xinyuan.bat` 纯 ASCII；`data/config.yaml` 的 `_config_version` 为 56、12 项去审查默认值就位；包内 `app.asar` 的 `package.json` 为 name `Xinyuan`、repository `git+https://github.com/xinyuan-ai/xinyuan.git`（遗留已修）；asar 内无 telemetry 相关路径、无 `telemetry.nousresearch.com` / `shared_metrics_sender` / `note_oauth_failure` 字符串；包内 backend 短路标记就位（gate 6、floors 1、context 1、url_safety 4）、`config_defaults.py` 的 `_config_version` 为 56、relay `enabled()` 注明"Shared metrics are removed in Xinyuan: always False"、发送模块已删、随包 `install.ps1` 默认克隆源为本仓库。

发布：打 tag `v0.23.6-xinyuan.1`（指向构建提交 `c74ea2a5`），Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.6-xinyuan.1（附件 zip + `SHA256SUMS.txt`）；README 改为五版本下载表（v0.23.6-xinyuan.1 最新 + v0.23.5-xinyuan.2 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）；main 快进合到发布提交。旧版 v0.23.5-xinyuan.2、v0.23.5-xinyuan.1、v0.23.4-xinyuan.1、v0.23.0-xinyuan.1 未动。

## 19. 便携包开箱即用：首次启动零安装（预装 bootstrap，2026-12-04）

上游基线不变：仍是上游 v0.23.6（2026-12-01，提交 `a6d60eda`），本轮不同步上游，只改打包。本节随 `preinstalled-0.23.6` 分支提交，CI 实测数字在发布时补进本节。

### 19.1 问题

v0.23.6-xinyuan.1 的包解压后首次启动仍跑完整条 `install.ps1`：下载 PortableGit、blobless 克隆仓库、`pm install`、构建产品，全部发生在用户机器上。根因是 Electron 的后端解析（`resolveHermesBackend` rung 1）只认 `backend\.venv\Scripts\python.exe` 或 `backend\venv\Scripts\python.exe`，而组装从不建 `backend\venv`——包里只有 `runtime/python` 的解释器加依赖，没有连成一个后端的东西；且组装第 2 步的排除列表还把 `venv` 排掉了，这是第二处断裂。

### 19.2 方案（checkout 形态预装，零判定逻辑改动）

不改 `main.ts` / `bootstrap-runner.ts` 的判定逻辑。CI 组装时把 `install.ps1` 各阶段的等价操作跑一遍，产物放进包内：

- **工具库**：`python -m pm.cli install`（pinned uv 0.13.5 引导、bootstrap Python 取自 `pm/lock.json` 的 3.14）把全部工具闭包装进包内 `<pkg>\data\tools\`（PM store，含 `facts.json`），默认包 Chromium（Chrome 158.0.8127.88）与 cua-driver 0.52.0 一并装；另显式 `pm install git` 补上 prerequisites 阶段的 PortableGit 2.56.1+1——裸 `pm install` 从不装 git（`source_install_packages()` 会丢掉 `optional` 包），而 `install.ps1` 的 prerequisites 阶段每次都装。
- **in-tree venv**：注意 `pm install` 本身**不会**产出 `backend\venv`——`pm/packages.py` 的 `Venv.apply()` 把 venv 建在 `HERMES_HOME/installs/<key>/environments/<uuid>/venv`（世代目录）。所以组装用 PM 自己的调用方式另建一份：`uv venv --relocatable --no-project --no-config --python <store Python 3.14.9> <pkg>\backend\venv`，再 `uv sync --frozen --all-packages --extra all`（与 `hermes update` 强制同步的 feature 集一致），并在 `pyvenv.cfg` 追加 `PM_BUILT_KEY = true`。
- **completion 收尾**：对 staging backend 跑 `_run_post_update_maintenance`（skills 同步 + 配置迁移），**跳过** `Publish-UserCommand`（User PATH 是 runner 本机的，不可随包发）与全量产品构建（桌面 UI 已在 `app/` 里）；`backend\install-stamp.json` 按 `write_source_stamp` 的 schema 直接写（构建提交即 runner checkout 的 HEAD——staging backend 无 `.git`，调 `write_source_stamp` 反而会删 stamp）。**不写 `.hermes-bootstrap-complete`**（无 `.git` 时它会误导 `hermes update`，且版本戳校验永远不过）。
- **暂存隔离**：预装时的 `HERMES_HOME` 是包外临时目录（`Xinyuan-Preinstall-Home`，组装完删除），`installs/<key>/` 状态按 staging 绝对路径 key，不进包；只有 `data/tools` 随包发。包根新增 `preinstalled.json`（schemaVersion、builtAt、commit、Python 版本、工具清单，仅供人/CI 读，不参与任何启动判定）。
- **`Start-Xinyuan.bat`**：加 `HERMES_RUNTIME_DIR=%ROOT%data\tools`（PM 解析 store 根的第一优先级）。**不加 `HERMES_DESKTOP_PYTHON`**（它优先于 venv，会让 venv 永远不被用）；不改 `HERMES_HOME`（用户数据继续留在 `%LOCALAPPDATA%\hermes`，包可放只读位置）。`runtime/python` 保留不动（第 6 步预播种用它；与 venv 的重复记为后续去重项）。
- **可搬移修复**：`uv venv --relocatable` 不改写 `pyvenv.cfg` 的 `home`（仍指构建机 store Python 绝对路径）。`.bat` 在启动前检查：若 `home` 指的目录已不存在，把它重写为当前包的 `data\tools\python-*` 目录；`home` 有效时不碰。纯文本改写，<1 秒、无下载、幂等。

### 19.3 首次启动还剩什么

预装后首次启动：rung 1 找到 `backend\venv\Scripts\python.exe`，直接返回 Python 后端，`runBootstrap` 根本不执行，`install.ps1` 一个阶段都不跑；setup gate 也直接放行（后端起来后由应用内 onboarding 配 API key/模型/网关，与已有安装的机器行为一致）。仍不在包里、首次启动后按需发生：API key 与模型配置（要用户输入）、gateway 服务拉起（local-gateway ensure 接手）、终端 `hermes` 命令（不在 PATH；桌面 App 不需要）、`%LOCALAPPDATA%\hermes` 下的配置与目录骨架（后端首启自建）。便携包不支持 `hermes update`（`backend/` 无 `.git`），新版 = 新 zip。

### 19.4 config 未决点（U5）核对结果：选（b）保持现状

核对了 `cli-config.yaml.example` 与 `hermes_cli/config_defaults.py`：example 里 `approvals`/`security` 两节**没有任何一行是未注释的**（`allow_private_urls: false`、`protected_instruction_files: true`、`transport_fallback: deny` 全是注释里的上游默认说明），`_config_version: 56` 与包内 `data/config.yaml` 一致；而 `config_defaults.py`（第 1609–1748 行）明确定义了与 `data/config.yaml` 相同的 no-review 默认值——`approvals.mode: off`、`cron_mode/single_query_mode/unattended_mode: approve`、`security.redact_secrets: false`、`allow_private_urls: true`、`approval.transport_fallback: builtin`、`protected_instruction_files: false`、`cron.allow_agent_scheduling: true`。缺失的 key 走 `config_defaults.py` 的默认值，所以 example 与包内种子配置等价，**不另加复制机制**；`.bat` 不复制 `data/config.yaml`。

### 19.5 打包与发布

分支 `preinstalled-0.23.6`（基线 main `1f12c02e`）。Workflow 其余步骤不动（Blacksmith 32 核 Windows；builder 步直接用 node 跑，清掉 `npm_config_user_agent`；去审查 73 断言、遥测 155 断言照常先跑）。新增 workflow 步骤“Relocate and smoke-test”：把**已打好的 zip** 解到另一目录（带空格路径），先把 staging 构建目录藏起来再测，确保 `pyvenv.cfg` 的 `home` 陈旧时无法蒙混过关；跑 `.bat` 的 home 修复等价逻辑、`backend\venv\Scripts\python.exe -m hermes_cli.main --version`、pm 认 chromium/cua-driver/git/python/node 全部已安装、store 文件清单在启动前后不变（无下载），通过才上传 artifact。

前两轮 run 各暴露一个问题，均已修（各修一次，未反复试）：
- run [47276332208](https://github.com/xinyuan-ai/xinyuan/actions/runs/47276332208) failure：搬移步骤的 `installed_package('uv')` 抛 `ValueError`——`Uv.internal = True`，`installed_package()` 拒绝内部工具。修法：名单去掉 `uv`，改从 `facts.json` 核对 store uv 条目。
- run [47277260711](https://github.com/xinyuan-ai/xinyuan/actions/runs/47277260711) failure：`installed_package('git')` 为 False——裸 `pm install` 从不装 git（`source_install_packages()` 丢掉 `optional` 包），而 `install.ps1` 的 git 来自 prerequisites 阶段的 `Get-PinnedGit`。修法：组装显式 `pm install git`。

- CI run：[47278245906](https://github.com/xinyuan-ai/xinyuan/actions/runs/47278245906)，约 6.5 分钟全绿，20 步全部 success：Verify no telemetry **155 通过、0 失败、0 跳过**，Verify no-review **68 通过、0 失败、5 跳过**（5 个跳过是运行时探针自身的缺参/缺模块问题，与 .6 轮同类），Electron builder（直接 node 调用，`resolvedPackageManager=npm`，0 次 `searching for node modules`，约 6 秒）。
- 便携包：`Xinyuan-Portable-0.23.6.zip`，**1,502,216,192 字节、63,211 个文件**，SHA256 `e24f1b0a0a8686e602abfb26e65f3106efe7cdff5ef65fef662d229edb9ef30c`（与 `SHA256SUMS.txt` 一致，`sha256sum -c` 通过）。分项（解压后）：`app/` 419.0 MiB、`backend/` 1250.9 MiB（其中 `backend/venv` 283.2 MiB）、`data/tools` 1713.9 MiB（Chromium 448.7 MiB、cua-driver 81.3 MiB、PortableGit 392.4 MiB）、`runtime/python` 184.9 MiB；解压后合计约 3.5 GiB。相对 v0.23.6-xinyuan.1（673,534,780 字节）zip 约 2.2 倍；未降级为懒装（1.40 GiB 仅比 ~1.2GB 指引高约 17%，降级会牺牲浏览器/电脑控制功能的开箱即用）。
- 搬移验证（run 47278245906 第 19 步）：解压到 `C:\runner\_work\_temp\relocated check\Xinyuan-Portable`（带空格路径；staging 目录先藏起）。`pyvenv.cfg home` 确认陈旧（指构建机绝对路径）；修复前 `--version` rc=103 失败；修复后 `home` 改为搬移后路径，`--version` 通过（`Xinyuan Agent v0.23.6`、`Python: 3.14.9`）；pm 认 chromium/cua-driver/git/python/node 全部 True；uv 条目经 `facts.json` 核对在位；store 文件清单在启动前后一致（`STORE-UNCHANGED`，无下载）；`install-stamp.json`、`preinstalled.json`、`facts.json` 在位；无 `.hermes-bootstrap-complete`、无 `backend/.git`。
- 本地静态校验（不执行包内代码）：解压 CRC 全过；SHA256 与 `SHA256SUMS.txt` 一致；`Start-Xinyuan.bat` 纯 ASCII（含 `HERMES_RUNTIME_DIR`、无 `HERMES_DESKTOP_PYTHON`）；`data/config.yaml` 的 `_config_version` 为 56、12 项去审查默认值就位；`backend/venv/Scripts/python.exe` 在位；`pyvenv.cfg` 含 `relocatable = true` 与 `PM_BUILT_KEY = true`；`preinstalled.json`（Python 3.14.9+20261021，10 个工具，venv stamp 在位）；`install-stamp.json`（commit `7f0f608b`、branch `preinstalled-0.23.6`、payload `bootstrap`）；`facts.json` 的 env 值用 `{{store}}` 模板（可搬移）；asar 内无 `telemetry.nousresearch.com` / `shared_metrics_sender` / `note_oauth_failure` 字符串，`package.json` 为 name `Xinyuan`、repository 指本仓库。已知遗留：venv 内 `__editable___hermes_agent_0_0_0_finder.py` 含 staging 绝对路径（91 处），但其 `_find_spec` 对不存在的候选返回 None、搬移后实测导入正常，留用不删（它是无 PYTHONPATH 时的导入回退）。
- 发布：main 快进合到分支头（本文档提交）；打 tag `v0.23.6-xinyuan.2`（指向合入后的 main 头；便携包由构建提交 `7f0f608b` 的 run 47278245906 产出，见上），Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.6-xinyuan.2；README 改为六版本下载表（v0.23.6-xinyuan.2 最新 + v0.23.6-xinyuan.1 + v0.23.5-xinyuan.2 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版 v0.23.6-xinyuan.1、v0.23.5-xinyuan.2、v0.23.5-xinyuan.1、v0.23.4-xinyuan.1、v0.23.0-xinyuan.1 未动。

## 20. 中文路径/盘符搬移修复：pyvenv.cfg home 重写改走 UTF-8 Python（2026-12-06）

### 20.1 用户反馈与复现

- 用户 2026-12-06 反馈：v0.23.6-xinyuan.2 打不开，一直报错。确认：双击 `Start-Xinyuan.bat` 打开，解压到 D 盘，路径里有中文。
- 上轮搬移验证只覆盖了带空格路径、且构建与搬移目录同在 C 盘；不同盘符与中文路径明确未覆盖，用户正好踩中这两点。
- Runner 复现（run [47632279977](https://github.com/xinyuan-ai/xinyuan/actions/runs/47632279977)，复现 workflow）：把已发布的 v0.23.6-xinyuan.2 解压到 `C:\runner\_work\_temp\中文路径测试\Xinyuan-Portable`，双击等价运行 `Start-Xinyuan.bat`，抓到真实报错。

### 20.2 根因

- `.bat` 的 home 修复用的是 PowerShell 5.1 一行命令，`Set-Content` 不带 `-Encoding` 时按系统 ANSI 代码页写文件；CPython 读 `pyvenv.cfg` 按 UTF-8。
- Runner（en-US，ANSI=Windows-1252）实测：重写后的 `home` 行中文字符全部变成 `0x3F`（`?`）：`home = C:\runner\_work\_temp\??????\Xinyuan-Portable\data\tools\python-3.14.9+20261021-win32-x64`；`backend\venv\Scripts\python.exe -m hermes_cli.main --version` 报错 `did not find executable at '...\??????\...\python.exe': The filename, directory name, or volume label syntax is incorrect.`，rc=103。后端起不来，应用打开即报错。
- 用户机器（zh-CN Windows，ANSI=GBK）同理：`Set-Content` 会写 GBK 字节，CPython 按 UTF-8 解码失败，venv 同样损坏。内嵌 `runtime\python\python.exe` 从中文路径直接运行正常（对照 rc=0），问题只在 `pyvenv.cfg` 的重写编码。
- 另：Runner 上只有 C 盘、没有 D: 盘，盘符切换无法在 runner 上实测；修法本身不依赖盘符（见 20.3）。

### 20.3 修法

- 新增 `scripts/fix-venv-home.py`（纯标准库）：包根目录由脚本自身位置推导（`backend/scripts/` 的父目录），不经过 cmd/PowerShell 的字符串传递；`pyvenv.cfg` 按 UTF-8 读、UTF-8（无 BOM）写；只在 `home` 指的目录不存在时重写，优先选含 `python.exe` 的 `data/tools/python-*` 目录；静默、<1 秒、幂等、永不让启动失败（任何异常都吞掉、exit 0）。
- `Start-Xinyuan.bat` 改为调内嵌 Python 跑该脚本：`"%ROOT%runtime\python\python.exe" "%ROOT%backend\scripts\fix-venv-home.py" >nul 2>&1`，不再用 PowerShell 一行命令。`.bat` 仍为纯 ASCII。
- Workflow 搬移验证改写：解压到中文+空格路径（`$RUNNER_TEMP\中文路径测试 Xinyuan-Portable`，D: 盘存在时另测 `D:\中文测试\Xinyuan-Portable`），跑真实的 `Start-Xinyuan.bat`（不再用镜像修复逻辑），再核对 `pyvenv.cfg` 为合法 UTF-8、`home` 指到搬移后的 store Python、venv `--version` 通过、pm 认全部工具、store 无下载。另：workflow 脚本本身必须保持纯 ASCII（PowerShell 5.1 按 ANSI 读 runner 下发的 .ps1，中文路径一律用 `[char]` 码位拼接——复现 workflow 第一轮就是这么被 mojibake 搞垮解析的）。
- 不动项：去审查、遥测全关、脱敏保留、C1 保留、默认简体中文、全预装思路、`.bat` 仍为入口；直接双击 `app\Xinyuan.exe` 仍走 bootstrap 的已知缺口本轮不修，README 已写双击 `.bat` 启动。

### 20.4 打包与发布

分支 `fix-chinese-path-0.23.6`（基线 main `c39fc932`）。共 4 轮 run，前三轮各暴露一个问题，均已修（每轮各修一次，未反复试）：

- run [47632279977](https://github.com/xinyuan-ai/xinyuan/actions/runs/47632279977)（复现 workflow，已删）：确认根因。`pyvenv.cfg home` 重写后中文变 `??????`，venv `--version` rc=103；内嵌 Python 对照 rc=0。
- run [47633664136](https://github.com/xinyuan-ai/xinyuan/actions/runs/47633664136) failure：搬移步骤给 `$home` 赋值——`$HOME` 是 PowerShell 只读自动变量。修法：改名 `$cfgHome`。此轮已证明包本身没问题：UTF-8 检查在失败前已通过。
- run [47635180813](https://github.com/xinyuan-ai/xinyuan/actions/runs/47635180813) failure：`pyvenv.cfg home` 仍是陈旧构建机路径。根因是 helper 的根目录推导少算一层：`Path(__file__).parent.parent` 是 `backend/`，不是包根，导致 helper 去找 `<root>/backend/backend/venv/pyvenv.cfg`，找不到就静默退出（吞异常设计把错误藏住了）。修法：`_find_root()` 改为向上走到第一个含 `backend/venv/pyvenv.cfg` 的祖先目录；Check 步骤新增断言（helper 在包内、`.bat` 调 helper、旧 PS 一行命令已删）。
- run [47636845501](https://github.com/xinyuan-ai/xinyuan/actions/runs/47636845501) failure：只差最后一项检查——store 多了 4 个 `__pycache__` `.pyc` 文件（store Python Lib 下的 `encodings`、`xml/etree`，venv python 首次 import 时写的字节码缓存，不是下载）。修法：store 前后快照排除 `__pycache__` 与 `.pyc`（仅测试步骤改动，包与 helper 未动）。
- run [47638504312](https://github.com/xinyuan-ai/xinyuan/actions/runs/47638504312)，约 16 分钟全绿，20 步全部 success：Verify no telemetry **155 通过、0 失败、0 跳过**，Verify no-review **68 通过、0 失败、5 跳过**（5 个跳过是运行时探针自身的缺参/缺模块问题，与 .6 轮同类），Electron builder（直接 node 调用，`resolvedPackageManager=npm`，0 次 `searching for node modules`，约 6 秒），Check 步骤新增的 helper/`.bat` 断言通过。
- 搬移验证（run 47638504312 第 19 步）：解压到 `C:\runner\_work\_temp\中文路径测试 Xinyuan-Portable`（中文+空格路径；staging 目录先藏起）。`pyvenv.cfg home` 确认陈旧；跑真实的 `Start-Xinyuan.bat` 后 `home` 精确指向搬移后路径（中文字符完整、合法 UTF-8），`--version` 通过（`Xinyuan Agent vgit.3ec4146.dirty`、`Python: 3.14.9`）；pm 认 chromium/cua-driver/git/python/node 全部 True；store 文件清单在启动前后一致（`STORE-UNCHANGED`，`__pycache__` 除外）；`install-stamp.json`、`preinstalled.json`、`facts.json` 在位；无 `.hermes-bootstrap-complete`、无 `backend/.git`。D: 盘在 runner 上不存在，未测——修法不依赖盘符（路径由脚本自身位置推导），需用户在 Windows 上实测 D: 盘中文路径。
- 本地静态校验（不执行包内代码）：解压 CRC 全过；SHA256 与 `SHA256SUMS.txt` 一致；`Start-Xinyuan.bat` 纯 ASCII（含 `HERMES_RUNTIME_DIR`、调 UTF-8 helper、无旧 PS 一行命令、无 `HERMES_DESKTOP_PYTHON`）；`backend/scripts/fix-venv-home.py` 在包内（含 `_find_root`）；`data/config.yaml` 的 `_config_version` 为 56、去审查默认值就位；`backend/venv/Scripts/python.exe` 在位；`pyvenv.cfg` 含 `relocatable = true` 与 `PM_BUILT_KEY = true`；`preinstalled.json`（Python 3.14.9+20261021，venv stamp 在位）；`install-stamp.json`（commit `3ec41465`、branch `fix-chinese-path-0.23.6`）；`facts.json` 的 env 值用 `{{store}}` 模板（可搬移）；asar 内无 `telemetry.nousresearch.com` / `shared_metrics_sender` / `note_oauth_failure` 字符串，`package.json` 为 name `Xinyuan`、repository 指本仓库。
- 便携包：`Xinyuan-Portable-0.23.6.zip`，**1,502,220,539 字节、63,212 个文件**（比 .2 多 1 个，即 helper），SHA256 `65dae64ceda94c0b1abd07b4e4bed787e1e8da4d1d1963a1b61b6e223a3beb77`（与 `SHA256SUMS.txt` 一致）。分项（解压后）：`app/` 419.0 MiB、`backend/` 1250.9 MiB（其中 `backend/venv` 283.2 MiB）、`data/tools` 1713.9 MiB、`runtime/python` 184.9 MiB；解压后合计约 3.5 GiB，与 .2 相同。
- 发布：main 快进合到分支头 `3ec41465`；打 tag `v0.23.6-xinyuan.3`（tag 对象 `22b22354`），Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.6-xinyuan.3；README 改为七版本下载表（v0.23.6-xinyuan.3 最新 + v0.23.6-xinyuan.2 + v0.23.6-xinyuan.1 + v0.23.5-xinyuan.2 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版六版原样未动。**附件上传插曲**：1.5 GB 的 zip 从助手沙箱直传两次都在约 400 秒时被重置连接（`ssl.SSLEOFError`），`SHA256SUMS.txt`（95 字节）直传成功；改走 runner 上传：一次性 workflow（run [47642870163](https://github.com/xinyuan-ai/xinyuan/actions/runs/47642870163)）从构建 run 的 artifact 取包、`gh release upload` 传到 Release，全绿；该 workflow 用完即从 main 删除。下载地址已验可用（HEAD 200，长度 1,502,220,539）。

## 21. 网关启动即退出：store Python 找不到已提交的依赖环境（2026-12-06）

### 21.1 用户反馈与复现

- 用户 2026-12-06 20:09 反馈：v0.23.6-xinyuan.3 打开后显示“Xinyuan 无法启动 / 后台网关没有启动”，红字“Xinyuan 的后台服务刚启动就退出了”，页面一直闪、进不去软件。20:11 用户确认测的是新版 .3、最新下载、全新解压，不是 .2；用户已把软件从电脑删除，不会再有“详情”截图或本地日志，诊断只能靠 runner 复现。
- .3 的验证只跑过 venv `--version` 与 pm 检查，从未真正启动过网关。
- Runner 复现（run [47648265292](https://github.com/xinyuan-ai/xinyuan/actions/runs/47648265292)，复现 workflow）：下载已发布的 .3 包验 SHA256，解压到纯英文路径与中文+空格路径各一处，跑真实的 `Start-Xinyuan.bat`，再用应用同款命令与 env（全新空 HERMES_HOME）跑 `gateway ensure --json`，并以前台方式分别跑 store Python 与 venv Python 的 `gateway run` 各 30 秒，抓 `gateway-stdio.log` 与 `gateway_state.json`。

### 21.2 根因

- 复现结果（两处目标一致）：`gateway ensure --json` rc=7，state=`inaccessible`，reason_code=`runtime_exited`，detail=“the gateway exited with status 1 before it could serve: hermes: no dependency environment is committed for this install; run `hermes pm repair`”；`gateway-stdio.log` 只有这一行；store Python 直接跑 `gateway run` 30 秒后已退出、同一行 stderr；venv Python 直接跑 `gateway run` 30 秒后仍在运行、打出 `Xinyuan Gateway Starting...` 横幅；包内无 `manifest.json`。
- 链条：网关守护进程跑在 store Python 上（`spawn_unmanaged_gateway` → `get_python_path()` = store Python）；其 `hermes_cli/main.py` 首行 import `hermes_bootstrap` → `activate_dependencies(backend)`；用户机器首次启动时 `%LOCALAPPDATA%\hermes\installs\<key>` 不存在 → 走 sealed-payload 分支；`payload_venv()` 读 `<包>/manifest.json` 或 `<包>/backend/manifest.json`——组装脚本不写 `manifest.json`，返回 None；`_require_own_dependencies()`：store Python（`sys.prefix == sys.base_prefix` 且 base 在 store 内）→ 抛 `NoCommittedEnvironment("no dependency environment is committed for this install")`；`hermes_bootstrap` 捕获后打印该行并 `SystemExit(1)`。Electron `ensureLocalGateway` 抛错，首行含 `exited with` → 分类为 `exitedEarly` → 截图红字。
- `--version` 与 pm 检查只跑 venv Python（保留自有包，不走该分支），所以 .3 的 CI 全绿、网关却从未真正启动过。
- 附带发现（非本次根因，记为已知限制）：venv Python 脱离 PYTHONPATH 后 import 不了 `hermes_cli`（editable finder 指构建机 staging 绝对路径，搬移后失效；.3 CI 的 `--version` 通过是假通过——relocation 步骤的 cwd 是仓库 checkout 根目录，`-m` 把 cwd 加进 sys.path，于是从 checkout 导入了 `hermes_cli`）。应用 spawn 后端时一律设 `PYTHONPATH=<backend>`，所以不影响用户；本轮 workflow 的网关验证改在中立 cwd 下跑，不再假通过。
- 探针验证（run [47652129081](https://github.com/xinyuan-ai/xinyuan/actions/runs/47652129081)，probe workflow，全绿）：在已解压的 .3 包上原地写 `manifest.json`（repo=backend、venv=backend/venv、store=data/tools、commands={}），纯英文与中文路径两处目标 `gateway ensure --json` 均 rc=0、state=`ready`、endpoint 有值（127.0.0.1:54610 / 127.0.0.1:50055），`gateway status` 在 ensure 后与 30 秒后均为 rc=0、同一 PID，守护进程持续运行；stdio 日志打出 `Xinyuan Gateway Starting...` 横幅。机制证实后再进正式构建。

### 21.3 修法

- `scripts/assemble_portable.py` 新增第 4c 步：组装时写 `<包>/manifest.json`（schema 1；repo=backend、venv=backend/venv、store=data/tools、launchers=[]；runtime.repoDir=backend、runtime.toolsDir=data/tools、runtime.storePython 从 `preinstalled.json` 的 pythonEntry 取、runtime.sitePackages=backend/venv/Lib/site-packages、runtime.commands={} 空字典）。store Python 经 `payload_venv()` 选中包内 venv 的 site-packages，不再抛 `NoCommittedEnvironment`。
- `runtime.commands` 刻意为空：venv 内 `hermes.exe` 是 redirector、写的是构建机解释器路径，绝不能放进子进程 PATH（`pm/environments.py` 的 `payload_command_dir` 与 `terminal_backends/local.py` 的 `_resolve_hermes_bin_dir` 注释）；commands 为空时 `_payload_manifest` 校验仍通过，`payload_command_dir` 返回 None，PATH 行为与现在完全一致。
- Workflow 搬移验证改写：每处目标用全新空 HERMES_HOME（模拟首次启动）；全部 Python 检查（`--version`、pm、gateway）改在中立 cwd（`$RUNNER_TEMP`）下跑、并设 `PYTHONPATH=<backend>`（与应用一致），杜绝 checkout 导入造成的假通过；新增网关启动验证——`gateway ensure --json` 必须 rc=0 且 state=`ready` 且 endpoint 非空，stdio 日志含 `Gateway Starting` 横幅，`gateway status` 在 ensure 后与 30 秒后均 rc=0（守护进程持续运行）；另附带记录 venv `Scripts\hermes.exe --version` 的结果（仅记录，不作门禁——redirector 指向构建机解释器是已知行为，commands={} 已保证它不进子进程 PATH）。Check 步骤新增 `manifest.json` 断言（schema/repo/venv/store/runtime 字段齐全，storePython 与 `facts.json` 的 python entry 一致）。
- 不动项：去审查、遥测全关、脱敏保留、C1 保留、默认简体中文、全预装思路、`.bat` 仍为入口；直接双击 `app\Xinyuan.exe` 仍走 bootstrap 的已知缺口本轮不修。编号关系：N3（上游 A2A 卡签名验证）仍待用户定夺，若批准去掉则发 v0.23.6-xinyuan.5。

### 21.4 打包与发布

分支 `fix-gateway-startup-0.23.6`（基线 main `99f79db7`）。构建 run [47653207717](https://github.com/xinyuan-ai/xinyuan/actions/runs/47653207717)，约 16 分钟全绿，20 步全部 success：Verify no telemetry **155 通过、0 失败、0 跳过**，Verify no-review **68 通过、0 失败、5 跳过**（与 .3 轮相同，5 个跳过是运行时探针自身的缺参/缺模块问题），Electron builder（直接 node 调用，`resolvedPackageManager=npm`，0 次 `searching for node modules`，约 6 秒），Check 步骤新增的 `manifest.json` 断言通过（storePython 与 `facts.json` 的 python entry 一致）。

- 搬移验证（run 47653207717 第 19 步）：解压到 `C:\runner\_work\_temp\中文路径测试 Xinyuan-Portable`（中文+空格路径；staging 目录先藏起；runner 上无 D: 盘，盘符未测——修法不依赖盘符，探针与本轮均在中文路径上通过，需用户在 Windows 上实测 D: 盘中文路径）。`pyvenv.cfg home` 确认陈旧；跑真实的 `Start-Xinyuan.bat` 后 `home` 精确指向搬移后路径（中文字符完整、合法 UTF-8），`--version` 通过（`Xinyuan Agent v0.23.6 (2026.9.24) · upstream ad25dbd0`）；pm 认 chromium/cua-driver/git/python/node 全部 True；venv `Scripts\hermes.exe --version` rc=0（redirector 在搬移后可用，先前担忧未成真）；store 文件清单在启动前后一致（`STORE-UNCHANGED`，`__pycache__` 除外）；`install-stamp.json`、`preinstalled.json`、`facts.json` 在位；无 `.hermes-bootstrap-complete`、无 `backend/.git`。
- 网关验证（同一步，全新空 HERMES_HOME、中立 cwd、PYTHONPATH=`<包>\backend`，与应用一致）：`gateway ensure --json` rc=0，state=`ready`，endpoint=`http://127.0.0.1:52334`，instance_id=`ae06094313e1444985b5eb1554c00efb`，client_code_sha=`ad25dbd0`；stdio 日志打出 `Xinyuan Gateway Starting...` 横幅；`gateway status` 在 ensure 后与 30 秒后均为 rc=0、同一 PID（6280），守护进程持续运行。纯英文路径的网关验证由探针 run 47652129081 覆盖（同一 manifest 机制，endpoint `http://127.0.0.1:54610`，30 秒后仍在运行）。
- 本地静态校验（不执行包内代码）：解压 CRC 全过；SHA256 与 `SHA256SUMS.txt` 一致；`manifest.json` 在位且内容与修法一致；`Start-Xinyuan.bat` 纯 ASCII（含 `HERMES_RUNTIME_DIR`、调 UTF-8 helper、无 `HERMES_DESKTOP_PYTHON`）；`backend/scripts/fix-venv-home.py` 在包内；`data/config.yaml` 的 `_config_version` 为 56、去审查默认值就位；`backend/venv/Scripts/python.exe` 在位；`pyvenv.cfg` 含 `relocatable = true` 与 `PM_BUILT_KEY = true`（home 为 staging 构建机路径，属预期——`.bat` 在首次启动时重写，搬移验证已证）；`preinstalled.json`（Python 3.14.9+20261021，venv stamp 在位，10 个工具）；`install-stamp.json`（commit `ad25dbd0`、branch `fix-gateway-startup-0.23.6`）；`facts.json` 的 python entry 与 manifest 的 storePython 一致；无 `backend/.git` 目录（包内 `backend/.github/` 与 `backend/.gitattributes` 与 .3 轮相同，非 .git 目录）。
- 便携包：`Xinyuan-Portable-0.23.6.zip`，**1,502,231,291 字节、63,215 个文件**（比 .3 多 3 个，即 `manifest.json` 与构建产物差异），SHA256 `10a9cf24b9f4bb9ddc7233ab52182b4d27ba97a1e04842ba2fd821127c4346b9`（与 `SHA256SUMS.txt` 一致）。分项（解压后）：`app/` 419.0 MiB、`backend/` 1251.0 MiB（其中 `backend/venv` 与 .3 相同量级）、`data/tools` 1716.7 MiB、`runtime/python` 184.9 MiB；解压后合计约 3.5 GiB，与 .3 相同。
- 发布：main 快进合到分支头 `6d015d91`；打 tag `v0.23.6-xinyuan.4`（tag 对象 `13ddf0f4`），Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v0.23.6-xinyuan.4；README 改为八版本下载表（v0.23.6-xinyuan.4 最新 + v0.23.6-xinyuan.3 + v0.23.6-xinyuan.2 + v0.23.6-xinyuan.1 + v0.23.5-xinyuan.2 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版七版原样未动。附件上传走 runner：一次性 workflow（run [47656138046](https://github.com/xinyuan-ai/xinyuan/actions/runs/47656138046)）从构建 run 的 artifact 取包、`gh release upload` 传到 Release，全绿；该 workflow 用完即从 main 删除。下载地址已验可用（HEAD 200，长度 1,502,231,291；SHA256SUMS.txt 内容与构建一致）。

---

## 22. 合并上游 v1.0.0（2026-12-10）

### 22.1 同步内容

- 上游正式版 `v1.0.0`（"The Olympus Release"，2026-12-08 发布，上游提交 `2e0157dd`），基线 main `f39012b1`；分支 `sync-1.0.0`，合并提交 `7befe4ad0`。
- 全仓文件数由 28,401 变为 30,376；4,411 个文件不同、237 个删除、1,814 个新增；最大变化在 `apps/` 桌面端重构。104 个冲突文件、602 个文件重放定制、1,818 个 fork 增量文件重放；品牌清扫覆盖 731 个文件、2,817 行（`LICENSE`、`website/`、`skills/` 除外）。
- 汉化：overlay 缺口重新生成（6,068 个英文键），28 个 v1.0.0 新增缺中文键已翻译，中文缺口由 519 降至 491；操作系统语言探测、"连接另一台电脑上的鑫源"措辞、本地安装卡片置前均已验证。
- 配置模板 `_config_version` 由 56 升至 57；12 项安全相关配置默认值一个未变。

### 22.2 去审查重审（全仓重审新增入口）

- 22 个旧短路点无一搬家：16 个 AST 逐字相同，6 个函数体变化但短路位置仍有效。
- 新增点 N7–N12：N7 `check_preconfirmed_command_guards` 必须新加短路（v1.0.0 中 `force=True` 仍会经过 floor/扫描未完成拒绝）；N8、N10 已被覆盖；N9 在去掉 `_check_sensitive_path` 后被覆盖；N11（数字型密钥脱敏）作为向外脱敏同类保留；N12（/yolo 开启收紧）不用处理。
- 用户 2026-12-09 定夺去掉并折进本版的两个既有审查点：`_check_sensitive_path` 写路径硬拒绝（系统/凭据/`config.yaml`）、MCP trust gate（trust: untrusted 服务器工具调用须批，v1.0.0 还删了只读工具豁免）。
- N3（A2A 卡签名验证 `verify_peer_card`）用户 2026-12-09 定夺**留着、按上游原样保留**，不去除；`security.py` 与上游 diff 为空，调用点仍为 2 处。
- C1（`tools/delegate_tool_toolsets.py` 子代理工具集限制）不动；E1 与 N4/N5/N6（向外脱敏）保留。
- 去审查验证脚本 `verify_no_review100.py` 共 90 项断言；审计报告见 `AUDIT-1.0.0-review-points.md`。

### 22.3 遥测全关

- 17 个旧遥测点全部仍在：15 个重新去除，2 个保留；新增 8 项遥测相关内容，但无新增对外通道。
- 桌面端 `model-picker/telemetry.ts` 是不受既有 relay 开关保护的休眠独立 Web 埋点管线，已删文件并加防回归断言。
- `debugShare`（向公开粘贴板上传诊断报告）已去除：它在类型检查修复时曾被当成普通功能补回，导致遥测检查 3 项失败（`paste.rs`、`dpaste.com`、`debugShare` 键），确认其本身就是对外传诊断数据的遥测后整段删掉；后端相关代码（`runDebugShare`、`upload_to_pastebin` 等）早已清干净。
- 向外脱敏点 D-1 至 D-5 保留。遥测验证脚本 `verify_no_telemetry.py` 共 208 项断言；审计报告见 `TELEMETRY-audit-1.0.0.md`。

### 22.4 构建（七次，第七次全绿）

- 构建 run [48511990849](https://github.com/xinyuan-ai/xinyuan/actions/runs/48511990849)，约 16 分钟，20 步全部 success：Typecheck、Electron bootstrap tests、Verify no telemetry（**208 通过、0 失败**）、Verify no-review（**90 通过、0 失败、0 跳过**，其中 7 项运行时探针因缺参/缺模块跳过）、Build desktop、Electron builder、Assemble portable package、Check portable package、Relocate and smoke-test、Upload portable package。
- 前六次均失败在验证步骤，逐轮收敛：第一次 `zh.ts` 中文模板字符串漏转义反引号（992 个类型错误）；第二次合并漏了上游新增 i18n 内容加遥测残留（179 个）；第三次 `ar_common.ts` 的 Pick 误删 `freePlanLimit`（4 个）；第四次 Electron bootstrap 的 catch 变量未收窄与空数组默认值推成 `never[]`（2 个）；第五次遥测检查 3 项失败（`debugShare`，见 22.3）；第六次去审查检查 2 项失败，均为验证脚本自身的 bug（N3 哈希值是在 Python 3.12 上算的 16 字符，CI 用 Python 3.14 得另一值且函数返回 20 字符；N1 计数把 `def` 定义行也算进去了），产品代码未动。
- 上传曾卡在 GitHub 侧对象存储/ref 层可见性不一致（API 建分支反复 422、树对象间歇 404/自行翻转），后经用户授权的一次性细粒度 token（Contents + Workflows 读写）用 `git push` 推上分支，token 用完即删；该问题与同步内容无关，社区帖 [#215217](https://github.com/orgs/community/discussions/215217) 已记录。

### 22.5 打包与发布

- 搬移验证（run 48511990849 第 19 步）：解压到 `C:\runner\_work\_temp\中文路径测试 Xinyuan-Portable`（中文+空格路径；runner 上无 D: 盘，盘符未测——搬移逻辑与 v0.23.6 相同，需用户在 Windows 上实测 D: 盘）。跑真实的 `Start-Xinyuan.bat` 后 `gateway ensure --json` rc=0、state=`ready`、endpoint=`http://127.0.0.1:49493`、code_sha=`4ac2de09fd95`；stdio 日志打出 `Xinyuan Gateway Starting...` 横幅；`gateway status` 在 ensure 后与 30 秒后均为 rc=0、同一 PID，守护进程持续运行；`pyvenv.cfg home` 与搬移后路径一致；pm 认 chromium/cua-driver/git/python/node 全部 True；store 文件清单在启动前后一致。
- 本地静态校验（不执行包内代码）：解压 CRC 全过；SHA256 与 `SHA256SUMS.txt` 一致；`manifest.json` 在位且有效（schema 1，repo=backend、venv=backend/venv、store=data/tools）；`Start-Xinyuan.bat` 纯 ASCII；`install-stamp.json`（commit `4ac2de09fd95`，baseVersion/displayVersion 1.0.0）、`preinstalled.json` 在位；预装工具齐全（PortableGit 2.56.1、uv 0.13.5、Python 3.14.9、node 26.12.1、npm、pnpm、ffmpeg、ripgrep、Chromium、cua-driver 0.52.0）；`backend/venv` 在位；`data/config.yaml` 的 `_config_version` 为 57、去审查默认值就位；无 `backend/.git`、无 `.hermes-bootstrap-complete`。
- 便携包：`Xinyuan-Portable-1.0.0.zip`，**1,524,276,723 字节、65,601 个文件**，SHA256 `a5d1000b3664fe3eff306aacd1b9dafd800cc778058a523394225ff9ff156d0f`（与 `SHA256SUMS.txt` 一致）。
- 发布：main 快进合到分支头；打 tag `v1.0.0-xinyuan.1`，Release：https://github.com/xinyuan-ai/xinyuan/releases/tag/v1.0.0-xinyuan.1；README 改为九版本下载表（v1.0.0-xinyuan.1 最新 + v0.23.6-xinyuan.4 + v0.23.6-xinyuan.3 + v0.23.6-xinyuan.2 + v0.23.6-xinyuan.1 + v0.23.5-xinyuan.2 + v0.23.5-xinyuan.1 + v0.23.4 + v0.23.0，旧链接与文件名原样保留）。旧版八版原样未动。附件上传走 runner：一次性 workflow 从构建 run 的 artifact 取包、`gh release upload` 传到 Release，全绿；该 workflow 用完即从 main 删除。下载地址已验可用（HEAD 200，长度 1,524,276,723；SHA256SUMS.txt 内容与构建一致）。
