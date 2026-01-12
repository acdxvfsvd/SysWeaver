from agents import Agent
from prompts.normalizer_prompt import CALL_SIGNATURE_NORMALIZER_USER_PROMPT
from models.normalized_harness_spec import NormalizedHarnessSpec

CallSignatureNormalizerAgent = Agent(
    name="call_signature_normalizer_agent",
    instructions=CALL_SIGNATURE_NORMALIZER_USER_PROMPT,
    tools=[],
    output_type=NormalizedHarnessSpec,
    model="gpt-5",
)
