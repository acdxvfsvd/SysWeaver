import asyncio
import logging
from typing import List
from subagents.utility_inventory import UtilityInventoryAgent
from pathlib import Path
from models.utility_inventory import UtilityInventory
from agents import Runner
from prompts.utility_inventory_prompt import UTILITY_INVENTORY_USER_PROMPT
from subagents.interface_discovery import InterfaceDiscoveryAgent
from prompts.interface_discovery_prompt import INTERFACE_DISCOVERY_USER_PROMPT
from models.candidate_interface_set import CandidateInterfaceSet
from models.semantic_cf_slice import SemanticCFSlice
from models.common import SliceQuery
from subagents.slice import SliceAgent
from prompts.slice_prompt import SLICE_USER_PROMPT
from subagents.constraint_miner import ConstraintMinerAgent
from prompts.constraint_miner_prompt import CONSTRAINT_MINER_USER_PROMPT
from models.subsystem_model import SubsystemModel
from subagents.refine_harness import RefineHarnessAgent
from prompts.harness_refine_prompt import HARNESS_REFINE_USER_PROMPT


async def find_utility_inventory(util_dir: Path, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3, additional_constraint: str = "") -> UtilityInventory:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"utility_inventory_{util_dir.name}.json".replace("/", "_")
    if cache_path.exists():
        logging.info(f"Loading utility inventory from cache: {cache_path}")
        return UtilityInventory.model_validate_json(cache_path.read_text())
    for _ in range(max_retries):
        try:
            logging.info(f"Analyzing utility inventory {util_dir.name}, try {_ + 1} times")
            result = await Runner.run(
                UtilityInventoryAgent,
                UTILITY_INVENTORY_USER_PROMPT
                .replace("{{REPO_ROOT}}", util_dir.absolute().as_posix())
                .replace("{{ADDITIONAL_CONSTRAINT_OR_NULL}}", additional_constraint if additional_constraint else "null"),
                max_turns=1000,
            )
            cache_path.write_text(result.final_output.model_dump_json())
            return result.final_output
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to analyze utility inventory")

async def find_candidate_interface_set(util_dir: Path, util_inventory: UtilityInventory, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3, additional_constraint: str = "") -> CandidateInterfaceSet:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"candidate_interface_set_{util_dir.name}.json".replace("/", "_")
    if cache_path.exists():
        logging.info(f"Loading candidate interface set from cache: {cache_path}")
        return CandidateInterfaceSet.model_validate_json(cache_path.read_text())
    for _ in range(max_retries):
        try:
            logging.info(f"Analyzing candidate interface set {util_dir.name}, try {_ + 1} times")
            result = await Runner.run(
                InterfaceDiscoveryAgent,
                INTERFACE_DISCOVERY_USER_PROMPT.replace("{{REPO_ROOT}}", util_dir.absolute().as_posix())
                .replace("{{COMPILE_COMMANDS}}", str(util_inventory.compile_commands))
                .replace("{{INCLUDE_DIRS}}", str(util_inventory.include_dirs))
                .replace("{{DEFINES}}", str(util_inventory.defines))
                .replace("{{ADDITIONAL_CONSTRAINT_OR_NULL}}", additional_constraint if additional_constraint else "null"),
                max_turns=1000,
            )
            candidate_interface_set = result.final_output
            cache_path.write_text(candidate_interface_set.model_dump_json())
            return candidate_interface_set
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to analyze candidate interface set")

async def find_semantic_cf_slice(util_dir: Path, util_inventory: UtilityInventory, slice_query: SliceQuery, hops: int = 1, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3) -> SemanticCFSlice:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"semantic_cf_slice_{util_dir.name}_{slice_query.goal_interface.identifier}.json".replace("/", "_")
    if cache_path.exists():
        logging.info(f"Loading semantic CF slice from cache: {cache_path}")
        return SemanticCFSlice.model_validate_json(cache_path.read_text())
    for _ in range(max_retries):
        try:
            logging.info(f"Analyzing semantic CF slice {slice_query.goal_interface.identifier}, try {_ + 1} times")
            result = await Runner.run(
                SliceAgent,
                SLICE_USER_PROMPT.replace("{{REPO_ROOT}}", util_dir.absolute().as_posix())
                .replace("{{COMPILE_COMMANDS}}", str(util_inventory.compile_commands))
                .replace("{{INCLUDE_DIRS}}", str(util_inventory.include_dirs))
                .replace("{{DEFINES}}", str(util_inventory.defines))
                .replace("{{SLICE_QUERIES_JSON}}", slice_query.model_dump_json())
                .replace("{{UTILITY_INVENTORY_JSON}}", util_inventory.model_dump_json())
                .replace("{{INTERPROC_HOP}}", str(hops)),
                max_turns=1000,
            )
            semantic_cf_slice = result.final_output
            cache_path.write_text(semantic_cf_slice.model_dump_json())
            return semantic_cf_slice
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to analyze semantic CF slice")


async def mine_subsystem_model(util_inventory: UtilityInventory, candidate_interface_set: CandidateInterfaceSet, slices: List[SemanticCFSlice], cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3) -> SubsystemModel:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_path = cache_dir / f"subsystem_model.json".replace("/", "_")
    if cache_path.exists():
        logging.info(f"Loading subsystem model from cache: {cache_path}")
        return SubsystemModel.model_validate_json(cache_path.read_text())
    for _ in range(max_retries):
        try:
            logging.info(f"Mining subsystem model, try {_ + 1} times")
            result = await Runner.run(
                ConstraintMinerAgent,
                CONSTRAINT_MINER_USER_PROMPT
                .replace("{{UTILITY_INVENTORY_JSON}}", util_inventory.model_dump_json())
                .replace("{{CANDIDATE_INTERFACE_SET_JSON}}", candidate_interface_set.model_dump_json())
                .replace("{{SEMANTIC_CFSLICE_SET_JSON}}", str([slice.model_dump_json() for slice in slices])),
                max_turns=1000,
            )
            subsystem_model = result.final_output
            cache_path.write_text(subsystem_model.model_dump_json())
            return subsystem_model
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to mine subsystem model")

async def refine_harness(subsystem_model: SubsystemModel, harness: str, max_retries: int = 3) -> str:
    for _ in range(max_retries):
        try:
            logging.info(f"Refining harness, try {_ + 1} times")
            result = await Runner.run(
                RefineHarnessAgent,
                HARNESS_REFINE_USER_PROMPT.replace("{{SUBSYSTEM_MODEL_JSON}}", subsystem_model.model_dump_json())
                .replace("{{ORIGINAL_HARNESS_C_SOURCE}}", harness),
                max_turns=1000,
            )
            return result.final_output
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to refine harness")


async def user_analysis(util_dir: Path, hops: int = 1, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3, additional_constraint: str = "") -> SubsystemModel:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    case_cache_dir = cache_dir / util_dir.name
    if not case_cache_dir.exists():
        case_cache_dir.mkdir(parents=True, exist_ok=True)
    utility_inventory = await find_utility_inventory(util_dir, case_cache_dir, max_retries, additional_constraint)
    candidate_interface_set = await find_candidate_interface_set(util_dir, utility_inventory, case_cache_dir, max_retries, additional_constraint)
    slice_queries = candidate_interface_set.seeds
    slices = await asyncio.gather(*[find_semantic_cf_slice(util_dir, utility_inventory, slice_query, hops, case_cache_dir, max_retries) for slice_query in slice_queries])
    # return slices
    subsystem_model = await mine_subsystem_model(utility_inventory, candidate_interface_set, slices, case_cache_dir, max_retries)
    return subsystem_model

async def refine_harness_based_on_userspace_util(subsystem_model: SubsystemModel, harness: str, max_retries: int = 3) -> str:
    result = await refine_harness(subsystem_model, harness, max_retries)
    return result