# Offline delivery checks

With the same Python packages as the full suite (`pytest`, `cryptography`, `fastapi` and `httpx`), run this from the repository root to print the counters.

```sh
python -m pytest --no-skips -s tests/test_pressure.py
```

The checks use a temporary registration directory and the relay's workers, status snapshots and retry queue. A local function supplies push server responses. The checks need no running Hermes, network access or device. CI runs them on Python 3.11 and 3.14. They also run as part of `python -m pytest --no-skips`.

| Workload | Checks |
| --- | --- |
| 256 notifications to 16 devices at a fixed time | All 4,096 deliveries succeed. The relay retains 16 results and writes the registration file 16 times after setup. |
| 128 first attempts queued while 4 devices are removed, 4 register again and 4 start a quiet period | The 4 unchanged devices each receive 8 notifications. A single worker builds the registration index once and reuses it 127 times. The file stays unchanged while the queue drains, and all 128 slots become available again. |
| 2,112 registrations followed by manual removals, then 64 automatic removals | With no status polling, at most 1,056 results accumulate in the current-registration table. The next status check leaves the original active device and the 32 most recent automatic removals in separate tables. |
| 720 simulated days, with the same device registered 24 times | Alternating 12 recoveries and 12 removals leave two outcomes, including the untouched registration in a second profile. The test advances a clock without waiting. |
| 257 temporary failures with 64 KiB notifications | The queue accepts 256 and rejects the next one. Each queued body is a 34-byte trimmed delivery, for 8,704 bytes of bodies in all. Unloading empties the queue. |

The counters measure retained records, file writes and queued plaintext bytes. The byte count excludes Python object overhead, registration metadata and transient allocations. No elapsed-time or process-memory threshold depends on the test machine.

## Coverage and package checks

CI installs `coverage` and `PyYAML` only in its test environment. With a clean checkout and the dependencies from `.github/workflows/test.yml` installed, run the following from the repository root.

```sh
python -m pip check
git archive --format=tar HEAD | python -B tests/check_package.py
python -m coverage run -m pytest --no-skips
python -m coverage report
```

Hermes installs the repository directly. The archive check compares the runtime files and license with the checkout, reads both manifests, checks the dashboard entry point and flags unexpected Python imports or dependency declarations. Run it after committing changes to these files. The check needs no Hermes installation.

CI runs the pressure tests separately to print their counts and appends their coverage before reporting. Each Python job shows line and branch results for the plugin in its summary. Tests are excluded from the measurement. A skipped test still fails the job.
