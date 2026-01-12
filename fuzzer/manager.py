from runner import Runner
from pathlib import Path
import logging
import time

class Manager:
    def __init__(self, runner: Runner, workspace: Path):
        self.runner = runner
        self.workspace = workspace
        if not self.workspace.exists():
            self.workspace.mkdir(parents=True, exist_ok=True)
        self.fuzzer_pid = None
        self.corpus_size = 0
        self.coverage = 0
        self.module_coverage = 0
        self.last_update_time = time.time()
        self.fuzz_start_time = 0

    def upload_corpus(self):
        # upload the corpus to the VM
        self.runner.qemu.upload_directory(self.workspace / "corpus", "/root/corpus")

    def start_fuzzer(self):
        try:
            self.runner.prepare_fuzzer()
        except RuntimeError as e:
            logging.error(f"Failed to start fuzzer: {e}")
            raise e
        # check if the corpus exists in local workspace
        if (self.workspace / "corpus").exists():
            self.upload_corpus()
        self.fuzzer_pid = self.runner.run_fuzzer()
        self.fuzz_start_time = time.time()
        
    def restart_fuzzer(self):
        self.runner.stop_fuzzer()
        try:
            self.runner.prepare_fuzzer()
        except RuntimeError as e:
            logging.error(f"Failed to restart fuzzer: {e}")
            raise e
        if (self.workspace / "corpus").exists():
            self.upload_corpus()
        self.fuzzer_pid = self.runner.run_fuzzer()
        self.fuzz_start_time = time.time()

    def get_corpus(self):
        # download the corpus from the VM
        self.runner.qemu.download_directory("/root/corpus", self.workspace / "corpus")
        # count the number of files in the corpus
        return len(list((self.workspace / "corpus").glob("*")))

    def get_coverage(self):
        # download the coverage file from the VM
        self.runner.qemu.download_file("/dev/shm/kcov_pcs.txt", self.workspace / "coverage.txt")
        # calculate the coverage
        coverage = 0
        module_coverage = 0
        with open(self.workspace / "coverage.txt", "r") as f:
            for line in f:
                pc = int(line.strip(), 16)
                if pc >= 0xffffffff81000000 and pc <= 0xffffffff9fffffff:
                    coverage += 1
                elif pc >= 0xffffffffa0000000 and pc <= 0xfffffffffeffffff:
                    module_coverage += 1
        return coverage, module_coverage

    def check_fuzzer_status(self):
        # check if the kernel crashed
        serial_content = self.runner.qemu.get_serial_content().decode("utf-8", errors="ignore")
        serial_content_last = serial_content[-4096:]
        if 'panic' in serial_content_last or 'UBSAN' in serial_content_last or 'KASAN' in serial_content_last or 'BUG' in serial_content_last:
            logging.error(f"Kernel crashed")
            logging.error(f"Serial content: {serial_content[-16384:]}")
            return False
        # check if the fuzzer is running
        # check if the qemu is alive, using ssh connection
        logging.debug(f"Checking QEMU SSH connection")
        if not self.runner.qemu.ssh_client.get_transport().is_active():
            logging.error(f"QEMU SSH connection lost")
            return False
        logging.debug(f"Checking fuzzer process {self.fuzzer_pid}")
        stdout, stderr = self.runner.qemu.execute_command(f"ps -p {self.fuzzer_pid}", timeout=10)
        if "Failed to execute command" in stdout:
            logging.error(f"No response from QEMU: {f'ps -p {self.fuzzer_pid}'}")
            return False
        if 'libfuzzer_fuzz' not in stdout:
            logging.error(f"Fuzzer process {self.fuzzer_pid} is not running")
            self.fuzzer_pid = None
            try:
                logging.debug(f"Saving fuzzer log")
                self.save_fuzzer_log()
            except Exception as e:
                logging.error(f"Failed to save fuzzer log: {e}")
            try:
                logging.debug(f"Saving corpus")
                self.corpus_size = self.get_corpus()
            except Exception as e:
                logging.error(f"Failed to save corpus: {e}")
            return False
        return True

    def update_fuzzer_status(self):
        logging.debug(f"Updating fuzzer status")
        if not self.check_fuzzer_status():
            logging.error(f"Fuzzer status check failed")
            return False
        self.coverage, self.module_coverage = self.get_coverage()
        self.corpus_size = self.get_corpus()
        self.last_update_time = time.time()
        logging.info(f"T: {self.last_update_time - self.fuzz_start_time}, S: {self.corpus_size}, C: {self.coverage}, M: {self.module_coverage}")
        return True

    def save_serial_content(self):
        timestamp_sec = int(time.time())
        with open(self.workspace / f"serial_{timestamp_sec}.txt", "wb") as f:
            f.write(self.runner.qemu.get_serial_content())
        return True

    def save_fuzzer_log(self):
        timestamp_sec = int(time.time())
        self.runner.qemu.download_file("/tmp/fuzzer.log", self.workspace / f"fuzzer_log_{timestamp_sec}.txt")
        return True