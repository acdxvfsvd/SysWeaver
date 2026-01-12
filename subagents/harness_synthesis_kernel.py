from pydantic import BaseModel
from agents import Agent, prompts, ModelSettings

from tools.think import ThinkTools
from tools.cc import check_compile_only_tool

from prompts.harness_synthesis_prompt import HARNESS_SYNTHESIS_PROMPT


HarnessSynthesisKernelAgent = Agent(
    name="harness_synthesis_kernel_agent",
    handoff_description="An agent that can synthesize a harness for kernel fuzzing",
    instructions=HARNESS_SYNTHESIS_PROMPT,
    # tools=[*ThinkTools],
    tools = [check_compile_only_tool],
    output_type=str,
    model="gpt-5",
    model_settings=ModelSettings(max_tokens=1280000),
)