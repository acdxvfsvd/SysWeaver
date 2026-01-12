from __future__ import annotations
from typing import List, Optional, Dict, Literal
from pydantic import BaseModel, Field

from models.common import SourceSpan, TargetSelector, ConfigGate


class Member(BaseModel):
    op: Literal[
        "unlocked_ioctl", "compat_ioctl", "ioctl",
        "read", "write", "mmap", "open", "release", "llseek",
        "sendmsg", "recvmsg", "setsockopt", "getsockopt",
        "bind", "connect", "listen", "accept", "poll"
    ] | str                    
    fn: str                    
    file: str
    line: int

class TargetBinding(BaseModel):
    selector: TargetSelector
    via: Literal["miscdevice", "cdev", "gendisk", "proto", "genl_family", "proc_dir_entry", "sysfs_file", "debugfs_file", "other"]
    site_file: str
    site_line: int


class GenlFamily(BaseModel):
    name: str
    hdrsize: int = 0
    version: int = 0


class GenlOpRef(BaseModel):
    cmd: str
    file: str
    line: int


class NlaPolicyRef(BaseModel):
    name: str
    file: str
    line: int


class GenlBlock(BaseModel):
    family: GenlFamily
    ops: List[GenlOpRef] = Field(default_factory=list)
    nla_policies: List[NlaPolicyRef] = Field(default_factory=list)


class HandlerBinding(BaseModel):
    id: str
    kind: Literal["file_operations", "block_device_operations", "proto_ops", "genl", "debugfs", "sysfs", "procfs"]

    table_symbol: str                          
    table_file: str
    table_line: int
    table_hash: str                            

    members: List[Member] = Field(default_factory=list)  
    targets: List[TargetBinding] = Field(default_factory=list)

    genl: Optional[GenlBlock] = None           

    config_gates: List[ConfigGate] = Field(default_factory=list)
    evidence: List[SourceSpan] = Field(default_factory=list)

    confidence: float = Field(ge=0.0, le=1.0, default=0.5)

    model_config = {
        "extra": "forbid",
        "populate_by_name": True,
    }
    
class HandlerBindingList(BaseModel):
    bindings: List[HandlerBinding]
