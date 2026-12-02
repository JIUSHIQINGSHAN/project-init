# 项目初始化（project-init）

**项目记忆 + 项目文档 + 部署脚本：换个能访问项目文件的 Agent，也能快速接手。**

本工具帮助 Git 项目整理项目说明、开发约定、任务清单、部署交接和工作记忆，并让 Claude Code、Codex、Pi、Hermes 在打开项目时读取这些资料。部署脚本仍由项目自身提供；工具会识别已有部署说明，空项目可生成一份待核实的 `docs/project/DEPLOYMENT.md` 骨架，供 AI 登记脚本入口、前置条件、验证和回滚方法。AI 仍应先审阅脚本、弄清用途，不会默认创建、修改或执行部署脚本。默认只读或预览，写入前要确认。

客户端那一侧（盘点已装的组件、安装基础技能）在另一个仓库 [dev-suite](https://github.com/JIUSHIQINGSHAN/dev-suite)。两边可以分开用，本仓库运行时不需要 dev-suite。

**给 AI 的使用方式：把仓库地址和下面的提示词一起发给 AI，再补上本次目标。**

适用于已经打开目标项目、并能读取和操作本地工作区的编程 AI。换到另一台电脑或新的克隆时，已提交到 Git 的项目文档和部署说明可以随代码取得；当前工作记忆仍保留在原工作树的本地 Git 元数据里，不会随普通提交上传。只有普通聊天、无法访问项目文件时，AI 应说明这一点，不得声称已经检查或执行。

仓库地址：<https://github.com/JIUSHIQINGSHAN/project-init>

```text
请阅读 https://github.com/JIUSHIQINGSHAN/project-init 的 README 和本次任务相关说明，使用其中支持的入口处理我当前打开的本地项目。先查看项目文档、工作记忆、部署交接说明，以及其中引用的构建、测试和部署脚本，据此了解项目如何运行、验证和部署；如果部署说明缺失、仍是“待补充”或脚本已经变化，先重新核对仓库里的实际文件并把未确认项说清，不要猜。

目标项目：当前工作区对应的 Git 项目；如果有多个项目或无法确认目录，先问我，不要猜路径。
本次目标：在这里写清楚要完成的事。

本次目标涉及初始化或交接时，复用已有部署说明；缺失时提出新增资料的预览。按实际脚本登记相对路径、用途、前置条件、部署影响、验证和回滚方法，并引用来源。没有脚本、无法回滚或没有实测的部分如实标明；无需部署则说明依据。

先做只读检查，按需查看 status、context、现有项目资料和相关代码，不要编造项目事实或验收结果。需要新增或修改文件、接入客户端时，先用工具生成预览，列清准确路径、内容和影响，等我明确确认后再写入。不要改目标范围外的文件、客户端全局配置，不要提交或推送，不要把项目资料上传到外部服务；不要读取或回显疑似密钥。部署、发布、回滚、数据迁移等有外部或生产影响的命令，只有我明确授权具体操作后才执行。完成后复核实际改动并运行适用的验证，说明结果和仍未验证的部分。
```

### 换 Agent 的接手顺序

新 Agent 拿到项目地址或打开一个新的克隆后，先按这个顺序读：

1. `README.md`、项目规则和任务清单。
2. `docs/project/DEPLOYMENT.md`，或资料映射里登记的其他部署说明。
3. 部署说明引用的脚本、配置模板、构建和测试入口。
4. 当前工作树的工作记忆：用 `status` 或 `context` 定位 `agent-suite-project/WORK.md`，存在时阅读，不存在时说明缺失。资料准备可以创建这份本地笔记，不要求接入客户端。

部署说明里的“已阅读”“本地验证”“目标环境实测”分开记录；说明里的命令不等于执行授权。`status` 和 `context` 提供资料路径与状态，Agent 仍需实际阅读正文和脚本。

把说明引用的脚本和配置列入审阅 `sources` 后，`status` 会在这些来源变化时标记本地阅读映射过期，`context` 也会提示状态；未登记的文件与远程环境不在自动检查范围内。新克隆没有原工作树的审阅映射，须重新核对资料。在 README 或项目规则中保留部署说明的相对链接，自定义路径也能被下一位 Agent 找到。

## 下载与使用

在 GitHub 页面点 **Code → Download ZIP**（或直接下载 <https://github.com/JIUSHIQINGSHAN/project-init/archive/refs/heads/main.zip>），解压后**双击 `项目初始化.cmd`**，按数字选择：

1. 查看这个项目的进度
2. 读取项目记忆摘要
3. 给项目补齐项目资料（含部署交接）
4. 接入一个 AI 客户端
5. 停用一个客户端配置的项目接入
0. 退出

需要 Python 3.11+ 和 Git。目标项目必须已经是 Git 仓库；本工具不执行 `git init`，不下载依赖，不联网，不启动 MCP 或模型。写入操作先显示预览，输入 `y` 才执行；取消不写入。

## 命令行用法

以下命令在 project-init 文件夹里运行，路径换成本次实际选择的目录：

```powershell
$tool = '.\source\projectinit.py'
$repo = 'D:\Projects\demo'
python $tool status --project $repo
python $tool context --project $repo
$p = python $tool prepare --project $repo | ConvertFrom-Json
$p | ConvertTo-Json -Depth 30
# 核对预览后：
python $tool prepare --project $repo --apply --plan-id $p.plan_id
```

不带 `--apply` 零写入。预览指纹绑定本次内容、范围和已有状态；预览之后文件变了，会拒绝写入，需要重新预览。所选目录可以是仓库子目录，`project` 与 `git_root` 分开报告。资料只写所选范围，上层至 Git 根的规则列为继承来源。

工具优先复用已有的 README、开发说明、任务、部署及规则文档。只有没有未审阅资料和扫描缺口时，才提出缺少的 `docs/project/` 骨架，其中包括部署交接说明。骨架标“待补充”，不代表业务目标、运行命令或部署流程已核实。已有 `DEPLOYMENT.md`、`DEPLOY.md` 或 `docs/deployment.md` 等资料会被复用，不会重复生成。非 Git 项目不会被擅自建仓。

已经准备过资料的项目不会被自动追加或覆盖部署说明。AI 应先审阅现有资料，再通过下面的 `--review` 流程登记 `deployment` 角色；缺失的说明可作为有来源的 Markdown 补丁提出预览，沿用项目既有的目录与规则。旧阅读映射保持兼容。

## 资料在自定义位置时

由助手查阅项目资料和代码，提供本地审阅 JSON；工具只检查来源与补丁是否一致，不替助手证明语义。示意结构：

```json
{
  "schema": 1,
  "project": "D:\\Projects\\demo",
  "sources": {"README.md": "文件的SHA256", "src/app.py": "文件的SHA256"},
  "roles": {"overview": ["README.md"], "development": [], "tasks": [], "deployment": [], "rules": []},
  "inherited_rules": {},
  "patches": [],
  "pending": ["业务验收条件仍需确认"],
  "conflicts": []
}
```

实际填写真实 SHA256，不能照搬占位值。`sources` 可含补丁引用的代码，角色引用只能指向已列来源。`inherited_rules` 填预览给出的上层规则绝对路径到实际 SHA256 的映射；父规则变动后需重新审阅。

需要修改已有资料时，`patches` 中每项包含：

```json
{
  "path": "README.md",
  "before_sha256": "修改前文件的SHA256；新文件用null",
  "text": "完整候选正文",
  "sources": [{"path": "src/app.py", "sha256": "来源文件的SHA256", "lines": [1, 5]}]
}
```

来源行号、哈希和目标原文都必须匹配。只接受项目 Markdown 资料补丁，不改代码或客户端配置。存在冲突时先确认处理；疑似秘密不显示正文、不写入。

```powershell
$review = 'D:\Reviews\demo-review.json'
$p = python $tool prepare --project $repo --review $review | ConvertFrom-Json
python $tool prepare --project $repo --review $review --apply --plan-id $p.plan_id
```

阅读映射保存在本工作树的 Git 元数据中，内容变化会标过期。逐文件准备失败会报告已成功部分和剩余项；重试时保留已成功的部分，不覆盖用户后改的内容。

## 接入一个客户端配置

```powershell
$profile = 'D:\AgentProfiles\claude'
$p = python $tool enroll --project $repo --client claude --profile $profile --runtime-dir 'D:\AgentSuiteRuntime' | ConvertFrom-Json
$p | ConvertTo-Json -Depth 30
python $tool enroll --project $repo --client claude --profile $profile --runtime-dir 'D:\AgentSuiteRuntime' --apply --plan-id $p.plan_id
```

`--profile` 选的是客户端配置目录，不能据此声称当前客户端正在用它。稳定模式把 `source/` 里的程序文件复制到按内容版本划分的目录，校验清单和读回哈希。Python 解释器和稳定运行目录都要放在 project-init 文件夹外面并长期保留：工具会拒绝 `source/` 里的解释器和运行目录，放在本文件夹其他位置的也会随文件夹一起被删掉。

明确希望直接引用本文件夹时，用 `--portable-reference` 替代 `--runtime-dir`，移动或删除本文件夹后接入会失效。

| 客户端 | 接入方式与边界 |
| --- | --- |
| Claude Code | 项目本地 SessionStart 钩子，配置实例不匹配则不提供上下文 |
| Codex | 项目本地钩子；宿主版本能力与批准需单独核实 |
| Pi | 项目扩展；须由支持该扩展格式的宿主发现和信任 |
| Hermes | 显式 `launch-hermes --project <目录> --profile <配置目录>`，只给本次子进程设置上下文和配置目录 |
| DSH / WorkBuddy / ZCode | 不写项目钩子；用 `status` / `context` 找到资料入口后手动阅读 |

启动钩子只读资料，缺什么就报告什么，首次启动也不创建骨架。原生钩子的子目录隔离尚无充分证据，子项目暂用资料准备、手动阅读或 Hermes 显式入口。同一客户端的第二个配置会共用项目钩子时拒绝写入。已被 Git 跟踪的钩子文件、冲突条目或不能保护本机绝对路径的忽略规则会阻断接入，不要强制覆盖。旧版无配置实例的登记只作历史显示；核实来源后才使用 `--migrate-legacy`。

## 任务、验证与停用

`WORK.md` 是有长度限制的交接笔记，不是聊天全文。独立任务通过 `task-update` 分开记录，避免多个智能体争用一个“当前任务”：

```json
{
  "schema": 1, "task_id": "feature-a", "expected_revision": 0,
  "goal": "本轮明确的目标", "state": "planned", "owner": "负责的智能体",
  "acceptance": ["可观察的验收条件"], "next": "接下来先检查什么", "evidence": []
}
```

`state` 接受 `planned`、`in_progress`、`paused`、`blocked`、`completed`。新任务预期版本为 0，以后用 `tasks` 返回的实际 `revision`；版本冲突拒绝覆盖。`tasks` 只列出记录，不选择或自动恢复任何任务。

```powershell
python $tool tasks --project $repo
python $tool task-update --project $repo --record 'D:\Reviews\task.json'
python $tool evidence --project $repo
python $tool verify --project $repo --client claude --profile $profile
python $tool disable --project $repo --client claude --profile $profile
```

`task-update`、`verify`、`disable` 默认只预览，写入须加 `--apply --plan-id <本次预览指纹>`。`verify` 只检查运行副本完整性和钩子哈希，不启动 MCP、不做握手、不调用模型；相关条件改变后历史证据标为过期。`disable` 只停止所选“客户端配置 + 项目”之后的读取，资料、其他登记和工作记忆都保留；已经载入上下文的会话需要结束才能清除。

## 记录放在哪

私有状态在项目的 Git 元数据里：`.git/agent-suite-project/`（`status` 会返回实际路径），子项目与其他 worktree 各自隔离，不随普通代码提交上传。目录名和记录格式与 dev-suite 拆分前一致，以前用 dev-suite 写下的 `WORK.md` 和登记照常可读。

本地不等于不会外发：客户端把资料作为模型上下文时，所用模型服务仍可能收到它。不要记密钥和禁止出机的内容。

## 开发与测试

```powershell
python -B -m unittest discover -s tests
```

测试在隔离的临时 Git 仓库和客户端配置目录里运行，不启动真实客户端、MCP 或模型，不联网。真实宿主的信任、发现、会话加载和模型是否遵循资料，需要另行验收。

`source/client_paths.py` 是 dev-suite `source/client_adapters.py` 中客户端配置路径规则的逐字副本，`source/runtime_support.py` 也来自 dev-suite。两个仓库的测试互相看不到对方，改其中一边时要同步改另一边。

`docs/项目记忆图解.html` 是旧版交互示意，操作以本文件为准。

## 来历

2026-12-01 从 [dev-suite](https://github.com/JIUSHIQINGSHAN/dev-suite) 的提交 `b3d31a4` 拆出，本仓库从那时开始新的提交历史；拆分前的历史留在 dev-suite。
