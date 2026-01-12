from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.common import KernelInterface, CodeAnchor, SliceQuery, Constant



class VarOrigin(str, Enum):
    PARAM = "param"
    ALLOCA = "alloca"
    GLOBAL = "global"
    CALL = "call"
    UNKNOWN = "unknown"


class StepKind(str, Enum):
    API_CALL = "API_CALL"
    STATE_GUARD = "STATE_GUARD"
    ASSIGN = "ASSIGN"
    RESOURCE = "RESOURCE"
    LOOP = "LOOP"
    ERROR_CHECK = "ERROR_CHECK"


class PrereqJustification(str, Enum):
    OBSERVED_CONTROL_FLOW = "observed_control_flow"
    DATA_GUARD_DEPENDENT = "data_guard_dependent"
    HEURISTIC_DOMAIN_KNOWLEDGE = "heuristic_domain_knowledge"


class IRVar(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str
    c_type: Optional[str] = None
    origin: VarOrigin = VarOrigin.UNKNOWN



class Assignment(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    target: IRVar
    expr: str
    site: CodeAnchor



class APICall(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    callee: str
    args: List[str] = Field(default_factory=list)
    site: CodeAnchor
    resolved: Optional[KernelInterface] = None


class PathCondition(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    expr: str
    site: CodeAnchor



class SourceRegion(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    file: str
    line_start: int
    line_end: int


class PathStep(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    id: str
    kind: StepKind
    label: str
    site: CodeAnchor
    tags: List[str] = Field(default_factory=list)
    writes: List[Assignment] = Field(default_factory=list)
    guard: Optional[str] = None
    resolved: Optional[KernelInterface] = None


class PathEdge(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    from_: str 
    to: str
    cond: Optional[str] = None


class PathGraph(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    steps: List[PathStep] = Field(default_factory=list)
    edges: List[PathEdge] = Field(default_factory=list)
    entry_step: str
    exit_step: str


class TargetInfo(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    call: APICall
    interface: KernelInterface


class Prerequisite(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    event: str
    must_precede: str
    justification: PrereqJustification
    anchors: List[str] = Field(default_factory=list)  # step ids
    confidence: float = 0.7


class Recipe(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    ordered_events: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class SemanticCFSlice(BaseModel):
    """
    Control-flow-aware semantic slice for a target interface call.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    query: SliceQuery
    target: TargetInfo
    path: PathGraph

    prerequisites: List[Prerequisite] = Field(default_factory=list)
    path_conditions: List[PathCondition] = Field(default_factory=list)
    value_writes: List[Assignment] = Field(default_factory=list)
    constants: List[Constant] = Field(default_factory=list)

    recipe: Recipe = Field(default_factory=Recipe)
    included_regions: List[SourceRegion] = Field(default_factory=list)
    provenance: List[str] = Field(default_factory=list)

    confidence: float = 0.8