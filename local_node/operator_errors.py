"""Typed failures for Local Node operator commands.

Every refusal an operator command can make (unknown account,
non-node database, corrupt archive, unsafe restore target)
raises this type, so the CLI can report it as one ``error:``
line with a non-zero exit instead of a traceback.
"""

from __future__ import annotations


class LocalNodeOperatorError(Exception):
    """One operator command refused to run, with the reason."""


__all__ = ["LocalNodeOperatorError"]
