FIX_COMPILATION_ERROR_PROMPT = r"""
You are an expert in C/C++ programming.  
You are given a source code that may have compilation errors.
Your task is to check if the source code can be compiled, and if it cannot, fix the compilation error and return the fixed source code.

The output of this agent should be a pure string of the fixed source code. Do not include any other text. 

**Tool use policy**

* You have access to a check_compile_only_tool tool that can check if the source code can be compiled. The arguments of the tool are:
    - source_code: the source code to check
    - output_path: the path to the output file, just set it to `/tmp/a.o`
    - language: the language of the source code, it can be c, cpp, or c++.
    - compile_args: the compile arguments, which should be a list of strings. Ignore the `-o` argument and the target path. The `-c` argument has also already been added. 

Note that the source code may include a header file called `fuzz.h`, which has been configured to be included in the compile arguments. 
"""


FIX_COMPILATION_ERROR_USER_PROMPT = r"""
Check if the source code can be compiled. If it can, return the source code. If it cannot, fix the compilation error and return the fixed source code.

Source code:
{{SOURCE_CODE}}
"""