# trace: REQ-0001@v2, REQ-0002@v1, CLS-Manager, CLS-User
# req2code requirement IDs: R1=REQ-0002@v1, R2=REQ-0001@v2
"""Code skeleton generated from the shared model of PIPE/input.
Every class and method records the requirement(s) it traces to."""
from __future__ import annotations

import dataclasses as _dc
import enum as _enum
import typing as _t


@_dc.dataclass
class Manager:
    """Source: R1"""
    pass


@_dc.dataclass
class User:
    """Source: R2"""
    identity: _t.Optional[str] = None
    password: _t.Optional[str] = None

    def resetPassword(self) -> None:
        """Realizes UC2 "Reset Password" (R2)."""
        raise NotImplementedError
