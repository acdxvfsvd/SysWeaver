from agents import function_tool
import time

thoughts_log = []

@function_tool
async def think_tool(thoughts: str) -> str:
    """
    Use this tool to think about the input. It will not obtain new information or change anything, but just append the thought to the log. Use it when complex reasoning or cache memory is needed, especially during long chains of tool calls, policy adherence scenarios, or sequential decision making.
    """
    print(f"[{time.time()}] Thoughts: {thoughts}")
    thoughts_log.append({"thoughts": thoughts, "timestamp": time.time()})
    return f"Thoughts appended to the log at {time.time()}"

@function_tool
async def get_thoughts_tool(timestamp: float | None = None) -> str:
    """
    Use this tool to get the thoughts of the agent.
    """
    if timestamp is None:
        return "\n".join([f"[{thought['timestamp']}] {thought['thoughts']}" for thought in thoughts_log])
    else:
        return "\n".join([f"[{thought['timestamp']}] {thought['thoughts']}" for thought in thoughts_log if thought['timestamp'] == timestamp])

@function_tool
async def clear_thoughts_tool() -> str:
    """
    Use this tool to clear the thoughts of the agent.
    """
    thoughts_log.clear()
    return "Thoughts cleared."

ThinkTools = [think_tool, get_thoughts_tool, clear_thoughts_tool]