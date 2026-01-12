import asyncio
from pathlib import Path
from agents import Runner, OutputGuardrailTripwireTriggered
import logging
from typing import Optional
from subagents.find_handler import FindHandlerAgent
from subagents.operation_id_mining import OperationIdMiningAgent
from subagents.constraint_extraction import ConstraintExtractionAgent
from prompts.find_handler_prompt import FIND_HANDLER_USER_PROMPT
from prompts.operation_id_mining_prompt import OPERATION_ID_MINING_USER_PROMPT
from prompts.constraint_extraction_prompt import CONSTRAINT_EXTRACTION_USER_PROMPT
from prompts.harness_synthesis_prompt import HARNESS_SYNTHESIS_USER_PROMPT
from models.handler_binding import HandlerBinding, HandlerBindingList
from models.operation_id_record import OperationIdRecord, OperationIdRecordList
from models.call_signature import CallSignatureList
from subagents.harness_synthesis_kernel import HarnessSynthesisKernelAgent
from subagents.fix_compilation_error import FixCompilationErrorAgent
from prompts.fix_compilation_error_prompt import FIX_COMPILATION_ERROR_USER_PROMPT
from subagents.call_signature_normalizer import CallSignatureNormalizerAgent
from prompts.normalizer_prompt import CALL_SIGNATURE_NORMALIZER_USER_PROMPT
from models.normalized_harness_spec import NormalizedHarnessSpec, Limits

async def extract_kernel_handlers(subsystem_dir: Path, cache_dir: Path = Path("/tmp/harness_cache"), compile_commands: Optional[Path] = None, max_retries: int = 3, additional_constraint: Optional[str] = None) -> HandlerBindingList:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"bindings_{subsystem_dir.name}.json".replace("/", "_")
    if cache_file.exists():
        logging.info(f"Loading bindings from cache: {cache_file}")
        return HandlerBindingList.model_validate_json(cache_file.read_text())

    for _ in range(max_retries):
        try:
            logging.info(f"Extracting kernel handlers for {subsystem_dir.name}, try {_ + 1} times")
            result = await Runner.run(
                FindHandlerAgent,
                FIND_HANDLER_USER_PROMPT.replace("{{REPO_ROOT}}", subsystem_dir.absolute().as_posix())
                                        .replace("{{COMPILE_COMMANDS_OR_NULL}}", compile_commands.absolute().as_posix() if compile_commands else "null")
                                        .replace("{{ADDITIONAL_CONSTRAINT_OR_NULL}}", additional_constraint if additional_constraint else "null"),
                max_turns=1000,
            )
            bindings = result.final_output
            logging.info(f"Extracted {len(bindings.bindings)} kernel handlers for {subsystem_dir.name}")
            cache_file.write_text(bindings.model_dump_json())
            return bindings
        except OutputGuardrailTripwireTriggered:
            logging.error("OutputGuardrailTripwireTriggered")
            continue
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to extract kernel handlers")
            
async def extract_operation_id(subsystem_dir: Path, handler_binding: HandlerBinding, compile_commands: Optional[Path] = None, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3) -> OperationIdRecordList:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"records_{subsystem_dir.name}_{handler_binding.id}.json".replace("/", "_")
    if cache_file.exists():
        logging.info(f"Loading records from cache: {cache_file}")
        return OperationIdRecordList.model_validate_json(cache_file.read_text())
    
    for _ in range(max_retries):
        try:
            logging.info(f"Extracting operation id for {subsystem_dir.name}_{handler_binding.id}, try {_ + 1} times")
            result = await Runner.run(
                OperationIdMiningAgent,
                OPERATION_ID_MINING_USER_PROMPT.replace("{{REPO_ROOT}}", subsystem_dir.absolute().as_posix())
                                               .replace("{{BINDINGS_JSON_INLINE}}", handler_binding.model_dump_json())
                                               .replace("{{COMPILE_COMMANDS_OR_NULL}}", compile_commands.absolute().as_posix() if compile_commands else "null"),
                max_turns=1000,
            )
            records = result.final_output
            logging.info(f"Extracted {len(records.records)} operation ids for {subsystem_dir.name}_{handler_binding.id}")
            cache_file.write_text(records.model_dump_json())
            return records
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to extract operation id")

async def extract_call_signatures(subsystem_dir: Path, handler_binding: HandlerBinding, operation_id_record: OperationIdRecord, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3) -> CallSignatureList:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"signatures_{subsystem_dir.name}_{handler_binding.id}_{operation_id_record.id}.json".replace("/", "_")
    if cache_file.exists():
        logging.info(f"Loading signatures from cache: {cache_file}")
        return CallSignatureList.model_validate_json(cache_file.read_text())
    
    for _ in range(max_retries):
        try:
            logging.info(f"Extracting call signatures for {subsystem_dir.name}_{handler_binding.id}_{operation_id_record.id}, try {_ + 1} times")
            result = await Runner.run(
                ConstraintExtractionAgent,
                CONSTRAINT_EXTRACTION_USER_PROMPT.replace("{{REPO_ROOT}}", subsystem_dir.absolute().as_posix())
                                               .replace("{{BINDING_JSON_INLINE}}", handler_binding.model_dump_json())
                                               .replace("{{OP_ID_JSON_INLINE}}", operation_id_record.model_dump_json()),
                max_turns=1000,
            )
            signatures = result.final_output
            logging.info(f"Extracted {len(signatures.signatures)} call signatures for {subsystem_dir.name}_{handler_binding.id}_{operation_id_record.id}")
            cache_file.write_text(signatures.model_dump_json())
            return signatures
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to extract call signatures")

async def normalize_call_signatures(call_signatures: CallSignatureList, cache_dir: Path = Path("/tmp/harness_cache"), max_retries: int = 3) -> NormalizedHarnessSpec:
    if len(call_signatures.signatures) == 0:
        return NormalizedHarnessSpec(
            limits=Limits(
                max_calls=512,
                max_blob=65536,
                max_iov=4,
            ),
            resources=[],
            enums=[],
            macros=[],
            types=[],
            calls=[],
        )
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"normalized_harness_spec_{call_signatures.signatures[0].id}.json".replace("/", "_")
    if cache_file.exists():
        logging.info(f"Loading normalized harness spec from cache: {cache_file}")
        return NormalizedHarnessSpec.model_validate_json(cache_file.read_text())
    
    for _ in range(max_retries):
        try:
            logging.info(f"Normalizing call signatures with {len(call_signatures.signatures)} call signatures, try {_ + 1} times")
            result = await Runner.run(
                CallSignatureNormalizerAgent,
                CALL_SIGNATURE_NORMALIZER_USER_PROMPT.replace("{{CALLSIGNATURES_JSON}}", call_signatures.model_dump_json()),
                max_turns=1000,
            )
            normalized_harness_spec = result.final_output
            logging.info(f"Normalized {len(call_signatures.signatures)} call signatures into {len(normalized_harness_spec.calls)} calls")
            cache_file.write_text(normalized_harness_spec.model_dump_json())
            return normalized_harness_spec
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to normalize call signatures")

async def synthesize_harness(normalized_harness_spec: NormalizedHarnessSpec, max_retries: int = 3) -> str:
    for _ in range(max_retries):
        try:
            logging.info(f"Synthesizing harness with {len(normalized_harness_spec.calls)} calls, try {_ + 1} times")
            result = await Runner.run(
                HarnessSynthesisKernelAgent,
                HARNESS_SYNTHESIS_USER_PROMPT.replace("{{NORMALIZED_HARNESS_SPEC_JSON}}", normalized_harness_spec.model_dump_json()),
                max_turns=1000,
            )
            logging.info(f"Synthesized harness with {len(normalized_harness_spec.calls)} calls")
            return result.final_output
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to synthesize harness")

async def fix_harness(harness: str, max_retries: int = 3) -> str:
    for _ in range(max_retries):
        try:
            logging.info(f"Fixing harness, try {_ + 1} times")
            result = await Runner.run(
                FixCompilationErrorAgent ,
                FIX_COMPILATION_ERROR_USER_PROMPT.replace("{{SOURCE_CODE}}", harness),
                max_turns=1000,
            )
            return result.final_output
        except Exception as e:
            logging.error(e)
            continue
    raise Exception("Failed to fix harness")


async def generate_harness_by_subsystem(subsystem_dir: Path, compile_commands: Optional[Path] = None, additional_constraint: Optional[str] = None, max_retries: int = 3, cache_dir: Path = Path("/tmp/harness_cache")) -> str:
    if not cache_dir.exists():
        cache_dir.mkdir(parents=True, exist_ok=True)
    case_cache_dir = cache_dir / subsystem_dir.name
    if not case_cache_dir.exists():
        case_cache_dir.mkdir(parents=True, exist_ok=True)
    
    # step 1: extract kernel handlers
    bindings = await extract_kernel_handlers(subsystem_dir, cache_dir = case_cache_dir, compile_commands = compile_commands, max_retries = max_retries, additional_constraint = additional_constraint)
    
    # step 2: extract operation id
    record_lists = await asyncio.gather(*[extract_operation_id(subsystem_dir, binding, cache_dir = case_cache_dir, compile_commands = compile_commands, max_retries = max_retries) for binding in bindings.bindings])
    # build (binding, record) tuple list
    # 1 binding -> 1 record_list -> N records
    binding_records_lists = [(binding, records) for binding, records in zip(bindings.bindings, record_lists)]
    binding_record_tuples = [(binding, record) for binding, records in binding_records_lists for record in records.records]


    # step 3: extract call signatures
    signature_lists = await asyncio.gather(*[extract_call_signatures(subsystem_dir, binding, record, cache_dir = case_cache_dir, max_retries = max_retries) for binding, record in binding_record_tuples])
    # merge signature lists into a single list
    signatures = CallSignatureList(
        signatures=[signature for sublist in signature_lists for signature in sublist.signatures],
    )
    
    # step 3.5: normalize call signatures
    normalized_harness_spec = await normalize_call_signatures(signatures, cache_dir = case_cache_dir, max_retries = max_retries)

    # step 4: synthesize harness
    harness = await synthesize_harness(normalized_harness_spec, max_retries)
    
    # step 5: fix harness
    # harness = await fix_harness(harness, max_retries)
    
    return harness