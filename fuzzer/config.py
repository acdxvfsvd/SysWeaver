from dataclasses import dataclass
from pathlib import Path

@dataclass
class Config:
    testcase_dir: Path = Path("/path/to/dataset")
    qemu_user: str = "root"
    qemu_password: str = ""
    qemu_port: int = 10022
    qemu_image: Path = Path("path/to/qemu-images/bullseye.test.img").expanduser()
    qemu_id_rsa: Path = Path("path/to/qemu-images/bullseye.id_rsa").expanduser()
    harness_dir: Path = Path("path/to/harnesses").expanduser()
    