# 来源与实现定位

核验日期：2026-12-01。无需先取得本机归档包，可以直接查看在线页面与浏览器开发者工具。此索引记录研究依据，不保证原站以后保持相同资源文件名。

## 在线入口

- [首页](https://lusion.co/)：首屏、视频预览、作品网格、隧道及页尾。
- [about](https://lusion.co/about)：峡谷、团队粒子、客户标识、奖项列表、能力卡组。
- [能力卡组定位](https://lusion.co/about?JUMP_SECTION=about-capability&JUMP_OFFSET=2)：采用站点发布版本支持的区块跳转参数，若未来失效则从 about 向下浏览。
- [官方 MIT 滚动示例](https://github.com/lusionltd/WebGL-Scroll-Sync)及[演示](https://webgl-scroll-sync.lusion.co/)：研究原生滚动与 DOM/WebGL 对齐。

## 核验过的发布资源

| 文件 | 在线地址 | 字节数 | SHA-256 |
|---|---|---|---|
| 首页 HTML | [查看](https://lusion.co/) | 59758 | `2c11d830e186624ef651bd451ece84171886f6916051a12a71bcf584ba6eb349` |
| about | [查看](https://lusion.co/about) | 59874 | `8ca65fdaeb72ec291bbb6612a342af3b9e29d0754c43f25cf194f95bbae9b63f` |
| hoisted.CUO_IjfL.js | [查看](https://lusion.co/_astro/hoisted.CUO_IjfL.js) | 1251728 | `b453312bc9b3ae3bdd64b4e57231ed06cd2cef222a26379288925afb4ae57a37` |
| about.CNa9RfUh.css | [查看](https://lusion.co/_astro/about.CNa9RfUh.css) | 90367 | `f88b2a61d89b451fdc3e130e25050602c0c377482dd14fc404bf1a59cf6258b4` |

原发布脚本内没有有效 Source Map 指引，内含 Three.js 及站点运行时。浏览器开发者工具 Sources 打开脚本并格式化后，以以下类名查找；不要把本机格式化副本的历史行号当成原站固定行号。完整元数据见 [source-index.json](source-index.json)。

## 实现类导航

| 类名 | 历史格式化副本起始行 |
|---|---|
| `HomeBalloons` | 28156 |
| `HomeBalloonsPhysics` | 28041 |
| `HomeHeroSection` | 29866 |
| `HomeReelSection` | 31983 |
| `ProjectItem` | 32744 |
| `ProjectItemList` | 33011 |
| `GoalSectionRanges` | 36487 |
| `GoalTunnels` | 36896 |
| `GoalBlackTunnel` | 33619 |
| `GoalWhiteTunnel` | 35476 |
| `GoalTunnelGlass` | 35624 |
| `HomeGoalSectionTunnelTitle` | 37148 |
| `AboutHero` | 41291 |
| `AboutHeroParticlesSimulation` | 39752 |
| `AboutHeroParticles` | 40002 |
| `AboutHeroScatter` | 39876 |
| `AboutHeroLightField` | 39637 |
| `AboutHeroRocks` | 40194 |
| `AboutHeroGround` | 40387 |
| `AboutHeroFog` | 40788 |
| `AboutHeroFaces` | 40934 |
| `AboutHeroLetters` | 41175 |
| `AboutWhoSection` | 42304 |
| `WhoSubsectionTeam` | 41854 |
| `AboutClientSection` | 42525 |
| `AboutAwardSection` | 44218 |
| `AboutCapabilitySection` | 44463 |
| `Header` | 38067 |
| `TextAnimationHelper` | 41795 |
| `TransitionOverlay` | 46836 |
| `Preloader` | 50306 |
| `EndSection` | 46498 |
| `FlipSim` | 45598 |
| `FlipAnimation` | 46152 |
| `ScreenPaint` | 27736 |
| `ScreenPaintDistortion` | 48240 |
| `FooterSection` | 36223 |
| `ScrollNavSection` | 46730 |
| `ScrollManager` | 47489 |
| `UfxMesh` | 30019 |
| `SecondOrderDynamics` | 26017 |

## 归档可用性

工作区曾保存 167 个发布资源文件、41 个类摘录和 13 个区块标记摘录。原归档包在整理者本地；本仓库的分类、实施指南及现有组件足以启动开发，不把取得该压缩包设为前置条件。

需要复核某个实现时，B 在在线页面开发者工具中查找对应类、DOM ID 与 CSS，记录本次观察日期及截图；若原站不可用，按实施指南从现有组件开发，在线复核项标记待核验即可。

官网自定义滚动不直接替换本项目原生滚动；公开发布文件不等同于完整源码工程或整站开源许可。
