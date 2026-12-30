# Project setup, app configuration and deployment

## Project structure

`rio new` creates a project directory with a `rio.toml`:

```plain
my_project/
├── rio.toml
├── my_project/
│   ├── __init__.py          # creates `app = rio.App(...)`
│   ├── components/
│   ├── pages/               # auto-discovered pages
│   ├── assets/
│   ├── theme.py             # (templates)
│   ├── data_models.py       # (templates)
│   └── utils.py             # (templates)
└── ...
```

`rio.toml`:

```toml
[app]
app-type = "website"    # or "app"
main-module = "my_project"
```

- `app-type = "website"` serves the app over HTTP; `"app"` opens it in a native window.
- `main-module` is the importable package/module that creates the `app` object.
- `rio add page <name>` / `rio add component <name>` add template files. On platforms where the
  `rio` script isn't on `PATH`, use `python -m rio ...`.

A single-file project is also valid: just create `app = rio.App(...)` and call one of the run
methods.

## App configuration

```python
app = rio.App(
    name="My App",
    description="...",
    icon="assets/icon.png",              # favicon/window icon
    build=RootComponent,                 # called once per session
    pages=None,                          # default: auto-discover ./pages
    theme=rio.Theme.from_colors(...),    # or a (light, dark) tuple
    assets_dir="assets",                 # relative to the module creating the App
    default_attachments=[Settings()],    # instances, not types
    on_app_start=..., on_app_close=...,
    on_session_start=..., on_session_close=...,
    meta_tags={"og:title": "..."},
    ping_pong_interval=timedelta(seconds=50),
)
```

- `build` is optional. Without it the root is a plain `PageView`, which is enough for a
  page-only website. `build` may be a class if its constructor takes no arguments.
- `build` runs once per session, so it must not capture per-user state at module level.
- `on_app_start` blocks startup until it returns (use it for DB connections and other resources).
  `on_session_start` does **not** block session creation.
- Assets default to an `assets/` directory next to the module that creates the App. Use paths
  relative to that directory (`session.assets / "logo.png"`) or
  `session.url_for_asset(path)` for a client URL.
- `rio.App` raises immediately if you pass types instead of instances in `default_attachments`.

## Running

From a project directory:

```bash
rio run                    # debug mode: hot reload + dev tools
rio run --release          # optimized, no dev tools
rio run --port 8000 --public
rio run --base-url https://example.com/my-app/
```

From Python (single-file apps and scripts):

```python
app.run_in_browser()                         # local server + opens the browser
app.run_in_window(maximized=False)           # native window (needs rio-ui[window])
app.run_as_web_server(host="localhost", port=8000)
fastapi_app = app.as_fastapi()               # serve with uvicorn/gunicorn yourself
```

`run_in_browser`, `run_in_window` and `run_as_web_server` block. The dev tools (component tree,
layout inspector, icon search, live theme editor) are visible only in debug mode, i.e. without
`--release`.

## Deployment

The recommended setup is a hardened reverse proxy (nginx, Caddy, ...) in front of Rio:

```bash
rio run --port 8000 --release        # do NOT pass --public
```

The proxy handles TLS and the public interface; Rio listens on localhost only. Configure the proxy
to forward WebSocket upgrades (`Upgrade` / `Connection` headers) — Rio's live sync uses a
websocket.

Alternatively, serve the FastAPI app yourself:

```python
# my_project/serve.py
from my_project import app

fastapi_app = app.as_fastapi()
```

```bash
uvicorn my_project.serve:fastapi_app --host 0.0.0.0 --port 8000
```

If the app is hosted under a sub-path, pass `base_url` and let the reverse proxy strip the prefix.
Without a proxy, asset and API routes will not resolve correctly. See the website's deployment
guide for nginx and Docker examples:
<https://rio-ui.dev/docs/howto/deployment>.

## Debugging

- Run with `rio run` (debug) to get the in-app dev tools. The component tree, attributes view and
  layout view explain why a component is sized/positioned the way it is.
- Python exceptions in event handlers and lifecycle methods are logged by Rio; check the server
  console.
- Hot reload reloads the app on file changes, but state is lost. Reproduce from a fresh session.
- For layout problems, the dev tools' layout view is usually faster than guessing from the code.
