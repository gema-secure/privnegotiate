# 已确认的前端基线与后续交接

确认日期：2026-12-01。用户已确认当前粒子、亮点回溯和翻面效果作为后续开发基础。后续成员直接在项目 `frontend/` 中迭代，不另建一套前端替换本版。

## 当前项目中的正式入口

| 页面 | 实现与数据来源 | 访问范围 |
|---|---|---|
| 本人回溯 `/n/:id/me/history` | `HistoryPage.vue` → `ChoiceOrbit.vue` → `experience/orbitScene.ts`；读取本人历史与公共结果。滚动抬升镜头，沿亮点回看选择，末尾展示已结束的共同方案 | 只有令牌对应的本人；发起者无他人历史读取特权 |
| 共同结果 `/n/:id/result` | `ResultPage.vue` → `ChoiceOrbit` 的 `public-plan` 展示 → `SharedPlanDeck.vue`；粒子方案、鼠标波纹和翻面卡组均使用公共结果。公开展示传入空个人记录列表 | 本协商有效成员；不请求个人历史，不展示个人选择导航 |
| 示例 `/experience` | `ExperiencePreview.vue`，只使用固定合成样例；首页“体验选择星轨”可进入 | 示例可公开查看，不读取真实协商 |

公开结果保留待确认、未确认及有异议等状态语义。粒子画面最多概览前三项，完整结果清单/卡组仍保留全部项目。新场景不靠复制示例数据接入真实结果。

## 已确认源码快照

- `accepted-2026-12-01.zip`：用户确认时的 54 个前端源文件、配置、锁文件和现有测试；不含依赖目录、构建产物或环境变量文件。
- `accepted-2026-12-01.json`：对应文件的 SHA-256；代码基础提交为 `1a074de`，快照包含其后的前端工作区改动，不能只检出这个旧提交就认为已拿到新版。
- `particle-readable-still.png`、`particle-readable-wave.png`、`particle-readable-mobile.png`：已确认的桌面静态、波纹及手机参考图。
- `integrated-result-desktop.png`、`integrated-result-mobile.png`：接入项目正式结果页后的截图；数据为接口模拟样例。
- `integration-2026-12-01.json`：正式页面的浏览器验收记录，覆盖公共粒子/卡组、无私人历史请求、手机、未确认/有异议状态、本人回溯和访客拦截。验证使用模拟 API，不代表云部署验收。

快照用于核对与取回单个文件。后续代码以当前 `frontend/` 为准；正式结果页的公共粒子接入是在快照之上完成的项目集成。集成没有替换全局页面结构或另引入一套框架。

## 后续改进方式

成员 B 主笔全部前端文件和依赖，成员 A 主笔接口、私密权限、部署与后端回归。详细分工见 [团队执行文档](../两人分工与功能迭代方案.md)。

参考优先级：用户已确认的本版体验 → [Lusion 官方网站](https://lusion.co/)与 [about 页](https://lusion.co/about)的视觉/交互 → [Lusion 官方 GitHub 账号](https://github.com/lusionltd)中适用的示例。已确认适用的官方示例是 [WebGL-Scroll-Sync](https://github.com/lusionltd/WebGL-Scroll-Sync)，MIT，适合研究 DOM/WebGL 滚动同步和移动端裁切处理。

2026-12-01 已将官网首页/about 的公开发布资源归档到工作区 `frontend-references/2026-12-01-lusion-site/`：含原 HTML/JS/CSS、已加载资产、可读副本、41 个实现类摘录、13 个区块模板、截图和本地回放脚本。效果分类 E01～E17、业务模板 T1～T6 和改进方向 R1～R5 见 [团队执行文档第 8.2 节](../两人分工与功能迭代方案.md#82-网站发布资源归档效果分类与推荐思考)。原归档包仍在整理者本地。随仓库提供的 [效果分类](../lusion-reference/EFFECTS_CATALOG.md)、[在线来源索引](../lusion-reference/SOURCES.md)及 [A/B 实施指南](../lusion-reference/IMPLEMENTATION.md)已经补齐，无需等归档包即可开始 R1/R5。官网卡组已在 `AboutCapabilitySection` 中定位，优先研究该实现的节奏与设备分支；整站发布包不等于独立开源组件，业务组件继续自行适配。

第三方 [卡组翻转示例](https://github.com/gobinda-das-dev/lusion-3d-card-yt)、[LusionCard](https://github.com/Q4zerr/LusionCard)仅作为视觉参考，不标为官方开源；此前未发现其许可证，产品组件继续自行实现。参考资料保存在工作区 `frontend-references/2026-11-30/`，该目录在项目仓库之外，需要查看时由团队共享。

每次改进在一个小 PR 中说明：参考 URL/仓库与版本、借鉴哪一处、修改哪些文件、对比截图、滚轮/鼠标/触屏检查、性能与权限影响。先优化当前回溯的镜头节奏、粒子中文清晰度、波纹恢复、卡片布局，再逐页统一创建、作答、确认和结果页面的质感。

保留用户已确认的行为：亮点对应本人实际记录；方案文字由粒子组成并受到波纹扭曲；停止鼠标后字形恢复；公开最终方案可翻面；手机、减少动画和 WebGL 降级可用。新增特效必须服务于对应页面的信息，不能改变确认状态或扩大数据可见范围。

## 启动与验证

```powershell
cd frontend
npm ci
npm run dev
```

启动页为本机 Vite 地址，示例路径为 `/experience`；正式业务页面需要原有后端及当前协商的本人参与身份。

```powershell
npm run build
npm test
```

后端历史权限相关检查在仓库根目录运行：

```powershell
.venv/Scripts/python.exe -m pytest -q backend/app/tests/test_history_privacy.py backend/app/tests/test_public_access.py backend/app/tests/test_auth.py backend/app/tests/test_membership.py
```

每次合并保留桌面/手机效果对比，并验证公开结果页没有 `/me/history` 请求。云端正式部署验收按项目部署文档进行。
