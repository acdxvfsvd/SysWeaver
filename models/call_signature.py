from __future__ import annotations
from typing import List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict

from models.common import Constant

Direction = Literal["in", "out", "inout"]
Shape = Literal["scalar", "pointer", "array", "struct", "union", "bytes", "tlv"]
InterfaceKind = Literal["ioctl", "setsockopt", "getsockopt", "sendmsg", "recvmsg", "netlink", "prctl", "fcntl", "bpf", "read", "write"]

class SourceSpan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file: str
    line_start: int
    line_end: int
    context_hash: Optional[str] = Field(default=None)

class ConfigGate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str
    required: bool = True
    negated: bool = False

class CapabilityGate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capability: str
    comment: Optional[str] = Field(default=None)  # optional, non-nullable

class LengthRelation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_arg: str
    relation: str
    confidence: float

class ValueEnum(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    values: List[Constant] = Field(default_factory=list)
    bitmask: bool

class FieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    c_type: str
    shape: Shape
    direction: Direction
    optional: bool
    pointer_depth: int
    size_expr: Optional[str] = Field(default=None)   # optional, non-nullable
    length_of: Optional[str] = Field(default=None)   # optional, non-nullable
    enum: Optional[ValueEnum] = Field(default=None)  # optional, non-nullable
    constraints: List[str]
    children: Optional[List["FieldSpec"]] = Field(default=None)

FieldSpec.model_rebuild()

class TargetSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")
    device_nodes: Optional[List[str]] = Field(default=None)
    major_minor: Optional[str] = Field(default=None)     # optional, non-nullable
    fs_types: Optional[List[str]] = Field(default=None)
    socket_family: Optional[str] = Field(default=None)
    socket_type: Optional[str] = Field(default=None)
    socket_protocol: Optional[str] = Field(default=None)
    netlink_family: Optional[str] = Field(default=None)
    sysfs_path: Optional[str] = Field(default=None)
    procfs_path: Optional[str] = Field(default=None)

class OperationId(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ioctl_cmd: Optional[str] = Field(default=None)
    level: Optional[str] = Field(default=None)
    optname: Optional[str] = Field(default=None)
    nlmsg_type: Optional[str] = Field(default=None)
    genl_cmd: Optional[str] = Field(default=None)
    prctl_option: Optional[str] = Field(default=None)
    fcntl_cmd: Optional[str] = Field(default=None)
    bpf_cmd: Optional[str] = Field(default=None)
    sysfs_method: Optional[str] = Field(default=None)
    procfs_method: Optional[str] = Field(default=None)

class ArgumentSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    c_type: str
    shape: Shape
    direction: Direction
    pointer_depth: int
    size_expr: Optional[str] = Field(default=None)
    enum: Optional[ValueEnum] = Field(default=None)
    constraints: Optional[List[str]] = Field(default=None)
    fields: Optional[List[FieldSpec]] = Field(default=None)

class Preconditions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capabilities: Optional[List[CapabilityGate]] = Field(default=None)
    config_gates: Optional[List[ConfigGate]] = Field(default=None)
    state_checks: Optional[List[str]] = Field(default=None)

class Evidence(BaseModel):
    model_config = ConfigDict(extra="forbid")
    spans: List[SourceSpan]
    notes: List[str]
    confidence: float

class MacroInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    definition: Optional[str] = Field(default=None)
    numeric: Optional[int] = Field(default=None)

# ----- Top-level -----
class CallSignature(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    id: str
    interface_kind: InterfaceKind
    selector: TargetSelector
    operation: OperationId

    ret_type: str
    errno_set: List[str]

    args: List[ArgumentSpec]
    relations: List[LengthRelation]
    flags: List[ValueEnum]
    macros: List[MacroInfo]
    preconditions: Preconditions

    evidence: Evidence

class CallSignatureList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    signatures: List[CallSignature]