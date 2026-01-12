from agents import Agent, AgentOutputSchema
from tools.fs import FsTools
from tools.think import ThinkTools
from tools.ast import ASTTools
from prompts.slice_prompt import SLICE_PROMPT
from models.semantic_cf_slice import SemanticCFSlice

SliceAgent = Agent(
    name="slice_agent",
    instructions=SLICE_PROMPT,
    tools=[*FsTools, *ThinkTools, *ASTTools],
    output_type=SemanticCFSlice,
    model="gpt-5",
)
