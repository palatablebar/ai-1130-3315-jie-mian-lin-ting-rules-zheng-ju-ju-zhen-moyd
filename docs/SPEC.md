# 街面临停规则证据矩阵 · 业务规格

路政热线坐席提交临停许可位置与时间追问。定位方向和路段，切分跨小时管制窗口并逐格检索条文，冲突或权限不足时保留未知格。

最终输出为区间逐格标证的临停答复。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `kerb_context`

末轮取指定时间段，延续来电人给出的最近道路和方向，坐席文本不覆盖道路事实。来电人另报要连续停放多久时，从对话里读出连续分钟数写入 `permit_focus.continuous_minutes`（未报为 `null`）。

输入字段 `dialogue`（rows）、`roads`（words）。

可复算核对项 `permit_focus.road`、`permit_focus.direction`、`permit_focus.bounds.1.minute`、`permit_focus.continuous_minutes`。

### `street_editions`

仅索引问题道路、方向、当前日和通话可公开使用的规则。

规则更新只涉及部分时段：较新版本（`valid_from` 更晚）或显式 `supersedes` 指向的条文，只在重叠分钟上使旧条文失效，未重叠部分继续有效。

通话不可公开使用（不在 `visibility` 中）的条文不进入检索语料，其编号、原文与精确时段都不落地。当这类内部禁令或内部更正触及公开条文时，公开条文整条转为受限覆盖，写入 `permit_focus.restricted_spans`，且始终以公开条文自身边界表示，不暴露内部边界。

输入字段 `permit_focus`（obj）、`day`（int）、`visibility`（words）、`rules`（rows）。

可复算核对项 `eligible_street_rules.1.id`、`redacted`、`permit_focus.restricted_spans`。

### `interval_lattice`

按通话范围、固定分格和法规端点分割，确保每格条件不变。受限覆盖不额外切分，避免以内部边界泄露禁令时段。

输入字段 `permit_focus`（obj）、`eligible_street_rules`（rows）、`grid_step`（int）。

可复算核对项 `review_cells`。

### `restriction_lookup`

各格只标注完全覆盖的可信条款，多个效力类型并存时标记冲突。

输入字段 `review_cells`（rows）、`eligible_street_rules`（rows）、`trusted_ids`（words）。

可复算核对项 `annotated_cells.1.state`、`annotated_cells.1.evidence.0.id`。

### `permit_response`

汇总已有证据并保留未知区间。任何未决格都阻止签发全时段许可说明。

被受限覆盖命中的公开许可格转为 `restricted`、清空证据，不签发也不进坐席话术；转派条目不含原文、编号或精确时段。命中公开禁止格则维持禁止结论。

来电人报明连续停放时长时，只认最长一段连续可停窗口；零散可停分钟数之和不能凑够，最长窗口不足即判 `INSUFFICIENT_CONTINUOUS_WINDOW`，不予签发。

输入字段 `permit_focus`（obj）、`annotated_cells`（rows）、`redacted`（int）。

可复算核对项 `decision`、`resolved_minutes`、`states`、`longest_continuous_minutes`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
