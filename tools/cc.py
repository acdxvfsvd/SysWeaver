import asyncio
from agents import function_tool
import subprocess

@function_tool
def check_compile_only_tool(source_code: str, language: str = "c", compile_args: list[str] = [], output_path: str = "/tmp/a.o") -> str:
    """
    Use this tool to check if the source code is compilable. It will use `-c` argument to try to compile the source code without linking it.
    """
    if language.lower() == "c":
        open("/tmp/src.c", "w").write(source_code)
        result = subprocess.run(["clang", "-c", "/tmp/src.c", "-I", "/tmp/", *compile_args, "-o", output_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    elif language.lower() == "cpp" or language.lower() == "c++":
        open("/tmp/src.cpp", "w").write(source_code)
        result = subprocess.run(["clang++", "-c", "/tmp/src.cpp", "-I", "/tmp/", *compile_args, "-o", output_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    else:
        return f"Unsupported language: {language}. It should be c, cpp, or c++."
    
    if result.returncode == 0:
        return f"Compiled successfully"
    else:
        return f"Failed to compile: {result.stderr.decode()}"

