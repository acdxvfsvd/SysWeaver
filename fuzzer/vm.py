import os
import uuid
import time
import base64
import subprocess
import random
from typing import Optional
from pathlib import Path
import logging
import paramiko

class QemuVM:
    def __init__(
        self,
        image_path: Path,
        user: str,
        id_rsa_path: Path,
        qemu_path: str = "qemu-system-x86_64",
        cpu: int = 2,
        memory: str = "8G",
        kernel_path: Path | None = None,
    ):
        self.vm_id = uuid.uuid4()
        self.image = image_path.absolute().as_posix()
        self.user = user
        self.id_rsa = id_rsa_path.absolute().as_posix()
        self.qemu = qemu_path
        self.cpu = cpu
        self.memory = memory
        self.kernel_path = kernel_path.absolute().as_posix()

        # serial file
        base = f"/dev/shm/qemu_{self.vm_id}"
        self.serial_file = base + ".serial"

        # port, randomly choose a port between 30000 and 40000
        self.port = random.randint(30000, 40000)

        # subprocess handle
        self.proc: Optional[subprocess.Popen] = None

    def start(self) -> None:
        qemu_cmd = [
            self.qemu,
            "-nographic",
            "-enable-kvm",
            "-cpu", "host",
            "-kernel", self.kernel_path,
            "-m", self.memory,
            "-smp", str(self.cpu),
            "-serial", f"file:{self.serial_file}",
            "-net", f"user,host=10.0.2.10,hostfwd=tcp:127.0.0.1:{self.port}-:22",
            "-net", "nic",
            "-drive", f"file={self.image},format=raw",
            "-snapshot",
            "-append", "console=ttyS0 root=/dev/sda earlyprintk=serial net.ifnames=0 nokaslr selinux=0 panic_on_warn=0",
        ]
        # ensure old sockets are removed
        try: os.remove(self.serial_file)
        except FileNotFoundError: pass

        logging.info(f"Starting QEMU with command: {qemu_cmd}")    
        self.proc = subprocess.Popen(
            qemu_cmd,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        if not self.proc:
            raise RuntimeError("Failed to start QEMU")

        logging.debug(f"QEMU started with PID: {self.proc.pid}")

        

    def stop(self) -> None:
        logging.info(f"Stopping QEMU with PID: {self.proc.pid}")
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
        self.proc = None
    
    def force_stop(self) -> None:
        logging.info(f"Force stopping QEMU with PID: {self.proc.pid}")
        if self.proc and self.proc.poll() is None:
            self.proc.kill()
        self.proc = None

    def wait_for_ssh(self) -> paramiko.SSHClient:
        tries = 0
        while True:
            try:
                logging.debug(f"Waiting for SSH on port {self.port}")
                ssh_client = paramiko.SSHClient()
                ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
                ssh_client.connect(hostname="localhost", port=self.port, username=self.user, key_filename=self.id_rsa, banner_timeout=120)
                logging.info(f"SSH connected to port {self.port}")
                self.ssh_client = ssh_client
                return ssh_client
            except Exception as e:
                tries += 1
                time.sleep(tries * 3)
                if tries > 10: 
                    raise RuntimeError("Failed to connect to SSH")
                continue
        raise RuntimeError("Failed to connect to SSH")

    def upload_file(self, local_path: Path, remote_path: str) -> None:
        logging.debug(f"Uploading file {local_path.absolute().as_posix()} to {remote_path}")
        ssh_client = self.ssh_client
        sftp = ssh_client.open_sftp()
        sftp.put(local_path.absolute().as_posix(), remote_path)
        sftp.close()
        
    def execute_command(self, command: str, read_stdout_stderr: bool = True, timeout: int = 1200) -> tuple[str, str]:
        logging.debug(f"Executing command: {command}")
        ssh_client = self.ssh_client
        try:
            stdin, stdout, stderr = ssh_client.exec_command(command, timeout=timeout)
        except Exception as e:
            logging.error(f"Failed to execute command: {command}: {e}")
            return "Failed to execute command", ""
        if read_stdout_stderr:
            return stdout.read().decode('utf-8'), stderr.read().decode('utf-8')
        else:
            return 

    def download_file(self, remote_path: str, local_path: Path) -> None:
        logging.debug(f"Downloading file {remote_path} to {local_path.absolute().as_posix()}")
        ssh_client = self.ssh_client
        sftp = ssh_client.open_sftp()
        sftp.get(remote_path, local_path.absolute().as_posix())
        sftp.close()
        # check if the file is downloaded successfully
        if not local_path.exists():
            raise RuntimeError(f"Failed to download file {remote_path} to {local_path.absolute().as_posix()}")
        logging.info(f"File {remote_path} downloaded successfully to {local_path.absolute().as_posix()}")

    def download_directory(self, remote_path: str, local_path: Path) -> None:
        logging.debug(f"Downloading directory {remote_path} to {local_path.absolute().as_posix()}")
        # create the directory if not exists
        if not local_path.exists():
            os.makedirs(local_path.absolute().as_posix())
        ssh_client = self.ssh_client
        sftp = ssh_client.open_sftp()
        for file in sftp.listdir(remote_path):
            # check if the file exists in the local path
            if not os.path.exists(os.path.join(local_path.absolute().as_posix(), file)):
                try:
                    sftp.get(os.path.join(remote_path, file), os.path.join(local_path.absolute().as_posix(), file))
                except FileNotFoundError:
                    logging.error(f"File {os.path.join(remote_path, file)} not found")
                    continue
        sftp.close()
       
        logging.info(f"Directory {remote_path} downloaded successfully to {local_path.absolute().as_posix()}")

    def upload_directory(self, local_path: Path, remote_path: str) -> None:
        logging.debug(f"Uploading directory {local_path.absolute().as_posix()} to {remote_path}")
        ssh_client = self.ssh_client
        sftp = ssh_client.open_sftp()
        for file in local_path.glob("*"):
            sftp.put(file.absolute().as_posix(), os.path.join(remote_path, file.name))
        sftp.close()
        logging.info(f"Directory {local_path.absolute().as_posix()} uploaded successfully to {remote_path}")

    def get_serial_content(self):
        logging.debug(f"Getting serial content from {self.serial_file}")
        try:
            with open(self.serial_file, "rb") as f:
                return f.read()
        except FileNotFoundError:
            return ""
        except Exception as e:
            return f"Error reading serial file: {e}"

