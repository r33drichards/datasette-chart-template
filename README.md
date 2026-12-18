# Datasette Chart Template

A small, read-only Datasette app that charts a CSV without running SQL on every chart load. The demo ships with synthetic monthly observations; it doesn't require credentials or an external chart library.

## Run it

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python build_snapshot.py
python edge/serve.py
```

Open [http://127.0.0.1:8001/chart](http://127.0.0.1:8001/chart). Pick a series, inspect its JSON, or open the Datasette source table.

## Use your data

Click **Use this template** on GitHub. Prepare a **public** CSV with the header `series,date,value`, ISO dates (`YYYY-MM-DD`), numeric values, and one row per series/date. Run `python build_snapshot.py path/to/public.csv` and restart or redeploy. Change the chart in `src/templates/pages/chart.html` and `src/static/chart.js`.

The build emits SQLite for browsing and one JSON file per series for the chart. The chart HTML points directly to the generated URLs. Each URL contains a SHA-256 of its JSON bytes, so unchanged series keep the same URL and changed series get a new one. Build outputs are ignored by Git. Build in a fresh checkout for a clean deploy; to support already-open clients across deployments, keep previous assets available during the transition.

## Cache behavior

| Request | Origin policy |
| --- | --- |
| Anonymous GET/HEAD for an existing hashed JSON file | `public, max-age=31536000, immutable` and explicit `Content-Length` |
| Hashed JSON with a query string, Cookie, Authorization, or Range | `private, no-store` |
| Chart HTML and other routes | Datasette defaults with the default cache TTL set to zero; the plugin doesn't rewrite them |

**Treat every shipped artifact as public.** An edge cache can serve already-cached public bytes before the request reaches Datasette. The origin's no-store rules are not an access control. Don't mount a private database or put personal or secret data in the snapshot.

## Deploy

Run the same launcher on any Python host with `python edge/serve.py --host 0.0.0.0 --port 8000`. Generate the snapshot before starting. Configure the CDN to honor origin cache headers and avoid blanket caching of application routes.

For **Wasmer Edge**, the sample manifests mirror the Python/WASIX configuration used for this pattern:

1. Use the Python 3.12 setup above to build the repository, then copy `wasmer.example.toml` to `wasmer.toml` and `app.example.yaml` to `app.yaml`.
2. Replace `YOUR_NAMESPACE` in both files with your Wasmer namespace, and choose an app and package name. Review the mounted `src`, `build`, `edge`, and dependency directories before publishing.
3. Log in to Wasmer and run `wasmer deploy`. The example opts in to the [Wasmer Edge CDN cache](https://docs.wasmer.io/edge/learn/cdn-cache/#how-it-works). Wasmer starts a fresh CDN cache for each app version, even when a JSON URL is unchanged. Expect a miss on the first request to a cold edge after deploying.
4. Open `/chart`, copy **View JSON**'s URL, and GET it twice from the same location:

   ```sh
   url=https://YOUR-APP.wasmer.app/chart-data/YOUR-HASH.json
   for i in 1 2; do
     curl -fsS -D - -o /dev/null "$url" | grep -Ei '^(cache-control|content-length|x-cache-status):'
   done
   ```

   Check for a CDN hit on a repeated request; origin headers alone don't prove the edge cached it.

## Check it

```sh
python -m unittest discover -s tests -v
```

The tests start Datasette over HTTP, verify the chart's JSON against SQLite, and check cache headers, HEAD, missing files, and URL changes on rebuild.
