from dataclasses import dataclass


@dataclass(frozen=True)
class ChaosConfig:
    model_timeout: bool = False
    tool_error: str = ""
    rate_limit: bool = False


class ChaosError(RuntimeError):
    pass


def maybe_break_model(chaos: ChaosConfig) -> None:
    if chaos.model_timeout:
        raise TimeoutError("CHAOS: mô phỏng model timeout")


def maybe_break_tool(chaos: ChaosConfig, tool_name: str) -> None:
    if chaos.tool_error and chaos.tool_error == tool_name:
        raise ChaosError(f"CHAOS: mô phỏng lỗi công cụ {tool_name}")
    if chaos.rate_limit:
        raise ChaosError("CHAOS: mô phỏng rate limit")
