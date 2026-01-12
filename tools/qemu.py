from agents import function_tool
from infra.qemu import QemuVM
from typing import Optional
import uuid

_vms = {}


@function_tool
def start_vm(
    image_path: str,
    vm_id: Optional[str] = None,
    cpu: int = 2,
    memory: str = "8G",
    kernel_path: str | None = None,
) -> str:
    if vm_id is None:
        vm_id = str(uuid.uuid4())[:8]
    if vm_id in _vms:
        return f"VM {vm_id} is already running."
    vm = QemuVM(image_path=image_path, vm_id=vm_id, cpu=cpu, memory=memory, kernel_path=kernel_path)
    vm.start()
    _vms[vm_id] = vm
    return vm_id

@function_tool
def stop_vm(vm_id: str) -> str:
    vm = _vms.get(vm_id)
    if not vm:
        return f"No VM found with id {vm_id}"
    vm.stop()
    _vms.pop(vm_id, None)
    return f"VM {vm_id} stopped."

@function_tool
def monitor_vm(vm_id: str) -> dict:
    vm = _vms.get(vm_id)
    if not vm:
        return {"error": f"No VM found with id {vm_id}"}
    return vm.status()

@function_tool
def exec_command(vm_id: str, cmd: str, timeout: Optional[int] = 30) -> str:
    vm = _vms.get(vm_id)
    if not vm:
        return f"No VM found with id {vm_id}"
    try:
        return vm.exec(cmd, timeout=timeout)
    except Exception as e:
        return f"Error executing command: {e}"

@function_tool
def get_serial_output(vm_id: str, length: int = 4096) -> str:
    vm = _vms.get(vm_id)
    if not vm:
        return f"No VM found with id {vm_id}"
    try:
        return vm.get_serial(length)
    except Exception as e:
        return f"Error reading serial: {e}"

@function_tool
def read_file(vm_id: str, path: str, length: int = 1048576) -> str:
    """
    Read up to `length` bytes from a file inside the VM.
    """
    vm = _vms.get(vm_id)
    if not vm:
        return f"No VM found with id {vm_id}"
    try:
        return vm.read_file(path, length=length)
    except Exception as e:
        return f"Error reading file: {e}"

@function_tool
def send_stdin(vm_id: str, data: str) -> str:
    """
    Send raw data directly to the VM's serial console input.
    """
    vm = _vms.get(vm_id)
    if not vm:
        return f"No VM found with id {vm_id}"
    try:
        vm.send_stdin(data)
        return "Data sent to VM stdin."
    except Exception as e:
        return f"Error sending stdin data: {e}"

QemuTools = [
    start_vm,
    stop_vm,
    monitor_vm,
    exec_command,
    get_serial_output,
    read_file,
    send_stdin,
]