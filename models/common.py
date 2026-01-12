from __future__ import annotations
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum


class SourceSpan(BaseModel):
    file: str
    line_start: int
    line_end: int
    context_hash: str  

class TargetSelector(BaseModel):
    device_nodes: List[str] = Field(default_factory=list)
    major_minor: Optional[str] = None
    fs_types: List[str] = Field(default_factory=list)
    socket_family: Optional[str] = None
    socket_type: Optional[str] = None
    socket_protocol: Optional[str] = None
    netlink_family: Optional[str] = None
    procfs_path: Optional[str] = None
    sysfs_path: Optional[str] = None
    debugfs_path: Optional[str] = None

class ConfigGate(BaseModel):
    symbol: str               # e.g., "CONFIG_TUN"
    negated: bool = False     # True if must be disabled
    
class InterfaceType(str, Enum):
    IOCTL = "ioctl"
    NETLINK = "netlink"
    SOCKET_OPT = "socket_opt"
    FILE_OP = "file_op"
    SYSFS = "sysfs"
    PROCFS = "procfs"
    BPF = "bpf"
    OTHER = "other"
    
class SliceMode(str, Enum):
    BACKWARD = "backward"
    FORWARD = "forward"
    BACK_AND_FORTH = "back_and_forth"

    
class Constant(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str
    value: int

class KernelInterface(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: InterfaceType
    identifier: str
    path_hint: Optional[str] = None          # repo-relative or absolute
    device_name: Optional[str] = None        # e.g., "/dev/video#"
    protocol_meta: Optional[List[Constant]] = None
    handler_symbol: Optional[str] = None
    procfs_path: Optional[str] = None
    sysfs_path: Optional[str] = None
    debugfs_path: Optional[str] = None

class CodeAnchor(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    file: str
    line: int
    symbol: Optional[str] = None
    context: str = ""

class SliceQuery(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    goal_interface: KernelInterface
    seeds: List[CodeAnchor] = Field(default_factory=list)
    mode: SliceMode = SliceMode.BACK_AND_FORTH
    include_io_paths: bool = True
    include_error_paths: bool = True
    depth_limit: int = 2000
    data_of_interest: List[str] = Field(default_factory=list)