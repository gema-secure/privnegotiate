#!/usr/bin/env bash
# 部署验收：健康检查 + 业务级验收（创建、公共视图、本人视图）。
# 用法：bash deploy/verify.sh http://127.0.0.1        # 本机
#       bash deploy/verify.sh http://<ECS 公网 IP>    # 云上
set -euo pipefail

BASE="${1:-http://127.0.0.1}"

python3 - "$BASE" <<'PY'
import json
import sys
import urllib.error
import urllib.request

base = sys.argv[1].rstrip("/")
root = base[:-4] if base.endswith("/api") else base
api_base = root + "/api"


def call(method: str, path: str, payload=None, token=None, root_path=False):
    data = None if payload is None else json.dumps(payload).encode("utf-8")
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    url = (root if root_path else api_base) + path
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read()
            return resp.status, json.loads(body) if body else None
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


status, health = call("GET", "/healthz", root_path=True)
if status == 404:
    status, health = call("GET", "/healthz")
print("healthz:", status, health)
if status != 200 or not isinstance(health, dict) or health.get("db") != "ok" or health.get("redis") != "ok":
    sys.exit("健康检查未通过。注意 db=ok 只代表 SELECT 1 能连通，不能代替业务验收。")

payload = {
    "title": "寝室部署验收",
    "initiator_name": "deploy-check",
    "scenario": "dorm",
    "candidate_source": "elicited",
    "member_count": 3,
    "candidates": [],
    "budget_cents": 0,
    "exact_count": 1,
    "round_limit": 3,
}
status, created = call("POST", "/negotiations", payload)
print("create:", status, created if status != 201 else {"negotiation_id": created.get("negotiation_id")})
if status != 201:
    sys.exit("业务验收失败：创建协商未返回 201，通常是迁移未执行或表结构不匹配。")
if created.get("status") != "PREPARING":
    sys.exit("业务验收失败：空候选寝室未进入 PREPARING。")

negotiation_id = created["negotiation_id"]
member_token = created.get("member_token")
if not member_token:
    sys.exit("业务验收失败：创建响应缺少成员令牌。")

status, public = call("GET", f"/negotiations/{negotiation_id}/public", token=member_token)
print("public:", status, public.get("status") if isinstance(public, dict) else public)
if status != 200:
    sys.exit("业务验收失败：携带成员令牌读取公共视图失败。")
if public.get("scenario_key") != "dorm":
    sys.exit("业务验收失败：服务端未持久化寝室场景。")
if public.get("domain_config", {}).get("selection_mode") != "single_protocol_v1":
    sys.exit("业务验收失败：寝室场景选择内核标识不正确。")

status, mine = call("GET", f"/negotiations/{negotiation_id}/me?wording=template", token=member_token)
print("me:", status, mine.get("status") if isinstance(mine, dict) else mine)
if status != 200 or mine.get("member", {}).get("role") != "initiator":
    sys.exit("业务验收失败：本人视图或成员角色不正确。")

revision = created["input_revision"]
status, requirements = call(
    "POST",
    f"/negotiations/{negotiation_id}/me/requirements",
    {"requirements": [], "request_id": "deploy-requirements-1", "expected_input_revision": revision},
    token=member_token,
)
print("requirements:", status, requirements.get("requirements_version") if isinstance(requirements, dict) else requirements)
if status != 200:
    sys.exit("业务验收失败：保存本人需求失败。")
revision = requirements["input_revision"]

drafts = [
    {
        "name": f"寝室协议 {index}",
        "attributes": {"quiet_after": 270 + index * 30, "main_light_off_at": 300 + index * 30},
        "cost_cents": 0,
        "cost_status": "free",
        "source": "manual",
        "shared": True,
    }
    for index in range(1, 4)
]
status, draft_body = call(
    "POST",
    f"/negotiations/{negotiation_id}/candidate-drafts",
    {"drafts": drafts, "generate": False, "context": {}, "request_id": "deploy-drafts-1", "expected_input_revision": revision},
    token=member_token,
)
print("drafts:", status, len(draft_body.get("drafts", [])) if isinstance(draft_body, dict) else draft_body)
if status != 201:
    sys.exit("业务验收失败：创建候选草稿失败。")

status, published = call(
    "POST",
    f"/negotiations/{negotiation_id}/candidates/publish",
    {
        "draft_ids": [item["draft_id"] for item in draft_body["drafts"]],
        "request_id": "deploy-publish-1",
        "expected_input_revision": draft_body["input_revision"],
    },
    token=member_token,
)
print("publish:", status, published.get("status") if isinstance(published, dict) else published)
if status != 200 or published.get("status") != "COLLECTING_BOTTOMLINE":
    sys.exit("业务验收失败：候选发布后未进入底线收集。")
if published.get("candidate_version") != 1:
    sys.exit("业务验收失败：候选版本未递增到 1。")

print("业务验收通过：negotiation_id=%s，scenario=dorm，candidate_version=1" % negotiation_id)
PY
