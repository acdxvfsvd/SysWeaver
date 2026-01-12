from __future__ import annotations

from typing import List

from pydantic import BaseModel, Field, ConfigDict

from models.common import KernelInterface, SliceQuery
    


class CandidateInterfaceSet(BaseModel):
    """
    Container for discovered userspace↔kernel interfaces and ready-to-run slicing seeds.
    Schema:
      {
        "interfaces": [KernelInterface],
        "seeds": [SliceQuery],
        "evidence": ["file:line", ...]
      }
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    interfaces: List[KernelInterface] = Field(default_factory=list)
    seeds: List[SliceQuery] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
