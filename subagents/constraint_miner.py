from agents import Agent
from tools.fs import FsTools
from tools.ast import ASTTools
from prompts.constraint_miner_prompt import CONSTRAINT_MINER_USER_PROMPT
from models.subsystem_model import SubsystemModel

ConstraintMinerAgent = Agent(
    name="constraint_miner_agent",
    instructions=CONSTRAINT_MINER_USER_PROMPT,
    tools=[*FsTools, *ASTTools],
    output_type=SubsystemModel,
    model="gpt-5",
)
