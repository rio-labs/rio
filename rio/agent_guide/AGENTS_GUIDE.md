# Building apps with Rio

> This is Rio's official agent guide. It ships inside the `rio-ui` package at
> `rio/agent_guide/AGENTS_GUIDE.md`, so it always matches the installed Rio version. The deep-dive
> documents in the `references/` directory live next to this file.

Rio is a pure-Python UI framework: you write components in Python, Rio renders them in a browser
(or a webview window) and keeps the two in sync over a websocket. No HTML/CSS/JS. Think React,
but components are dataclasses and state changes are detected automatically.

## Installation

The PyPI distribution is **`rio-ui`**; the import name and the CLI command are both `rio`:

```bash
pip install rio-ui        # NOT `pip install rio`
```

The bare `rio` package on PyPI is a different, unrelated project — installing it does not provide
this framework. Projects created by `rio new` already depend on `rio-ui`.

## Where to find ground truth

This guide is versioned together with the package you have installed (check with `rio --version`
or `python -c "import rio; print(rio.__version__)"`). Rio is pre-1.0, so older training material
may be stale. When unsure about a component's exact parameters, read its source docstrings instead
of guessing: `rio/components/<name>.py` inside the installed package. Locate the package directory
with:

```bash
python -c "import rio; print(rio.__file__)"
```

The bundled project templates in `rio/snippets/snippet-files/project-template-*` are complete,
readable example apps (Empty, Todo App, Simple CRUD, Multipage Website, AI Chatbot, Admin Panel,
and more). Online docs: <https://rio-ui.dev/docs>.

This guide is about _using_ Rio to build apps. For working on Rio itself (contributing to the
framework), see the `AGENTS.md` at the root of the Rio source repository.

## Reference files

Read these on demand; the sections below cover only the fundamentals. The files are plain Markdown
in the `references/` directory next to this guide (`rio/agent_guide/references/` in the package).

- `references/layout.md` — sizing/alignment, containers, scrolling, responsive layouts.
- `references/state-and-events.md` — deeper rebuild rules, bindings, custom events, lifecycle,
  async work, parent/child state.
- `references/pages-and-routing.md` — page discovery, nested pages, URL/query parameters, guards,
  explicit registration.
- `references/sessions-and-settings.md` — per-user state, attachments, persistent settings, dialogs,
  file pickers, clipboard, notifications.
- `references/theming.md` — colors, themes, fonts, fills, color contexts.
- `references/components.md` — catalog of built-in components, icons, colors.
- `references/api/index.md` — generated API reference. Its
  `api/components/index.md` has a one-line summary of every built-in component,
  with links to per-component files (`api/components/Button.md`, ...) containing
  the full constructor signatures and attribute documentation. Generated from
  the source, so it always matches the installed version.
- `references/project-and-deployment.md` — project layout, CLI, App options, lifecycle callbacks,
  running and deploying.

## Components

```python
import rio


class Counter(rio.Component):
    label: str                 # positional constructor parameter
    count: int = 0
    history: list[int] = []    # mutable defaults are fine: Rio deep-copies them per instance

    def _increment(self) -> None:
        self.count += 1        # assignment => Rio rebuilds this component automatically

    def build(self) -> rio.Component:
        return rio.Row(
            rio.Text(f"{self.label}: {self.count}", grow_x=True),
            rio.Button("+1", on_press=self._increment),
            spacing=1,
        )
```

- Components are **automatically dataclasses**. Declare attributes as annotated class variables.
  **Never write `__init__`**; use `__post_init__` for setup code (it may read `self.session`).
- Fields you declare are positional (after the base class's keyword-only fields like `margin`,
  `key`, `grow_x`, ...). Add `_: rio.KW_ONLY` to make the rest keyword-only.
- Private state that shouldn't be a constructor parameter: `_title: str = rio.field(init=False, default="")`.
- `build()` must be **pure**: read state, return a tree. Don't mutate state in it.
- **Don't subclass built-in Rio components** (raises). Compose them in `build()` instead.
  Subclassing your own components is fine.
- Every component accepts layout kwargs: `margin`/`margin_x`/`margin_y`/`margin_left`/...,
  `min_width`, `min_height`, `grow_x`, `grow_y`, `align_x`, `align_y`, `key`.

## State and rebuilds

Rio tracks which attributes `build()` reads and rebuilds the component when any of them is
**assigned** — after event handlers _and_ immediately during them (since 0.12). This also covers
session values read in `build()`: `self.session.window_width`, `self.session.active_page_url`,
`self.session[SomeAttachment]`, the theme, etc. — no `force_refresh()` needed for those (some older
examples/templates still call it; that's outdated).

**In-place mutation is invisible.** `self.items.append(x)` on a plain `list` does _not_ trigger a
rebuild. Preferred fix: use the observable containers, which rebuild every component that read them:

```python
class TodoList(rio.Component):
    items: rio.List[str] = rio.List()        # also rio.Dict, rio.Set

    def build(self) -> rio.Component:
        return rio.Column(
            *[rio.Text(item) for item in self.items],
            rio.Button("Add", on_press=lambda: self.items.append("new")),
        )


class Employee(rio.Dataclass):     # like a dataclass, but attribute writes trigger rebuilds
    name: str
    rank: int = 1
```

`rio.Dataclass` instances can be shared between components (and sessions); every component that
read an attribute is rebuilt when it changes. Fallbacks: reassign (`self.items = [*self.items, x]`)
or call `self.force_refresh()` (synchronous; don't `await` it).

### Parent rebuilds and reconciliation (important)

When a parent rebuilds, its `build()` creates _new_ child instances. Rio reconciles them with the
existing ones (by `key` if given, otherwise by position/type) and keeps the **old** instance. The
rule for each attribute:

- Attributes the parent **passes explicitly** in the new `build()` overwrite the child's value —
  even if the child changed that attribute itself in the meantime.
- Attributes the parent doesn't pass keep the child's current value.

So a child that modifies an attribute its parent passes in will have that change reverted on the
next parent rebuild. Fix it with an attribute binding (below), or by moving the state up into the
parent and passing an event handler down.

Use `key=` when list items can be reordered/inserted, so state follows the right item. Keys must be
unique within a build.

### Attribute bindings: passing values up

```python
class Settings(rio.Component):
    dark_mode: bool = False
    name: str = ""

    def build(self) -> rio.Component:
        return rio.Column(
            rio.Switch(is_on=self.bind().dark_mode),   # two-way: the switch writes self.dark_mode
            rio.TextInput(label="Name", text=self.bind().name),
            rio.Text("dark" if self.dark_mode else "light"),
        )
```

- `self.bind().attr` creates a two-way link between the child's attribute and the parent's.
  It's how you read values out of inputs (`TextInput(text=self.bind().name)`,
  `Dropdown(..., selected_value=self.bind().choice)`, `Slider(value=self.bind().volume)`, ...).
- Bindings only work **as a constructor argument inside `build()`**. You can't do anything else
  with `self.bind().x` (no arithmetic, no attribute access, no assigning it later).
- Bindings chain through any number of components: the grandchild writes all the way up.
- The alternative is an event handler (`on_change=...`), which receives an event object such as
  `rio.TextInputChangeEvent` (`.text`). Use handlers when you need to do something besides storing
  the value (validate, call an API, navigate).

## Events and lifecycle

- Built-in components expose `on_*` handlers (`on_press`, `on_change`, `on_confirm`, ...). Handlers
  may be sync or async. Type: `rio.EventHandler[[]]` (no args) or `rio.EventHandler[SomeEvent]`.
- Your own components expose events the same way and fire them with
  `await self.call_event_handler(self.on_select, value)` (handles `None`, sync/async, and logs
  exceptions).
- Per-item handlers: `functools.partial(self._delete, item)` or a lambda with a default arg.
- Lifecycle decorators (sync or async methods):
    - `@rio.event.on_populate` — after creation _and_ after each reconciliation. The "async init":
      fetch data here and assign it to attributes.
    - `@rio.event.on_mount` / `@rio.event.on_unmount` — added to / removed from the tree (can fire
      repeatedly).
    - `@rio.event.on_page_change`, `@rio.event.on_window_size_change`,
      `@rio.event.on_resize` (gets a `rio.ComponentResizeEvent`).
    - `@rio.event.periodic(interval)` — seconds or `timedelta`; runs while the component exists.
- Long-running work: `self.session.create_task(coro)` (cancelled when the session closes).
  Assignments made while a handler is still running show up immediately, so updating a progress
  attribute from within a loop works.

## Layout essentials

- **Units are "font heights"** (≈ one line of text, roughly 1rem), not pixels. `margin=1`,
  `spacing=0.5`, `min_width=40` are typical values. Don't use pixel-sized numbers.
- Components **fill all space their parent gives them** by default. To make one only as big as it
  needs, set `align_x`/`align_y` (0 = start, 0.5 = center, 1 = end). Centered fixed-width content:
  `rio.Column(..., min_width=40, align_x=0.5)`.
- Rio has no `width`/`height`, but it does have `max_width`/`max_height`. Use `min_width`/`min_height`
  to set a floor and `max_width`/`max_height` to set a ceiling, then `grow_x`/`grow_y` to let the
  component expand into leftover space.
- `rio.Row` / `rio.Column` (children as `*args`, `spacing=`, `proportions=`): extra space goes to
  children marked `grow_x` (in a Row) or `grow_y` (in a Column) first. Mark **only** the child
  that should absorb the extra space — typically one per container, often a `PageView`, a list, or
  a text area. If none is marked, the extra space is split evenly among _all_ children, which is a
  common cause of unexpectedly huge layouts, so don't add `grow_x`/`grow_y` to every child "just
  in case". Pair `grow_*` with `max_width`/`max_height` when you want expansion but not beyond a
  certain size (e.g. keeping line lengths readable on wide screens). `rio.Spacer()` soaks up space
  in both directions.
- Use `align_x`/`align_y` when a component should shrink to its content and be positioned inside
  the available space; use `grow_x`/`grow_y` when it should expand to take leftover space; use
  `max_width`/`max_height` to cap that expansion. `align_*` and `grow_*` serve opposite purposes,
  so combining them on the same child is usually meaningless.
- `rio.ScrollContainer` is required for scrollable content; long text needs
  `rio.Text(..., overflow="wrap")` (default is `"nowrap"`).
- Responsive layouts: branch on `self.session.window_width` in `build()` (auto-rebuilds).

All containers and the full sizing model are in `references/layout.md`.

## App and pages

```python
app = rio.App(
    name="My App",
    build=RootComponent,            # optional; defaults to a plain PageView
    theme=rio.Theme.pair_from_colors(primary_color=rio.Color.from_hex("#01dffd")),
    default_attachments=[MySettings(), db_connection],   # instances, not types
    on_session_start=on_session_start,
    assets_dir="assets",            # relative to the file that creates the App
)

app.run_in_browser()                # or run_in_window() / run_as_web_server()
```

- Run a project with `rio run` (hot reload and dev tools). `rio new` scaffolds a project;
  `rio add page|component <name>` adds files.
- **Pages are auto-discovered** from the `pages/` directory next to the module creating the App:
  one `@rio.page`-decorated component (or build function) per `.py` file. Don't put pages in
  `pages/__init__.py`.
- Nested pages: `pages/docs_page.py` is the parent for `pages/docs_page/*.py`. The parent must
  render a `rio.PageView()` where the child appears; add a child with `url_segment=""` for the
  parent's own URL.
- **Auto-discovery caveat:** the parent file and its child directory share a name (`docs_page.py`
  and `docs_page/`), so ordinary Python imports can't reach both. Auto-discovery works because Rio
  imports each file by path, but if you need to import the pages (tests, sharing code, explicit
  registration), keep pages in distinctly named modules and pass them explicitly to
  `rio.App(pages=[...])`.
- URL params, query params, guards, navigation and explicit registration are in
  `references/pages-and-routing.md`.

### Navigation: URLs and pages, not in-memory tabs

Don't track the "current screen" in component state (e.g. `self.current_tab = 'home'` with
`rio.Switcher` or `if/else` in `build()`). That state lives only in one session, is lost on
reload, and can't be bookmarked or linked to. Instead, give each screen its own page with a URL
segment, put a `rio.PageView` in the root component, and navigate with `rio.Link` (or
`self.session.navigate_to()` after an action such as login or save):

```python
@rio.page(url_segment="")
class HomePage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Text("Welcome home")


@rio.page(url_segment="settings")
class SettingsPage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Text("Settings")


class Root(rio.Component):
    def build(self) -> rio.Component:
        return rio.Column(
            rio.Row(
                rio.Link("Home", "/"),
                rio.Link("Settings", "/settings"),
                spacing=1,
            ),
            # The active page renders here, based on the browser URL.
            rio.PageView(grow_x=True, grow_y=True),
        )


app = rio.App(
    build=Root,
    theme=rio.Theme.pair_from_colors(primary_color=rio.Color.from_hex("#01dffd")),
)
```

- `rio.Link` renders a real anchor (`<a>`): middle-click, right-click "open in new tab", and the
  browser's back button all work.
- Use `self.session.navigate_to("/settings")` for programmatic navigation after an action.
- `rio.PageView` needs `grow_x=True`/`grow_y=True` so the page content fills the available space;
  without it the page collapses to its content.

## Sessions and attachments

- One `rio.Session` per connected client (browser tab / the window). `rio.App` is shared by all.
  Never store per-user data in globals or on the App.
- Attachments are a per-session, type-keyed store for shared objects (current user, DB handle):
  `self.session.attach(user)`, `self.session[User]` (raises `KeyError` if absent),
  `self.session.detach(User)`. `default_attachments` are the _same objects_ in every session
  (except `UserSettings`).
- Persistent per-user settings (browser local storage / a file for windowed apps):

```python
class MySettings(rio.UserSettings):
    language: str = "en"
    token: rio.HttpOnly[str | None] = None    # stored in an http-only cookie instead


settings = self.session[MySettings]
settings.language = "de"
self.session.attach(settings)    # re-attach after every change, or it isn't reliably persisted
```

Dialogs, file pickers, clipboard, notifications and the rest of the session API are in
`references/sessions-and-settings.md`.

## Testing

`rio.testing` (`DummyClient`, `BrowserClient`) is internal: it exists to test Rio itself, not apps
built with Rio. Don't use it in app test suites; keep business logic in plain functions/classes
that can be tested without a UI.

## Pitfalls checklist

- Wrote `__init__` on a component → use fields + `__post_init__`.
- Mutated a list/dict/object in place and the UI didn't update → `rio.List`/`rio.Dict`/
  `rio.Dataclass`, reassign, or `force_refresh()`.
- Child's state "resets" when the parent rebuilds → the parent passes that attribute; use
  `self.bind()` or lift the state up.
- Expected something to shrink to fit → set `align_x`/`align_y`.
- Content cut off → wrap it in `rio.ScrollContainer`, or use `overflow="wrap"` on text.
- Sizes like `min_width=300` → those are font heights, not pixels (300 ≈ 4800px).
- Passed a type in `default_attachments` → pass an instance.
- Page file not picked up → it must be in `pages/` next to the module creating `App`, contain
  exactly one `@rio.page`, and not be `__init__.py`.
- Durations in Rio's API are plain seconds (`float`) or `timedelta` (e.g. `periodic`,
  `transition_time`).
