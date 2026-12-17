# Offline operation

From the repository root after frozen installation, run the commands below. The default mode is discover and live requests require the trusted dispatch environment.

```sh
export UV_OFFLINE=1 PROJ_NETWORK=OFF
uv run --frozen python scripts/01_fetch.py --offline --run-id schema --fixture-dir tests/fixtures
for mode in coverage full; do
  for script in scripts/0*.py; do
    uv run --frozen python "$script" --offline --run-id "$mode" --mode "$mode" --fixture-dir tests/fixtures
  done
done
for script in scripts/0*.py; do
  uv run --frozen python "$script" --offline --mode full --run-id full --work-dir work/replayed --replay-dir work/full
done
diff -r work/full/bundle work/replayed/full/bundle
```

01_fetch captures private raw responses and schema discovery. 02_classify_lithology writes canonical classifications and unknowns. 03_analyze_emo7 calculates private metrics. 04_export_public validates and stages a three-file bundle. The isolated workflow revalidates it before promoting files. Keep synthetic outputs in ignored work only. Use a fresh run directory. Preserve authorised private snapshots separately under the source terms. Ephemeral Actions runners do not retain raw evidence.

Replay needs the same code commit, Python and native library versions, frozen inputs, run ID, mode and original request times. Each retained response is hashed before reuse. Feature order can change raw digests even when metrics agree. Hashes cannot restore unavailable historical data or prove authenticity without a trusted manifest.
