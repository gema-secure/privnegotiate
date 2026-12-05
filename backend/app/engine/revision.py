"""提案反馈后的最小修订建议：只使用本人反馈与公共场景信息。"""

from __future__ import annotations

from app.llm.maas_client import LlmUnavailable, TextLlmClient
from app.models.business import Negotiation
from app.schemas.commands import ProposalFeedbackCommand

_SYSTEM_PROMPT = (
    "你是协商应用的修订建议助手。只依据本人反馈、公开场景与提案版本，"
    "给出一条具体、可执行的修订建议，不得猜测或引用其他成员的任何私密条件。"
    "只输出一句中文建议，不要解释过程。"
)


def build_revision_suggestion(
    negotiation: Negotiation,
    command: ProposalFeedbackCommand,
    client: TextLlmClient | None,
) -> tuple[str | None, str, bool, str | None]:
    if command.decision == "accept":
        return None, "manual", False, None
    if client is not None and client.enabled:
        try:
            output = client.chat(
                _SYSTEM_PROMPT,
                (
                    f"场景：{negotiation.scenario_key}\n"
                    f"提案版本：{command.result_version}\n"
                    f"反馈决定：{command.decision}\n"
                    f"本人调整请求：{command.adjustment_request}\n"
                    f"本人可选原因：{command.reason or '未填写'}"
                ),
                max_tokens=300,
            )
            suggestion = output.strip()
            if suggestion:
                return suggestion[:500], "llm", False, None
        except LlmUnavailable:
            pass
    return (
        "已记录您的调整请求，请重新确认本人需求后由系统重新校验并生成下一版提案。",
        "template",
        True,
        "template_fallback",
    )