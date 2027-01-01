"""Boundary checks for persisted and displayed evidence."""

import os
import re
from collections.abc import Iterable
from typing import Any

_SECRET_FIELD = re.compile(
    r"(?:^|[_-])(?:api[_-]?key|apikey|authorization|password|passwd|secret|token|cookie|credential|private[_-]?key)$",
    re.I,
)
_PRIVATE_FIELD = re.compile(
    r"^(?:reasoning(?:[_-]?(?:content|details|summary|trace))?|chain[_-]?of[_-]?thought|"
    r"(?:redacted[_-]?)?thinking(?:[_-]?blocks)?|thought[_-]?signature|"
    r"encrypted[_-]?content|hidden[_-]?states)$",
    re.I,
)
_PRIVATE_TAG = re.compile(r"<\s*(/?)\s*(?:think(?:ing)?|reasoning|analysis)\s*>", re.I)
_CREDENTIAL_URL = re.compile(r"\b[a-z][\w+.-]{1,30}://[^\s/?#@]+@[^\s]+", re.I)
_HEADER = re.compile(
    r"(?im)^[ \t]*(?:set-cookie|cookie|authorization|proxy-authorization)\s*:[^\r\n]*"
)
_INLINE = re.compile(
    r"""(?ix)\b(?:
        bearer\s+[a-z0-9._~+/=-]+
        |sk-[\w-]{8,}|AIza[a-z0-9_-]{20,}|gh[pousr]_\w{15,}|github_pat_\w{15,}
        |[\w-]{0,64}(?:api[_-]?key|token|password|passwd|secret|authorization|credential|cookie)
        ["']?\s*[=:]\s*(?:(?:bearer|basic)\s+)?
        (?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s,;]+)
    )"""
)
MASK = "[redacted]"


def public_text(text: str) -> str:
    """Drop tagged private blocks, including a truncated last block, in one pass."""
    if "<" not in text:
        return text
    pieces: list[str] = []
    depth = start = 0
    for match in _PRIVATE_TAG.finditer(text):
        if match.group(1):
            # A compatible server can omit the opening tag. Discard its prefix.
            if not depth:
                pieces.clear()
            depth = max(0, depth - 1)
            start = match.end()
        else:
            if not depth:
                pieces.append(text[start : match.start()])
            depth += 1
    if not depth:
        pieces.append(text[start:])
    return "".join(pieces)


def private_field(name: str) -> bool:
    return bool(_PRIVATE_FIELD.fullmatch(name))


class Redactor:
    def __init__(self, env_names: Iterable[str] = ()):
        names = set(env_names) | {name for name in os.environ if _SECRET_FIELD.search(name)}
        self.secrets = sorted(
            {os.environ[n] for n in names if os.environ.get(n) and len(os.environ[n]) >= 4},
            key=len,
            reverse=True,
        )

    def text(self, s: str) -> str:
        s = public_text(s)
        for value in self.secrets:
            s = s.replace(value, MASK)
        return _INLINE.sub(MASK, _HEADER.sub(MASK, _CREDENTIAL_URL.sub(MASK, s)))

    def clean(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                self.text(str(k)): MASK if _SECRET_FIELD.search(str(k)) else self.clean(v)
                for k, v in value.items()
                if not private_field(str(k))
            }
        if isinstance(value, (list, tuple)):
            return [self.clean(v) for v in value]
        if isinstance(value, str):
            return self.text(value)
        return value


class PolicyViolation(Exception):
    """A control prevented execution. Never retry it."""


class AgentError(Exception):
    """An adapter or tool could not produce an acceptable response."""
