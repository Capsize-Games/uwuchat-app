"""Policy gate for private knowledge entering model context.

Private records may be read by the local system assistant, but they must not
become prompt or tool-result context for a hosted model.  The deployment must
explicitly opt into local inference for private context; the default is
disabled so a provider-routing mistake fails closed.
"""

from __future__ import annotations

from airunner_engine.privacy.private_context import (
    private_inference_enabled,
    private_inference_provider,
)


__all__ = ["private_inference_enabled", "private_inference_provider"]
