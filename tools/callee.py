import asyncio
from agents import function_tool, Runner

from tools.fs import FsTools
from tools.think import ThinkTools

from subagents.callee import CalleeAgent

@function_tool
async def callee_tool(function_name: str, file_path: str, context: str) -> list[str]:
    """
    Use this tool to find the callees of a given function.

    Args:
        function_name: The name of the function to find the callees of.
        file_path: The path to the file containing the function.
        context: The context of the function.

    Returns:
        The callees of the function.
    """
    result = await Runner.run(
        CalleeAgent,
        f"Find the callees of the function {function_name} in the file {file_path}. There is some context about the function: {context}",
        max_turns=100,
    )
    return result.final_output.callees

CalleeTools = [
    callee_tool,
]