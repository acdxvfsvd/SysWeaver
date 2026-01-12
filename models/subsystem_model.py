from __future__ import annotations

from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.common import Constant


# ============================================================
# Enums
# ============================================================

class InterfaceType(str, Enum):
    IOCTL = "ioctl"
    NETLINK = "netlink"
    SOCKET_OPT = "socket_opt"
    FILE_OP = "file_op"
    SYSFS = "sysfs"
    PROCFS = "procfs"
    BPF = "bpf"
    OTHER = "other"
    DEBUGFS = "debugfs"


class DomainKind(str, Enum):
    ENUM = "enum"
    BITSET = "bitset"
    RANGE = "range"
    REGEX = "regex"
    DISCRETE = "discrete"


class ValueSource(str, Enum):
    STATIC = "static"
    INFERRED = "inferred"


class DistributionKind(str, Enum):
    CATEGORICAL = "categorical"
    UNIFORM = "uniform"
    ZIPF = "zipf"
    NORMAL = "normal"
    MIXTURE = "mixture"


class InitStrategy(str, Enum):
    CONST = "const"
    RANGE = "range"
    ENUM = "enum"
    BITSET = "bitset"
    DERIVED = "derived"
    POINTER = "pointer"
    BUFFER = "buffer"
    NONE = "none"


# ============================================================
# Shared leaf models
# ============================================================

class ProtocolMeta(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    key: str
    value: str

class KernelInterface(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: InterfaceType
    identifier: str
    path_hint: Optional[str] = None
    device_name: Optional[str] = None
    protocol_meta: List[ProtocolMeta] = Field(default_factory=list)
    handler_symbol: Optional[str] = None


class SampleValue(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    repr: str
    as_int: Optional[int] = None



class ValueDomain(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: DomainKind = DomainKind.DISCRETE
    values: List[SampleValue] = Field(default_factory=list)
    min: Optional[int] = None
    max: Optional[int] = None
    step: Optional[int] = None
    regex: Optional[str] = None


class ValueConstraint(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    var: str                                 # dotted path, e.g., "fmt.fmt.pix.width"
    domain: ValueDomain
    source: ValueSource = ValueSource.INFERRED
    confidence: float = 0.7
    evidence: List[str] = Field(default_factory=list)


class CrossFieldConstraint(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    expr: str
    evidence: List[str] = Field(default_factory=list)
    confidence: float = 0.7


class DistributionParam(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    key: str
    value: str

class DistributionSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    var: str
    distribution: DistributionKind = DistributionKind.CATEGORICAL
    params: List[DistributionParam] = Field(default_factory=list)


class ProtocolEdge(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    from_: str = Field(alias="from")
    to: str


class ProtocolModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    events: List[str] = Field(default_factory=list)
    edges: List[ProtocolEdge] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class StructFieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    path: str                                  # dotted path, e.g., "fmt.fmt.pix.width"
    c_type: str
    init_strategy: InitStrategy = InitStrategy.NONE
    value: Optional[SampleValue] = None
    domain: Optional[ValueDomain] = None
    derive_expr: Optional[str] = None


class StructSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str
    sizeof: Optional[int] = None
    fields: List[StructFieldSpec] = Field(default_factory=list)

class ArgBinding(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    argp: str
    arg: str

class KernelOp(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    interface: KernelInterface
    arg_bindings: List[ArgBinding] = Field(default_factory=list)    # e.g., [{"argp":"&fmt", "arg":"fmt"}]
    preconditions: List[str] = Field(default_factory=list)        # guards like "fd>=0"
    required_prereqs: List[str] = Field(default_factory=list)     # ordered events
    effects: List[str] = Field(default_factory=list)
    weight: float = 1.0


class ConstraintSet(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    values: List[ValueConstraint] = Field(default_factory=list)
    cross_field: List[CrossFieldConstraint] = Field(default_factory=list)
    distributions: List[DistributionSpec] = Field(default_factory=list)
    protocol: Optional[ProtocolModel] = None


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    source: str                                 # "slice" | "doc" | "human"
    ref: str                                    # "file:line|step_id"
    claim: str
    confidence: float = 0.7



# ============================================================
# Top-level: SubsystemModel
# ============================================================

class SubsystemModel(BaseModel):
    """
    Normalized model mined from semantic slices, suitable for harness refinement.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = "unknown"
    kernel_ops: List[KernelOp] = Field(default_factory=list)
    constraints: ConstraintSet = Field(default_factory=ConstraintSet)
    structs: List[StructSchema] = Field(default_factory=list)
    constants: List[Constant] = Field(default_factory=list)
    evidence: List[EvidenceRecord] = Field(default_factory=list)

