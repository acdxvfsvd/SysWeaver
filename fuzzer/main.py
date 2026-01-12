

import argparse
from pathlib import Path
from typing import List
from testcase import Testcase
from runner import Runner
from config import Config
from manager import Manager
import logging
import time 

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--testcase", type=str, required=True)
    parser.add_argument("--harness", type=str, required=True)
    parser.add_argument("--workspace", type=str, required=True)
    args = parser.parse_args()
    testcase = Testcase(Path(Config.testcase_dir / args.testcase))
    if args.debug:
        logging.basicConfig(level=logging.DEBUG)
    else:
        logging.basicConfig(level=logging.INFO)
    harness = args.harness
    runner = Runner(testcase, harness)
    manager = Manager(runner, Path(args.workspace))
    manager.start_fuzzer()
    run_cnt = 0
    while True:
        run_cnt += 1
        if run_cnt > 60:
            logging.warning(f"No crash found for 60 minutes, restarting fuzzer")
            manager.save_serial_content()
            while True:
                try:
                    manager.restart_fuzzer()
                    break
                except RuntimeError as e:
                    logging.error(f"Failed to restart fuzzer: {e}")
                    time.sleep(10)
                    continue
            run_cnt = 0
        time.sleep(60)
        if not manager.update_fuzzer_status():
            logging.error(f"Found crash, restarting fuzzer")
            manager.save_serial_content()
            while True:
                try:
                    manager.restart_fuzzer()
                    break
                except RuntimeError as e:
                    logging.error(f"Failed to restart fuzzer: {e}")
                    time.sleep(10)
                    continue
            run_cnt = 0

if __name__ == "__main__":
    main()