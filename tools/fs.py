# https://github.com/SDGLBL/mcp-claude-code

import os
import subprocess
import json
import logging
from agents import function_tool
from langchain_core.tools import tool, Tool

@function_tool
async def read_file_tool(path: str, start: int | None = None, lines: int | None = None) -> str:
    """
    Read a file and return the contents.

    Args:
        path: The path to the file to read.
        start: The start line number of the file to read.
        lines: The number of lines to read.

    Returns:
        The contents of the file.
    """
    # check if the file exists
    if not os.path.exists(path):
        return f"File {path} does not exist"

    # read the file
    with open(path, "r") as f:
        if start is not None and start > 1:
            # skip the first start - 1 lines
            for _ in range(start - 1):
                f.readline()

        # read the next lines lines
        if lines is not None:
            result = ""
            for _ in range(lines):
                result += f.readline()
            return result
        else:
            return f.read()

@function_tool
async def directory_tree_tool(path: str, max_depth: int = 3) -> str :
    """
    List the contents of a directory and its subdirectories. 

    Args:
        path: The path to the directory to list.
        max_depth: The maximum depth of the directory tree to list.

    Returns:
        The contents of the directory and its subdirectories.
    """
    logging.debug(f"Running directory_tree_tool with path: {path}, max_depth: {max_depth}")
    if not os.path.exists(path):
        return f"Directory {path} does not exist"
    
    if not os.path.isdir(path):
        return f"Path {path} is not a directory"
    
    lines = []

    def _tree(dir_path: str, prefix: str, depth: int):
        # Stop if we've hit the maximum depth
        if max_depth is not None and depth > max_depth:
            return

        entries = sorted(os.listdir(dir_path))
        for index, name in enumerate(entries):
            full_path = os.path.join(dir_path, name)
            connector = "└── " if index == len(entries) - 1 else "├── "
            lines.append(f"{prefix}{connector}{name}")

            if os.path.isdir(full_path):
                # Prepare prefix for children
                extension = "    " if index == len(entries) - 1 else "│   "
                _tree(full_path, prefix + extension, depth + 1)

    # Start with root at depth 0
    lines.append(path)
    _tree(path, prefix="", depth=1)
    return "\n".join(lines)


@function_tool
async def grep_tool(path: str, pattern: str, include_pattern: str | None = None) -> str:
    """
    Run ripgrep with the given parameters and return the results.

    Args:
        pattern: The regular expression pattern to search for
        path: The directory or file to search in
        include_pattern: Optional file pattern to include in the search

    Returns:
        The search results
    """
    logging.debug(f"Running grep_tool with path: {path}, pattern: {pattern}, include_pattern: {include_pattern}")
    if not os.path.exists(path):
        return f"File {path} does not exist"
    
    # with open(path, "r") as f:
    command = ["rg", "--json", pattern, path]
    if include_pattern is not None:
        command.extend(["-g", include_pattern])
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        if result.stderr == "":
            return "No results found"
        return f"Error running ripgrep: {result.stderr}"
    # parse the json, return the file path and the line number
    file_results = {}
    output = result.stdout.split("\n")
    for line in output:
        if line == "":
            continue
        data = json.loads(line)
        if data.get("type") == "match":
            file_path = data.get("data", {}).get("path", {}).get("text", "")
            line_number = data.get("data", {}).get("line_number", 0)
            line_text = (
                data.get("data", {}).get("lines", {}).get("text", "").rstrip()
            )

            if file_path not in file_results:
                file_results[file_path] = []

            file_results[file_path].append((line_number, line_text))

    result = "\n".join([f"{file_path}:{line_number}:{line_text}" for file_path, lines in file_results.items() for line_number, line_text in lines])
    if result == "":
        return "No results found"
    if len(result) > 100000:
        return "Result is too long, please refine the search pattern"
    return result

@function_tool
async def write_file_tool(path: str, mode: str = "w", file_content: str = "") -> str:
    """
    Write a file and return the contents.

    Args:
        path: The path to the file to write. Required.
        mode: The mode to write the file. Required.
        content: The content to write to the file. Required.

    Returns:
        The path of the file that is written.
    """
    try:
        with open(path, mode) as f:
            f.write(file_content)
        return f"Wrote {path} with mode {mode}, written {len(file_content)} bytes"
    except Exception as e:
        return f"Failed to write {path}: {e}"


FsTools = [read_file_tool, directory_tree_tool, grep_tool]
WriteTools = [write_file_tool]

