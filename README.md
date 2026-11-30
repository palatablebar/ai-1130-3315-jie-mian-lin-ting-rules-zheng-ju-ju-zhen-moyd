> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 街面临停规则证据矩阵

路政热线坐席用它处理临停许可位置与时间追问，取得区间逐格标证的临停答复。定位方向和路段，切分跨小时管制窗口并逐格检索条文，冲突或权限不足时保留未知格。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m curb_rag.cli answer-curb --summary
docker compose exec -T app python -m curb_rag.cli answer-curb --case exception --summary
docker compose exec -T app python -m curb_rag.cli inspect kerb_context
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18274/docs`
- 工作台 `http://127.0.0.1:18274/`

调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

[业务规格](docs/SPEC.md)
