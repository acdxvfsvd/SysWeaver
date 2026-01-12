import asyncio
from agents import function_tool, Runner

from tools.fs import FsTools
from tools.think import ThinkTools

from subagents.callgraph import CallGraphAgent

@function_tool
async def callgraph_tool(function_name: str, file_path: str, context: str) -> list[list[str]]:
    """
    Use this tool to build a call graph starting from a given function.

    Args:
        function_name: The name of the function to start the call graph from.
        file_path: The path to the file containing the function.
        context: The context of the function.

    Returns:
        The call graph.
    """
    result = await Runner.run(
        CallGraphAgent,
        f"Build a call graph starting from the function {function_name} in the file {file_path}. There is some context about the function: {context}",
        max_turns=100,
    )
    return result.final_output.callgraph

CallGraphTools = [
    callgraph_tool,
]