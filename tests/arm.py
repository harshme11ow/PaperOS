"""Execute the actual ELF with a minimal simulated Linux syscall boundary."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".test-deps"))
from elftools.elf.elffile import ELFFile
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_INTR
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R7


def execute(name, syscall, args=()):
    cpu = Uc(UC_ARCH_ARM, UC_MODE_ARM)
    with (ROOT / "build" / name).open("rb") as f:
        elf = ELFFile(f)
        for segment in elf.iter_segments(type="PT_LOAD"):
            start = segment["p_vaddr"]
            base = start & ~4095
            size = (start - base + segment["p_memsz"] + 4095) & ~4095
            cpu.mem_map(base, size)
            cpu.mem_write(start, segment.data())
        entry = elf["e_entry"]
    cpu.mem_map(0x700000, 0x100000)
    cpu.reg_write(UC_ARM_REG_SP, 0x7f0000)
    words = [len(args) + 1]
    for i, arg in enumerate((name, *args)):
        ptr = 0x7f1000 + i * 128
        cpu.mem_write(ptr, arg.encode() + b"\0")
        words.append(ptr)
    cpu.mem_write(0x7f0000, b"".join(w.to_bytes(4, "little") for w in (*words, 0, 0)))
    exits = []

    def interrupt(machine, number, _):
        assert number == 2
        code, a, b, c = map(machine.reg_read, (UC_ARM_REG_R7, UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2))
        if code == 1:
            exits.append(a)
            machine.emu_stop()
        else:
            machine.reg_write(UC_ARM_REG_R0, syscall(machine, code, a, b, c))

    cpu.hook_add(UC_HOOK_INTR, interrupt)
    cpu.emu_start(entry, 0, count=100_000_000)
    assert len(exits) == 1, "No clean exit"
    return exits[0]


def probe():
    output = bytearray()

    def linux(cpu, code, a, b, c):
        if code == 122:
            fields = [b"Linux", b"private", b"2.6.31-rt11-lab126", b"test", b"armv7l", b""]
            cpu.mem_write(a, b"".join(s.ljust(65, b"\0") for s in fields))
            return 0
        assert code == 4 and a == 1
        output.extend(cpu.mem_read(b, min(c, 3)))
        return min(c, 3)

    assert execute("probe", linux) == 0
    assert output == b"PaperOS probe 0.1.0\nLinux 2.6.31-rt11-lab126 armv7l\n"
    assert execute("probe", lambda *_: -1) == 1
    print("ARM probe passed (emulated uname, partial writes and failure)")


if __name__ == "__main__":
    probe()
