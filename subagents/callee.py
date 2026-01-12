import asyncio
import os

from agents import Agent, Runner
from pydantic import BaseModel

from tools.fs import FsTools
from tools.think import ThinkTools

from prompts.think_tool_prompt import THINK_TOOL_PROMPT

class CalleeAgentOutput(BaseModel):
    callees: list[str]
    context: str

CalleeAgent = Agent(
    name="callee_agent",
    handoff_description="An agent that finds the callees of a given function",
    instructions=f"""
    You are an expert in programming languages and program analysis.
    Your task is to find the callees of a given function.
    You will be provided with a function name and the source code file of the function. 
    You will have the access of the code repository and you can use the tools to find the callees. 
    You are an AI agent, so you should be powerful than traditional static analysis tools. 
    You will be able to handle some complex cases such as indirect calls, virtual function calls, etc. 
    You will also be able to find the callees based on some context such as the known branches the program can take. 
    You should also be able to filter out which functions this function calls within a small range of code.

    You have access to several filesystem tools to help you find the callees.
    
    {THINK_TOOL_PROMPT}
    """,
    tools=[*FsTools, *ThinkTools],
    model="gpt-5",
    output_type=CalleeAgentOutput,
)