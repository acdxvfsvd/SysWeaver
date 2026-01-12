# SysWeaver: Mining User-space Utilities for Kernel Fuzzing

# Prerequisities

Make Debian image by the script at https://github.com/google/syzkaller/blob/master/tools/create-image.sh .

Install `make` and `clang / clang++` in the image.

Download Linux 6.8 source code.

Build Linux kernel 6.8 using the kernel config at https://syzkaller.appspot.com/text?tag=KernelConfig&x=1859476832863c41 .

(Optional) Install LLVM 18 toolchains. 

Set the following environment in `.env`. 

```
OPENAI_API_KEY="sk-XXX"
ANTHROPIC_API_KEY="sk-XXX"

LANGSMITH_TRACING=true
LANGSMITH_ENDPOINT="https://api.smith.langchain.com"
LANGSMITH_API_KEY="lsv2_XXX"
LANGSMITH_PROJECT="project"

LIBCLANG_FILE="/usr/lib/llvm-18/lib/libclang.so.1"
```

Set the following configs in `fuzzer/config.py`. 

```python
    testcase_dir: Path = Path("/path/to/dataset")
    qemu_user: str = "root"
    qemu_password: str = ""
    qemu_port: int = 10022
    qemu_image: Path = Path("path/to/qemu-image.img").expanduser()
    qemu_id_rsa: Path = Path("path/to/qemu-image.id_rsa").expanduser()
    harness_dir: Path = Path("path/to/harnesses").expanduser()
```

Install uv python package manager and execute `uv sync`. 

# Prepare dataset

In-tree: (`dataset/kernelgpt_drivers` / `dataset/kernelgpt_sockets`)

- Change the paths in the `config.yml` to the correct paths
- Download all the userspace utilities provided in the corresponding `csv` file
- (Optional) Build the utilities using `bear` to generate `compile_commands.json`

Out-of-tree: (`dataset/out-of-tree`)
- Change the paths in the `config.yml` to the correct paths
- Build the out-of-tree modules using the previous built Linux 6.8 kernel (provided in `projects`)
- Put the generated `ko` files into the `files` directory of each test case
- (Optional) Build the utilities (provided in `utils`) using `bear` to generate `compile_commands.json`


# Run harness generation 

```shell
# kernel-only harness
uv run --env-file=.env run_generate.py  --testcase_dir <testcase_dir>  --harness_dir <harness_output_dir>  --cache_dir <cache_dir> 
# user-space refined harness
uv run --env-file=.env run_generate.py  --testcase_dir <testcase_dir>  --harness_dir <previous_harness_output_dir>  --cache_dir <cache_dir> --refine_user_space --new_harness_dir <new_harness_dir>
```

# Run fuzzers 

```shell
uv run --env-file=.env fuzzer/multi_run.py --workers <workers_num> --testcases_file <testcase_list_file>  --workspaces_dir <workspaces_dir> <--debug>
```

# Collect coverages

```shell
uv run --env-file=.env get_testcases_coverage.py --testcase_file <testcase_list_file> --workspace_dir <workspace_dir_of_fuzzer>  --testcase_dir <testcase_file>
```
