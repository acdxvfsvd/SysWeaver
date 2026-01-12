

import argparse
from pathlib import Path
from typing import List
from testcase import Testcase
from runner import Runner
from config import Config
from manager import Manager
import logging
import time 

import multiprocessing as mp


def fuzz_worker(name: str, testcase: Testcase, harness: str, workspace: Path):
    # set logger format for this process 
    proc = mp.current_process()
    proc.name = name
    logger = logging.getLogger(__name__)
    logger.info(f"Starting fuzzer for {name}")
    runner = Runner(testcase, harness)
    manager = Manager(runner, workspace)
    manager.start_fuzzer()
    run_cnt = 0
    while True:
        time.sleep(60)
        run_cnt += 1
        if not manager.update_fuzzer_status():
            logger.error(f"Crashed, restarting fuzzer")
            manager.save_serial_content()
            while True:
                try:
                    # manager.runner.force_stop_fuzzer()
                    manager.restart_fuzzer()  
                    break
                except RuntimeError as e:
                    logger.error(f"Failed to restart fuzzer: {e}")
                    manager.runner.force_stop_fuzzer()
                    time.sleep(10)
                    continue
            run_cnt = 0
        if run_cnt > 60:
            logger.warning(f"No crash found for 60 minutes, restarting fuzzer")
            manager.save_serial_content()
            while True:
                try:
                    manager.restart_fuzzer()
                    break
                except RuntimeError as e:
                    logger.error(f"Failed to restart fuzzer: {e}")
                    manager.runner.force_stop_fuzzer()
                    time.sleep(10)
                    continue
            run_cnt = 0
    return


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--testcases_file", type=str, required=True)
    parser.add_argument("--workspaces_dir", type=str, required=True)
    parser.add_argument("--workers", type = int, required=True)
    parser.add_argument("--debug", action="store_true")


    args = parser.parse_args()
    workspaces_dir = Path(args.workspaces_dir)
    testcases_file = Path(args.testcases_file)
    workers = args.workers
    if args.debug:
        level = logging.DEBUG
    else:
        level = logging.INFO
    logging.basicConfig(
        level=level,
        format='[%(asctime)s] [%(processName)s/%(process)d] %(levelname)s: %(message)s'
    )

    with open(testcases_file, "r") as f:
        testcases = f.readlines()
    for testcase in testcases:
        testcase = testcase.strip()
        workspace = workspaces_dir / testcase
        if not workspace.exists():
            workspace.mkdir(parents=True, exist_ok=True)

    # start the workers 
    pool = mp.Pool(workers)
    for t in testcases:
        t = t.strip()
        testcase = Testcase(Path(Config.testcase_dir / t))
        harness = Config.harness_dir / f"{testcase.project}.cpp"
        workspace = workspaces_dir / testcase.project
        pool.apply_async(fuzz_worker, (t, testcase, harness, workspace))
    pool.close()
    pool.join()

    # testcase = Testcase(Path(Config.testcase_dir / args.testcase))

    # harness = args.harness
    # runner = Runner(testcase, harness)
    # manager = Manager(runner, Path(args.workspace))
    # manager.start_fuzzer()
    # while True:
    #     time.sleep(60)
    #     if not manager.update_fuzzer_status():
    #         logging.error(f"Found crash, restarting fuzzer")
    #         manager.restart_fuzzer()

if __name__ == "__main__":
    main()