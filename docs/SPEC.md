# 街面临停规则证据矩阵 · 业务规格

路政热线坐席提交临停许可位置与时间追问。定位方向和路段，切分跨小时管制窗口并逐格检索条文，冲突或权限不足时保留未知格。

最终输出为区间逐格标证的临停答复。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `kerb_context`

末轮取指定时间段，延续来电人给出的最近道路和方向，坐席文本不覆盖道路事实。

输入字段 `dialogue`（rows）、`roads`（words）。

可复算核对项 `permit_focus.road`、`permit_focus.direction`、`permit_focus.bounds.1.minute`。

### `street_editions`

仅索引问题道路、方向、当前日和通话可公开使用的规则。

输入字段 `permit_focus`（obj）、`day`（int）、`visibility`（words）、`rules`（rows）。

可复算核对项 `eligible_street_rules.1.id`、`redacted`。

### `interval_lattice`

按通话范围、固定分格和法规端点分割，确保每格条件不变。

输入字段 `permit_focus`（obj）、`eligible_street_rules`（rows）、`grid_step`（int）。

可复算核对项 `review_cells`。

### `restriction_lookup`

各格只标注完全覆盖的可信条款，多个效力类型并存时标记冲突。

输入字段 `review_cells`（rows）、`eligible_street_rules`（rows）、`trusted_ids`（words）。

可复算核对项 `annotated_cells.1.state`、`annotated_cells.1.evidence.0.id`。

### `permit_response`

汇总已有证据并保留未知区间。任何未决格都阻止签发全时段许可说明。

输入字段 `permit_focus`（obj）、`annotated_cells`（rows）、`redacted`（int）。

可复算核对项 `decision`、`resolved_minutes`、`states`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
