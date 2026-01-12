import asyncio
import os

from agents import Agent, Runner
from pydantic import BaseModel

from tools.fs import FsTools
from tools.think import ThinkTools
from tools.callee import callee_tool

from prompts.think_tool_prompt import THINK_TOOL_PROMPT

class CallGraphAgentOutput(BaseModel):
    callgraph: list[list[str]]
    context: str

CallGraphAgent = Agent(
    name = "callgraph_agent",
    handoff_description="An agent that finds the call graph of a given function",
    instructions=f"""
    You are an expert in program analysis and call graph generation.
    Your task is to find the call graph starting from a given function.
    You will be provided with a function name and the source code file of the function. 
    You will have the access of the code repository and you can use the tools to find the call graph. 

    Please return the call graph in the format of a list of tuples, where the first element is the function name and the second element is the callee function name.
    
    You have access to a "callee" tool that finds the callees of a given function.

    {THINK_TOOL_PROMPT}
    """,
    tools=[*FsTools, *ThinkTools, callee_tool],
    model="gpt-5",
    output_type=CallGraphAgentOutput,
)