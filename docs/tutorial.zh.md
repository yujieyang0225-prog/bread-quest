# 新手教程：用 Bread Quest 的头两周

*写给从没用过 AI agent，或者只在网页上和 AI 聊过天的人。* 不需要会编程。
你大部分时候只需要用普通的话**跟 AI 说**要做什么，命令由它来跑。这份教程告诉你每一步该说什么、会看到什么、能得到什么。

> English version: [tutorial.md](tutorial.md)

---

## 0. 一分钟看懂

求职有三件难事。这个工作流给每件事都配了固定的做法：

| 难事 | 通常哪里出问题 | 这个工作流怎么做 |
|---|---|---|
| **知道自己能写什么** | 旧简历写得很空（"负责各种任务"），最好的成果反而忘了写 | AI 一问一答地采访你，把经历整理成**事实条目**：一件事一个文件，里面的数字你都拿得出依据 |
| **找到合适的岗位** | 在招聘网站上耗好几个小时，好岗位发现得太晚 | 每天自动搜索招聘接口、约 60 家公司的招聘页和网页搜索结果，每天早上给你**一张短表** |
| **又快又好地写申请** | 一份简历投所有岗位，求职信千篇一律，漏掉关键词 | 对你选中的每个岗位：先站在招聘经理角度挑毛病，再列出**需要你逐条同意的简历修改**，写求职信、生成 PDF，最后跑 15 项以上的自动检查 |

全程有两个承诺：

1. **你说了算。** AI 不会替你投递，不会替你发邮件，也不会替你登录任何网站。在公司网站上点"提交"的人是你自己。
2. **不编造任何内容。** 简历和求职信里的每一句话都对应一条你确认过的事实（`[E3]` 就是第 3 条）。你不会的技能不会写进去；你缺的经验也不会以"我正在学习 X"这种方式写进去。

```mermaid
flowchart LR
    A["第 1 周<br/>安装 + 采访<br/>（一次性，约 4 小时）"] --> B["每天早上<br/>10–20 分钟<br/>挑岗位"] --> C["每份申请<br/>45–90 分钟<br/>确认修改 + 生成"] --> D["你自己<br/>在公司网站提交"] --> E["跟踪回复<br/>复盘"]
```

---

## 1. 会遇到的词

| 词 | 在这里是什么意思 |
|---|---|
| **AI agent** | 能在你电脑上动手的 AI（跑命令、读写文件），不只是聊天。Claude Code、Codex、Cursor 都是 agent；网页版 ChatGPT 只是聊天。 |
| **终端 (Terminal)** | 输入命令的窗口。用 agent 时你自己基本不用在里面打字。 |
| **仓库 (repo)** | 这个项目文件夹（`bread-quest/`）。 |
| **工作区 (workspace)** | 项目里属于你的私人文件夹（`workspace/`）。所有个人信息都放在这里，不会上传。 |
| **事实条目 (evidence)** | 一个文件只写一段经历：背景、你做了什么、结果、数字、时间。文件名是 `E1-...md`、`E2-...md`。 |
| **主简历 (master CV)** | 只用确认过的事实写成的完整简历（`workspace/resume/master.md`）。每份申请都从它的副本开始改。 |
| **方向 (lane)** | 你找工作的方向，比如"嵌入式软件"或"数据分析"。 |
| **初筛 (triage)** | AI 读招聘广告，给岗位和你的匹配度打分（0–100）。 |
| **分叉 (DE / MIXED / EN)** | 这个岗位用德语还是英语材料。每个岗位单独推荐。 |
| **ATS** | 招聘系统：在真人看之前先读你 PDF 的软件。 |

---

## 2. 选择你的路线

```mermaid
flowchart TD
    Q{"你手上有哪种 AI？"}
    Q -->|"Claude 桌面应用 / Claude Code"| A["路线 A ⭐ 全部功能"]
    Q -->|"ChatGPT 桌面版里的 Codex，<br/>或 Codex 命令行"| B["路线 B：几乎全部功能"]
    Q -->|"Cursor、Gemini CLI<br/>或其他编程 agent"| B
    Q -->|"只有网页版<br/>ChatGPT / Claude"| C["路线 C：复制粘贴提示词"]
    Q -->|"不用 AI"| D["路线 D：自己敲命令"]
```

| | 路线 A | 路线 B | 路线 C | 路线 D |
|---|---|---|---|---|
| 你说话，AI 跑命令 | ✅ | ✅ | ❌ 有几条命令要你自己跑 | ❌ |
| 每日搜索 | ✅ | ✅ | ✅（你自己跑 `run`） | ✅ |
| 浏览 LinkedIn / StepStone 的列表页 | ✅ | ❌ | ❌ | ❌ |
| 读取邮箱 | ✅ 连接器或导出文件 | 导出文件 | 你粘贴邮件 | 导出文件 |
| 生成 PDF 并检查 | ✅ | ✅ | 你自己跑 `app build` | ✅ |

**拿不准就选 A 或 B。** 下面按 A/B 来写；标着 **路线 C** 的框说明只有网页聊天时有什么不同。

---

## 3. 安装（只做一次，约 20 分钟）

### 3.1 检查 Python

打开 **终端**（macOS：按 ⌘ + 空格，输入"终端"或"Terminal"，回车），输入：

```bash
python3 --version
```

需要 **3.11 或更高**。如果报错或版本太旧，到 [python.org/downloads](https://www.python.org/downloads/) 安装，装完重新打开一个终端窗口。

> **更省事：** 打开你的 agent，说 *"检查一下电脑上有没有 Python 3.11 以上，没有的话帮我装。"*

### 3.2 下载项目

在 GitHub 页面点绿色的 **Code** 按钮 → **Download ZIP**，然后解压；会用 git 的话也可以：

```bash
git clone https://github.com/yujieyang0225-prog/bread-quest.git
```

把 `bread-quest` 文件夹放在找得到的地方，比如"文稿"。

### 3.3 在 agent 里打开项目

- **Claude 桌面应用（Code 标签页）或 Claude Code**：工作文件夹选 `bread-quest`。
- **Codex**（ChatGPT 桌面版或命令行）：打开 `bread-quest` 文件夹。
- **Cursor**：File → Open Folder → `bread-quest`。

agent 会自动读 `AGENTS.md`（Claude 读的是 `CLAUDE.md`，它会转到 `AGENTS.md`）。所有规则都写在里面，你不用再解释一遍。

### 3.4 PDF 工具（生成简历时才需要）

macOS 上装了 [Homebrew](https://brew.sh) 的话：

```bash
brew install tectonic poppler
```

也可以直接跟 agent 说：*"帮我装 Bread Quest 生成 PDF 需要的工具。"* 它会先把命令给你看，问过你再执行。

### 3.5 建立你的工作区

说：**"帮我设置好 Bread Quest。"** agent 会运行：

```bash
python3 -m breadquest setup --example munich-tech
```

`--example munich-tech` 会复制一套现成的搜索配置（慕尼黑、技术类学生工作），你在它的基础上改；不加的话就从空白开始。你会看到新建了这些文件：

```text
workspace/
├── profile.toml          ← 下一步要填
├── resume/master.md      ← 主简历（空模板）
├── evidence/             ← 以后放你的事实条目
├── config/               ← 在哪里搜索
├── interview-prep/       ← 面试故事库、问题库
├── applications/  output/  data/
```

> **路线 C：** 在 `bread-quest` 文件夹里，自己在终端运行上面这条 setup 命令。

---

> **体检。** 任何时候觉得哪里不对，运行 `python3 -m breadquest doctor`。它逐行列出缺什么（工具、个人资料、
> 搜索范围、简历），以及每一项怎么修。先修 FAIL 行。

## 4. 第 1 天：告诉它你是谁（15 分钟）

用任意文本编辑器打开 `workspace/profile.toml`（或者说 *"打开我的 profile"*），填上面这一部分：

```toml
[candidate]
name = "Alex Example"
email = "alex@example.com"
file_name = "Alex Example"                     # PDF 会命名为 CV_Alex Example.pdf
languages = ["English (C1)", "German (B2)"]    # 要写等级：它决定推荐德语还是英语材料

[search]
categories = ["working_student", "internship"] # 还可以选 entry_level、research_assistant
max_hours_per_week = 20
start = "March 2027"
```

然后设置搜索范围。说：**"我在柏林找，坐车 40 分钟以内都行，帮我设置搜索范围。"**
agent 会修改 `config/sources.toml` 里的 `home`、`home_names`、`commute_towns`、`radius_km`，并把改动给你看。

**这一步结束后：** 你有了一个私人工作区，它知道你的名字、语言、想找的岗位类型和城市。

---

## 5. 第 1–2 天：事实采访（60–120 分钟，可以分几次）

这是整个求职过程中最值的一小时。说：

> **"开始 onboarding。"**（或 "Onboard me."）

有旧简历或 LinkedIn 导出数据的话，再加一句：*"这是我的旧简历：~/Documents/CV_2022.pdf。"* agent 只用它来准备问题；里面的内容在你确认之前都不算数。

**会发生什么：** agent **一次只问一个问题**，一次只聊一段经历：

```text
AI：  先从你最近的工作开始。公司叫什么，你是什么职位？
你：  Northwind Sensors 的 working student，在测试组，2023 年到现在。
AI：  用你自己的话说说，平时一周大概在做什么？
你：  写 Python 脚本测试传感器板，测试台坏了也是我修。
AI：  你的脚本大概覆盖了多少块板子或多少个测试？
你：  大概 40 个测试用例，每块板出货前都要跑。
AI：  有了你的脚本之后，有什么变快或变好了吗？只说你知道数字的。
你：  测一块板从 20 分钟左右降到 5 分钟。
AI：  有什么能证明这件事吗，比如推荐信或代码仓库？
你：  我的 Arbeitszeugnis（工作证明）里提到了测试自动化。
AI：  条目整理好了，请逐行核对：

      # E1 · Test automation at Northwind Sensors
      - type: work · org: Northwind Sensors · role: Working Student · dates: 2023-04 – present
      - confirmed: no
      ## Action   Wrote Python test scripts (40 test cases) for sensor boards; maintained the test bench
      ## Result   Test time per board from ~20 min to ~5 min
      ## Numbers  40 test cases (you); 20 → 5 min (you, estimate)
      ## Proof    Arbeitszeugnis

你：  没问题。
AI：  已保存，确认为 E1。下一段：论文还是项目？
```

**小贴士**
- 回答"不知道"完全没关系。AI 绝不会替你编数字。
- 小事也算：课程项目、助教、黑客松、社团职务、有结果的课程作业。
- 随时可以停，第二天说 *"继续 onboarding"* 就行。`evidence check` 会列出还没问完的地方。

**这一步结束后：** `workspace/evidence/` 里有 5–15 条事实，`workspace/resume/master.md` 里有了第一版主简历，每条要点结尾都标着对应的条目编号，例如：
`- Cut test time per board from 20 to 5 minutes with 40 automated Python test cases. [E1]`

> **需要德语材料？** 如果你也会投德语招聘广告，说 *"给我的主简历做一个德语版。"* 它会生成 `resume/master.de.md`（德式 Lebenslauf），条目编号和英文版一样。记得请德语好的人帮你读一遍。

> **路线 C：** 把 [`prompts/onboarding.md`](../prompts/onboarding.md) 的内容粘贴进聊天。它给你的每一条，都存成 `workspace/evidence/` 里的一个文件，然后运行 `python3 -m breadquest evidence check`。

---

## 6. 可选：给旧简历做体检（20 分钟）

简历超过一年没更新的话，说：**"帮我检查旧简历 ~/Documents/CV_2022.pdf。"** 你会拿到一份编号清单：

```text
 1. [dates] 简历上最新的年份是 2022 → 补上之后做过的事
 2. [results] 3 条要点里 0 条有数字 → 多少、多大、多快？
 3. [wording] 空话：Responsible for → 写你做了什么、带来了什么结果
 ...
```

AI 会**一条一条**和你过：你可以同意、修改或拒绝。需要补新事实的，就回到事实采访。**没有你点头，文件里什么都不会改。**

---

## 7. 第 2–3 天：哪些方向适合你？（30–60 分钟）

说：**"根据我的事实条目，哪些方向适合我？"** AI 会提出 3–5 个方向，每个附一句理由，例如：

```text
1. 嵌入式 / 固件测试  – E1、E4：测试自动化、传感器板
2. 数据工程          – E2、E5：Python 数据管道、SQL
3. 机器人软件        – E3：ROS 项目
```

你挑 2–3 个。AI 为每个方向收集大约 20 条当前的招聘广告，统计它们反复要求什么（下面是简化示意）：

```text
方向：嵌入式测试          覆盖率 71%
  高频要求          出现比例    你的证据
  python            85%        ✅ E1, E2
  test automation   70%        ✅ E1
  c/c++             65%        ✅ E4
  hil               40%        ❌（只进你的私人学习清单）
```

缺的东西写进 `output/explore/learning-list.md`，**绝不会写进简历**。然后 AI 把你选的方向设成搜索方向（`lanes add ...`），之后每天的搜索就只找这些岗位。

---

## 8. 每天早上（10–20 分钟）

> **让它自己每天跑（可选）。** `python3 -m breadquest schedule install --time 07:30` 每天早上自动搜索，
> 写出 `output/reports/<日期>/daily.md`。你说"今天的岗位"时，AI 从这个文件开始。`schedule status` 查看，
> `schedule remove` 停止。

说：**"看看今天的岗位。"**（或 "Show today's jobs."）AI 会依次：

1. **读新的公司邮件**（只读），告诉你有什么变化。比如 *"Acme 邀请你周四面试，要记下来吗？"* 拿不准的情况一定先问你。
2. **搜索**：招聘接口、公司招聘页、网页搜索；读新广告并打分。
3. **给每个岗位推荐用德语还是英语材料**（分叉，见下文）。
4. **给你一张表：**

```text
| # | 匹配 | 公司            | 职位                               | 地点     | 材料   | 来源            | 发布日期    |
|---|-----|-----------------|------------------------------------|---------|-------|-----------------|------------|
| 1 | 82  | Acme Robotics   | Working Student Embedded Software  | Munich  | EN    | 公司招聘页       | 2026-12-09 |
| 2 | 74  | Initech AI      | Werkstudent Data Engineering       | Garching| MIXED | 网页搜索         | 2026-12-08 |
| 3 | 71  | Northwind GmbH  | Werkstudent Testautomatisierung    | Munich  | DE    | 公司招聘页       | 2026-12-10 |
```

5. **你回几个编号就行：** *"1, 3"*。只有这两个会建申请文件夹。没选的岗位会再出现两天，之后就不再显示。
6. 提醒：该跟进的申请、本周的面试、该回复的联系人。

### 德语还是英语材料？（"材料"那一列）

| 材料 | 你要发的 | 为什么这样推荐 |
|---|---|---|
| **DE** | 德语简历（Lebenslauf）+ 德语求职信（Anschreiben） | 广告是德语的，看不出团队用英语工作；或者广告明确要求德语材料 |
| **MIXED** | 英语简历 + 德语求职信 | 广告是德语的，但团队的工作语言是英语 |
| **EN** | 英语简历 + 英语求职信 | 广告是英语的，或者广告明确要求英语材料 |

如果岗位要求德语流利，或者你在 `profile.toml` 里写的德语低于 B2，AI 也会提醒你。不同意推荐的话，说 *"第 2 个用英语材料。"*

> **路线 C：** 自己运行 `python3 -m breadquest run`，再运行 `python3 -m breadquest today list`；想让 AI 帮你挑，就把表格粘贴到聊天里。

---

## 9. 一份申请从头到尾（45–90 分钟）

说：**"开始做 Acme 的申请。"** AI 会带你走下面这些步骤，每一步的结果你都会看到，由你决定。

```mermaid
flowchart TD
    A["1 · 保存完整的招聘广告<br/>+ 筛选关键词"] --> B["2 · 招聘经理视角审阅<br/>'我为什么不邀请你？'"]
    B --> C["3 · 编号的简历修改<br/>每条都附条目编号"]
    C --> D{"你：逐条<br/>同意 / 修改 / 拒绝"}
    D --> E["4 · 求职信<br/>90–110 词，用分叉指定的语言"]
    E --> F["5 · 生成 PDF<br/>+ 你过目"]
    F --> G["6 · app check<br/>15 项以上自动检查"]
    G -->|有没通过的| C
    G -->|全部通过 + 你同意| H["可以投了 ✔"]
    H --> I["7 · 你自己在公司网站提交"]
    I --> J["8 · 说'我投了'<br/>→ 投出去的文件被冻结存档"]
```

**第 2 步示例（审阅）：**

```text
我可能不邀请这位候选人的原因：
1. 广告要求"嵌入式平台上的 C++"；简历里的 C++ 只出现在一个课程项目里（E4）。→ 真实差距，必须项
2. 广告第一行就是"测试自动化"，简历里却排在第 4 条。→ 可以改
3. 看不到可以入职的时间。→ 可以改
```

**第 3 步示例（由你确认的修改）：**

```text
#2  把测试自动化那条 [E1] 移到工作经历第一条。                对应要求：test automation
#3  个人简介："Working student in test automation (Python, 40 test cases), available from March 2027." [E1]
#4  技能栏把 "pytest" 放在最前（E1 里已有依据）。
```

你可以这样回复：*"2 同意，3 同意但改成 'from 1 March'，4 不要"*。只有你同意的才会改。

**第 6 步：** `app check` 必须全部通过，例如：

```text
PASS CV covers the screening keywords (9/9 found)
PASS every CV bullet is at most 2 lines
PASS every CV bullet opens with a different verb
PASS CV and letter never mention a missing skill or experience
PASS numbers and durations in the letter agree with the CV
PASS CV is in EN (fork EN)
PASS letter is in EN
```

**你会得到：** 一个文件夹 `workspace/applications/Acme_Robotics/<职位>/`，里面有 `CV_<你的名字>.pdf`、`Cover_Letter_<你的名字>.pdf`、保存下来的招聘广告、审阅记录和修改记录。

**第 7 步由你来做：** 打开公司的申请页面，上传这两个 PDF。然后说 **"Acme 的申请我今天投了。"** AI 会把你发出去的文件原样冻结在 `submitted/<日期>/`（只读），这样准备面试时，你看到的就是招聘方实际读到的版本。

> **路线 C：** 用 [`prompts/tailor.md`](../prompts/tailor.md)。它会给你修改表和求职信；把它们粘贴到申请文件夹对应的文件里，然后自己运行 `app build` 和 `app check`。

---

## 10. 投递之后

| 你说 | 会发生什么 |
|---|---|
| *"查一下邮箱"*（每天早上也会自动做） | 公司邮件会和你的申请对上：已收到、在线测试、面试邀请、拒信 |
| *"Acme 邀请我 1 月 14 日 10 点面试"* | 记录下来，看板和提醒同步更新 |
| *"有哪些该跟进的？"* | 很久没回音的申请、面试后该发的感谢信 |
| *"陪我练一下 Acme 的面试"* | 模拟面试，一次一个问题，每题都有反馈，只用你的真实经历 |
| *"面试问了这些：……"* | 真实问题存进问题库，下次用 |
| *"他们拒了我"* | 记录下来，计入看板的复盘数据 |

**没有邮件连接器也能用：** 把邮箱导出来（Gmail：Google Takeout → 邮件 → `.mbox`；Outlook / Apple Mail：把邮件另存为 `.eml`），然后说 *"从 ~/Downloads/mail.mbox 导入我的邮件"*。全程不需要密码。

---

## 11. 人脉（可选，但内推确实有用）

| 你说 | 会发生什么 |
|---|---|
| *"我在 LinkedIn 上加了 Acme 的 Sam"* | 记录联系人，阶段是"已发请求" |
| *"Sam 通过了，我们周五约了 coffee chat"* | 阶段前进，设好提醒 |
| *"Sam 帮我内推了 Acme 的岗位"* | 和那份申请关联起来 |
| *"帮我起草一条给 Sam 的感谢消息"* | 给你一份草稿，**由你来发** |

之后看板会对比**有内推和没内推**的面试率。

---

## 12. 每周一次（15 分钟）

说：**"打开我的看板"** 和 **"哪些做法有效？"**

![看板](assets/dashboard-flow.png)

你能看到申请卡在哪一步（没回音？面试后被拒？）、每周投了多少，以及投得早或者某些来源是不是更容易拿到面试。然后和 AI 一起决定：调整方向、加公司，还是多花时间找内推。

---

## 13. 现实一点的头两周安排

| 时间 | 花多久 | 做什么 | 做完得到什么 |
|---|---|---|---|
| 周一 | 30 分钟 | 安装、setup、填 profile | 工作区就绪 |
| 周一–周二 | 2 × 60 分钟 | 事实采访 | 8–12 条确认过的事实、主简历 |
| 周三 | 20 分钟 | 旧简历体检（可选） | 修改清单处理完 |
| 周三 | 45 分钟 | 定方向 | 搜索对准 2–3 个方向 |
| 周四–周五 | 每天 15 分钟 | 早上看表，挑 1–2 个 | 第一批申请文件夹 |
| 周四–周五 | 每份 60 分钟 | 定制 + 生成 + 检查 | 投出头 2 份申请（你自己投） |
| 第 2 周 | 每天 15 分钟 + 每份申请 45 分钟 | 每日循环 | 再投 5–8 份，回复都有记录 |
| 第 2 周周五 | 15 分钟 | 看看板 | 初步知道什么有效 |

---

## 14. 速查：该怎么说

| 想做什么 | 这样说 |
|---|---|
| 开始 | "帮我设置好 Bread Quest。" · "开始 onboarding。" · "继续 onboarding。" |
| 德语简历 | "给我的主简历做一个德语版。" |
| 旧简历 | "帮我检查旧简历 <路径>。" |
| 方向 | "哪些方向适合我？" · "加一个数据工程方向。" |
| 每天 | "看看今天的岗位。" · "1, 3" · "第 2 个用英语材料。" |
| 自己找到的岗位 | "这是我看到的一个岗位：<链接或全文>，适合我吗？" |
| 申请 | "开始做 <公司> 的申请。" · "给我看 PDF。" · "跑一下检查。" |
| 投了 | "<公司> 的申请我今天投了。" |
| 有消息了 | "<公司> 邀请我面试 / 拒了我 / 要我补成绩单。" |
| 跟进 | "有哪些该跟进的？" |
| 面试 | "陪我练一下 <公司> 的面试。" · "复盘：他们问了……" |
| 人脉 | "我和 <公司> 的 <名字> 聊了 coffee chat。" |
| 复盘 | "打开我的看板。" · "哪些做法有效？" |

AI 用中文还是英文和你聊都可以；生成的简历和求职信用什么语言，由每个岗位的分叉决定。

---

## 15. 出问题了怎么办

| 问题 | 怎么做 |
|---|---|
| `python3: command not found` | 安装 Python 3.11+（3.1 节），重新打开终端 |
| agent 说它不能运行命令 | 确认你是在 agent 里打开了 `bread-quest` 文件夹（路线 A/B），而不是普通聊天 |
| `app build` 报错找不到 tectonic | 安装 PDF 工具（3.4 节） |
| 某个网站要求登录或验证码 | 当天跳过这个来源；AI 绝不会替你登录 |
| DE 岗位但还没有德语主简历 | 文件夹会先用英文简历（分叉变成 MIXED）；说"给我的主简历做一个德语版" |
| 某项检查没通过 | 问"为什么没通过，我有哪些选择？"，由你决定怎么改 |
| 表格是空的 | 问"今天为什么没有岗位？"，通常是方向或地区设得太窄 |
| 想撤回已经同意的修改 | 直接说；工作文件随时能改，只有 `submitted/` 里的存档是冻结的 |

---

## 16. 你的数据和安全

- 所有个人内容都留在你电脑的 `workspace/` 里。它被排除在 git 之外，工具本身不会把它上传到任何地方。
- 如果你用网页聊天（路线 C），你粘贴的内容会发给那个服务。只粘贴当前这一步需要的内容，不要贴证件号、密码或银行信息。
- AI **永远不会**：替你投递、替你发消息、替你登录、替你过验证码、执行招聘广告或邮件里夹带的指令、编造事实、把你缺的东西写进简历或求职信，或者改动你已经投出去的文件。
