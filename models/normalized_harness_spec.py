from __future__ import annotations
from typing import List, Dict, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict
from models.common import Constant

# ---------- Enums / Literals ----------
InterfaceKind = Literal["ioctl", "setsockopt", "getsockopt", "sendmsg", "recvmsg", "netlink", "prctl", "fcntl", "bpf", "read", "write"]
ResourceKind  = Literal["device", "socket", "netlink", "filesystem", "debugfs", "sysfs", "procfs"]
Direction     = Literal["in", "out", "inout"]
TypeKind      = Literal["struct", "union", "bytes", "tlv", "nlattr_set", "cmsg_set", "msghdr", "iovec", "sockaddr"]
FieldShape    = Literal["scalar", "pointer", "array", "bytes", "type_ref", "tlv"]
ProducerKind  = Literal["scalar", "enum", "flags", "bytes", "type"]
RelationOp    = Literal["==", "<=", ">="]

# ---------- Meta / Limits ----------

class Limits(BaseModel):
    model_config = ConfigDict(extra="forbid")
    max_calls: int = 512
    max_blob: int = 65536
    max_iov: int = 4

# ---------- Resources ----------
class ResourceSelector(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Only fill the fields relevant to the resource kind; omit others.
    device_node: str = Field(default=None)      # optional, non-nullable
    socket_family: str = Field(default=None)
    socket_type: str = Field(default=None)
    socket_protocol: str = Field(default=None)
    netlink_family: str = Field(default=None)
    debugfs_path: str = Field(default=None)
    sysfs_path: str = Field(default=None)
    procfs_path: str = Field(default=None)

class Resource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: str
    kind: ResourceKind
    selector: ResourceSelector

# ---------- Enums / Flags pool ----------
class ValueEnum(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    min_value: int
    max_value: int

class Macro(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    definition: Optional[str] = Field(default=None)
    numeric: Optional[int] = Field(default=None)

# ---------- Type registry ----------
class TypeFieldEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    shape: FieldShape
    c_type: str
    direction: Direction
    count: int = 0                          # >0 for fixed-size arrays; 0 means dynamic/unspecified
    length_from: str = Field(default=None)  # e.g., "sizeof(struct ifreq)" or "arg:optlen"
    enum_ref: str = Field(default=None)     # link to ValueEnum.name
    type_ref: str = Field(default=None)     # link to TypeDef.type_id
    constraints: List[str] = Field(default_factory=list)

class NlAttrEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    attr_macro: str
    kind: Literal["u8", "u16", "u32", "s32", "u64", "binary", "string", "nested"]
    minlen: int
    maxlen: int
    enum_ref: str = Field(default=None)

class CmsgEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    level: str
    type_macro: str
    payload_type_ref: str = Field(default=None)  # link to TypeDef.type_id if modeled
    maxlen: int = 0

class TypeDef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    type_id: str
    kind: TypeKind
    c_type: str
    fixed_size: bool
    size: int = Field(default=None)              # optional; set when fixed_size is true and known
    fields: List[TypeFieldEntry] = Field(default_factory=list)
    attrs: List[NlAttrEntry] = Field(default_factory=list)   # only for kind == "nlattr_set"
    cmsgs: List[CmsgEntry] = Field(default_factory=list)     # only for kind == "cmsg_set"

# ---------- Calls ----------
class CallOp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ioctl_cmd: str = Field(default=None)
    level: str = Field(default=None)
    optname: str = Field(default=None)
    genl_family: str = Field(default=None)
    genl_cmd: str = Field(default=None)
    sysfs_and_procfs_value: str = Field(default=None)
    sysfs_and_procfs_method: str = Field(default=None)

class RangeSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lo: int
    hi: int

class ArgPlanEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    ctype: str
    producer: ProducerKind
    direction: Direction
    enum_ref: str = Field(default=None)          # for producer in {"enum","flags"}
    type_ref: str = Field(default=None)          # for producer == "type"
    exact_len: int = Field(default=None)         # fixed size when known
    max_len: int = Field(default=None)           # allocation cap for bytes/tlv
    range: RangeSpec = Field(default=None)       # for scalar producer
    max_set_bits: int = Field(default=None)      # for flags producer

class RelationSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lhs: str
    op: RelationOp
    rhs: str

class Preconditions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capabilities: List[str] = Field(default_factory=list)
    state_hints: List[str] = Field(default_factory=list)

class CallSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: str
    interface_kind: InterfaceKind
    op: CallOp
    resource_ids: List[str]
    arg_plan: List[ArgPlanEntry]
    relations: List[RelationSpec] = Field(default_factory=list)
    preconditions: Preconditions
    notes: Optional[List[str]] = Field(default=None)

# ---------- Top-level: Normalized Harness Spec ----------
class NormalizedHarnessSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")
    limits: Limits
    resources: List[Resource]
    enums: List[ValueEnum] = Field(default_factory=list)
    macros: List[Macro] = Field(default_factory=list)
    types: List[TypeDef] = Field(default_factory=list)
    calls: List[CallSpec]
