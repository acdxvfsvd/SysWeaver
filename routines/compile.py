import subprocess

from subagents.fix_compilation_error import FixCompilationErrorAgent
from langchain_core.messages import HumanMessage

def compile_src(src_path: str, compile_args: list[str], target_path: str = "/tmp/a.out") -> tuple[bool, str]:
    """
    Compile the source code at the given path with the given compile arguments.
    """
    result = subprocess.run(["clang++", src_path, *compile_args, "-o", target_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE)   
    if result.returncode == 0:
        return True, ""
    else:
        return False, result.stderr.decode()

def fix_compilation_error(src_path: str, compile_args: list[str], error_message: str) -> tuple[str, list[str]]:
    """
    Fix the compilation error of the source code at the given path with the given compile arguments.
    """
    result = FixCompilationErrorAgent.invoke(
        {"messages": HumanMessage(content=f"Fix the compilation error of the source located at {src_path}. The compile arguments are: {compile_args}. The error message is: {error_message}.")},
    )
    return result["structured_response"].fixed_code, result["structured_response"].compile_args

def compile_and_check(src_path: str, compile_args: list[str], src_code: str) -> tuple[bool, str]:
    open(src_path, "w").write(src_code)
    compile_result = compile_src(src_path, compile_args)
    for i in range(5):
        if compile_result[0]:
            return True, ""
        fixed_code, fixed_compile_args = fix_compilation_error(src_path, compile_args, compile_result[1])
        open(src_path, "w").write(fixed_code)
        compile_result = compile_src(src_path, fixed_compile_args)
    return False, "Failed to compile the source code after 5 attempts, the error message is: " + compile_result[1]