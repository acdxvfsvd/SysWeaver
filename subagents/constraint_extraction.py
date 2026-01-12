from agents import Agent, AgentOutputSchema
from tools.fs import FsTools
from tools.think import ThinkTools
from prompts.constraint_extraction_prompt import CONSTRAINT_EXTRACTION_PROMPT
from models.call_signature import CallSignatureList

ConstraintExtractionAgent = Agent(
    name="constraint_extraction_agent",
    instructions=CONSTRAINT_EXTRACTION_PROMPT,
    tools=[*FsTools, *ThinkTools],
    output_type=CallSignatureList,
    model="gpt-5",
)
