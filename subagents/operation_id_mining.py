

from agents import Agent
from tools.fs import FsTools
from tools.think import ThinkTools
from tools.ast import ASTTools
# from tools.hash import HashTools
from prompts.operation_id_mining_prompt import OPERATION_ID_MINING_PROMPT

from models.operation_id_record import OperationIdRecordList

OperationIdMiningAgent = Agent(
    name="operation_id_mining_agent",
    instructions=OPERATION_ID_MINING_PROMPT,
    tools=[*FsTools, *ThinkTools, *ASTTools],
    output_type=OperationIdRecordList,
    model="gpt-5",
)
