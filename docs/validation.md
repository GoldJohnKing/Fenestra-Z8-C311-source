# Testing and compatibility

## Host tests

Install the dependencies and run from the source root:

```sh
python -B -m unittest discover -s tests -v
python -B verify_source.py
```

Unit tests cover patch round trips, input identity, truncation, overlapping and out-of-bounds ranges, content digests, file protection, and host protocols. `verify_source.py` compares files with the distribution inventory. In a freshly extracted tree without local outputs, add `--distribution` to reject unlisted files as well.

## Build-fixture gates

Four test families need local build outputs. Each family runs only after you set one environment variable. If you leave the variable unset, that family skips. If a required file is missing under a set variable, that family also skips. The message names the variable, the value you set and the missing file.

- Set `Z8_DIAG_BUILD` to the output directory of `host/build_z8_diag.py`. This enables `tests/test_z8_diag_emulation.py`.
- Set `FX_Z8_BUILD` to the output directory of `host/build_z8_core.py`. This enables `tests/test_z8_full_lifecycle.py` and the compiled-core test in `tests/test_z8_power_diagnostic.py`.
- Set `Z8_WLM_BUILD` to the components output directory of `nativepacks/wlm_controls/build.py`. That directory holds one subdirectory per component. Each subdirectory holds `controls.elf` and `controls.json`. This enables `tests/test_z8_wlm_native_component_inputs.py`.
- Set `FX_Z8_PHOTO_MENU_BUILD` to the output directory of `host/build_z8_photo_menu.py`. This enables `tests/test_cube_lut_menu.py`. Run this module with pytest because `unittest discover` does not collect it. The module also reads three pinned inputs. These are `inputs/z8-c311-main.bin`, `inputs/cold-retry3-main.bin` and `inputs/r10-c1/photo_tools.wlm`. Generate the foundation input with the `extract-foundation` step in `docs/wlm-current-build.zh-CN.md`.

The full-lifecycle family also requires the original UI data fixture. Its default path is `inputs/z8-c311-main.bin`. Set `Z8_ORIGINAL_MAIN` to use another path.

Example:

```sh
Z8_DIAG_BUILD=build/z8-diag-compile-v2 python -B tests/test_z8_diag_emulation.py
FX_Z8_PHOTO_MENU_BUILD=build/cube-lut python -B -m pytest tests/test_cube_lut_menu.py
```

## WLM C-composer equivalence

`host/verify_wlm_native.py` compares the production C composer with the host
reference for all 31 selections, using a real components directory instead of
synthetic data. Run it after a full WLM build. Compile the driver first, then
run the verifier. The verifier refuses an existing --output directory, so
use a fresh directory for every run:

```sh
clang -std=c11 -O1 -Wall -Wextra -Werror -Wconversion -Wshadow \
  -Wno-misleading-indentation -I include \
  tests/test_wlm_native_driver.c src/wlm_native.c src/memory.c src/sha256.c \
  -o build/wlm-native-driver
.venv/bin/python -B host/verify_wlm_native.py \
  --components build/current-wlm/components \
  --driver build/wlm-native-driver --output build/verify-wlm-native
```

## Core builds

Install LLVM and the Python dependencies, then supply the original application component matching each target profile:

```sh
python fenestra.py build --target z8-c311 --firmware inputs/z8-original-application.bin --output build/verify-z8
```

The builder checks input identity, binding windows, branch targets, linked-region sizes, and dependencies. Output directories must not already exist. The cold-retry3 reproduction toolchain is LLVM 19.1.5 targeting AArch64 bare-metal. Other toolchains may produce different machine code.

For `make-patch`, the original update package must match its fixed digest exactly, and the core is built from the current source. Modified source produces a different result; test the affected startup paths, interfaces, modules, and resource lifetimes. The expected update-package identity is documented in [Repacker](repacker.md).

## Platform tests

Test native initialization, the inactive state, manual activation, module loading, fault recovery, and normal shutdown separately. Compare original and candidate firmware using the same device model, inputs, and configuration. Observe task creation, callback order, control registers, and menu responses. Check flash operations independently. See the [porting guide](porting.md) for the full platform workflow.

Function-level instruction tests, full-system emulation, and hardware tests address different behaviors. Emulation does not replace hardware testing of interrupts, cache coherence, DMA, power, or storage.

## Compatibility limits

- The supported firmware identity is Z8 C3.11. Other versions require independent profiles.
- The core is experimental; complete hardware installation and runtime qualification is not finished.
- Auto activate defaults to off, but existing card settings may enable automatic loading.
- Module capacity depends on the file format, available memory, tasks, and retained resources. See the module format and lifecycle documentation.
- Published native callbacks can retain module code. Disabling a module takes effect at the next boot; general hot unloading is not supported.
- USB, remote debugging over SSH, and the Linux agent also depend on host drivers, network conditions, target ABI, and device permissions.
