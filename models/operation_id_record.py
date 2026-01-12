from __future__ import annotations
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, model_validator

from models.common import SourceSpan, TargetSelector



class SourceRef(BaseModel):
    binding_id: str               # id from Step-2 HandlerBinding
    table_symbol: str             # e.g., "tun_fops"
    member_op: str                # e.g., "unlocked_ioctl", "setsockopt"
    handler_fn: str               # callee symbol
    file: str
    line: int


class TargetRef(BaseModel):
    selector: TargetSelector
    via: Literal["miscdevice", "cdev", "gendisk", "proto", "genl_family", "procfs", "sysfs", "debugfs", "other"]

IoctlDir = Literal["NONE", "READ", "WRITE", "READWRITE"]

class IoctlOpKey(BaseModel):
    macro: Optional[str] = None                # e.g., "TUNSETIFF"
    macro_definition: Optional[str] = None      # e.g., "_IOC_TYPE(dir, type, nr)"
    numeric: Optional[int] = Field(default=None, ge=0)
    compat_numeric: Optional[int] = Field(default=None, ge=0)
    dir: IoctlDir = "NONE"
    type: Optional[int] = Field(default=None, ge=0, le=0xFF)     # _IOC_TYPE
    nr: Optional[int] = Field(default=None, ge=0, le=0xFF)       # _IOC_NR
    size: Optional[int] = Field(default=None, ge=0, le=0xFFFF)   # _IOC_SIZE


class SockoptOpKey(BaseModel):
    level_macro: Optional[str] = None          # e.g., "SOL_IP"
    level_macro_definition: Optional[str] = None      # e.g., "SOL_IP"
    level: Optional[int] = None
    optname_macro: Optional[str] = None        # e.g., "IP_MTU_DISCOVER"
    optname_macro_definition: Optional[str] = None      # e.g., "IP_MTU_DISCOVER"
    optname: Optional[int] = None


class CmsgOpKey(BaseModel):
    level_macro: Optional[str] = None          # e.g., "SOL_SOCKET"
    level_macro_definition: Optional[str] = None      # e.g., "SOL_SOCKET"
    level: Optional[int] = None
    type_macro: Optional[str] = None           # e.g., "SCM_RIGHTS"
    type_macro_definition: Optional[str] = None      # e.g., "SCM_RIGHTS"
    type: Optional[int] = None


class GenlCmdOpKey(BaseModel):
    family: str                                 # e.g., "nl80211"
    cmd_macro: Optional[str] = None             # e.g., "NL80211_CMD_NEW_INTERFACE"
    cmd_macro_definition: Optional[str] = None      # e.g., "NL80211_CMD_NEW_INTERFACE"
    cmd: Optional[int] = None


class GenlAttrOpKey(BaseModel):
    family: str                                  # e.g., "nl80211"
    attr_macro: Optional[str] = None             # e.g., "NL80211_ATTR_IFINDEX"
    attr_macro_definition: Optional[str] = None      # e.g., "NL80211_ATTR_IFINDEX"
    attr: Optional[int] = None

class SysfsAndProcfsOpKey(BaseModel):
    method: Literal["read", "write"]
    size: Optional[int] = None    
    value: Optional[str] = None

class DebugfsOpKey(BaseModel):
    path: str
    method: Literal["read", "write", "ioctl"]
    size: Optional[int] = None    
    value: Optional[str] = None

class OpKey(BaseModel):
    ioctl: Optional[IoctlOpKey] = None
    sockopt: Optional[SockoptOpKey] = None
    cmsg: Optional[CmsgOpKey] = None
    genl_cmd: Optional[GenlCmdOpKey] = None
    genl_attr: Optional[GenlAttrOpKey] = None
    sysfs_and_procfs: Optional[SysfsAndProcfsOpKey] = None
    debugfs: Optional[DebugfsOpKey] = None
    model_config = {"extra": "forbid"}


Kind = Literal["ioctl", "sockopt", "cmsg", "genl_cmd", "genl_attr", "debugfs", "sysfs", "procfs"]

class OperationIdRecord(BaseModel):
    id: str
    kind: Kind
    op_key: OpKey

    sources: List[SourceRef] = Field(min_items=1)
    targets: List[TargetRef] = Field(default_factory=list)
    evidence: List[SourceSpan] = Field(min_items=1)

    confidence: float = Field(ge=0.0, le=1.0, default=0.5)

    model_config = {"extra": "forbid", "populate_by_name": True}

    @model_validator(mode="after")
    def _op_key_matches_kind(self) -> "OperationIdRecord":
        # Ensure the appropriate branch of op_key is populated for this kind
        branch = {
            "ioctl": self.op_key.ioctl,
            "sockopt": self.op_key.sockopt,
            "cmsg": self.op_key.cmsg,
            "genl_cmd": self.op_key.genl_cmd,
            "genl_attr": self.op_key.genl_attr,
            "debugfs": self.op_key.debugfs,
            "sysfs": self.op_key.sysfs_and_procfs,
            "procfs": self.op_key.sysfs_and_procfs,
        }[self.kind]
        if branch is None:
            raise ValueError(f"op_key.{self.kind} must be populated when kind == '{self.kind}'")
        return self

class OperationIdRecordList(BaseModel):
    records: List[OperationIdRecord]