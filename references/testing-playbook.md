# Testing playbook

How to verify a `skillcraft` change, and what the checks can and cannot prove.

## 1. Run the offline suite

From a clean checkout:

```bash
python -m pytest -q
```

Observed result on Python 3.15.2 with pytest 9.2.0:

```text
115 passed, 18 skipped, 61 subtests passed
```

- The suite is offline: no network, no GitHub account, no Folia server.
- 18 tests are skipped for known detector gaps; fixture-level tests still run and pass.
- A `PytestDeprecationWarning` about `asyncio_default_fixture_loop_scope` can come from an installed `pytest-asyncio` plugin. It comes from the environment, not this project, and does not affect the result.

Focused runs:

```bash
python -m pytest -q tests/test_rulebook_sync.py
python -m pytest -q tests/test_analyze.py
python -m pytest -q tests/test_pasta.py
python -m pytest -q tests/test_fork.py
```

## 2. Fixture checks

`fixtures/clean-plugin` must analyze clean. Every directory under `fixtures/bad-plugins` must exit 1 and report its expected rule family. Java fixtures compile with `javac -encoding UTF-8 --release 21 -Xlint:all` against Paper API. Compilation proves the fixture builds against Paper; it does not prove runtime behavior.

## 3. What "known detector gap" means

A skipped test names a rule the analyzer does not yet detect in that fixture shape (for example indirect calls, reflection, generated code, or Kotlin sources). The fixture stays in the repository so the gap is visible. The skip is expected; do not unskip these tests without implementing the detector, and do not treat the skip as a pass.

## 4. MockBukkit is not Folia

MockBukkit runs on the main thread and has no region scheduler. A test that passes under MockBukkit proves nothing about Folia region threading, region ownership, or cross-region races. It can still catch ordinary Bukkit API misuse and unit-level logic errors.

## 5. Static analysis is not proof

The analyzer is regex-based heuristics. It can miss indirect calls, reflection, generated code, and Kotlin. A clean run is not a security audit and not proof of thread safety. `pasta` bytecode output cannot check `SEC001`-`SEC030`; review it by hand and test on a staging server.

## 6. Manual server testing

Run the compiled JAR on a real Paper server, then on a real Folia server, then on Spigot (or document that Spigot was not tested). Use a test world and record the server build, plugin build, and date. The Spigot fallback path uses the Bukkit scheduler, `player.teleport`, and `world.getChunkAt`.

### Live Folia checklist

- [ ] Plugin enables with no `UnsupportedOperationException`, `IllegalStateException`, or "not the owning thread" errors.
- [ ] Every command runs from console and from a player.
- [ ] Every command denies a player without its permission node.
- [ ] Teleports complete, including cross-world teleports, and no main-thread `.get()`/`.join()` appears in the thread dump.
- [ ] Scheduled tasks run at the intended delay and period; no zero-delay scheduling remains.
- [ ] Entity and player tasks stop cleanly after logout, death, or removal.
- [ ] Two players in different regions trigger the same feature at once without shared-state corruption.
- [ ] Config reload runs on the global region scheduler and does not race with region tasks.
- [ ] Chunk load and unload during the feature does not throw.
- [ ] A Spark profile is captured for `PlayerMoveEvent` and `BlockPhysicsEvent` before and after any hot-path change.
- [ ] Server shutdown completes without dangling tasks or thread errors.
- [ ] The same jar starts on Paper and Spigot, with the legacy fallback path active.
