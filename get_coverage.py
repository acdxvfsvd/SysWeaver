import argparse
import subprocess
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--kernel_dir", type=str, required=True)
parser.add_argument("--coverage_file", type=str, required=True)
parser.add_argument("--subsystem_dir", type=str, required=True)
args = parser.parse_args()
kernel_dir = Path(args.kernel_dir)
coverage_file = Path(args.coverage_file)

with open(coverage_file, "r") as f:
    coverage = [int(line.strip(), 16) for line in f.readlines() if line.strip()]

addr2line_process = subprocess.Popen(["addr2line", "-i", "-e", (kernel_dir / "vmlinux").as_posix()], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1)

def get_code_location(pc: int, kernel: Path) -> str:
    # result = subprocess.check_output(["addr2line", "-i", "-e", kernel.as_posix(), str(hex(pc))], text=True)
    addr2line_process.stdin.write(str(hex(pc)) + "\n\n")
    addr2line_process.stdin.flush()
    # sentinel
    addr2line_process.stdin.write("0x111222333\n")
    # print(str(hex(pc)))
    addr2line_process.stdin.flush()
    result = ''
    while True:
        current = addr2line_process.stdout.readline().strip()
        # print(current)
        if current == "??:0" or current == "??:?":
            break
        result += current + "\n"
        # print(result)
        # print(result)
    return result.strip()

subsystem_dir = args.subsystem_dir
subsystem_related_pcs = set()
curr = 0
for pc in coverage:
    loc = get_code_location(pc, kernel_dir)
    # print(loc)
    if subsystem_dir in loc:
        subsystem_related_pcs.add(pc)
    curr += 1
    if curr % 100 == 0:
        print(curr)
print(len(subsystem_related_pcs))
    