# Repacker and ciphertext patches

## Two-stage workflow

`fenestra.py make-patch` verifies and decodes the original package, extracts the original application, compiles the source, runs independent checks, rebuilds the container, and generates a ciphertext patch. `patcher.py` only verifies the original package and applies that patch. Applying a patch requires no keys, LLVM toolchain, cryptographic library, or camera connection.

The source distribution, prebuilt patch, and original firmware are separate files. The source distribution contains no original firmware or key material. A `.fxpatch` contains replacement ranges for a specified result and must be used with its matching original package.

## Original package identities

| Profile | Bytes | Original SHA-256 |
| --- | ---: | --- |
| `z8-c311` | 99051117 | `d67413c2ede6b9ce8887175f20700bd9fbad2a973a4820968c45503d15d80d96` |

Generator profiles pin these identities. The patcher independently verifies the complete input SHA-256 from the manifest, rather than accepting a filename, size, or partial header. An input hash failure stops processing before replacement payloads are read or an output is created.

## User-supplied material

### Z8 C3.11

- `--firmware`: the exact original update package. Its complete SHA-256 must match the pinned identity in the table above.
- `--external-project`: a local NikonFirmwarePatch reader/writer project directory, for example `vendor/NikonFirmwarePatch-container`. The reader source path and SHA-256 are pinned in `targets/nikon-z8-c311.json`, and it carries its own separate license. No key, digest suffix, or envelope material is required.

The generator verifies the complete original package, the extracted MAIN component identity and CRC, and the complete application before compiling. After the core build passes independent verification, the container is rebuilt with the verified replacement MAIN. Non-MAIN components, the component directory, all plaintext outside MAIN, and the package length must remain unchanged.

## Exact cold-retry3 reproduction

The pinned public result is the `cold-retry3` foundation. It is reproduced from the fixed `cold-retry3-source` source tag using the LLVM 19.1.5 toolchain targeting AArch64 bare-metal. The expected result SHA-256 and the precompiled patch digest are listed in [Z8 usage](z8-usage.zh-CN.md).

`make-patch` always builds the core from the current source tree, verifies it independently, and then derives the ciphertext replacement ranges for the rebuilt container. A tree that differs from the fixed tag, or a different toolchain, produces different result bytes. Build records retain source identity; the repack receipt records the external reader dependency separately. Test builds with modified source according to their actual changes.

## `.fxpatch` format v1

The archive uses ZIP_STORED, with neither ZIP compression nor encryption. Processing does not extract members to the filesystem. Members are `manifest.json` and sequential payloads such as `ranges/0000.bin`.

The manifest contains exactly these fields:

| Field | Meaning |
| --- | --- |
| `schema` | `fenestra.ciphertext-patch/v1` |
| `target` | Profile ID |
| `firmware_bytes` | The identical length of the original and result |
| `original_sha256` | Complete original package SHA-256 |
| `result_sha256` | Complete patched package SHA-256 |
| `ranges` | Replacement records ordered by ascending offset |

Each record contains `offset`, `length`, `before_sha256`, `after_sha256`, and `member`. Offsets are absolute positions in the encrypted update file, not application virtual addresses or decoded-body offsets. Ranges may cover body ciphertext or outer header fields. Length must be positive; ranges must be ordered, nonoverlapping, and within the file. Each member name must match the canonical path for its record index.

The generator locates differences in 4096-byte blocks, merges adjacent changed blocks, and trims equal leading/trailing bytes. File length is unchanged, and all bytes outside the replacement ranges remain original. A range may contain unchanged interior bytes to avoid excessive fragmentation.

## Patcher validation and output order

1. Read the size-limited input and ZIP metadata. Reject duplicate, unknown, compressed, or encrypted members and an oversized manifest.
2. Parse the manifest. Reject duplicate JSON keys, unknown schemas, and incorrect types.
3. Verify the original package length and complete SHA-256.
4. Verify every range, original-range digest, payload length, and payload digest; apply replacements in memory.
5. Verify the complete result SHA-256.
6. Write and fsync a temporary file in the output directory, publish it with a non-overwriting atomic hard link, and read back the result.

An existing or concurrently created destination causes failure instead of replacement. Output requires a local filesystem with hard-link support, such as NTFS or ext4. Do not use FAT/exFAT as the direct output location. Generate locally, then copy the result to a card separately if needed.

Limits are 256 MiB of firmware, a 2 MiB manifest, and 8192 ranges. Members are accessed through fixed names; archive member paths are never passed directly to the filesystem.

## Integrity, origin, and device behavior

Manifest digests establish byte consistency, not authorship. Anyone can construct a manifest; obtain source, patches, and expected digests through a trusted release channel. The generator additionally pins original inputs, while the standalone patcher is a general range applicator.

The fixed cold-retry3 result is documented in [Z8 usage](z8-usage.zh-CN.md). Patch tools generate files without connecting to a camera or performing an update. Runtime behavior also depends on the model, card configuration, loaded modules, and device state.
