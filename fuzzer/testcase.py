import yaml
from pathlib import Path

class Testcase:
    def __init__(self, path: Path):
        self.path = path
        self.yaml_data = yaml.load(open(path / "config.yml", "r"), Loader=yaml.FullLoader)
        if self.yaml_data is not None:
            self.kernel_path: Path = Path(self.yaml_data["kernel_path"])
            self.bzImage_path: Path = Path(self.yaml_data["bzImage_path"])
            self.subsystem_path: Path = Path(self.yaml_data["subsystem_path"])
            self.util_path: Path = Path(self.yaml_data["util_path"])
            self.type: str = self.yaml_data["type"]
            self.project: str = self.yaml_data["project"]
        else:
            raise ValueError(f"config.yml not found in {path}")
        
