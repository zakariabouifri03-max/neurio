"""Train NEXORA Mini from random initialization (or resume) on the local corpus.

Key improvement in v2: prompt tokens are MASKED (label = -100) so the model
learns to generate assistant answers instead of echoing user prompts.

Usage:
    nexora/.venv/bin/python -m app.training.train_cli --examples 20000 --steps 1200
    nexora/.venv/bin/python -m app.training.train_cli --resume --lessons data/chat_lessons.jsonl --steps 120

No pretrained weights are loaded at any point.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import random
import time
from dataclasses import asdict
from pathlib import Path

import torch

from .corpus import ASSISTANT, END, USER, build_pairs, corpus_text
from .model import MiniConfig, MiniGPT


def train_tokenizer(text: str, out_dir: Path, vocab_size: int = 2048) -> object:
    import sentencepiece as spm

    raw = out_dir / "corpus.tmp.txt"
    raw.write_text(text, encoding="utf-8")
    model_prefix = out_dir / "tokenizer"
    spm.SentencePieceTrainer.train(
        input=str(raw),
        model_prefix=str(model_prefix),
        vocab_size=vocab_size,
        model_type="bpe",
        character_coverage=1.0,
        max_sentence_length=4096,
        pad_id=0,
        unk_id=1,
        bos_id=2,
        eos_id=3,
        user_defined_symbols=[USER, ASSISTANT, END],
        train_extremely_large_corpus=True,
    )
    raw.unlink(missing_ok=True)
    return spm.SentencePieceProcessor(model_file=str(model_prefix) + ".model")


def encode_masked(sp, pairs: list[dict]) -> tuple[list[int], list[int]]:
    """Encode examples into flat (tokens, labels) streams with prompt masking."""
    tokens: list[int] = []
    labels: list[int] = []
    pad = sp.pad_id()
    for pair in pairs:
        for m in pair["messages"]:
            tag = USER if m["role"] == "user" else ASSISTANT
            chunk = f"{tag}\n{m['content'].strip()}\n"
            ids = sp.encode(chunk, out_type=int)
            tokens.extend(ids)
            labels.extend([-100] * len(ids) if m["role"] == "user" else ids)
        end_ids = sp.encode(f"{END}\n", out_type=int)
        tokens.extend(end_ids)
        labels.extend(end_ids)
        tokens.append(pad)
        labels.append(-100)
    return tokens, labels


def load_lessons(path: Path) -> list[dict]:
    """Load user chat history exported as JSONL into message-list examples."""
    pairs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        msgs = row.get("messages") or []
        if not msgs and "conversations" in row:
            msgs = [
                {"role": "assistant" if c.get("from") == "gpt" else "user", "content": c.get("value", "")}
                for c in row["conversations"]
            ]
        if len(msgs) >= 2:
            pairs.append({"messages": msgs[:8]})
    return pairs


def get_batch(tokens: list[int], label_stream: list[int], block_size: int, batch_size: int, rng: random.Random):
    n = len(tokens) - block_size - 1
    xs, ys = [], []
    for _ in range(batch_size):
        i = rng.randint(0, max(0, n))
        xs.append(tokens[i : i + block_size])
        ys.append(label_stream[i + 1 : i + block_size + 1])
    return torch.tensor(xs, dtype=torch.long), torch.tensor(ys, dtype=torch.long)


@torch.no_grad()
def estimate_loss(model: MiniGPT, tokens: list[int], labels: list[int], block_size: int, batch_size: int, iters: int, rng: random.Random) -> float:
    model.eval()
    losses = []
    for _ in range(iters):
        x, y = get_batch(tokens, labels, block_size, batch_size, rng)
        _, loss = model(x, y)
        if loss is not None:
            losses.append(loss.item())
    model.train()
    return sum(losses) / max(1, len(losses))


def main() -> None:
    p = argparse.ArgumentParser(description="Train NEXORA Mini from scratch or continue training")
    p.add_argument("--examples", type=int, default=20000)
    p.add_argument("--steps", type=int, default=1200)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--block", type=int, default=160)
    p.add_argument("--vocab", type=int, default=2048)
    p.add_argument("--embd", type=int, default=160)
    p.add_argument("--layers", type=int, default=4)
    p.add_argument("--heads", type=int, default=4)
    p.add_argument("--lr", type=float, default=3e-3)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--out", type=str, default="")
    p.add_argument("--resume", action="store_true", help="Continue from existing checkpoint + tokenizer in --out")
    p.add_argument("--lessons", type=str, default="", help="Extra JSONL chat lessons to mix into training")
    args = p.parse_args()

    from ..config import MODELS_DIR

    out_dir = Path(args.out) if args.out else MODELS_DIR / "nexora-mini"
    out_dir.mkdir(parents=True, exist_ok=True)

    torch.manual_seed(args.seed)
    random.seed(args.seed)
    torch.set_num_threads(max(1, min(2, os.cpu_count() or 1)))
    t0 = time.time()

    resuming = args.resume and (out_dir / "checkpoint.pt").is_file() and (out_dir / "tokenizer.model").is_file()
    if resuming:
        import sentencepiece as spm

        ckpt = torch.load(out_dir / "checkpoint.pt", map_location="cpu", weights_only=True)
        cfg = MiniConfig(**ckpt["config"])
        model = MiniGPT(cfg)
        model.load_state_dict(ckpt["state"])
        sp = spm.SentencePieceProcessor(model_file=str(out_dir / "tokenizer.model"))
        print("[model] resumed from existing checkpoint (no new random init)", flush=True)
        previous_metrics = json.loads((out_dir / "metrics.json").read_text()) if (out_dir / "metrics.json").is_file() else {}
    else:
        pairs = build_pairs(count=args.examples, seed=args.seed)
        split = int(len(pairs) * 0.95)
        train_pairs, holdout_pairs = pairs[:split], pairs[split:]
        print(f"[data] {len(train_pairs)} train / {len(holdout_pairs)} holdout examples", flush=True)
        sp = train_tokenizer(corpus_text(train_pairs), out_dir, vocab_size=args.vocab)
        cfg = MiniConfig(
            vocab_size=sp.get_piece_size(),
            block_size=args.block,
            n_embd=args.embd,
            n_head=args.heads,
            n_layer=args.layers,
        )
        model = MiniGPT(cfg)
        previous_metrics = {}

    if args.lessons:
        extra = load_lessons(Path(args.lessons))
        print(f"[data] +{len(extra)} chat lessons from {args.lessons}", flush=True)
        pairs = build_pairs(count=max(1000, args.examples // 8), seed=args.seed + 99) + extra
    elif not resuming:
        pass
    else:
        pairs = build_pairs(count=max(1000, args.examples // 4), seed=args.seed + 13)

    train_tok, train_lbl = encode_masked(sp, pairs)
    holdout_pairs = build_pairs(count=400, seed=9999) if not args.lessons else pairs[-40:]
    hold_tok, hold_lbl = encode_masked(sp, holdout_pairs)
    supervised = sum(1 for x in train_lbl if x != -100)
    print(f"[data] {len(train_tok)} tokens ({supervised} supervised assistant tokens), vocab={sp.get_piece_size()}", flush=True)

    n_params = sum(p.numel() for p in model.parameters())
    print(f"[model] {n_params:,} parameters", flush=True)

    rng = random.Random(args.seed + 7)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=0.01)
    initial_loss = estimate_loss(model, hold_tok, hold_lbl, cfg.block_size, args.batch, 6, rng)
    print(f"[eval] step 0 holdout_loss={initial_loss:.4f} ppl={math.exp(min(initial_loss, 20)):.2f}", flush=True)

    curve = []
    for step in range(1, args.steps + 1):
        lr = args.lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * step / args.steps)))
        for g in opt.param_groups:
            g["lr"] = lr
        x, y = get_batch(train_tok, train_lbl, cfg.block_size, args.batch, rng)
        opt.zero_grad(set_to_none=True)
        _, loss = model(x, y)
        if loss is None:
            continue
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        if step % 50 == 0 or step == 1:
            curve.append({"step": step, "train_loss": round(loss.item(), 4)})
            print(f"[train] step {step}/{args.steps} loss={loss.item():.4f} lr={lr:.5f} elapsed={time.time()-t0:.1f}s", flush=True)

    final_loss = estimate_loss(model, hold_tok, hold_lbl, cfg.block_size, args.batch, 10, rng)
    print(f"[eval] step {args.steps} holdout_loss={final_loss:.4f} ppl={math.exp(min(final_loss, 20)):.2f}", flush=True)

    torch.save(
        {
            "config": asdict(cfg),
            "state": model.state_dict(),
            "step": args.steps,
            "initial_loss": initial_loss,
            "final_loss": final_loss,
            "params": n_params,
            "examples": len(pairs),
            "tokens": len(train_tok),
            "seed": args.seed,
            "created_at": time.time(),
        },
        out_dir / "checkpoint.pt",
    )
    metrics = {
        "name": "NEXORA Mini (trained from scratch)",
        "version": "v2-masked-chat",
        "resumed": resuming,
        "lessons": args.lessons or None,
        "params": n_params,
        "examples": len(pairs),
        "tokens": len(train_tok),
        "supervised_tokens": supervised,
        "initial_holdout_loss": initial_loss,
        "final_holdout_loss": final_loss,
        "initial_perplexity": math.exp(min(initial_loss, 20)),
        "final_perplexity": math.exp(min(final_loss, 20)),
        "previous_holdout_loss": previous_metrics.get("final_holdout_loss"),
        "curve": curve,
        "elapsed_seconds": round(time.time() - t0, 1),
        "checkpoint": str(out_dir / "checkpoint.pt"),
    }
    (out_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(f"[done] saved {out_dir / 'checkpoint.pt'} in {metrics['elapsed_seconds']}s", flush=True)


if __name__ == "__main__":
    main()
