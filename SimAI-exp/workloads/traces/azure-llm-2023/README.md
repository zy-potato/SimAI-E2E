# Azure LLM inference trace 2023

推理负载 IN 的请求长度来源（`docs/s3-workload.md` S3.6）。原样复制，不改动。

| 项 | 内容 |
| --- | --- |
| 来源 | [Azure/AzurePublicDataset](https://github.com/Azure/AzurePublicDataset) `data/`，commit `77ed9f007086c68a9780a2091a1259523fef508d`，说明见仓库中的 `AzureLLMInferenceDataset2023.md` |
| 内容 | Azure 多个 LLM 推理服务 2023-11-16 约 1 小时的请求采样；字段 `TIMESTAMP, ContextTokens, GeneratedTokens` |
| 许可 | CC-BY 4.0（仓库 `LICENSE`）；使用时引用：Patel et al., *Splitwise: Efficient generative LLM inference using phase splitting*, ISCA 2024 |
| SHA-256 | `AzureLLMInferenceTrace_conv.csv` `2f1e5b666d4e3055fdbba98598ce2ec307767b9064e03e2fa46676dbcc7d0bf8`；`AzureLLMInferenceTrace_code.csv` `54e9a6d2a4bd06ba1e060304b900abbc74cbea53de96506e60fe5bb4f2277fb6` |

| 轨迹 | 请求数 | 时长 | 平均到达率 | 输入 token 均值 / P50 / P90 / P99 / 最大 | 输出 token 均值 / P50 / P90 / P99 / 最大 |
| --- | --- | --- | --- | --- | --- |
| conv（对话） | 19,366 | 3,502 s | 5.53 /s | 1155 / 1020 / 2734 / 4142 / 14050 | 211 / 129 / 424 / 601 / 1000 |
| code（代码） | 8,819 | 3,436 s | 2.57 /s | 2048 / 1469 / 5186 / 7436 / 7437 | 28 / 13 / 55 / 249 / 1899 |
