"""Model structures, parameter counts and FLOPs for the S3 workload generators (docs/s3-workload.md S3.3).

Structures come from the public model configs (Hugging Face config.json of each model). FLOPs count the matrix
multiplications (2 FLOPs per multiply-add) of one token. Attention scores and values are counted over the full
s x s matrix, as Megatron-LM and NeMo count model FLOPs (their published TFLOP/s match this formula exactly, see
docs/s3-workload.md 7.3); the efficiencies below are measured with the same convention. Backward = 2 x forward. Norms, activations, softmax and the router are left out
(well under 1% of the FLOPs).

Compute time = FLOPs / (PEAK_BF16 * efficiency). PEAK_BF16 is the dense BF16 Tensor Core peak of an H100 SXM
(989.4 TFLOPS; H800 is the same). The efficiencies are model FLOPs utilisation measured end to end in public
training runs (EFFICIENCY below); they include exposed communication, so they make compute slightly too slow.
"""
from dataclasses import dataclass

PEAK_BF16 = 989.4e12

# Llama 3 (Dubey et al., 2024, Table 4): BF16 MFU 38-43% on 8K-16K H100 for the 405B model; 43% at 8,192 GPUs.
# DeepSeek-V3 (technical report, 2024): derived in moe_efficiency() from the reported pre-training cost.
EFFICIENCY = {"dense": 0.43}


@dataclass(frozen=True)
class Dense:
    """Llama-style decoder: GQA attention, SwiGLU MLP, untied embeddings."""
    name: str
    layers: int
    hidden: int
    heads: int
    kv_heads: int
    head_dim: int
    ffn: int
    vocab: int

    def attn_params(self):
        h, q, kv = self.hidden, self.heads * self.head_dim, self.kv_heads * self.head_dim
        return h * (q + 2 * kv) + q * h + h          # QKV, output, input norm

    def mlp_params(self):
        return 3 * self.hidden * self.ffn + self.hidden  # gate, up, down, post-attention norm

    def params(self):
        return self.layers * (self.attn_params() + self.mlp_params()) + 2 * self.vocab * self.hidden + self.hidden

    def attn_flops(self, s):
        """Forward FLOPs per token of one layer's attention block at sequence length s."""
        h, q, kv = self.hidden, self.heads * self.head_dim, self.kv_heads * self.head_dim
        linear = 2 * h * (q + 2 * kv) + 2 * q * h
        core = 2 * 2 * q * s                         # QK^T and AV over the full s x s matrix
        return linear, core

    def mlp_flops(self):
        return 2 * 3 * self.hidden * self.ffn

    def flops_per_token(self, s):
        """Training FLOPs per token (forward + backward), including the output layer."""
        linear, core = self.attn_flops(s)
        fwd = self.layers * (linear + core + self.mlp_flops()) + 2 * self.hidden * self.vocab
        return 3 * fwd


@dataclass(frozen=True)
class MLAMoE:
    """DeepSeek-V3-style decoder: multi-head latent attention, first dense_layers with a dense MLP, then MoE."""
    name: str
    layers: int
    dense_layers: int
    hidden: int
    heads: int
    q_lora: int
    kv_lora: int
    qk_nope: int
    qk_rope: int
    v_head: int
    dense_ffn: int
    expert_ffn: int
    experts: int
    shared: int
    topk: int
    vocab: int

    def attn_params(self):
        h, n = self.hidden, self.heads
        return (h * self.q_lora + self.q_lora + self.q_lora * n * (self.qk_nope + self.qk_rope)
                + h * (self.kv_lora + self.qk_rope) + self.kv_lora + self.kv_lora * n * (self.qk_nope + self.v_head)
                + n * self.v_head * h + h)

    def expert_params(self):
        return 3 * self.hidden * self.expert_ffn

    def moe_params(self):
        return (self.experts + self.shared) * self.expert_params() + self.hidden * self.experts + self.hidden

    def params(self, active=False):
        moe = self.moe_params() if not active else (self.topk + self.shared) * self.expert_params() + \
            self.hidden * self.experts + self.hidden
        dense_mlp = 3 * self.hidden * self.dense_ffn + self.hidden
        return (self.layers * self.attn_params() + self.dense_layers * dense_mlp
                + (self.layers - self.dense_layers) * moe + 2 * self.vocab * self.hidden + self.hidden)

    def attn_flops(self, s):
        h, n = self.hidden, self.heads
        linear = 2 * (h * self.q_lora + self.q_lora * n * (self.qk_nope + self.qk_rope)
                      + h * (self.kv_lora + self.qk_rope) + self.kv_lora * n * (self.qk_nope + self.v_head)
                      + n * self.v_head * h)
        core = 2 * n * (self.qk_nope + self.qk_rope + self.v_head) * s       # QK^T (192 wide) and AV (128)
        return linear, core

    def expert_flops(self):
        """Forward FLOPs of one token through one expert."""
        return 2 * self.expert_params()

    def flops_per_token(self, s):
        linear, core = self.attn_flops(s)
        moe = (self.topk + self.shared) * self.expert_flops()
        fwd = (self.layers * (linear + core) + self.dense_layers * 2 * 3 * self.hidden * self.dense_ffn
               + (self.layers - self.dense_layers) * moe + 2 * self.hidden * self.vocab)
        return 3 * fwd


LLAMA3_70B = Dense("llama3-70b", layers=80, hidden=8192, heads=64, kv_heads=8, head_dim=128, ffn=28672, vocab=128256)
LLAMA3_8B = Dense("llama3-8b", layers=32, hidden=4096, heads=32, kv_heads=8, head_dim=128, ffn=14336, vocab=128256)
DEEPSEEK_V3 = MLAMoE("deepseek-v3", layers=61, dense_layers=3, hidden=7168, heads=128, q_lora=1536, kv_lora=512,
                     qk_nope=128, qk_rope=64, v_head=128, dense_ffn=18432, expert_ffn=2048, experts=256, shared=1,
                     topk=8, vocab=129280)
MODELS = {m.name: m for m in (LLAMA3_70B, LLAMA3_8B, DEEPSEEK_V3)}


def moe_efficiency():
    """MFU of DeepSeek-V3 pre-training: 14.8T tokens at sequence length 4096 in 2,664K H800 GPU hours
    (technical report, Table 1). FP8 GEMMs are counted against the BF16 peak, as the other numbers are."""
    flops = DEEPSEEK_V3.flops_per_token(4096) * 14.8e12
    return flops / (2664e3 * 3600 * PEAK_BF16)


EFFICIENCY["moe"] = round(moe_efficiency(), 3)


def compute_ns(flops, kind):
    return flops / (PEAK_BF16 * EFFICIENCY[kind]) * 1e9
