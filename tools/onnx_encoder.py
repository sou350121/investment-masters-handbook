"""CPU-only path for the pinned MiniLM model. No runtime downloads."""
from hashlib import sha256
from pathlib import Path

import numpy as np

# Public SHA-256 checksums for the pinned encoder assets.
VOCAB_SHA256 = "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037"
MODEL_SHA256 = "6fd5d72fe4589f189f8ebc006442dbb529bb7ce38f8082112682524616046452"
HASHES = {"tokenizer.json": VOCAB_SHA256, "model.onnx": MODEL_SHA256}


class Encoder:
    def __init__(self, directory):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        root = Path(directory)
        for name, expected in HASHES.items():
            digest = sha256()
            with (root / name).open("rb") as f:
                for block in iter(lambda: f.read(1024 * 1024), b""):
                    digest.update(block)
            if digest.hexdigest() != expected:
                raise ValueError("MiniLM file does not match pinned revision")
        self.tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=256)
        self.tokenizer.enable_padding(pad_id=0, pad_token="[PAD]")
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = False
        self.session = ort.InferenceSession(str(root / "model.onnx"), sess_options=opts,
                                            providers=["CPUExecutionProvider"])

    def __call__(self, texts):
        rows = []
        for offset in range(0, len(texts), 4):
            batch = self.tokenizer.encode_batch([s.strip() for s in texts[offset:offset + 4]])
            mask = np.asarray([e.attention_mask for e in batch], dtype=np.int64)
            values, = self.session.run(["last_hidden_state"], {
                "input_ids": np.asarray([e.ids for e in batch], dtype=np.int64),
                "attention_mask": mask,
                "token_type_ids": np.asarray([e.type_ids for e in batch], dtype=np.int64),
            })
            sums = (values * mask[:, :, None].astype(np.float32)).sum(axis=1)
            rows.append(sums / np.linalg.norm(sums, axis=1, keepdims=True))
        return np.vstack(rows)
