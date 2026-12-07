# CMLab Web Assets

Public brand images, research figures, and derived statistics for the official CMLab website and document automation. The sole official website is <https://cmlab-korea.github.io/>.

Public files are served under <https://cmlab-korea.github.io/cmlab-web-assets/>. Use the paths below relative to that base. Read the datasets from CMLab OS without copying the official per-paper catalog, Journal Registry, or JCR data into this repository.

## Publication statistics

`data/publication-stats.js` is a derivative snapshot for Excel, LaTeX CVs, PPTX, and research reports. The official website calculates its counters directly from the deployed [Publication Catalog](https://cmlab-korea.github.io/data/publications.json). The six-hour job and manual trigger keep the existing public JS path available for downstream tools.

| Schema v2 field | Meaning |
| --- | --- |
| `schema_version` | `2` |
| `counting_policy` | `cmlab-website-type-v1`, matching the deployed site's exact `type` comparisons |
| `conference`, `journal` | Number of exact `Conference` and `Journal` rows. The site counts both Accepted and Published rows of these types and applies no status filter. |
| `total` | `conference + journal` |
| `under_review_or_preprints` | Number of exact `Preprint` rows in the site's combined Preprints / Under Review category. Each catalog ID contributes at most once. This excludes the site's separate manuscripts-in-preparation indicator. |
| `source` | The final deployed catalog URL |
| `updated_at` | UTC time of the last snapshot change, including a source or schema change |

The JS still assigns `window.CMLAB_PUBLICATION_STATS` and calls `cmlabStatsApply(stats)` if present. Schema v2 replaces the old `preprint` field with `under_review_or_preprints`. Consumers should check the schema version and use the combined label.

The historical v1 snapshot came from the retired Google Sites Publications page at `https://cmlab.cau.ac.kr/publications`. Its `preprint` field represented manuscripts under review. The original snapshot and provenance remain in Git history. Operational generation now reads the final Pages catalog so it uses the data actually delivered to the official site.

## Scholar metrics

The official website loads `data/scholar-stats.js`. It assigns `window.CMLAB_SCHOLAR_STATS` and calls `cmlabScholarStatsApply(stats)` if present. It provides the designated PI's `citations`, `h_index`, `updated_at`, `source`, and `scholar_author_id`. The daily 10:41 KST job (01:41 UTC) and manual trigger use the existing GitHub Actions secret `SERPAPI_API_KEY`. Keep the key and credential-bearing URLs out of logs. The metrics describe that PI's profile. The published `updated_at` records the last change to the metrics. To find the last successful lookup, open the latest successful Scholar Actions run and check **Fetch and validate PI Google Scholar metrics**. GitHub may start scheduled runs after the configured time. Unchanged metrics keep their timestamp, and fetch or validation failures retain the prior published snapshot.

## Asset manifest

`data/assets-manifest.json` schema v1 lists images in `branding/` and `research/`. Use `asset_id` as the stable lookup key and `path` as the repository-relative path. URL-encode each path component when fetching. `format`, dimensions, transparency, and SHA-256 describe the original file bytes. `null` indicates unverified background suitability, provenance role, or reuse scope. Public repository visibility does not establish a reuse license. The research overview's existing `.png` path serves JPEG bytes. Convert into a separate derived file when a document tool requires a different format.

## Development and operation

Use Python 3.12 and Node.js for offline checks. Both generators use the Python standard library. Neither needs a browser.

```sh
python3.12 -B -m unittest discover -s tests -v
node tests/statistics-js.cjs
```

To verify the publication refresh without modifying the checkout, run the generator in a temporary directory.

```sh
scratch_dir="$(mktemp -d)"
cp -R scripts data "$scratch_dir/"
python3.12 -B "$scratch_dir/scripts/sync_publication_stats.py"
```

Publication fetch, JSON, or validation failures preserve the last good snapshot. The jobs commit only changed outputs. They share a per-ref concurrency group and check out the current branch tip when execution starts. GitHub Actions may replace an older pending run in this group. Each successful changed run requests a Pages rebuild after its push. Restrict manual operational runs to the intended publishing branch.
