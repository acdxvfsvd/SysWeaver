
import argparse
import asyncio

from pathlib import Path

from routines.kernel_analysis import generate_harness_by_subsystem
from routines.user_analysis import user_analysis, refine_harness_based_on_userspace_util

from agents import set_trace_processors
from langsmith.wrappers import OpenAIAgentsTracingProcessor
import logging

import yaml

async def run_generate_kernel_case(semaphore: asyncio.Semaphore, testcase: tuple[str, Path, Path, str], cache_dir: Path, harness_dir: Path) -> str:
    subsystem_name, subsystem_dir, util_dir, additional_constraint = testcase
    async with semaphore:
        harness = await generate_harness_by_subsystem(subsystem_dir, compile_commands = None, additional_constraint = additional_constraint, cache_dir = cache_dir / subsystem_name)
        harness_path = harness_dir / f"{subsystem_name}.cpp"
        harness = harness.replace("```c", "").replace("```", "")
        harness_path.write_text(harness)
        return harness

async def run_user_refine(semaphore: asyncio.Semaphore, testcase: tuple[str, Path, Path, str], cache_dir: Path, harness_dir: Path, new_harness_dir: Path) -> str:
    subsystem_name, subsystem_dir, util_dir, additional_constraint = testcase
    async with semaphore:
        subsystem_model = await user_analysis(util_dir, hops=2, cache_dir=cache_dir / subsystem_name, additional_constraint = additional_constraint)
        original_harness_path = harness_dir / f"{subsystem_name}.cpp"
        new_harness = await refine_harness_based_on_userspace_util(subsystem_model, original_harness_path.read_text())
        new_harness_path = new_harness_dir / f"{subsystem_name}.cpp"
        new_harness = new_harness.replace("```c", "").replace("```", "")
        new_harness_path.write_text(new_harness)
        return new_harness_path

async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--testcase_dir", type = str, required = True)
    parser.add_argument("--harness_dir", type = str, required = True)
    parser.add_argument("--threads", type = int, default = 4)
    parser.add_argument("--cache_dir", type = str, default = "./cache")
    parser.add_argument("--refine_user_space", action = "store_true")
    parser.add_argument("--new_harness_dir", type = str, default = "./harnesses_test_refined")
    args = parser.parse_args()
    testcase_dir = Path(args.testcase_dir)
    harness_dir = Path(args.harness_dir)
    new_harness_dir = Path(args.new_harness_dir)
    threads = args.threads
    cache_dir = Path(args.cache_dir)
    refine_user_space = args.refine_user_space
    semaphore = asyncio.Semaphore(threads)
    tasks = []
    for testcase in testcase_dir.iterdir():
        if testcase.is_dir():
            testcase_name = testcase.name
            testcase_config = yaml.load(open(testcase / "config.yml", "r"), Loader=yaml.FullLoader)
            # print(testcase_config)
            subsystem_dir = Path(testcase_config["subsystem_path"])
            subsystem_name = testcase_config["project"]
            additional_constraint = testcase_config["additional_constraint"] if "additional_constraint" in testcase_config else None
            util_dir = Path(testcase_config["util_path"])
            tasks.append((subsystem_name, subsystem_dir, util_dir, additional_constraint))
    
    for task in tasks:
        if not (cache_dir / task[0]).exists():
            (cache_dir / task[0]).mkdir(parents=True, exist_ok=True)
            
    #

    if refine_user_space:
        await asyncio.gather(*[run_user_refine(semaphore, task, cache_dir, harness_dir, new_harness_dir) for task in tasks])
    else:
        await asyncio.gather(*[run_generate_kernel_case(semaphore, task, cache_dir, harness_dir) for task in tasks])
 

if __name__ == "__main__":
    set_trace_processors([OpenAIAgentsTracingProcessor()])
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())