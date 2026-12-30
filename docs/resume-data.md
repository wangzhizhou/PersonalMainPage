# 简历数据格式

简历页面不再把内容写死在模板里。所有内容都存放在 `Orz/data/resumes/<profile>.yaml`，
Hugo 在构建时读取并渲染。这样同一套页面可以承载多个人的简历，也可以在不改模板的前提下
持续补充字段。

## 设计原则

- **内容与样式分离**：YAML 只描述事实和层级，不包含 HTML、CSS、颜色或布局信息。
- **纯文本可读**：不依赖数据库和后台，Git 直接 diff、review、回滚。
- **按档案隔离**：一个 YAML 文件对应一个人的一份简历，文件名即档案 ID。
- **向后兼容**：新增可选字段不破坏旧数据；破坏性变更通过 `schemaVersion` 管理。
- **模板按类型分发**：章节通过 `type` 选择渲染方式，新增内容类型不需要复制整页模板。

## 文件位置

```text
Orz/data/resumes/
├── wangzhizhou.yaml       # 档案 ID：wangzhizhou
└── <profile-id>.yaml      # 以后新增的档案
schemas/resume.schema.json # JSON Schema，约束字段与类型
scripts/validate_resumes.py # 本地 / CI 校验脚本
```

`Orz/content/resume.md` 通过 front matter 选择要渲染的档案：

```yaml
type: "resume"
resumeProfile: "wangzhizhou"
```

没有写 `resumeProfile` 时，使用 `Orz/config.toml` 中的默认档案：

```toml
[params.resume]
  defaultProfile = "wangzhizhou"
```

渲染流程：

1. `Orz/content/resume.md` 的 `resumeProfile` 决定读取哪个档案（缺省用 `defaultProfile`）。
2. `Orz/layouts/resume/single.html` 读取 `hugo.Data.resumes.<profile>`。
3. 模板按 `sections[].type` 分发到不同结构，自动编号并输出语义化 HTML。
4. 视觉样式集中在 `Orz/assets/css/extended/custom.css`，数据文件不参与样式决策。

## 顶层结构

```yaml
schemaVersion: 1             # 数据结构版本，当前模板只支持 1
kind: resume                 # 文档类型，便于以后复用同一目录
id: wangzhizhou              # 必须与文件名一致
locale: zh-CN
updatedAt: "2026-12"

person:                      # 姓名、求职方向、摘要、基本信息
  name: 王志舟
  headline: ...
  summary: ...
  jobTargets: [...]
  facts: [...]
  photo: /images/avatar.jpg        # 可选，打印 PDF 时显示在右上角

contacts: [...]              # 电话、邮箱等联系方式
links: [...]                 # 个人应用、主页等外部链接
pdf: /resume/name.pdf        # 可选，static 目录下的路径

sections: [...]              # 按顺序渲染的章节
```

所有对象都允许追加字段；模板会忽略它不认识的字段。删除字段前先确认模板不再依赖它。

## 章节类型

`sections` 是有序数组，页面按数组顺序渲染并自动编号。每个章节必须包含
`id`、`title`、`type`。

### `entries`：时间线 / 卡片式条目

适合教育经历、工作经历、项目经验。条目字段：

```yaml
- id: experience
  title: 工作经历
  type: entries
  variant: detailed          # detailed（卡片）或 compact（紧凑行）
  entries:
    - title: 公司名称
      subtitle: 职位 · 部门
      period: "2019.07 – 2026.05"
      summary: 一段概述
      bullets: [直接挂在条目下的要点]
      tags: [技术标签]
      links:
        - label: 相关链接
          href: https://example.com
      groups:                # 按主题分组的要点
        - label: 业务方向
          text: 一段说明
          bullets: [要点 1, 要点 2]
        - label: 技术方案
          fold: true         # 网页上折叠，PDF 中自动展开
          bullets: [方案细节 1, 方案细节 2]
```

`entries` 内的 `groups`、`bullets`、`tags`、`links` 都是可选的，可以按内容自由组合。

`group.fold: true` 用于渐进披露：网页上默认收起，点击标题展开，降低首屏阅读成本；
生成 PDF 前脚本会展开所有 `details`，所以折叠内容不会在打印时丢失。
建议只折叠「技术方案」这类可以后置阅读的细节，不要把关键成果也折叠进去。

### 网页章节导航

网页版会根据章节列表自动生成一条 sticky 目录（编号与标题由模板计算），
无需在数据里声明。`person.headline` 与 `person.summary` 在网页上
由首屏 Hero 展示，不会单独占一个带编号的章节；PDF 中则按传统简历顺序输出
「求职意向」「个人简介」小节。

### `groups`：标签 + 说明 / 要点

适合技能清单、兴趣爱好等“分组说明”。技能类内容优先用 `tags`（关键词胶囊），
比一排 `bullets` 更省版面，打印时也会自动压成单行：

```yaml
- id: skills
  title: 专业技能
  type: groups
  groups:
    - label: Apple 平台客户端开发
      bullets: [熟练使用 Objective-C、Swift, ...]
    - label: 开源技术社区
      text: 关注开源软件和技术社区……
```

### `bullets`：独立要点列表

适合自我评价：

```yaml
- id: evaluation
  title: 自我评价
  type: bullets
  bullets:
    - 具备扎实的软件工程基础……
```

### `prose`：段落文本

适合技术方向、个人总结：

```yaml
- id: direction
  title: 技术方向
  type: prose
  paragraphs:
    - 长期从事 Apple 平台客户端研发……
```

## 新增一个档案

1. 复制 `Orz/data/resumes/wangzhizhou.yaml` 为 `Orz/data/resumes/lisi.yaml`。
2. 修改 `id: lisi`，并替换内容。`id` 必须和文件名一致。
3. 如果沿用示例中的 `pdf`，把 PDF 放到对应路径；没有 PDF 时删除这个字段，
   页面不显示预览入口。
4. 新建页面 `Orz/content/resume-lisi.md`：

   ```yaml
   ---
   title: "李四 · 简历"
   type: "resume"
   resumeProfile: "lisi"
   url: "/resume/lisi/"
   hideMeta: true
   ---
   ```

   文件位置可以放在 `Orz/content/` 下，`url` 决定最终访问路径。

5. 如果这份简历要作为 `/resume/` 的默认内容，把 `config.toml` 中的
   `defaultProfile` 改成 `lisi`；否则保持 `wangzhizhou`。

不需要修改模板，也不需要新增 CSS。

## 扩展字段与版本

- **新增可选字段**：直接加到 YAML 和 JSON Schema，在模板中按需渲染，`schemaVersion`
  保持为 `1`。旧档案不补字段也能继续构建。
- **新增章节类型**：在 `schemas/resume.schema.json` 的 `section.type.enum` 中加入类型，
  在 `Orz/layouts/resume/single.html` 中增加对应分支，并补充本文档。
- **破坏性变更**：递增 `schemaVersion`，并让模板同时兼容旧版本，或一次性迁移所有档案。
  当前模板遇到非 `1` 的版本会直接给出构建错误，避免静默渲染错误内容。

## 编写约定

- YAML 中的内容按**纯文本**渲染，不会执行 Markdown 或 HTML。需要强调时通过章节层级表达。
- 强调：在 `summary` / `bullets` / `text` 等文本字段里写 `**1.24s**` 会渲染成加粗，
  模板先做 HTML 转义再替换 `**…**`，不会执行任何 HTML。**只用来强调关键数字与结论**，
  通篇加粗等于没有重点。
- 中文字段建议写成单行。YAML 的 `>-` 折叠写法会在换行处插入空格，可能出现
  “性能优化、 SDK” 这类中文标点后的多余空格。
- 日期、时间段统一加引号（例如 `"2019.07 – 2026.05"`），避免被 YAML 解析成日期。
- 章节 `id` 在一个档案内必须唯一，只使用小写字母、数字、`-`、`_`。
- 长文本尽量拆成 `bullets`，不要在一个字段里堆大段文字。
- **避免重复表达**：`工作经历` 写「负责什么 + 拿到什么结果」，`项目经验` 写「为什么做 + 怎么做」，
  同一件事不要在两个章节各写一遍。低价值项目用一句话承载，不展开成完整项目。
- 技能类内容用 `tags` 而非 `bullets`，每个分组控制在 5–8 个关键词。
- `工作经历` 的每条要点尽量控制在 50 个汉字以内：PDF 是时间线排版，要点折行会破坏左右整齐度。

## PDF 生成

网页简历和 PDF 共用同一份 YAML。PDF 通过打印样式排版，自动生成单栏简历和章节标题。

推荐一键生成：

```bash
./scripts/generate_resume_assets.sh
```

脚本依次完成：构建站点 → 生成 PDF → 再次构建。

分步执行：

```bash
./scripts/build_site.sh
node scripts/generate_resume_pdf.mjs
./scripts/build_site.sh
```

`generate_resume_pdf.mjs` 会启动临时静态服务和 Chrome / Chromium，输出
`Orz/static/resume/wangzhizhou-resume.pdf`，并调用 `protect_resume_pdf.py` 写入只读权限。
要求 Node.js 22+、Python 3 + PyMuPDF；可用 `--chrome <path>` 指定浏览器路径。

在页面中点击「预览 PDF」，可以使用浏览器 PDF 阅读器自带的打印和下载功能。

打印样式会隐藏网页上的卡片、按钮和标签，改为中心标题、章节标题和时间线条目。
网页端的章节目录仅用于屏幕阅读，不进入 PDF。

PDF 中的「时间 / 标题 / 副标题」三段之间**只用 CSS 的 `margin` 控制间距，不要在模板里写空格或竖线**：
中文全角标点（如 `）`）自带宽尾隙，配上一个居中的竖线会把两侧的视觉间距拉成 2:1。
副标题与角色靠灰度（`#555`）和字重区分，不依赖分隔符。

技能类的 `groups` 在 PDF 中会压成「标签：关键词 · 关键词」单行；
`fold: true` 的分组由生成脚本在打印前展开（浏览器里手动 Ctrl + P 时由 `beforeprint` 事件展开），
因此**不要依赖折叠来删减 PDF 内容**——折叠只影响屏幕阅读顺序，不影响 PDF 版面。
PDF 需要在 `@media print` 里单独控制取舍。
`@page` 同时设置白色页面背景，确保 PDF 页边距本身也是不透明白色，而不是透明区域。

### 体积控制（打印样式）

Chrome 导出 PDF 时会**按字号拆分字体子集**：同样的文字，用 1 个字号约 33 KB，用 10 个字号能到 240 KB。
所以 `@media print` 里的字号档位要尽量少，当前控制在 5 档：`24pt`（姓名）、`13.5pt`（章节）、
`12pt`（项目标题）、`9.6pt`（正文）、`9pt`（日期／角色）。新增字号前先想想能不能复用现有档位。

字体方面有个取舍：macOS 上 `PingFang SC`、`Hiragino Sans GB` 是 TTC 集合，Chrome 无法子集化，
会把每个字形输出成 Type3 字体程序（一份简历能多出 100+ 个 Type3、体积翻倍）；
`Heiti SC` 可子集化为 Type0，PDF 能小 40%，但它只有 Light 字重，正文观感偏细。

当前取**清晰度优先**，打印字体用 `PingFang SC`（Windows 回退 `Microsoft YaHei`、macOS 无 PingFang 时回退 `Heiti SC`）。
若要更小的体积，把 `@media print` 里的 font-family 换成 `Heiti SC` 即可，其余样式无需改动。

另外：打印用到的 `<img>` 不要加 `loading="lazy"`，否则 `printToPDF` 可能在图片加载完成前截图，
PDF 里会缺图（`protect_resume_pdf.py` 会在图片数为 0 时给出提示）。
照片通过 `person.photo` 控制；当前与首页 Hero 共用 `Orz/static/images/avatar.jpg`，打印时按一寸比例 2.5 : 3.5 裁切为 21 × 29.4mm 并垂直居中，不填时 PDF 不显示照片。

PDF 头部依次是：姓名 → `facts`（生日 / 学历 / 籍贯）与 `contacts`（电话 / 邮箱）合并的一行 → `person.summary`。
`person.summary` 在打印样式中两端对齐，`max-width` 取的是上面那行联系方式的右边界，
所以改动联系方式长度时，`.resume-print-summary` 的 `max-width` 需要同步调一次。
`contacts[].label` 在打印样式中隐藏（号码和邮箱本身可辨认，不需要「电话：」前缀）。
`jobTargets` 在打印版里取代原来的「个人简介」章节位置，作为「求职意向」小节输出；
`entries` 类型的工作经历在 PDF 中排成竖向时间线（整段一条竖线 + 每家公司在线上一个节点），
条目内部的 `groups` 只靠缩进表示层级，不再单独划线；
`links` 只在网页版展示，印刷版不输出外部链接；`entries[].tags`（项目技术标签）同理，
因为与「专业技能」矩阵重复，PDF 中不渲染。

PDF 会写入只读权限：允许阅读、打印、高质量打印、复制文本和无障碍读取；禁止修改页面、
添加注释/标注、填写表单和组装页面。权限由阅读器遵守，不能阻止截图或不遵守权限的工具。

简历页的「预览 PDF」会在新窗口中使用浏览器自带的 PDF 阅读器以 100% 缩放打开 PDF；PDF 页面本身
已有不透明白色背景，不再受阅读器深色画布影响。

## 校验

本地：

```bash
python3 -m pip install pyyaml jsonschema
python3 scripts/validate_resumes.py
```

校验内容包括：

- YAML 语法与 JSON Schema 字段约束
- `id` 与文件名是否一致
- 章节 `id` 是否重复
- 章节类型与所需字段是否匹配
- 默认档案是否真实存在

GitHub Actions 在构建前会执行同一脚本；Hugo 构建时模板还会检查档案是否存在、
`schemaVersion` 是否受支持。

## 密码解锁完整版

公开 HTML、YAML 和公开 PDF 均不包含手机号码、出生日期、籍贯。默认显示公开版，保留原有「基本信息」区块。
网站不展示完整版入口按钮。Mac 按住 Option（Windows/Linux 为 Alt）点击导航「简历」或简历页「预览 PDF」，
才会弹出密码框。正确解锁后原有基本信息区域补齐私有字段，同一个 PDF 入口指向完整 PDF；再次使用快捷操作或刷新即恢复公开版。
快捷操作只是隐藏入口，真正的访问保护仍然依赖密码和加密；它不是额外安全边界。
完整版采用独立加密包：AES-256-GCM，PBKDF2-HMAC-SHA256（600000 次），每次生成随机 salt/nonce，
并将加密包绑定至简历档案 ID。浏览器通过 HTTPS 使用 Web Crypto 在本地解密，密码不会发送给服务器，
明文仅存在于当前页面内存。解锁后同时展示补充信息及原始完整 PDF；重新上锁或刷新页面会清除解锁状态。
已打开、下载、截图的副本无法强制撤回。静态站的加密包可被下载并离线尝试破解，必须采用密码管理器生成的
24 字符以上高熵随机密码，不能使用生日、手机号等可猜测密码。

将完整 YAML 和完整 PDF 保存在本地私有目录（不得提交到 Git）。生成加密包：

```bash
python3 -m pip install pyyaml cryptography
python3 scripts/encrypt_resume.py \
  --source /path/to/private/resume.yaml \
  --pdf /path/to/private/resume.pdf \
  --output Orz/static/resume/wangzhizhou-private.enc
```

脚本交互读取密码并确认；明文文件、密码文件、预览加密包均不要提交。生产发布前须单独配置经确认的
加密包注入发布产物，不能只合并 UI 就宣称完整版已上线。更新密码需要重新生成和部署加密包；
旧加密包或已下载的 PDF 仍可能被旧密码访问。Git 仓库的历史明文信息不是此功能能够删除的，
需要单独进行历史治理。CI 使用合成数据验证正确/错误密码、篡改检测、解锁、重新上锁及 PDF 访问，
不会使用真实隐私信息或真实密码。
