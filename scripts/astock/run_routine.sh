#!/usr/bin/env bash
# A股 Claude harness 定时节律运行器。
#
# 用法： run_routine.sh <routine>
#   routine ∈ premarket | intraday | review | screen | analyze
#
# 行为：先做 A 股交易日门控（非交易日直接跳过），再以 headless 方式调用
# Claude CLI 执行对应 astock-* 技能，输出追加到 reports/astock/_cron/<routine>.log。
# 供 cron / launchd 调用；不会自行写入你的 crontab。
#
# 依赖：仓库根存在 .venv（python 环境）与 claude CLI；.env 已配置数据源 key。
set -euo pipefail

ROUTINE="${1:-}"
if [[ -z "${ROUTINE}" ]]; then
  echo "usage: run_routine.sh <premarket|intraday|review|screen|analyze>" >&2
  exit 2
fi

# 切到仓库根（本脚本位于 scripts/astock/ 下）
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "${REPO_ROOT}"

PY="${REPO_ROOT}/.venv/bin/python"
[[ -x "${PY}" ]] || PY="python3"

LOG_DIR="${REPO_ROOT}/reports/astock/_cron"
mkdir -p "${LOG_DIR}"
LOG_FILE="${LOG_DIR}/${ROUTINE}.log"

STAMP="$(date '+%Y-%m-%d %H:%M:%S')"

# A 股交易日门控：非交易日（退出码非 0）直接跳过，避免空跑。
if ! "${PY}" scripts/astock/trading_day.py >/dev/null 2>&1; then
  echo "[${STAMP}] 非 A 股交易日，跳过 ${ROUTINE}" >> "${LOG_FILE}"
  exit 0
fi

# 允许通过环境变量覆盖 claude 可执行文件与额外参数。
CLAUDE_BIN="${CLAUDE_BIN:-claude}"
PROMPT="请执行 astock-${ROUTINE} 技能，按其剧本完成本节律的分析并产出报告（仅 A 股、研究参考、非投资建议）。"

echo "[${STAMP}] 开始 ${ROUTINE}" >> "${LOG_FILE}"
# -p 进入 headless（print）模式；权限模式按需调整。
"${CLAUDE_BIN}" -p "${PROMPT}" >> "${LOG_FILE}" 2>&1 || {
  echo "[${STAMP}] ${ROUTINE} 运行失败（见上文）" >> "${LOG_FILE}"
  exit 1
}
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 完成 ${ROUTINE}" >> "${LOG_FILE}"
