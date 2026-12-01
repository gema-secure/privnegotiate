# 官网效果、区块模板与项目改进思路

依据：2026-12-01 从 [首页](https://lusion.co/) / [about](https://lusion.co/about) 获取的公开 HTML、发布脚本、CSS 与浏览器截图。表中“模板”指页面区块结构；“实现类”来自发布包，不代表可直接安装的独立组件。本仓库提供自主撰写的研究总结；在线原站、发布包定位和哈希见 [来源索引](SOURCES.md)。上手步骤及验收见 [实施指南](IMPLEMENTATION.md)。

## 效果分类与实现定位

| 编号 / 类别 | 页面实际区块与效果 | 已定位的实现 / 标记 | 在本项目中的推荐思考 |
|---|---|---|---|
| **E01 · 三维首屏** | 首页 `#home-hero`：带材质、光照和相互作用的蓝白立体块体群 | `HomeBalloons`、`HomeBalloonsPhysics`；几何与 EXR 材质 | 场景入口可试少量可推动的原创几何体；先控制数量，保持开始按钮清晰 |
| **E02 · 视频与版式** | 首页 `#home-reel`：大标题、说明、视频预览框及播放入口随章节切换 | `HomeReelSection`；`#home-reel-video-placeholder` | 产品介绍或比赛演示页展示短流程；视频入口与真实协商流程分开 |
| **E03 · 候选浏览** | 首页 `.project-item`：两列图文网格、悬停聚焦、深度视差与滚动形变 | `ProjectItem`、`ProjectItemList`；`home.webp` 配 `home_depth.webp` | 旅游/点菜候选试轻视差；普通照片没有深度图时先采用平面缩放，不能把深度效果当作图片自带属性 |
| **E04 · 分段镜头** | 首页 `#home-goal`：画框进入、大字放大、黑白隧道、宇航员及碎裂相关阶段 | `GoalSectionRanges`、`GoalTunnels`、`GoalTunnelGlass` | 借鉴阶段权重和前后连续性，用于回溯到方案的过渡；场景对象换成项目自己的轮廓 |
| **E05 · 峡谷镜头** | about `#about-who`：粒子、月面、人物、岩石、雾与光束随镜头推进 | `AboutHero`、`AboutHeroRocks`、`AboutHeroGround`、`AboutHeroFog`；`camera_spline.buf` | 优化现有镜头曲线、景深层次、亮点出现与停留时机；保留现有原创场景 |
| **E06 · 粒子与光场** | about 开场粒子流、发光粒子与散射 | `AboutHeroParticlesSimulation`、`AboutHeroParticles`、`AboutHeroLightField`、`AboutHeroScatter` | 研究 GPU 位置纹理和分层粒子，优化已有汇聚效果；中文笔画仍确定采样，不能因随机散射长期缺笔 |
| **E07 · 形态切换** | about 团队章节：点阵人脸、姓名/职责、索引、方向与切换反馈 | `AboutHeroFaces`、`WhoSubsectionTeam`、`AboutHeroLetters` | 只借鉴形态插值与索引导航，用于“餐盘/房间/地标 → 方案文字”；不采用人物脸模，不做他人私密回溯切换 |
| **E08 · 滚动章节** | about 自我介绍、文字、团队区域在桌面横向推进，移动布局使用不同阈值 | `AboutWhoSection`；`THRESHOLDS` / `MOBILE_THRESHOLDS` | 本人多轮回溯用少量章节节点；手机保持纵向，不把官网横移流程整体搬入表单 |
| **E09 · 标识走马灯** | about `#about-clients`：多行客户 Logo 循环移动 | `AboutClientSection`；`.about-clients-carousel-line` | 场景标签或功能词的介绍页装饰；不将其他成员的回答做成公共滚动展示 |
| **E10 · 信息列表与大字** | about `#about-award`：分类、计数、细分隔线、文章列表及超大轮廓字 | `AboutAwardSection`；`.about-award-item` | 将列表版式用于公共修改记录与待确认事项；计数来自真实字段，背景文字减弱以保证可读 |
| **E11 · 方案卡组** | about `#about-capability`：四卡聚拢后展开、错峰翻面、轻浮动；手机另有卡片流 | `AboutCapabilitySection`；`.about-capability-card-front` / `-back` | 直接研究官网的时间映射和设备分支，优化已有 `SharedPlanDeck`；新增价值应是长内容和多卡可读性 |
| **E12 · 导航与按钮** | 两页共用胶囊按钮、主题适配、小型展开菜单与文字/箭头切换 | `Header`；`#header-right-menu-btn`、`#header-menu` | 建立本项目的导航、按钮和焦点规范；保留明确的场景、返回和结果入口 |
| **E13 · 文字入场** | 标题/说明按字符、词、行错峰显现，部分文字有随机字符过渡 | `TextAnimationHelper`；各区块 `SplitType` 与裁切容器 | 少量用于标题和阶段说明；方案正文、金额、状态及私密原因直接清晰显示，中文不要照搬英文分词方式 |
| **E14 · 加载与转场** | 预加载数字、进度以及 Canvas 像素/几何遮罩 | `Preloader`、`TransitionOverlay`；`#preloader`、`#transition-overlay` | 创建/生成/确认后给予短反馈；显示真实任务状态，不用假的百分比掩盖未知耗时 |
| **E15 · 结束页互动** | 共用 `#end-section`：大号行动文案、落下的几何碎片与堆积互动 | `EndSection`、`FlipSim`、`FlipAnimation` | 可选做确认完成后的轻量收尾；只有后端确认为结束时触发庆祝，异议和未确认保留各自呈现 |
| **E16 · 指针扭曲** | 页面视觉层对指针轨迹产生有惯性与衰减的扭曲/色差 | `ScreenPaint`、`ScreenPaintDistortion` | 优化现有波纹速度、半径、衰减与最大位移；文字静止后回到清晰形态，不照搬全屏强色差 |
| **E17 · 页尾与下一步** | 共用页尾信息列、返回顶部和继续滚动进入下一页 | `FooterSection`、`ScrollNavSection` | 借鉴信息层级与下一步提示；业务确认、提交和换方案仍需明确点击，不由滚动代替 |

上述均有 DOM/CSS/发布脚本证据。归档时的浏览器观察覆盖首屏、视频预览与作品网格、隧道入口、峡谷、团队、客户、奖项、卡组、菜单和收尾；未完整验证隧道所有阶段、影片播放、全部团队切换或每个加载过渡。代码里存在的分支不等同于已逐个完成交互验收。

## 六类可以借鉴的页面模板

| 模板 | 原站区块与在线查看链接 | 用于本项目时的组织方式 |
|---|---|---|
| **T1：产品介绍与场景入口** | [home-hero](https://lusion.co/?JUMP_SECTION=home-hero) + [home-reel](https://lusion.co/?JUMP_SECTION=home-reel) | 简明产品定位、三个场景入口、小型视觉区域、可选流程预览；主操作无需等待动画 |
| **T2：候选浏览** | [home-featured](https://lusion.co/?JUMP_SECTION=home-featured) | 图片/示意图、候选名称、公共属性与明确选择按钮；寝室改用时间/协议摘要 |
| **T3：个人过程回溯** | [about-who](https://lusion.co/about?JUMP_SECTION=about-who) 与章节节奏 | 本人轮次、本人记录、亮点详情、末尾公共方案；持续使用本人鉴权接口 |
| **T4：共同方案发布** | [about-capability](https://lusion.co/about?JUMP_SECTION=about-capability) | 当前公共粒子方案 + 已有翻面卡组 + 全部项目清单；正背面只含可公开字段 |
| **T5：修改记录与待办** | [about-award](https://lusion.co/about?JUMP_SECTION=about-award) | 版本、变化摘要、公共费用变化、待确认事项；本人私密反馈另设入口 |
| **T6：结束与下一步** | [end-section](https://lusion.co/?JUMP_SECTION=end-section) + [header](https://lusion.co/?JUMP_SECTION=header) / [footer-section](https://lusion.co/?JUMP_SECTION=footer-section) | 显示真实结束状态、完整方案、反馈和返回；保留异议及未确认语义 |

`about-clients` 可作为介绍页标签轮播的次要模板；`about-who-subsection-team` 仅借导航与形态切换。不要将团队人脸模板改成可以浏览各成员私密记录的入口。

## 与五个改进方向的对应关系

| 项目方向 | 对应效果 | 建议先做的原型 |
|---|---|---|
| **R1：连续镜头与章节节奏** | E04 / E05 / E08 | 在现有 `ChoiceOrbit` 里调整一段镜头曲线，验证亮点内容可停留、终点粒子可阅读、原生滚动与跳转正常 |
| **R2：三场景粒子主题** | E06 / E07 | 先做一个原创轮廓到中文名称的变形，继续保留笔画密集采样和波纹恢复 |
| **R3：候选图联动** | E03 | 三张候选图先验证平面视差；有合适深度数据时再比较景深方案，手机保持普通图片入口 |
| **R4：真实方案变化** | E10 / E11 | 等 A 提供公共版本数据后，展示未变、替换、新增、待确认四类信息；变化呈现是本项目的设计 |
| **R5：全流程视觉统一** | E12 / E13 / E14 / E17 | 先统一创建与作答两页的中文字号、间距、按钮、焦点和加载/错误反馈 |

优先 R1 + R5，再按三场景进度做 R2；R3、收尾物理互动等属于可选增强。E11 优化现有卡组，不重新从第三方模板选型。

## 源码阅读时需要分清的边界

- 官网首屏基于三维几何、材质与交互物理；作品图视差依赖深度纹理；两者不是一个可随处套用的 CSS 特效。
- `ScreenPaint` 的速度场/反馈纹理和 `ScreenPaintDistortion` 的后处理组合实现指针效果，不能只复制一个 shader 字符串就预期完整运行。
- 官网中定位的这些类共享 `properties`、`settings`、`fboHelper`、统一渲染循环、资产加载和 DOM 范围计算。业务工程中应重写组件边界、初始化、更新与释放流程。
- 官网自定义滚动与本项目的原生滚动不同；[官方 MIT 滚动示例](https://github.com/lusionltd/WebGL-Scroll-Sync)可用于研究原生滚动对齐。原站实现用于研究，项目自行适配；可按许可复用的官方示例单独记录来源。
- 390px 视口截图、桌面浏览器和本地回放能帮助判断布局，不能代替真机性能、完整无动画路径、权限或业务状态验收。
