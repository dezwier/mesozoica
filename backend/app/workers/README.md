# Field ensure worker

Always-on Railway service that drains field jobs from the shared lfd-jobs queue (`lfd_jobs`, kinds `field_ensure` and `field_survey`; see learnfromdata `shared/jobs/SPEC.md`). Ensure jobs run `ensure_field_sites_nearby` for one cell; survey jobs generate a site's fossils and record the count on `site.survey_fossil_count`. Each kind is capped at `FIELD_ENSURE_MAX_CONCURRENT` / `FIELD_SURVEY_MAX_CONCURRENT` running jobs across workers; a job whose worker vanished goes back to the queue after its 30-minute lease, and finished jobs are purged after 7 days.

## Run locally (Railway Postgres)

```bash
make fetch-coordinate-masks   # required once — OSM masks must exist locally
make run-field-ensure-worker
```

## Environment

| Variable | Default | Description |
|----------|---------|-------------|
| `DATABASE_URL` | — | **Required.** Same Postgres URL as the API service |
| `MESOZOICA_MINIMAL_SETTINGS` | `1` (in start command) | Skips API-only production checks (`SECRET_KEY`, `CORS_ORIGINS`, …) |
| `FIELD_COORDINATE_DATA_DIR` | `backend/app/data` | OSM mask storage (`/data` on Railway volume) |
| `FETCH_OSM_COORDINATE_MASKS` | `true` | Download masks on first boot when missing |
| `OSM_SIMPLIFY_TOLERANCE` | `0.0001` | ~10 m Douglas-Peucker tolerance (degrees) |
| `FIELD_ENSURE_MAX_CONCURRENT` | `2` | Max jobs with `status=running` globally |
| `FIELD_ENSURE_POLL_INTERVAL_S` | `5` | Sleep when no job is available |

Log lines use a unified format, e.g. `field_site_generate action=ensure_check service=api enqueued=true`. Worker logs `action=ensure_complete service=worker written=… total_in_radius=… elapsed_s=…`.

The worker **exits on startup** if OSM land/water shapefiles are missing and cannot be fetched. There is no Natural Earth fallback.

The API (`POST /api/v1/sites/field/ensure`) only enqueues jobs — it does not count sites or load OSM masks.

## Performance (local benchmark)

Integration test `test_ensure_generates_100_sites_within_time_budget` (marked `@pytest.mark.slow`) generates 100 sites with a test land polygon and asserts completion within **30 s**. Production timing depends on OSM rejection rate, archive-site count, and DB load; check worker logs for `elapsed_s`.

Sites are committed in batches of **25** (`WRITE_BATCH_SIZE`) *during* generation, so the map can poll progressive chunks. Sampling/geology between commits does not hold a write lock. After an ensure request the Flutter map polls at 3s, 6s, 10s, … up to 2 min, then every 60 s.

## Deploy

1. Add a Railway service pointing at [`railway.worker.toml`](../../railway.worker.toml).
2. Share the same `DATABASE_URL` as the API service.
3. Mount a volume at `/data` on **field-generate** and set `FIELD_COORDINATE_DATA_DIR=/data`.
4. Set `OSM_SIMPLIFY_TOLERANCE=0.0001`. The worker reads land/water polygons per tile from disk (~200 MB RAM); the one-time GeoPackage conversion briefly needs ~0.7 GB.
5. Run Alembic migrations before starting the worker.

Jobs are deduped by `cell_key` (`{ix}:{iy}:{cell_size_m}` on the fixed density grid). The API enqueues without counting; the worker re-counts density in that square before generating.

New field sites get `site.version` from `latest_site_type_image_version()`, which merges the (optional) curated-image volume with **bundled** `app/data/curated_version_meta/site-types/*/meta.yaml` run_dates. The worker does **not** need `CURATED_IMAGES_DATA_ROOT` / site-type PNGs — Railway volumes are not shared with the API. After changing `images/site-types/*/meta.yaml`, run `make sync-bundled-version-meta` and redeploy.

## Ops verification checklist

After deploy, confirm in field-generate logs:

- `OSM coordinate masks already present` or successful fetch into `/data/osm/`
- `Opened OSM land filter` and `Opened OSM water exclusion filter` (first boot after an update: `Converted ... .gpkg`)
- **Never** `falling back to Natural Earth land`
- `field_ensure_worker: coordinate masks ready`
- Jobs move from `pending` → `done` (`completed` on the `lfd_jobs` row; the API says `done`)

If the worker crash-loops, verify the volume is mounted, `FETCH_OSM_COORDINATE_MASKS=true` on first boot, and at least 1 GB of memory is available for the one-time conversion.
