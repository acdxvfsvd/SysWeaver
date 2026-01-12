from agents import function_tool
import hashlib

@function_tool
async def hash_tool(text: str) -> str:
    """
    Use this tool to hash a given text.
    """
    return hashlib.sha256(text.encode()).hexdigest()

HashTools = [hash_tool]