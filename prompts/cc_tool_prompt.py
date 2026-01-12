CC_TOOL_PROMPT = """
    You have access to a C compiler tool.

    ### Tools definition
    - cc_tool(language: str = "c", file_path: str = "", other_args: list[str] = []) -> str:
        Use this tool to compile a C/CPP file. Note that you cannot modify the output file name, this tool is only used to check if the source code is compilable.

        Args:
            language: The language of the file to compile. It can be c, cpp, or c++.
            file_path: The path to the C/CPP file to compile.   
            other_args: The other arguments to pass to the compiler. 

        Returns:
            The result of the compilation.
"""