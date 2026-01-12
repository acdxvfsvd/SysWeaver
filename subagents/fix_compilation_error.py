from agents import Agent
from tools.think import ThinkTools
from tools.cc import check_compile_only_tool
from prompts.fix_compilation_error_prompt import FIX_COMPILATION_ERROR_PROMPT

FixCompilationErrorAgent = Agent(
    name="fix_compilation_error_agent",
    instructions=FIX_COMPILATION_ERROR_PROMPT,
    tools=[check_compile_only_tool],
    output_type=str,
    model="gpt-5",
)