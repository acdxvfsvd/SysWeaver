from agents import Agent
from tools.think import ThinkTools
from prompts.slice_merge_prompt import SLICE_MERGE_PROMPT
from models.semantic_cf_slice import SemanticCFSlice

SliceMergeAgent = Agent(
    name="slice_merge_agent",
    instructions=SLICE_MERGE_PROMPT,
    tools=[*ThinkTools],
    output_type=SemanticCFSlice,
    model="gpt-5",
)
