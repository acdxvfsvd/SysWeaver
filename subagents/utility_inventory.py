

from agents import Agent
from tools.fs import FsTools
from tools.think import ThinkTools
from prompts.utility_inventory_prompt import UTILITY_INVENTORY_PROMPT

from models.utility_inventory import UtilityInventory

UtilityInventoryAgent = Agent(
    name="utility_inventory_agent",
    instructions=UTILITY_INVENTORY_PROMPT,
    tools=[*FsTools, *ThinkTools],
    output_type=UtilityInventory,
    model="gpt-5",
)
