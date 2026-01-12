from agents import Agent, RunContextWrapper, output_guardrail
from models.handler_binding import HandlerBindingList
from agents import GuardrailFunctionOutput
from pydantic import BaseModel
from agents import Runner

class GuardrailOutput(BaseModel): 
    reasoning: str
    is_valid: bool

guardrail_agent = Agent(
    name="handle_binding_guardrail",
    instructions="Check if all the bindings of the kernel handlers have either one or more `file_operations`, `block_device_operations`, `proto_ops`, `genl`, `device_attribute` or `proc_dir_entry`, and have either one or more `members` or `targets`. If any of the bindings only has the major_minor and does not have other selectors, it is not valid.",
    tools=[],
    model="gpt-5",
    output_type=GuardrailOutput,
)

@output_guardrail
async def handle_binding_guardrail(ctx: RunContextWrapper, agent: Agent, output: HandlerBindingList ) -> GuardrailFunctionOutput:
    
    result = await Runner.run(
        guardrail_agent,
        output.model_dump_json(),
        context=ctx.context,
    )
    return GuardrailFunctionOutput(
        output_info = result.final_output,
        tripwire_triggered = not result.final_output.is_valid,
    )