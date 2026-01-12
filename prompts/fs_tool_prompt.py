FS_TOOL_PROMPT = f"""
   You have access to some file system tools.

   ### Tools Included
   - read_file_tool(path: str, start: int | None = None, lines: int | None = None) -> str:
        Read a file and return the contents.
   - write_file_tool(path: str, mode: str = "w", file_content: str = "") -> str:
        Write to a file.
   - directory_tree_tool(path: str, max_depth: int = 3) -> str:
        Get the directory tree of a path.
   - grep_tool(path: str, pattern: str, include_pattern: str | None = None) -> str:
        Grep a file for a pattern.
"""