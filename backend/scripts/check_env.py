"""检查本地 Python/虚拟环境是否与项目锁定的 3.12 环境一致。"""

from __future__ import annotations

import sys


def main() -> int:
    if sys.version_info[:2] != (3, 12):
        print(
            f"环境错误：需要 Python 3.12，当前为 {sys.version.split()[0]}。"
            "请删除并从 Python 3.12 重建 .venv。"
        )
        return 1
    try:
        import pydantic
        import pydantic_core
    except Exception as exc:
        print(f"环境错误：pydantic / pydantic_core 导入失败：{exc}")
        return 1
    print(
        f"环境正常：Python {sys.version.split()[0]}，"
        f"pydantic {pydantic.VERSION}，pydantic_core {pydantic_core.__version__}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())