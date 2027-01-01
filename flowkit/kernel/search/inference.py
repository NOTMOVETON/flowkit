"""Run a downloaded ONNX model on the processor of this machine. Nothing here uses the network."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, TypeVar

from ..errors import KernelError
from .api import SearchContext
from .models import ModelFiles
from .optional import require_packages

if TYPE_CHECKING:
    import numpy as np

Result = TypeVar("Result")


class Inference:
    """One loaded model with its tokenizer. Threads may share it."""

    def __init__(self, folder: Path, weights: str, *, max_tokens: int, threads: int) -> None:
        import onnxruntime
        from tokenizers import Tokenizer

        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._tokenizer.no_padding()
        self._tokenizer.enable_truncation(max_tokens)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = threads
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        # Threads that wait for more work by spinning would only heat an idle session.
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self._session = onnxruntime.InferenceSession(str(folder / weights), options,
                                                     providers=["CPUExecutionProvider"])
        self._inputs = self._session.get_inputs()

    def run(self, text: str, second: str | None = None, *, output: str | None = None) -> np.ndarray:
        """Return one output, the first by default, for a text or a pair of texts.

        One text at a time: with int8 weights the others in a batch would change its result.
        """
        import numpy as np

        encoded = self._tokenizer.encode(text, second)
        known = {"input_ids": encoded.ids, "attention_mask": encoded.attention_mask,
                 "token_type_ids": encoded.type_ids}
        feed = {}
        for item in self._inputs:
            if item.name in known:
                feed[item.name] = np.array([known[item.name]], dtype=np.int64)
            else:
                # A model that also reads pictures or sound gets none of them.
                feed[item.name] = np.zeros([size if isinstance(size, int) else 0 for size in item.shape], np.float32)
        return self._session.run(None if output is None else [output], feed)[0][0]


class LocalModelRunner:
    """Loads a model on first use and works with it through ``context.kept``, so a server keeps it loaded."""

    def __init__(self, context: SearchContext, model: ModelFiles, failure: str) -> None:
        self._context = context
        self._model = model
        self._failure = failure

    def use(self, work: Callable[[Inference], Result]) -> Result:
        """Do some work with the loaded model."""
        model, threads = self._model, self._context.config.threads
        try:
            return work(self._context.kept.get((model.name, model.revision, threads), lambda: Inference(
                model.folder(self._context.models_folder), model.weights, max_tokens=model.max_tokens,
                threads=threads)))
        except Exception as exc:  # The libraries raise errors without a common type.
            raise KernelError(self._failure, f"The local search model {model.name} failed: {exc}",
                              model=model.name) from exc


def local_runner(context: SearchContext, model: ModelFiles, fetch_command: str, failure: str) -> LocalModelRunner:
    """Prepare a model without loading it, or explain what is missing on this machine.

    ``failure`` is the error code for a model that cannot be loaded or run.
    """
    fetched = model.is_fetched(context.models_folder)
    require_packages("numpy", "onnxruntime", "tokenizers", then=None if fetched else fetch_command)
    if not fetched:
        raise KernelError("model_not_fetched", f"The search model {model.name} is not on this machine. A "
                          f"person can download it with: {fetch_command}", model=model.name, enable=fetch_command)
    return LocalModelRunner(context, model, failure)
