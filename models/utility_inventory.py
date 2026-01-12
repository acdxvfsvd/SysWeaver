from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, ConfigDict


class UtilityInventory(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        frozen=False,
        populate_by_name=True,
    )

    roots: List[str] = Field(default_factory=list)
    compile_commands: Optional[str] = None
    include_dirs: List[str] = Field(default_factory=list)
    defines: List[str] = Field(default_factory=list)
    targets: List[str] = Field(default_factory=list)
    source_files: List[str] = Field(default_factory=list)
    header_roots: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)
