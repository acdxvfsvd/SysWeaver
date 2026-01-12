import argparse
import subprocess
from pathlib import Path
import yaml


def get_one_testcase_coverage(kernel_dir: Path, coverage_file: Path, subsystem_dir: str) -> tuple[int, int]:

    with open(coverage_file.absolute().as_posix(), "r") as f:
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

        subsystem_related_pcs = set()
        curr = 0
        for pc in coverage:
            loc = get_code_location(pc, kernel_dir)
            # print(loc)
            if subsystem_dir in loc:
                subsystem_related_pcs.add(pc)
            curr += 1
        return len(coverage), len(subsystem_related_pcs)

parser = argparse.ArgumentParser()
parser.add_argument("--testcase_file", type=str, required=True)
parser.add_argument("--workspace_dir", type=str, required=True)
parser.add_argument("--testcase_dir", type=str, required=True)
args = parser.parse_args()

testcase_file = Path(args.testcase_file)
workspace_dir = Path(args.workspace_dir)
testcase_dir = Path(args.testcase_dir)


for testcase in testcase_file.read_text().splitlines():
    testcase = testcase.strip()
    coverage_file = workspace_dir / testcase / "coverage.txt"
    if not coverage_file.exists():
        print(f"{testcase}: Coverage file {coverage_file} not found")
        continue
    testcase_config = yaml.load(open(testcase_dir / testcase / "config.yml", "r"), Loader=yaml.FullLoader)
    subsystem_dir = Path(testcase_config["subsystem_path"]).name
    kernel_dir = Path(testcase_config["kernel_path"]).parent
    coverage, subsystem_coverage = get_one_testcase_coverage(kernel_dir, coverage_file, subsystem_dir)
    print(f"{testcase}: Coverage: {coverage}, Subsystem-only Coverage: {subsystem_coverage}")