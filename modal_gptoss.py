"""Serve OpenAI's open-weight gpt-oss on a Modal GPU with an OpenAI-compatible API (after modal.com/docs/examples/gpt_oss_inference).

  VLLM_API_KEY=<random> modal deploy modal_gptoss.py
  MODAL_LLM_URL=https://<workspace>--crash-test-gpt-oss-serve.modal.run MODAL_LLM_KEY=<same random> \
      python run_design.py --provider modal --model openai/gpt-oss-120b
"""
import os
import subprocess

import modal

MODEL = os.environ.get("GPT_OSS_MODEL", "openai/gpt-oss-120b")
GPU_COUNT = int(os.environ.get("GPU_COUNT", "1"))
TENSOR_PARALLEL_SIZE = int(os.environ.get("TENSOR_PARALLEL_SIZE", "1"))
MAX_MODEL_LEN = int(os.environ.get("MAX_MODEL_LEN", "16384"))
MAX_NUM_SEQS = int(os.environ.get("MAX_NUM_SEQS", "8"))
GPU_MEMORY_UTILIZATION = float(os.environ.get("GPU_MEMORY_UTILIZATION", "0.9"))
if GPU_COUNT < 1 or not 1 <= TENSOR_PARALLEL_SIZE <= GPU_COUNT:
    raise ValueError("GPU_COUNT and TENSOR_PARALLEL_SIZE must be positive and TP cannot exceed GPU_COUNT")
if MAX_MODEL_LEN < 16384:
    raise ValueError("MAX_MODEL_LEN must be at least 16384")
if MAX_NUM_SEQS < 1:
    raise ValueError("MAX_NUM_SEQS must be positive")
if not 0 < GPU_MEMORY_UTILIZATION <= 1:
    raise ValueError("GPU_MEMORY_UTILIZATION must be in (0, 1]")
GPU = "H100" if GPU_COUNT == 1 else f"H100:{GPU_COUNT}"
PORT = 8000

image = (modal.Image.from_registry("nvidia/cuda:12.8.1-devel-ubuntu22.04", add_python="3.12")
         .entrypoint([]).uv_pip_install("vllm==0.18.1", "huggingface_hub[hf_transfer]==0.36.0")
         .env({"HF_HUB_ENABLE_HF_TRANSFER": "1", "GPT_OSS_MODEL": MODEL,
               "GPU_COUNT": str(GPU_COUNT), "TENSOR_PARALLEL_SIZE": str(TENSOR_PARALLEL_SIZE),
               "MAX_MODEL_LEN": str(MAX_MODEL_LEN), "MAX_NUM_SEQS": str(MAX_NUM_SEQS),
               "GPU_MEMORY_UTILIZATION": str(GPU_MEMORY_UTILIZATION)}))
hf_cache = modal.Volume.from_name("huggingface-cache", create_if_missing=True)
vllm_cache = modal.Volume.from_name("vllm-cache", create_if_missing=True)
app = modal.App(os.environ.get("MODAL_APP_NAME", "crash-test-gpt-oss"))


@app.function(image=image, gpu=GPU, scaledown_window=10 * 60, timeout=30 * 60,
              volumes={"/root/.cache/huggingface": hf_cache, "/root/.cache/vllm": vllm_cache},
              secrets=[modal.Secret.from_dict({"VLLM_API_KEY": os.environ.get("VLLM_API_KEY", "")})])
@modal.concurrent(max_inputs=16)
@modal.web_server(port=PORT, startup_timeout=30 * 60)
def serve():
    if not os.environ.get("VLLM_API_KEY"):
        raise RuntimeError("deploy with VLLM_API_KEY set, so the endpoint is not open to anyone")
    args = ["vllm", "serve", MODEL, "--served-model-name", MODEL, "--host", "0.0.0.0", "--port", str(PORT),
            "--api-key", os.environ["VLLM_API_KEY"], "--max-model-len", str(MAX_MODEL_LEN),
            "--max-num-seqs", str(MAX_NUM_SEQS), "--gpu-memory-utilization", str(GPU_MEMORY_UTILIZATION)]
    if MODEL.startswith("openai/gpt-oss"):
        args.append("--enforce-eager")
    if TENSOR_PARALLEL_SIZE > 1:
        args.extend(["--tensor-parallel-size", str(TENSOR_PARALLEL_SIZE)])
    subprocess.Popen(args)
