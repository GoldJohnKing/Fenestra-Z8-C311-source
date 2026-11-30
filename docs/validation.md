# Testing and compatibility

## Host tests

Install the dependencies and run from the source root:

```sh
python -B -m unittest discover -s tests -v
python -B verify_source.py
```

Unit tests cover patch round trips, input identity, truncation, overlapping and out-of-bounds ranges, content digests, file protection, and host protocols. `verify_source.py` compares files with the distribution inventory. In a freshly extracted tree without local outputs, add `--distribution` to reject unlisted files as well.

## Host compiler requirement

The suite prints `OK` only when a host `clang` is on `PATH`. The test modules that compile C fixtures all resolve their compiler through `tests/toolchain.py:host_compiler`: clang first, then a best-effort gcc fallback, and a missing compiler is an error, not a skip. The Linux agent test calls `host_compiler('gcc', 'clang')` to keep its gcc preference. Under the gcc fallback, modules whose fixtures use the compact single-line C style can fail: gcc 15 rejects that style with `-Werror=misleading-indentation`. Only `tests/test_wlm_native.py` fails in class-level setup, before any test method runs; the other failures happen inside their test methods.

Put a host clang on `PATH` and run the suite with no other setup:

```sh
PATH=/path/to/llvm/bin:$PATH python -B -m unittest discover -s tests
```

The repository's pinned toolchain is LLVM 19.1.5. Download it from the [LLVM 19.1.5 release page](https://github.com/llvm/llvm-project/releases/tag/llvmorg-19.1.5). On the current tree the run ends with:

```
Ran 355 tests

OK (skipped=18)
```

No environment variable and no fixture is required for this verdict. The 18 skips are the unset build-fixture gates plus the Windows-only PTP contract tests. Set the variables in Build-fixture gates to run those families.

A run without clang on `PATH` now follows the shared `host_compiler` policy: every module that compiles a C fixture reports the missing compiler as an error instead of a fallback, and the gcc fallback modules fail under gcc. A current snapshot without clang prints `Ran 347 tests` and `FAILED (failures=12, errors=2, skipped=18)`. The class-level setup error of `tests/test_wlm_native.py` removes its eight methods from the count. That is why the two totals differ by eight. Both counts are snapshots. They change when tests are added or removed.

## Build-fixture gates

Four test families need local build outputs. Each family runs only after you set one environment variable. If you leave the variable unset, that family skips. If a required file is missing under a set variable, that family also skips. The message names the variable, the value you set and the missing file. One further family gates on build-tree paths instead of variables.

- Set `Z8_DIAG_BUILD` to the output directory of `host/build_z8_diag.py`. This enables `tests/test_z8_diag_emulation.py`.
- Set `FX_Z8_BUILD` to the output directory of `host/build_z8_core.py`. This enables `tests/test_z8_full_lifecycle.py` and the compiled-core test in `tests/test_z8_power_diagnostic.py`.
- Set `Z8_WLM_BUILD` to the components output directory of `nativepacks/wlm_controls/build.py`. That directory holds one subdirectory per component. Each subdirectory holds `controls.elf` and `controls.json`. This enables `tests/test_z8_wlm_native_component_inputs.py`.
- Set `FX_Z8_PHOTO_MENU_BUILD` to the output directory of `host/build_z8_photo_menu.py`. This enables `tests/test_cube_lut_menu.py`. The default suite command runs it through the pytest bridge in `tests/test_pytest_modules.py`; a direct run of the module still needs pytest. The module also reads three pinned inputs. These are `inputs/z8-c311-main.bin`, `inputs/cold-retry3-main.bin` and `inputs/r10-c1/photo_tools.wlm`. Generate the foundation input with the `extract-foundation` step in `docs/wlm-current-build.zh-CN.md`.
- The catalog tests in `tests/test_wlm_packaging_chain.py` gate on build-tree paths. `test_a_catalog_without_shared_sites_is_refused` needs `build/baseline-registry/catalog/catalog.json`. `test_the_packaged_manifest_is_directory_independent` and `test_a_catalog_whose_shared_sites_content_drifts_is_refused` need `build/registry-final/catalog/catalog.json`. Build those catalogs with the full WLM chain in `docs/wlm-current-build.zh-CN.md`. Each test skips when its catalog file is missing. Rebuild `build/registry-final/catalog` after any change to `host/z8_wlm_registry.py`: packaging compares the catalog's embedded registry against the live `manifest()` and refuses a drifted catalog.
- The catalog-level tests in `tests/test_shared_sites.py` need `build/baseline-audit/catalog/catalog.json`, a pre-refactor all-owners baseline catalog. Build it with the full WLM chain in `docs/wlm-current-build.zh-CN.md`, or copy it from an existing baseline directory. Each test skips when the catalog file is missing.

The full-lifecycle family also requires the original UI data fixture. Its default path is `inputs/z8-c311-main.bin`. Set `Z8_ORIGINAL_MAIN` to use another path.

Example:

```sh
Z8_DIAG_BUILD=build/z8-diag-compile-v2 python -B tests/test_z8_diag_emulation.py
FX_Z8_PHOTO_MENU_BUILD=build/cube-lut python -B -m pytest tests/test_cube_lut_menu.py
```

## WLM C-composer equivalence

`host/verify_wlm_native.py` compares the production C composer with the host
reference for all 31 selections, using the packed card set instead of
synthetic data. The `--plugins` directory must hold `shared.wlm` plus the five
feature WLMs of a full WLM build. The verifier ignores the other files in that
directory. It decodes the six bundles, caches the component bytes, and feeds
the same bytes to the C driver and the Python reference. Run it after a full
WLM build. Compile the driver first, then run the verifier. The verifier
refuses an existing --output directory, so use a fresh directory for every
run:

```sh
clang -std=c11 -O1 -Wall -Wextra -Werror -Wconversion -Wshadow \
  -Wno-misleading-indentation -I include \
  tests/test_wlm_native_driver.c src/wlm_native.c src/memory.c src/sha256.c \
  -o build/wlm-native-driver
.venv/bin/python -B host/verify_wlm_native.py \
  --plugins build/shared-wlm-chain/final/FENESTRA \
  --driver build/wlm-native-driver --output build/shared-wlm-chain/verify
```

The report pins the input set with `plugins_sha256`. That key is the digest of
the six packed WLM files in packing order.

## Core builds

Install LLVM and the Python dependencies, then supply the original application component matching each target profile:

```sh
python fenestra.py build --target z8-c311 --firmware inputs/z8-original-application.bin --output build/verify-z8
```

The builder checks input identity, binding windows, branch targets, linked-region sizes, and dependencies. Output directories must not already exist. The cold-retry3 reproduction toolchain is LLVM 19.1.5 targeting AArch64 bare-metal. Other toolchains may produce different machine code.

For `make-patch`, the original update package must match its fixed digest exactly, and the core is built from the current source. Modified source produces a different result; test the affected startup paths, interfaces, modules, and resource lifetimes. The expected update-package identity is documented in [Repacker](repacker.md).

## Foundation equivalence across refactors

A rebuilt `z8-core.main` is not byte-comparable with a core built from an older source state. The debug build identity hashes the build configuration and the host input list. Retiring a core mode or a host tool changes the identity, and the binary changes with it. This is the expected result of a retirement. It is not a regression.

Do not verify a refactored core by comparing SHA-256 values with an older core. Use this evidence chain instead:

1. The goldens in `tests/data/golden-z8-native/` pin the profile, the bindings, the card capacity and the core roots.
2. `host/verify_z8_core.py` checks the rebuilt core's hooks, trampolines and arena against the stock MAIN.
3. The WLM chain in `docs/wlm-current-build.zh-CN.md` reproduces the published WLM set from the pinned foundation file `inputs/cold-retry3-main.bin`. A refactor does not change that file.

The published WLM set pins the exact cold-retry3 foundation SHA and core build identity. See [Repacker](repacker.md). A new foundation release therefore requires a new full WLM set. The foundation and its WLM set ship as one atomic release.

To compare two cores from different source states, rebuild each from its git tag with the pinned LLVM 19.1.5 toolchain. Compare the generated bindings, the hook inventory and the `verify_z8_core.py` result. Do not compare the binary bytes.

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
