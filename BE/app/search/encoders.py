"""Model mã hoá câu truy vấn (text -> vector), giống data_processor/text_encoder của BE cũ.

Mỗi encoder trả về numpy float32 shape (1, dim), đã chuẩn hoá L2.
torch / transformers chỉ được import khi thật sự nạp model.
"""

import collections
import logging
import threading
import time
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)


class BaseTextEncoder:
    def __init__(self, device: str, hf_token: str | None = None):
        self.device = device
        self.hf_token = hf_token

    def __call__(self, query: str) -> np.ndarray:
        return self.encode(query)

    def encode(self, query: str) -> np.ndarray:
        raise NotImplementedError

    @staticmethod
    def _to_numpy(features: Any) -> np.ndarray:
        import torch.nn.functional as F

        return F.normalize(features.float(), p=2, dim=-1).detach().cpu().numpy().astype(np.float32)


class CLIPTextEncoder(BaseTextEncoder):
    def __init__(self, device: str, hf_token: str | None = None, model_id: str = "openai/clip-vit-base-patch32"):
        super().__init__(device, hf_token)
        from transformers import CLIPTextModelWithProjection, CLIPTokenizer

        self.tokenizer = CLIPTokenizer.from_pretrained(model_id, token=hf_token)
        self.model = CLIPTextModelWithProjection.from_pretrained(model_id, token=hf_token).to(device).eval()

    def encode(self, query: str) -> np.ndarray:
        import torch

        inputs = self.tokenizer([query], padding=True, truncation=True, max_length=77, return_tensors="pt").to(self.device)
        with torch.inference_mode():
            features = self.model(**inputs).text_embeds
        return self._to_numpy(features)


class CLIPH14TextEncoder(BaseTextEncoder):
    def __init__(self, device: str, hf_token: str | None = None):
        super().__init__(device, hf_token)
        import open_clip

        model_id = "ViT-H-14-378-quickgelu"
        self.model, _, _ = open_clip.create_model_and_transforms(model_id, pretrained="dfn5b")
        del self.model.visual  # chỉ cần phần text
        self.model = self.model.to(device).eval()
        self.tokenizer = open_clip.get_tokenizer(model_id)

    def encode(self, query: str) -> np.ndarray:
        import torch

        with torch.inference_mode():
            features = self.model.encode_text(self.tokenizer([query]).to(self.device))
        return self._to_numpy(features)


class _SiglipFamilyEncoder(BaseTextEncoder):
    model_id = ""

    def __init__(self, device: str, hf_token: str | None = None):
        super().__init__(device, hf_token)
        from transformers import AutoProcessor, SiglipModel

        self.model = SiglipModel.from_pretrained(self.model_id, token=hf_token)
        del self.model.vision_model
        self.model = self.model.to(device).eval()
        self.processor = AutoProcessor.from_pretrained(self.model_id)
        self.max_length = 64

    def encode(self, query: str) -> np.ndarray:
        import torch

        inputs = self.processor(
            text=[query], padding="max_length", max_length=self.max_length, truncation=True, return_tensors="pt"
        ).to(self.device)
        with torch.inference_mode():
            out = self.model.get_text_features(**inputs)
            features = out.pooler_output if hasattr(out, "pooler_output") else out
        return self._to_numpy(features)


class SigLIPTextEncoder(_SiglipFamilyEncoder):
    model_id = "google/siglip-so400m-patch14-384"


class SigLIP2TextEncoder(_SiglipFamilyEncoder):
    model_id = "google/siglip2-giant-opt-patch16-384"


class Qwen3VLEmbeddingTextEncoder(BaseTextEncoder):
    task = "Retrieve video keyframes or images that depict the scene described in the query."

    def __init__(self, device: str, hf_token: str | None = None, model_id: str = "Qwen/Qwen3-VL-Embedding-2B"):
        super().__init__(device, hf_token)
        import torch
        from transformers import AutoModel, AutoProcessor

        # Checkpoint là BF16; nạp FP32 trên CPU tốn gấp đôi RAM
        dtype = torch.float16 if device == "cuda" else torch.bfloat16
        self.model = AutoModel.from_pretrained(model_id, dtype=dtype, token=hf_token)
        if hasattr(self.model, "visual"):
            del self.model.visual
        self.model = self.model.to(device).eval()
        self.processor = AutoProcessor.from_pretrained(model_id)

    def encode(self, query: str) -> np.ndarray:
        import torch

        messages = [
            {"role": "system", "content": [{"type": "text", "text": self.task}]},
            {"role": "user", "content": [{"type": "text", "text": query}]},
        ]
        text = self.processor.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        inputs = self.processor(text=[text], padding=True, truncation=True, max_length=2048, return_tensors="pt").to(
            self.device
        )
        with torch.inference_mode():
            hidden = self.model(**inputs).last_hidden_state
            mask = inputs["attention_mask"]
            last = mask.shape[1] - mask.flip(1).argmax(1) - 1
            features = hidden[torch.arange(hidden.shape[0], device=hidden.device), last]
        return self._to_numpy(features)


class FGCLIP2TextEncoder(BaseTextEncoder):
    def __init__(self, device: str, hf_token: str | None = None, model_id: str = "qihoo360/fg-clip2-so400m"):
        super().__init__(device, hf_token)
        import torch
        from transformers import AutoModel, AutoModelForCausalLM, AutoTokenizer

        try:
            self.model = AutoModelForCausalLM.from_pretrained(model_id, trust_remote_code=True, token=hf_token)
        except Exception:
            self.model = AutoModel.from_pretrained(model_id, trust_remote_code=True, token=hf_token)
        if hasattr(self.model, "vision_model"):
            del self.model.vision_model

        # Khởi tạo mask của embedding (tránh lỗi meta tensor khi nạp)
        embeddings = getattr(getattr(self.model, "text_model", None), "embeddings", None)
        if embeddings is not None:
            text_config = getattr(self.model.config, "text_config", None)
            longtext_len = getattr(text_config, "longtext_len", 196)
            keep_len = getattr(text_config, "keep_len", 64)
            if hasattr(embeddings, "mask1") and embeddings.mask1.is_meta:
                mask1 = torch.zeros([longtext_len, 1])
                mask1[:keep_len, :] = 1
                embeddings.mask1 = mask1
            if hasattr(embeddings, "mask2") and embeddings.mask2.is_meta:
                mask2 = torch.zeros([longtext_len, 1])
                mask2[keep_len:, :] = 1
                embeddings.mask2 = mask2

        self.model = self.model.to(device).eval()
        self.tokenizer = AutoTokenizer.from_pretrained(model_id, trust_remote_code=True)

    def encode(self, query: str) -> np.ndarray:
        import torch

        inputs = self.tokenizer([query], padding="max_length", max_length=64, truncation=True, return_tensors="pt").to(
            self.device
        )
        position_ids = torch.arange(inputs["input_ids"].shape[-1], dtype=torch.long, device=self.device).unsqueeze(0)
        with torch.inference_mode():
            try:
                out = self.model.get_text_features(**inputs, position_ids=position_ids, walk_type="short")
            except TypeError:
                out = self.model.get_text_features(**inputs, position_ids=position_ids)
            features = out.pooler_output if hasattr(out, "pooler_output") else out
        return self._to_numpy(features)


class Qwen3EmbeddingTextEncoder(BaseTextEncoder):
    task = "Given a video search query, retrieve relevant video shot descriptions that match the query"

    def __init__(self, device: str, hf_token: str | None = None, model_id: str = "Qwen/Qwen3-Embedding-0.6B"):
        super().__init__(device, hf_token)
        from transformers import AutoModel, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_id, padding_side="left")
        self.model = AutoModel.from_pretrained(model_id, token=hf_token).to(device).eval()

    def encode(self, query: str) -> np.ndarray:
        import torch

        batch = self.tokenizer(
            [f"Instruct: {self.task}\nQuery: {query.strip()}"],
            padding=True,
            truncation=True,
            max_length=2048,
            return_tensors="pt",
        ).to(self.model.device)
        with torch.inference_mode():
            hidden = self.model(**batch).last_hidden_state
            mask = batch["attention_mask"]
            if mask[:, -1].sum() == mask.shape[0]:  # left padding
                features = hidden[:, -1]
            else:
                lengths = mask.sum(dim=1) - 1
                features = hidden[torch.arange(hidden.shape[0], device=hidden.device), lengths]
        return self._to_numpy(features)


ENCODER_CLASSES: dict[str, type[BaseTextEncoder]] = {
    "CLIP": CLIPTextEncoder,
    "CLIP_B32": CLIPTextEncoder,
    "CLIP_H14": CLIPH14TextEncoder,
    "SigLIP": SigLIPTextEncoder,
    "SigLIP2": SigLIP2TextEncoder,
    "Qwen3_VL_Embedding": Qwen3VLEmbeddingTextEncoder,
    "FG_CLIP2": FGCLIP2TextEncoder,
    "Qwen3_Embedding": Qwen3EmbeddingTextEncoder,
}


class LRUCache:
    """Cache LRU an toàn đa luồng cho vector của câu truy vấn."""

    def __init__(self, maxsize: int = 8192):
        self.maxsize = maxsize
        self._data: collections.OrderedDict = collections.OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: Any) -> Any:
        with self._lock:
            if key not in self._data:
                return None
            self._data.move_to_end(key)
            return self._data[key]

    def set(self, key: Any, value: Any) -> None:
        with self._lock:
            self._data[key] = value
            self._data.move_to_end(key)
            if len(self._data) > self.maxsize:
                self._data.popitem(last=False)

    def __len__(self) -> int:
        with self._lock:
            return len(self._data)


class EncoderRegistry:
    """Giữ các encoder đã nạp + cache vector. Có thể nạp nền để server khởi động ngay."""

    def __init__(self, names: list[str], device: str, hf_token: str | None = None):
        self.names = [name for name in dict.fromkeys(names)]
        self.device = device
        self.hf_token = hf_token
        self.encoders: dict[str, BaseTextEncoder] = {}
        self.errors: dict[str, str] = {}
        self.loading: str | None = None
        self.finished = False
        self._cache = LRUCache()
        self._encode_lock = threading.Lock()  # 1 GPU: mã hoá tuần tự cho ổn định
        self._thread: threading.Thread | None = None

    def load_all(self) -> None:
        for name in self.names:
            cls = ENCODER_CLASSES.get(name)
            if cls is None:
                self.errors[name] = "không có encoder tên này"
                logger.error("Không có encoder '%s'", name)
                continue
            self.loading = name
            started = time.perf_counter()
            logger.info("Đang nạp encoder %s lên %s...", name, self.device)
            try:
                self.encoders[name] = cls(self.device, self.hf_token)
                logger.info("Đã nạp %s (%.1fs)", name, time.perf_counter() - started)
            except Exception as exc:  # thiếu RAM/VRAM, chưa tải model...
                self.errors[name] = str(exc)[:300]
                logger.exception("Không nạp được encoder '%s'; bỏ qua.", name)
        self.loading = None
        self.finished = True

    def start_background_load(self) -> None:
        self._thread = threading.Thread(target=self.load_all, name="encoder-loader", daemon=True)
        self._thread.start()

    def wait(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    def __contains__(self, name: str) -> bool:
        return name in self.encoders

    def available(self) -> list[str]:
        return list(self.encoders)

    def encode(self, model_name: str, query: str) -> np.ndarray:
        """Vector (1, dim) của câu truy vấn; có cache theo (model, câu)."""
        clean = query.strip()
        key = (model_name, clean)
        cached = self._cache.get(key)
        if cached is not None:
            return cached.copy()
        encoder = self.encoders[model_name]
        with self._encode_lock:
            vector = encoder(clean)
        self._cache.set(key, vector)
        return vector.copy()

    def encode_many(self, query: str, model_names: list[str]) -> dict[str, np.ndarray]:
        vectors: dict[str, np.ndarray] = {}
        for name in model_names:
            if name in self.encoders:
                vectors[name] = self.encode(name, query)
            else:
                logger.warning("Encoder '%s' chưa được nạp.", name)
        return vectors

    def status(self) -> dict[str, Any]:
        return {
            "requested": self.names,
            "loaded": self.available(),
            "loading": self.loading,
            "finished": self.finished,
            "errors": self.errors,
            "device": self.device,
        }
