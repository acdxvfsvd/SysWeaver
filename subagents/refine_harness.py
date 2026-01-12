from agents import Agent
from tools.cc import check_compile_only_tool
from prompts.harness_refine_prompt import HARNESS_REFINE_PROMPT

RefineHarnessAgent = Agent(
    name="refine_harness_agent",
    instructions=HARNESS_REFINE_PROMPT,
    tools=[check_compile_only_tool],
    output_type=str,
    model="gpt-5",
)
