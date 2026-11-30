"""Local IPC worker: stdout contains bounded aggregate results, never query text."""

import json
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from heh_api.infrastructure.nlp.adapters.onnx import ONNXQueryUnderstandingAdapter
from heh_api.services.model_registry import ModelRegistry


class ShadowComparison(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    model_version: str = Field(min_length=1, max_length=64)
    candidate_count: StrictInt = Field(ge=0, le=64)
    review_count: StrictInt = Field(ge=0, le=64)
    covered_count: StrictInt = Field(ge=0, le=64)

    @model_validator(mode="after")
    def validate_counts(self) -> "ShadowComparison":
        if self.review_count + self.covered_count > self.candidate_count:
            raise ValueError("Inconsistent aggregate counts")
        return self


def main() -> None:
    registry = ModelRegistry(Path(sys.argv[1]))
    try:
        registry.load().predict("mont")
    except Exception:
        print('{"ready":false}', flush=True)
        return
    adapter = ONNXQueryUnderstandingAdapter(registry, mode="shadow")
    print('{"ready":true}', flush=True)
    while line := sys.stdin.readline(4097):
        try:
            data = json.loads(line)
            query = data["query"]
            if not isinstance(query, str) or not 1 <= len(query) <= 500:
                raise ValueError("Invalid worker input")
            if data["input_source"] not in {"voice", "text"}:
                raise ValueError("Invalid input source")
            result = adapter.analyze(query, input_source=data["input_source"])
            if result.graph is None:
                raise ValueError("Unavailable model result")
            comparison = ShadowComparison(
                model_version=registry.definition.version,
                candidate_count=len(result.graph.decisions),
                review_count=len(result.graph.review_candidates),
                covered_count=sum(d.reason == "covered_by_rule" for d in result.graph.decisions),
            )
            print(comparison.model_dump_json(), flush=True)
        except Exception:
            print('{"error":true}', flush=True)


if __name__ == "__main__":
    main()
