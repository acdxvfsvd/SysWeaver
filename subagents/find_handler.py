

from agents import Agent
from tools.fs import FsTools
from tools.think import ThinkTools
from tools.ast import ASTTools
# from tools.hash import HashTools
from prompts.find_handler_prompt import FIND_HANDLER_PROMPT
from guardrails.handle_binding import handle_binding_guardrail

from models.handler_binding import HandlerBindingList

FindHandlerAgent = Agent(
    name="find_handler_agent",
    instructions=FIND_HANDLER_PROMPT,
    tools=[*FsTools, *ASTTools],
    output_guardrails = [handle_binding_guardrail],
    output_type=HandlerBindingList,
    model="gpt-5",
)
