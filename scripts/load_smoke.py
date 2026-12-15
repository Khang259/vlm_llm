"""Load smoke: gọi lặp plan/flags/canary (không load GPU)."""

import time

from app.application.plan_write import PlanWrite
from app.infrastructure.ops.canary import in_canary
from app.infrastructure.ops.feature_flags import FeatureFlags


def main() -> None:
    planner = PlanWrite("Asia/Ho_Chi_Minh")
    flags = FeatureFlags()
    started = time.perf_counter()
    n = 300
    for i in range(n):
        planner.execute(f"tạo nhắc task{i} vào ngày mai 9h", "load-user")
        planner.execute("nhắc team họp lúc 9h ngày mai", "load-user")
        _ = in_canary(f"user-{i}", 25)
        _ = flags.tool_enabled("list_documents")
    elapsed = time.perf_counter() - started
    rps = n / elapsed if elapsed else 0
    print(f"iterations={n} elapsed={elapsed:.3f}s rps~={rps:.1f}")
    print("PASS load_smoke")


if __name__ == "__main__":
    main()
