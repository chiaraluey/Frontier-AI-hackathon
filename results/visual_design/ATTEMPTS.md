# Visual pilot: model access

The Gateway model catalog authenticated successfully. Actual chat completions
returned HTTP 402 (`insufficient_funds`) for every attempt:
“AI Gateway requires a positive credit balance for all requests (including BYOK requests).”
Each row is one serial attempt per screen. No HTML was generated and no
model was scored; the dash denotes a missing measurement, not a failed design.

| Gateway model ID | Bookings chart | 3D preview |
|---|---|---|
| `openai/gpt-5.2` | — (402) | — (402) |
| `meta/muse-spark-open` | — (402) | — (402) |
| `amazon/ergo-1.0` | — (402) | — (402) |
| `openai/gpt-oss-120b` | — (402) | — (402) |
| `openai/gpt-oss-20b` | — (402) | — (402) |
| `alibaba/qwen-3-32b` | — (402) | — (402) |
| `alibaba/qwen3-coder-30b-a3b` | — (402) | — (402) |

The roster covers the model families in the stored pipeline and best-of-N
artifacts; the Qwen entries use their Gateway IDs. The runner accepts arbitrary
provider IDs rather than a fixed roster. The direct OpenAI API returned HTTP
401 with available credentials; the Modal URL and key were not provisioned.
