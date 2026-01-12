

from agents import Agent
from tools.fs import FsTools
from tools.think import ThinkTools
from tools.ast import ASTTools
from prompts.interface_discovery_prompt import INTERFACE_DISCOVERY_PROMPT

from models.candidate_interface_set import CandidateInterfaceSet

InterfaceDiscoveryAgent = Agent(
    name="interface_discovery_agent",
    instructions=INTERFACE_DISCOVERY_PROMPT,
    tools=[*FsTools, *ThinkTools, *ASTTools],
    output_type=CandidateInterfaceSet,
    model="gpt-5",
)
