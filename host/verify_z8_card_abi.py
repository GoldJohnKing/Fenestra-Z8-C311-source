"""Execute the nine original Z8 C3.11 card-wrapper ABIs offline in Unicorn.

Real original wrapper instructions run against the pinned original application
image and explicit synthetic caller RAM. The serialized filesystem entry/exit
guards, the original filesystem backend calls and the mutex implementation are
intercepted boundaries with explicit synthetic fixtures. This proves the tested
software argument/return/output behavior of the camera.card.* bindings; it does
not run a card, controller, DMA, cache coherence, RTOS scheduling or camera
firmware.

Z8 inputs only: no Z9 firmware, no correspondence table and no mapped_address.
Every expected value below is a pinned observation of this image. The
behavioral invariants and the partial_then_error plan come from the retired
Z9-referencing tool (host/verify_z8_file_abi.py at dce4766); its expectations
hold on this image, and probe shapes that simplify or extend them are marked
in comments.
"""
import argparse
import json
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN
from capstone.arm64 import ARM64_OP_IMM
from unicorn import Uc, UC_ARCH_ARM64, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_MEM_UNMAPPED, __version__ as unicorn_version
from unicorn.arm64_const import UC_ARM64_REG_TPIDR_EL1, UC_ARM64_REG_PSTATE, UC_ARM64_REG_CPACR_EL1
from cipher_patch import atomic_new
import z8_container
from platform_profiles import PROFILES
from verify_z8_native_abi import OriginalLab, require, BASE, STACK, SCRATCH, CONTEXT, STOP

ROOT = Path(__file__).resolve().parents[1]
API_NAMES = ('open', 'read', 'write', 'seek64', 'close',
             'directory.open', 'directory.next', 'directory.close', 'rename')
FUNCTIONS = PROFILES['z8-c311']['functions']

# Pinned observations of this image, probed with the same harness:
BACKPRESSURE = 0x80005010     # the write wrapper's dedicated backpressure code
DIRECTORY_END = 0x80000030    # directory.next end marker (the port maps it to FX_EMPTY)
MUTEX = 0xa02e81dd8           # the one shared serialized-card mutex object
OFFSET64 = 0x123456789abcdef0  # probe offset with high bits set
POSITION64 = 0xfedcba9876543210
ENTRY_SENTINEL = 0x1111111111111111
OUTPUT_SENTINEL = 0xa5a5a5a5
FIFTH_ARGUMENT = 0x7e57ed00   # the port passes NULL; a nonzero value pins "unused"


class CardLab(OriginalLab):
    """OriginalLab instruction/return/boundary machinery restricted to the application image.

    Only ROM pages of the pinned original application are admitted here. A
    wrapper that reads or writes native filesystem state outside the declared
    guard/backend boundaries is an error, not a fixture.
    """

    def __init__(self, application):
        self.application = application
        self.u = Uc(UC_ARCH_ARM64, UC_MODE_ARM)
        self.pages = set()
        self.boundaries = {}
        self.boundary_calls = []
        self.instructions = 0
        self.executed = set()
        for address, length in ((STACK, 0x10000), (SCRATCH, 0x20000), (CONTEXT, 0x1000), (STOP, 0x1000)):
            self.u.mem_map(address, length)
            self.pages.update(range(address, address + length, 4096))
        self.u.reg_write(UC_ARM64_REG_TPIDR_EL1, CONTEXT)
        self.u.reg_write(UC_ARM64_REG_CPACR_EL1, 3 << 20)
        self.u.reg_write(UC_ARM64_REG_PSTATE, 5)  # EL1h, DAIF clear; synthetic context.
        self.u.hook_add(UC_HOOK_MEM_UNMAPPED, self._unmapped)
        self.u.hook_add(UC_HOOK_CODE, self._instruction)

    def _page(self, address):
        page = address & ~4095
        if page in self.pages:
            return
        require(BASE <= page < BASE + len(self.application),
                'card wrapper accessed native filesystem state beyond declared boundaries: ' + hex(address))
        self.u.mem_map(page, 4096)
        self.u.mem_write(page, self.application[page - BASE:page - BASE + 4096])
        self.pages.add(page)


def disassemble_wrapper(application, address, limit=0x400):
    decoder = Cs(CS_ARCH_ARM64, CS_MODE_LITTLE_ENDIAN)
    decoder.detail = True
    instructions, calls = [], []
    for instruction in decoder.disasm(application[address - BASE:address - BASE + limit], address):
        instructions.append(instruction)
        if instruction.mnemonic == 'bl' and instruction.operands[0].type == ARM64_OP_IMM:
            calls.append((instruction.address, instruction.operands[0].imm))
        if instruction.mnemonic == 'ret':
            break
    require(instructions and instructions[-1].mnemonic == 'ret',
            'card wrapper has no bounded return: ' + hex(address))
    return instructions, calls


def discover_wrappers(application):
    """Identify the serialized guard pair and per-wrapper backend from the image alone.

    Pinned shape: every card wrapper is serialized. The first bl is the entry
    guard (mutex acquire), the last bl is the exit guard (release), and every
    bl in between targets exactly one filesystem backend. All nine bindings
    share the same two guards; that shared shape, not any external coordinate
    source, identifies them.
    """
    wrappers = {}
    for name in API_NAMES:
        address = FUNCTIONS['camera.card.' + name]
        instructions, calls = disassemble_wrapper(application, address)
        targets = [target for _, target in calls]
        require(len(targets) >= 3, 'card wrapper is not serialized around one backend: ' + name)
        acquire, backend, release = targets[0], targets[1], targets[-1]
        require(targets[1:-1] == [backend] * (len(targets) - 2),
                'card wrapper has unreviewed additional native boundary: ' + name)
        require(targets.count(acquire) == 1 and targets.count(release) == 1,
                'card wrapper guard pairing is not one acquire and one release: ' + name)
        wrappers[name] = dict(name=name, address=address, backend=backend, acquire=acquire, release=release,
                              backend_call_sites=targets.count(backend),
                              original_bytes=application[address - BASE:instructions[-1].address - BASE + 4].hex())
    require(len({(w['acquire'], w['release']) for w in wrappers.values()}) == 1,
            'card wrappers do not share one serialized guard pair')
    return wrappers


def make_lab(application, wrapper):
    lab = CardLab(application)
    locks = []
    lab.intercept(wrapper['acquire'], 'card.mutex.acquire', lambda a: locks.append(('acquire', a[0])) or 0)
    lab.intercept(wrapper['release'], 'card.mutex.release', lambda a: locks.append(('release', a[0])) or 0)
    return lab, locks


def finish_case(lab, locks, case, wrapper, result, details):
    # Pinned: one acquire and one release of the shared mutex object on every path.
    require(locks == [('acquire', MUTEX), ('release', MUTEX)],
            'card wrapper mutex pairing/identity differs: ' + case)
    return lab.receipt(case, case=case, interface='camera.card.' + wrapper['name'],
                       entry=hex(wrapper['address']), backend=hex(wrapper['backend']),
                       return_u32=result & 0xffffffff, mutex=hex(MUTEX),
                       mutex_acquire_release_balanced=True, details=details)


# Scalar status probes: 0x1f is a handle, 0x80000901 is the FCB exhaustion code
# pinned by platform_profiles.verify_card_capacity, 0xffffffff is -1. The other
# family covers the port-consumed codes: success 0, 0x80000010 (menu.c maps it
# to FX_EMPTY for directory.open), DIRECTORY_END, and the card error 0x80005000.
SCALAR_STATUSES = (0x1f, 0x80000901, 0xffffffff), (0x0, 0x80000010, DIRECTORY_END, 0x80005000)
ENTRY_BYTES = bytes(range(256)) * 2 + bytes(range(48))  # 0x230 deterministic directory-entry bytes


def scalar_case(application, wrapper, name, status):
    lab, locks = make_lab(application, wrapper)
    path, other, output = SCRATCH + 0x100, SCRATCH + 0x200, SCRATCH + 0x300
    lab.write(path, b'A:\\FENESTRA\\sample.wlm\0')
    lab.write(other, b'A:\\FENESTRA\\other.wlm\0')
    lab.write(output, b'\xa5' * 0x230)
    if name == 'open':
        # Pinned: only the low 32 bits of flags and mode are forwarded (w registers).
        arguments, expected = (path, 0x100000123, 0x100000020), [path, 0x123, 0x20]
    elif name == 'rename':
        arguments, expected = (path, other), [path, other]
    elif name == 'directory.open':
        arguments, expected = (path, output), [path, output]
    elif name == 'directory.next':
        arguments, expected = (31, output), [31, output]
    else:
        arguments, expected = (31,), [31]
    observed = []

    def backend(args):
        observed.append(args[:len(expected)])
        require(observed[-1] == expected, 'card scalar argument forwarding differs: ' + name)
        # The backend owns every output byte; the wrapper itself never writes.
        if name == 'directory.open' and status == 0:
            lab.w32(output, 31)
        if name == 'directory.next' and status == 0:
            lab.write(output, ENTRY_BYTES)
        return status

    lab.intercept(wrapper['backend'], 'card.backend', backend)
    result = lab.call(wrapper['address'], *arguments)
    require(len(observed) == 1, 'scalar wrapper must make exactly one backend call: ' + name)
    require(result & 0xffffffff == status & 0xffffffff, 'card scalar status forwarding differs: ' + name)
    details = dict(arguments=list(observed[0]), backend_status=status & 0xffffffff, backend_calls=1)
    if name == 'directory.open':
        # Pinned: the handle output is backend-owned; the wrapper leaves it untouched on error.
        require(lab.u32(output) == (31 if status == 0 else OUTPUT_SENTINEL),
                'directory handle output differs: ' + name)
        details.update(handle_output=lab.u32(output), output_untouched=status != 0)
    if name == 'directory.next':
        # Pinned: the entry bytes are backend-owned; the wrapper leaves them untouched on error.
        require(lab.read(output, 0x230) == (ENTRY_BYTES if status == 0 else b'\xa5' * 0x230),
                'directory entry bytes changed unexpectedly: ' + name)
        details.update(output_untouched=status != 0, payload_preserved=status == 0)
    return finish_case(lab, locks, name + '.' + hex(status & 0xffffffff), wrapper, result, details)


READ_PLANS = [
    ('full', [(7, 0)], 0, 7),
    ('partial_then_full', [(3, 0), (4, 0)], 0, 7),
    ('zero_progress', [(0, 0)], 0, 0),
    ('immediate_error', [(0, 0x80000002)], 0x80000002, 0),
    # Pinned: the first non-backpressure error returns immediately and the
    # accumulated progress survives in the caller count pointer. This is the
    # retired tool's own two-call shape: 3 clean bytes, then 1 erroring byte,
    # final count 4. The fixture writes only 1 on the last call, so the 4
    # proves the wrapper wrote the accumulated total.
    ('partial_then_error', [(3, 0), (1, 0x80000002)], 0x80000002, 4),
    # A simplified shape of the same property: an error status that already
    # carries partial progress on the first call also returns immediately
    # with the count kept. Same semantics as the retired tool's plan.
    ('error_with_partial_progress', [(3, 0x80000002)], 0x80000002, 3),
]

WRITE_PLANS = [
    ('full', [(7, 0)], 0, 7),
    ('partial_then_full', [(3, 0), (4, 0)], 0, 7),
    ('zero_progress', [(0, 0)], 0, 0),
    ('immediate_error', [(0, 0x80000002)], 0x80000002, 0),
    ('error_with_partial_progress', [(3, 0x80000002)], 0x80000002, 3),
    # Pinned: backpressure is distinct from a generic error. A generic error at
    # full progress returns its own code with the full progress, while the first
    # consecutive backpressure at full progress normalizes to success.
    ('full_generic_error', [(7, 0x80000002)], 0x80000002, 7),
    ('full_with_backpressure', [(7, BACKPRESSURE)], 0, 7),
    # Pinned: the first consecutive backpressure retries instead of returning.
    ('backpressure_then_success', [(3, BACKPRESSURE), (4, 0)], 0, 7),
    # Pinned: a second consecutive backpressure returns the backpressure code.
    ('repeated_backpressure', [(2, BACKPRESSURE), (0, BACKPRESSURE)], BACKPRESSURE, 2),
    ('second_backpressure_at_full', [(3, BACKPRESSURE), (4, BACKPRESSURE)], BACKPRESSURE, 7),
    # Pinned: one clean success resets the backpressure counter, so a later
    # backpressure gets one fresh retry before the code is returned.
    ('backpressure_reset_by_success', [(2, BACKPRESSURE), (2, 0), (1, BACKPRESSURE), (0, BACKPRESSURE)], BACKPRESSURE, 5),
]


def transfer_case(application, wrapper, name, label, plan, expected_status, expected_done, fifth=0):
    lab, locks = make_lab(application, wrapper)
    buffer, actual = SCRATCH + 0x1000, SCRATCH + 0x3000
    requested = 7
    lab.write(buffer, bytes(range(32)))
    lab.w32(actual, 0xaaaaaaaa)
    calls = []
    done = 0

    def backend(args):
        nonlocal done
        index = len(calls)
        require(index < len(plan), 'unexpected extra native transfer/retry: ' + name + '.' + label)
        amount, status = plan[index]
        require(args[0] == 31 and args[1] == buffer + done and args[2] == requested - done,
                'native transfer buffer/remaining count differs: ' + name + '.' + label)
        if name == 'read':
            # Pinned: read hands the caller's accumulator pointer to the backend.
            require(args[3] == actual, 'read count pointer must be the caller accumulator: ' + label)
            count_pointer = 'caller-actual'
        else:
            # Pinned: write passes a wrapper stack local as the per-call count
            # pointer and reports the accumulated total through the caller
            # pointer only at the end.
            require(STACK <= args[3] < STACK + 0x10000 and args[3] != actual,
                    'write count pointer must be the wrapper local accumulator: ' + label)
            count_pointer = 'wrapper-local'
        calls.append(dict(fd=args[0], buffer_delta=args[1] - buffer, request=args[2],
                          count_pointer=count_pointer, amount=amount, status=status & 0xffffffff))
        lab.w32(args[3], amount)
        if name == 'read' and amount:
            lab.write(args[1], bytes(range(done, done + amount)))
        done += amount
        return status

    lab.intercept(wrapper['backend'], 'card.backend', backend)
    result = lab.call(wrapper['address'], 31, buffer, requested, actual, fifth)
    require(len(calls) == len(plan), 'planned native transfer sequence was not consumed: ' + name + '.' + label)
    require(result & 0xffffffff == expected_status & 0xffffffff and lab.u32(actual) == expected_done,
            'transfer final status/count differs: ' + name + '.' + label)
    details = dict(calls=calls, final_actual=lab.u32(actual), requested=requested,
                   count_pointer=calls[0]['count_pointer'], fifth_argument=fifth)
    if name == 'read':
        details['payload_preserved'] = lab.read(buffer, expected_done) == bytes(range(expected_done))
        require(details['payload_preserved'], 'read backend payload was not preserved: ' + label)
    return finish_case(lab, locks, name + '.' + label, wrapper, result, details)


def seek_case(application, wrapper, origin, backend_result):
    lab, locks = make_lab(application, wrapper)
    output = SCRATCH + 0x300
    lab.w64(output, ENTRY_SENTINEL)
    observed = []

    def backend(args):
        # Pinned: the wrapper reorders (fd, offset64, origin, out) into
        # (fd, offset64, out, origin) and the full 64-bit offset survives.
        require(args[:4] == [31, OFFSET64, output, origin], 'seek64 backend order/width differs')
        observed.append(args[:4])
        # The real seek backend returns BOOL: 1 writes the position, 0 fails.
        # Other values below exercise wrapper normalization only; they are
        # synthetic boundaries, not valid native success/error conventions.
        if backend_result == 1:
            lab.w64(output, POSITION64)
        return backend_result

    lab.intercept(wrapper['backend'], 'card.backend', backend)
    result = lab.call(wrapper['address'], 31, OFFSET64, origin, output)
    require(len(observed) == 1, 'seek64 must make exactly one backend call')
    require(result == int(backend_result != 0), 'seek64 return must normalize nonzero backend result to 1')
    require(lab.u64(output) == (POSITION64 if backend_result == 1 else ENTRY_SENTINEL),
            'seek64 output width/BOOL handling differs')
    return finish_case(lab, locks, 'seek64.%d.%s' % (origin, hex(backend_result)), wrapper, result,
                       dict(offset=hex(OFFSET64), origin=origin, backend_result=backend_result,
                            fixture_kind='native-bool' if backend_result in (0, 1) else 'noncanonical-normalization-only',
                            backend_arguments=list(observed[0]), output_position=lab.u64(output),
                            backend_argument_order=['fd', 'offset64', 'position64_pointer', 'origin']))


def verify(application):
    z8_container.verify_application(application)
    wrappers = discover_wrappers(application)
    checks = []
    for name in ('open', 'close', 'rename', 'directory.open', 'directory.next', 'directory.close'):
        for status in (SCALAR_STATUSES[0] if name == 'open' else SCALAR_STATUSES[1]):
            checks.append(scalar_case(application, wrappers[name], name, status))
    for name, plans in (('read', READ_PLANS), ('write', WRITE_PLANS)):
        for label, plan, status, done in plans:
            checks.append(transfer_case(application, wrappers[name], name, label, plan, status, done))
    # Pinned: the port calls write with a fifth context argument (it passes
    # NULL); the wrapper reads only x0-x3, so a nonzero fifth value is ignored.
    checks.append(transfer_case(application, wrappers['write'], 'write', 'fifth_argument_ignored',
                                [(7, 0)], 0, 7, fifth=FIFTH_ARGUMENT))
    for origin in (0, 1, 2):
        for backend_result in (0, 1, 0x80000002):
            checks.append(seek_case(application, wrappers['seek64'], origin, backend_result))
    interfaces = [dict(name='camera.card.' + name,
                       entry=hex(wrappers[name]['address']), backend=hex(wrappers[name]['backend']),
                       guard_acquire=hex(wrappers[name]['acquire']), guard_release=hex(wrappers[name]['release']),
                       acquire_call_sites=1, release_call_sites=1,
                       backend_call_sites=wrappers[name]['backend_call_sites'],
                       original_bytes=wrappers[name]['original_bytes']) for name in API_NAMES]
    return dict(schema='fenestra.z8-card-abi-execution/v1', target='z8-c311', runtime_ready=False,
                application_bytes=len(application), application_sha256=z8_container.sha(application),
                engine='Unicorn ' + unicorn_version, software_validation='completed',
                inputs='z8-c311 application only; no Z9 firmware, correspondence table or mapped addresses',
                interfaces=interfaces, mutex=hex(MUTEX), cases=len(checks), checks=checks,
                address_flag_update='none',
                findings=['All nine card wrappers serialize on one shared mutex object and pair one entry-guard acquire with one exit-guard release on every tested success and error path.',
                          'Scalar wrappers forward caller arguments unchanged and return the backend status bits unchanged; open forwards only the low 32 bits of flags and mode.',
                          'Read and write accumulate partial-transfer progress and report the accumulated total through the caller count pointer even when the final status is an error.',
                          'Write distinguishes backpressure 0x80005010 from generic errors: the first consecutive backpressure retries (or normalizes to success at full progress), a second consecutive backpressure returns 0x80005010, and one clean success resets that counter; generic error statuses return immediately without normalization.',
                          'Seek64 forwards the full 64-bit offset and reorders the backend arguments to (fd, offset64, position64_pointer, origin); the wrapper returns BOOL, mapping any nonzero backend result to 1.',
                          'Directory.next passes the end marker 0x80000030 through unchanged, distinct from the card error 0x80005000; the entry output buffer is backend-owned on success and untouched otherwise.'],
                limitations=['The filesystem backend functions, the serialized entry/exit guards and the mutex implementation are intercepted boundaries with explicit synthetic return values and outputs.',
                             'Synthetic seek boundaries do not execute the real backend or establish hardware behavior; noncanonical return values are only wrapper-normalization probes.',
                             'No card/controller/sector I/O, file task, directory-name encoding, cache/DMA coherence, RTOS scheduling or persistence was exercised.',
                             'The retired tool expected the first non-backpressure error to return immediately with the accumulated count. This image agrees; the single-call error probes here are simplified shapes of that tool\'s two-call plan, not corrections.',
                             'required-addresses.json abi_validated flags are records of past validation; this report adds runtime evidence and does not change them.',
                             'This is bounded software ABI evidence for the listed cases only; complete ABI and hardware qualification remain separate.'])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--firmware', type=Path, default=ROOT / 'inputs/z8-c311-main.bin',
                        help='exact original Z8 application, without component CRC')
    parser.add_argument('--output', type=Path, help='new JSON software-execution report')
    args = parser.parse_args(argv)
    application, kind = z8_container.read_input(args.firmware)
    if kind != 'application':
        parser.error('provide the extracted original application without the two CRC bytes')
    result = verify(application)
    encoded = json.dumps(result, indent=2, sort_keys=True) + '\n'
    if args.output is not None:
        atomic_new(args.output, encoded.encode('utf-8'))
    print(encoded, end='')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
