
from __future__ import annotations

from enum import Enum
from typing import List, Optional, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from models.semantic_cf_slice import SemanticCFSlice
# ------------------------------------------------------------
# Enums (reused)
# ------------------------------------------------------------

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


# ------------------------------------------------------------
# Leaf models
# ------------------------------------------------------------

class OpKey(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    type: InterfaceType
    identifier: str
    device_name: Optional[str] = None
    protocol_meta_fingerprint: str


class Signature(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    slice_hash: str  # 16-hex (sha256[:16])
    event_seq: List[str] = Field(default_factory=list)
    api_seq: List[str] = Field(default_factory=list)
    confidence: float = 0.0

class DropRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    slice_hash: str
    reason: Literal["subsequence_of_kept", "duplicate", "low_confidence", "policy_limit"]
    covered_by: Optional[str] = None


class Cluster(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    op_key: OpKey
    signatures: List[Signature] = Field(default_factory=list)
    kept: List[str] = Field(default_factory=list)     # slice_hash[]
    dropped: List[DropRecord] = Field(default_factory=list)


class Policy(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    prefer_longest: bool = True
    prefer_high_confidence: bool = True
    merge_equivalents: bool = True
    top_k_per_op: int = 1

    min_event_gain: int = 0
    min_call_gain: int = 0
    drop_below_confidence: float = 0.0
    diversity_by: Literal["event_seq", "api_seq", "both"] = "event_seq"
    stable_hash_salt: str = ""



# ------------------------------------------------------------
# Top-level container
# ------------------------------------------------------------

class MergedSliceSet(BaseModel):
    """
    Output of the Slice Merge & Dedup Agent.
    - representatives: the kept SemanticCFSlice objects (possibly aggregated).
    - clusters: per-op clustering with signatures and kept/dropped records.
    - policy: effective consolidation policy.
    """
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    representatives: List[SemanticCFSlice] = Field(default_factory=list)
    clusters: List[Cluster] = Field(default_factory=list)
    policy: Policy = Field(default_factory=Policy)

MergedSliceSet.model_rebuild()
