"""CPU inference only: no training framework, network download or tokenizer truncation."""

from typing import Any

from heh_api.infrastructure.nlp.hybrid.constraint_builder import CandidateBatch, SpanCandidate
from heh_api.services.model_registry import SLOT_LABELS, VerifiedModel


class OnnxCandidateRuntime:
    def __init__(self, model: VerifiedModel) -> None:
        import onnxruntime as ort  # type: ignore[import-untyped]
        from tokenizers import Tokenizer  # type: ignore[import-untyped]

        self._checkpoint = model.definition.checkpoint_sha256
        self._category_count = model.category_count
        self._tokenizer = Tokenizer.from_str(model.tokenizer.decode("utf-8"))
        self._tokenizer.no_padding()
        self._tokenizer.no_truncation()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        # Load the verified bytes, avoiding a second filesystem read and external weight files.
        self._session: Any = ort.InferenceSession(
            model.model, sess_options=options, providers=["CPUExecutionProvider"]
        )
        if [(node.name, node.type) for node in self._session.get_inputs()] != [
            ("input_ids", "tensor(int64)"),
            ("attention_mask", "tensor(int64)"),
        ] or [(node.name, node.type) for node in self._session.get_outputs()] != [
            (name, "tensor(float)") for name in ("slots", "category", "ood")
        ]:
            raise ValueError("Runtime graph contract mismatch")

    def predict(self, normalized_query: str) -> CandidateBatch:
        import numpy as np

        if not normalized_query.strip() or len(normalized_query) > 500:
            raise ValueError("Query length outside serving contract")
        encoding = self._tokenizer.encode(normalized_query)
        length = len(encoding.ids)
        if not 1 <= length <= 128:
            raise ValueError("Sequence exceeds serving limit; truncation forbidden")
        outputs = self._session.run(
            None,
            {
                "input_ids": np.array([encoding.ids], dtype=np.int64),
                "attention_mask": np.array([encoding.attention_mask], dtype=np.int64),
            },
        )
        shapes = ((1, length, len(SLOT_LABELS)), (1, self._category_count), (1, 2))
        if len(outputs) != 3 or any(
            value.shape != shape or not np.isfinite(value).all()
            for value, shape in zip(outputs, shapes, strict=True)
        ):
            raise ValueError("Invalid runtime output")
        logits = outputs[0][0]
        ids = logits.argmax(-1)
        scores = np.exp(logits - logits.max(-1, keepdims=True))
        scores /= scores.sum(-1, keepdims=True)
        words: dict[int, list[int]] = {}
        for index, word_id in enumerate(encoding.word_ids):
            if word_id is not None:
                words.setdefault(word_id, []).append(index)
        spans: list[tuple[str, int, int, float]] = []
        current: tuple[str, int, int, float] | None = None
        invalid = 0
        for pieces in words.values():
            first, last = pieces[0], pieces[-1]
            tag = SLOT_LABELS[int(ids[first])]
            start, end = encoding.offsets[first][0], encoding.offsets[last][1]
            if tag == "O":
                if current is not None:
                    spans.append(current)
                    current = None
                continue
            prefix, field = tag.split("-", 1)
            score = float(scores[first, ids[first]])
            if prefix == "I" and (current is None or current[0] != field):
                invalid += 1
            if prefix == "I" and current is not None and current[0] == field:
                current = (field, current[1], end, min(current[3], score))
            else:
                if current is not None:
                    spans.append(current)
                current = (field, start, end, score)
        if current is not None:
            spans.append(current)
        return CandidateBatch(
            query=normalized_query,
            coordinate_space="normalized_query",
            checkpoint_sha256=self._checkpoint,
            invalid_bio=invalid,
            spans=tuple(
                SpanCandidate.model_validate(
                    dict(
                        field=field,
                        start=start,
                        end=end,
                        surface=normalized_query[start:end],
                        raw_score=score,
                    )
                )
                for field, start, end, score in spans
            ),
        )
