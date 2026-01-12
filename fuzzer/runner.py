from testcase import Testcase
from pathlib import Path
from vm import QemuVM
from config import Config
import logging

class Runner:
    def __init__(self, testcase: Testcase, harness: str):
        self.testcase = testcase
        self.harness = Path(Config.harness_dir / harness)
        self.qemu = None

    def init_testcase(self):
        # copy required files to the vm /root
        if self.testcase.type == "in_tree":
            logging.info(f"In-tree testcase")
            stdout, stderr = self.qemu.execute_command(f"mkdir -p /root/corpus")
            if "No such file or directory" in stderr:
                raise RuntimeError(f"Failed to create corpus directory")
            logging.info(f"Corpus directory created successfully")
            return
        files_path = self.testcase.path / "files"
        for file in files_path.glob("*"):
            self.qemu.upload_file(file, f"/root/{file.name}")
            # check if the files are uploaded successfully
            stdout, stderr = self.qemu.execute_command(f"ls -l /root/{file.name}")
            if "No such file or directory" in stderr:
                raise RuntimeError(f"Failed to upload file {file.name} to the VM")
        # upload the bootstrap script
        self.qemu.upload_file(self.testcase.path / "bootstrap.sh", f"/root/bootstrap.sh")
        # check if the bootstrap script is uploaded successfully
        stdout, stderr = self.qemu.execute_command(f"ls -l /root/bootstrap.sh")
        if "No such file or directory" in stderr:
            raise RuntimeError(f"Failed to upload bootstrap script to the VM")
        # make the bootstrap script executable
        self.qemu.execute_command(f"chmod +x /root/bootstrap.sh")
        # run the bootstrap script
        self.qemu.execute_command(f"./bootstrap.sh")
        # create the corpus directory
        self.qemu.execute_command(f"mkdir -p /root/corpus")
        # check if the bootstrap script ran successfully
        stdout, stderr = self.qemu.execute_command(f"ls -l /root/bootstrap.sh")
        logging.debug(f"Bootstrap script output: {stdout}")
        serial_content = self.qemu.get_serial_content().decode("utf-8", errors="ignore")[-512:]
        logging.debug(f"Serial content: {serial_content}")
        if "No such file or directory" in stderr:
            raise RuntimeError(f"Failed to run bootstrap script")
        
        logging.info(f"Testcase initialized successfully")

    def start_qemu_vm(self):
        # start the qemu vm
        qemu = QemuVM(
            image_path=Config.qemu_image,
            user=Config.qemu_user,
            id_rsa_path=Config.qemu_id_rsa,
            kernel_path=self.testcase.bzImage_path,

        )
        qemu.start()
        for i in range(5):
            try:
                qemu.wait_for_ssh()
                break
            except Exception as e:
                logging.error(f"Failed to connect to SSH: {e}")
                raise RuntimeError(f"Failed to connect to SSH")
        self.qemu = qemu

    def upload_harness(self):
        # upload the harness to the vm
        self.qemu.upload_file(self.harness, f"/root/target.cpp")
        self.qemu.upload_file(Config.harness_dir / "Makefile", f"/root/Makefile")
        self.qemu.upload_file(Config.harness_dir / "fuzz.h", f"/root/fuzz.h")
        self.qemu.upload_file(Config.harness_dir / "libfuzzer_entrypoint.c", f"/root/libfuzzer_entrypoint.c")
        self.qemu.upload_file(Config.harness_dir / "afl_entrypoint.cpp", f"/root/kcov_afl_bridge.cpp")
        # input("Press Enter to continue")
        self.qemu.execute_command(f"make libfuzzer_fuzz")
        # check if the harness is compiled successfully
        stdout, stderr = self.qemu.execute_command(f"ls -l /root/libfuzzer_fuzz")
        if "No such file or directory" in stderr:
            raise RuntimeError(f"Failed to compile harness")
        logging.info(f"Harness compiled successfully")


    def prepare_fuzzer(self):
        try:
            self.start_qemu_vm()
            self.init_testcase()
            self.upload_harness()
        except RuntimeError as e:
            logging.error(f"Failed to prepare fuzzer: {e}")
            self.stop_fuzzer()
            raise e

    def run_fuzzer(self):
        cmd = (
            "nohup ./libfuzzer_fuzz /root/corpus> /tmp/fuzzer.log 2>&1 &"
            " echo $!"
        )
        stdout, stderr = self.qemu.execute_command(cmd)
        pid = stdout.strip()
        logging.info(f"Fuzzer running with PID: {pid}")
        return pid
    
    def stop_fuzzer(self):
        self.qemu.stop()
        self.qemu = None

    def force_stop_fuzzer(self):
        self.qemu.force_stop()
        self.qemu = None

    def __del__(self):
        if self.qemu:
            self.qemu.stop()
            self.qemu = None
