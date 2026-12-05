# 私密协商器（和议）

3–15 人小组在预算与数量约束下分别表达偏好，由系统逐轮补问、收窄并求出当前估计模型下的组合方案。当前显式支持聚餐、团建、出游与通用场景；它们共用 `bundle_selection_v1` 组合选择内核，不代表已经支持自动行程规划或通用排期。

- 后端：FastAPI + SQLAlchemy/Alembic + MySQL + Redis + OR-Tools CP-SAT
- 前端：Vue 3 + TypeScript + Vite
- 前端展示：Three.js 亮点回溯、粒子方案与鼠标波纹、公开方案翻面卡组，已接入本人历史页和正式结果页
- LLM（可选）：华为云 MaaS，用于底线解析、问题措辞、顾虑整理；关闭后核心协商完整可跑

## 解决什么问题

群体决策的难点不是"没有方案"，而是"没人愿意先说出自己的真实偏好"：

- 公开讨论会让强势成员主导，沉默成员被代表；
- 直接投票只能表达"要/不要"，无法表达预算、数量、整组禁忌等硬约束；
- 一旦有人提出顾虑，往往以"算了"收场，缺少可审计的处理路径。

本项目的做法是把偏好收集与方案求解分离：成员只在本人视角作答，系统在服务端完成约束编译与组合求解，公共视野只看到候选、推荐与整体阶段。

成员治理和强制移除授权已实现，规则、接口边界与部署迁移见 [MEMBER_LIFECYCLE.md](MEMBER_LIFECYCLE.md)。

## 核心流程

1. **发起**：创建协商，导入候选清单（单次 13–30 项）、预算与数量约束、整组禁选项。
2. **私密作答**：成员通过邀请链接独立作答，可标记"能接受/最想要"，也可声明两类底线（整组避开、本人不参与并给出替代要求）。
3. **组合求解**：把硬约束编译为 CP-SAT 模型，在 `mean_fair` 目标（平均效用与最差成员效用的加权）下求解可行组合。
4. **补问收窄**：挑战池结合组合差异、不确定性、公平因子、作答负担和类别覆盖进行启发式派题；只有在最优解、完整破同分、版本一致且有新明确证据时，连续两轮相同组合才累计稳定。
5. **私下确认**：推荐方案下发到每位成员本人，当前参与成员针对同一版本全部接受才结束；任一成员拒绝则进入顾虑处理，不把稳定或超时当作同意。
6. **顾虑闭环**：成员可私下提交顾虑，系统明确告知保密例外与转交范围，由发起者决定继续或停止。

## 设计原则

- **硬约束不可妥协**：预算、数量、整组禁选、个人底线、替代要求在推荐组合中零违规，不做"先求解后过滤"；当前方案若必须依赖未知属性才能满足硬底线，核实前禁止接受定案。
- **成员间最小披露**：个人答案、理由、效用与调度分值不进入公共 DTO 或普通日志；服务端数据库仍保存业务事实，本系统不是端到端加密或安全多方计算。
- **未知不等于无解**：只有求解器证明不存在可行组合才返回无解，未计算、异常或属性事实未确认不得冒充无解。
- **算法模块无副作用**：约束、偏好、求解、调度、诊断只接收显式输入与种子，不读数据库、缓存、系统时间，不调用 LLM。
- **RDS 为权威事实，Redis 为投影**：先落库再投影，缓存失效可重建，历史不丢。
- **服务端校验权限**：前端不作为信任边界，邀请凭证与成员身份均在服务端校验。

## 目录结构

```text
backend/
  app/
    api/           HTTP 接口（协商、轮次、本人视图、顾虑、菜单、健康检查）
    engine/        状态机、封轮、确认、事件、投影
    constraints/   约束 DSL、编译与可行性预检
    preference/    接受预测、顶项模型、保守区间
    solver/        CP-SAT 公平求解、挑战池、DP 基线
    scheduler/     提问调度与覆盖
    diagnostics/   保守界与风险诊断
    llm/           MaaS 三入口（可整体关闭）
    workers/       outbox → Redis 投影 worker
    simulation/    模拟实验：生成器、作答者、指标、网格
    tests/         pytest 测试（277 项）
  alembic/         数据库迁移
  Dockerfile
frontend/
  src/
    pages/         创建、加入、作答、底线、顾虑、确认、结果、历史等页面
    components/    候选卡片、消息气泡、二维码等
    chat/          聊天式协商的派生逻辑
deploy/
  compose.yaml     Nginx + API + worker + migrate + MySQL + Redis 编排
  nginx/           前端构建与反向代理配置
  .env.example     容器部署环境变量模板
  verify.sh        健康检查 + 业务级验收脚本
  部署说明.md       ECS + RDS + DCS 部署步骤与常见失败点
experiments/       固定种子实验的原始结果与复现脚本
```

## 快速开始

### 1. 环境

- Python 3.12.14、Node 24.16.0、npm 11.x
- MySQL 8.0.45 与 Redis 7.4.2（SQLite 仅供本地演示/测试）

完整的 Windows/Linux 操作、配置、迁移、worker、超时及故障恢复说明见 [DEPLOYMENT.md](DEPLOYMENT.md)。CI 使用相同依赖锁文件运行。

### 2. 后端

```bash
cd backend
python -m venv ../.venv
../.venv/Scripts/pip install -r requirements.lock.txt   # Windows
# source ../.venv/bin/activate && pip install -r requirements.lock.txt   # macOS/Linux
../.venv/Scripts/python.exe scripts/check_env.py

python ../scripts/configure.py  # 生成独立密钥；按需修改 DATABASE_URL / REDIS_URL
../.venv/Scripts/alembic upgrade head
../.venv/Scripts/uvicorn app.main:app --reload --port 8000
```

仓库根目录的 `.python-version` 固定为 `3.12`；若 IDE 提示重建虚拟环境，请确认使用 Python 3.12.14，不要用系统默认的 3.14 覆盖 `.venv`。

服务启动后可访问 `http://127.0.0.1:8000/healthz` 与 `http://127.0.0.1:8000/docs`（非 prod 环境）。

### 3. 前端

```bash
cd frontend
npm ci
npm run dev     # http://127.0.0.1:5173，/api 自动代理到 :8000
```

用户已确认本版为后续前端基线。本人回溯位于 `/n/:id/me/history`，公共粒子方案和卡组位于 `/n/:id/result`；首页“体验选择星轨”进入 `/experience` 合成示例。后续成员在当前代码上参考 Lusion 的开源示例或网站效果继续改进，入口、源码快照与范围见 [前端基线与交接](docs/frontend-baseline/README.md)，两人职责见 [分工与功能迭代方案](docs/两人分工与功能迭代方案.md)。

### 4. 容器编排

```bash
# 在仓库根目录执行；尚未生成 .env 时先运行 python scripts/configure.py
docker compose --env-file .env -f deploy/compose.yaml up --build -d
```

云上（ECS + RDS + DCS）改用 `docker compose up -d --build`，不启本地 MySQL/Redis。完整步骤、验收标准与常见失败点见 [`deploy/部署说明.md`](deploy/部署说明.md)。

启动链路为 `mysql healthy → migrate(alembic upgrade head) → api + worker → api 健康 → web`。源码不自动建表，跳过迁移会出现 `/healthz` 显示 `db=ok` 而业务接口全部报错。

## 测试

```bash
# 仓库根目录，先激活本机重新创建的虚拟环境
python -m pytest -q
python backend/scripts/contract_snapshot.py --check
cd frontend
npm test
npm run build
```

当前基线：277 项全部通过，覆盖约束编译、n≤12 全枚举对照、偏好数值检查、权限越权、幂等与失败路径、公共进度接口的访问边界（`test_public_access.py`），以及本人历史隔离与禁缓存回归（`test_history_privacy.py`）。2026-12-01 合入组员分支后，前端 11 项测试与生产构建通过。

## 模拟实验

实验使用固定种子，结果与复现脚本归档在 `experiments/`：

```bash
cd backend
# 消融与配对可操纵性
../.venv/Scripts/python.exe -m app.simulation.grid --seeds 1001-1050 \
  --strategies heuristic --policies honest \
  --scenarios size_d3_n13,size_d4_n20,size_d6_n30,cond_minority,cond_heterogeneous,cond_skip_30 \
  --ablations no_category_sharing,no_top_likelihood,flat_top,fixed_unknown,no_personal_challenger,no_interval_challenger,no_exploration,no_load \
  --manipulation --workers 12 --output ../experiments/ablation-2026-10-26.json

# λ 曲线
../.venv/Scripts/python.exe -m app.simulation.grid --seeds 1001-1050 \
  --strategies heuristic --policies honest \
  --scenarios size_d3_n13,size_d4_n20,size_d6_n30,cond_minority,cond_heterogeneous,cond_skip_30,cond_tight_budget,cond_k3 \
  --ablations lam0,lam5,lam75 --manipulation --workers 10 \
  --output ../experiments/lambda-curve-2026-10-26.json

# 10–15 人规模补充
../.venv/Scripts/python.exe -m app.simulation.grid --seeds 1001-1050 \
  --strategies heuristic --policies honest \
  --scenarios size_d10_n20,size_d12_n20,size_d15_n20 \
  --workers 8 --output ../experiments/scale-10-15-50seeds-2026-11-19.json
```

规模补充结果（50 seeds）：10/12/15 人平均遗憾 0.0099/0.0106/0.0079，硬约束违反 0，平均求解 0.055–0.065 秒。

## 当前状态与限制

已完成：约束编译与 CP-SAT 求解、偏好估计、挑战池提问、封轮与确认闭环、顾虑流程、outbox 投影、MaaS 三入口降级、菜单导入与识别、前端全流程、公共进度接口的成员令牌鉴权。

公共进度仅本协商成员可见：`GET /negotiations/{id}/public` 必须携带该协商成员的 Bearer 令牌；无凭证、邀请凭证、无效/停用令牌和跨协商令牌均返回 401。该接口只返回公共字段白名单，不包含他人的回答、理由、底线来源或个人效用。邀请页加入前不预览协商内容；已有成员身份直接复用。

尚未完成，材料中不得声称已完成：

- 华为云 RDS/Redis 开通与公网部署；
- 演示模式与真实数据的隔离；
- 真实 Redis Lua 门控的云上验证；
- 真人 A/B 试用（模拟实验的真值与估计模型同族，只能验证求解器与管线，不能证明模型适合真人）；
- 开源所需的 LICENSE；仓库内已有部署编排与说明，但尚未在真实容器和云上验证。

## 文档

- [`HANDOVER.md`](HANDOVER.md)：赛题约束、算法规格、契约、批次与红线
- [`docs/两人分工与功能迭代方案.md`](docs/两人分工与功能迭代方案.md)：当前两人执行分工、文件归属、基于已确认前端继续迭代的要求
- [`docs/frontend-baseline/README.md`](docs/frontend-baseline/README.md)：已确认前端源码快照、正式入口、Lusion 参考与验证方式
- [`HARDENING.md`](HARDENING.md)：本轮 20 项改进、行为变化与验证记录
- [`DEPLOYMENT.md`](DEPLOYMENT.md)：固定依赖、配置生成、完整部署与恢复操作
- [`HANDOVER-2026-10-25-全量改动汇总.md`](HANDOVER-2026-10-25-全量改动汇总.md)：2026-10-25 全量改动与验证记录
- [`docs/两人分工与功能迭代方案.md`](docs/两人分工与功能迭代方案.md)：**团队执行真源**（2026-11-30 方案、2026-12-01 修订）；与旧文档冲突时以本方案为准
- [`docs/contracts/`](docs/contracts/README.md)：新增接口契约、字段权限表与前端 mock JSON 样例
- `../ict2026/项目文档/`：技术设计历史文档与参赛总体规划（不在本仓库；分工安排以仓库内新方案为准）

## 许可证

尚未选定。开源发布前需补齐 LICENSE 文件。
