
from pydantic import BaseModel
from agents import Agent

from tools.fs import FsTools
from tools.think import ThinkTools
from tools.qemu import QemuTools
from prompts.think_tool_prompt import THINK_TOOL_PROMPT


QemuAgent = Agent(
    name="qemu_agent",
    handoff_description="An agent that can start a qemu instance and execute commands on it",
    instructions=f"""
    You are an expert in virtual machine management and execution.
    You are given a task to execute on a qemu instance.
    
    You will have access to several tools to help you execute the task.

    {THINK_TOOL_PROMPT}
    """,
    tools=[*ThinkTools, *QemuTools],
    model="gpt-5",
)