"""Optional local multilingual dense encoder. No downloads during runtime."""
from pathlib import Path


class LocalE5:
    def __init__(self, model_path, *, revision, threads=2):
        if not Path(model_path).is_dir() or not revision:
            raise ValueError("provide pre-downloaded model directory and pinned revision")
        import torch

        torch.set_num_threads(threads)
        self.model_id = "multilingual-e5-small@" + revision
        self._torch = torch
        try:
            from sentence_transformers import SentenceTransformer

            self.model = SentenceTransformer(
                str(model_path), device="cpu", local_files_only=True, trust_remote_code=False
            )
            self.model.max_seq_length = 256
            self._backend = "sentence_transformers"
        except ImportError:
            from transformers import XLMRobertaModel, XLMRobertaTokenizerFast

            self._tokenizer = XLMRobertaTokenizerFast.from_pretrained(
                str(model_path), local_files_only=True
            )
            self._hf_model = XLMRobertaModel.from_pretrained(
                str(model_path), local_files_only=True
            )
            self._hf_model.eval()
            self._backend = "transformers"

    def encode(self, text, *, query):
        prefix = "query: " if query else "passage: "
        full = prefix + text
        if self._backend == "sentence_transformers":
            return self.model.encode(full, normalize_embeddings=True, show_progress_bar=False).tolist()
        torch = self._torch
        encoded = self._tokenizer(
            full, max_length=256, padding=True, truncation=True, return_tensors="pt"
        )
        with torch.no_grad():
            out = self._hf_model(**encoded)
            mask = encoded["attention_mask"].unsqueeze(-1).expand(out.last_hidden_state.size()).float()
            pooled = (out.last_hidden_state * mask).sum(dim=1) / mask.sum(dim=1).clamp(min=1e-9)
            normed = torch.nn.functional.normalize(pooled, p=2, dim=1)
        return normed[0].cpu().tolist()
