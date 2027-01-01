# Pages, routing and navigation

## Pages are components with a decorator

```python
@rio.page(name="About", url_segment="about")
class AboutPage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Markdown("About us")


@rio.page(url_segment="")            # "" is the root URL
class HomePage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Markdown("Welcome!")
```

`@rio.page` accepts `url_segment`, `name`, `icon`, `guard`, `meta_tags`, and `order` (sibling
sorting). If `url_segment` is omitted it is derived from the class name in kebab-case; if `name` is
omitted it is the class name in Title Case. URL segments never start with `/`.

## Automatic page discovery

By default `rio.App` scans the `pages/` directory next to the module that creates the App:

- Each `.py` file must contain exactly **one** `@rio.page`-decorated component (or build function).
  A file without one, with several, or with an import error becomes a warning and an error
  placeholder page.
- Pages must not be defined in `pages/__init__.py`; that is deprecated and will be ignored in
  future versions. `rio add page` deliberately does not create an `__init__.py` in `pages/`.
- To use a different directory, pass its path: `rio.App(pages="my_pages")`.

### Nested pages

A page file and a directory with the same name create a parent/child relationship:

```plain
pages/
├── docs_page.py            # parent, active on /docs and /docs/*
└── docs_page/
    ├── docs_root_page.py   # child with url_segment="" -> renders at /docs
    ├── tutorial_page.py    # /docs/tutorial
    └── api_page.py         # /docs/api
```

The parent page must contain `rio.PageView()` where the child should render:

```python
@rio.page(url_segment="docs")
class DocsPage(rio.Component):
    def build(self) -> rio.Component:
        return rio.Row(
            SideBar(),                       # persistent around all child pages
            rio.PageView(grow_x=True),       # the active child renders here
        )
```

A `PageView` needs a child to display, so add a child with `url_segment=""` for the parent's own
URL. The same applies at the top: the app's root component needs a `PageView` for the root page.
Put persistent UI (navbar, footer) outside the `PageView`.

### The file/directory name collision

`docs_page.py` and `docs_page/` are the same module name (`pages.docs_page`), so **ordinary Python
imports cannot reach both**: whichever one Python binds, the other's submodules fail
(`'pages.docs_page' is not a package`, or the root module is shadowed). Auto-discovery itself still
works because Rio imports each page file directly by path, without importing parent modules.

If you need to import the pages — for tests, shared code, or explicit registration — don't rely on
auto-discovery with this layout. Put the pages in distinctly named modules and pass them explicitly
to `rio.App(pages=[...])`.

## URL parameters

Path parameters are written in `url_segment` as `{name}` (one segment) or `{name:path}` (one or
more segments) and are passed to the page's constructor / build function:

```python
@rio.page(url_segment="users/{user_id}")
class UserPage(rio.Component):
    user_id: int

    def build(self) -> rio.Component:
        return rio.Text(f"User {self.user_id}")


@rio.page(url_segment="files/{path:path}")
class FilePage(rio.Component):
    path: str
```

Query parameters are annotated with `rio.QueryParameter[...]` and **must have a default**:

```python
@rio.page(url_segment="search")
class SearchPage(rio.Component):
    query: rio.QueryParameter[str] = ""
    page: rio.QueryParameter[int] = 1
```

Supported types: `int`, `float`, `bool`, `typing.Literal[...]`, `NewType`s of these, and
`| None` with a `None` default. Unions other than `| None` are not supported. A query parameter
that fails to parse falls back to its default; a path parameter that fails to parse means the URL
doesn't match the page (404 or another page).

For anything more complex, read `self.session.active_page_url` (a `rio.URL` with `.path`,
`.query`, `.host`, ...) in `build()`.

## Guards

```python
def require_login(event: rio.GuardEvent) -> None | str | rio.URL:
    if is_logged_in(event.session):
        return None                      # allow
    return "/login"                      # redirect


@rio.page(url_segment="app", guard=require_login)
class AppPage(rio.Component):
    ...
```

`rio.GuardEvent` exposes `session` and `active_pages` (the pages that *would* become active).
Returning `None` allows navigation; returning a string/`rio.URL` redirects. Exceptions in a guard
make navigation fail. Guards run before the session is fully initialized, so don't rely on
page-specific setup there.

A guard can also be set on a `ComponentPage` (`guard=...`). Guards on parent pages run for their
children too.

## Navigation

```python
rio.Link("Home", "/")                                  # real link: middle-click, SEO
rio.Link(rio.Button("Home"), target_url="/")
rio.Link("Docs", "/docs", open_in_new_tab=True)

self.session.navigate_to("/users/42")                  # programmatic
self.session.navigate_to("/users/42", replace=True)    # replace history entry
```

`navigate_to` also accepts a full external URL (handed to the browser). `Link` is preferable for
normal navigation; use `navigate_to` after an action (login, save, delete) or from a guard.

Navigating scrolls the page back to the top, including any `ScrollContainer`s in the layout.

Useful session properties:

- `session.active_page_url` — absolute `rio.URL` of the current page.
- `session.active_page_instances` — tuple of `ComponentPage`s active now (several for nested
  pages).
- `session.navigate_to(...)` respects guards and returns immediately; checking whether the
  navigation succeeded is not part of its API.

## Explicit registration

Explicit pages are useful for dynamic pages, importable pages, and avoiding auto-discovery
surprises. Pass them to the App:

```python
app = rio.App(
    build=lambda: rio.Column(
        rio.Text("Header shown on every page"),
        rio.PageView(grow_y=True),
    ),
    pages=[
        rio.ComponentPage("Home", "", HomePage),
        rio.ComponentPage(
            name="Blog",
            url_segment="blog",
            build=rio.PageView,             # parent page: render the child here
            children=[
                rio.ComponentPage("Blog Home", "", lambda: rio.Text("Blog")),
                rio.ComponentPage("Post", "post/{post_id}", PostPage),
            ],
        ),
        rio.Redirect(url_segment="old-blog", target="/blog"),
    ],
)
```

- `rio.ComponentPage(name, url_segment, build, *, icon=, children=, guard=, meta_tags=)`.
  `build` may be a component class or a function and receives path/query parameters.
- `rio.Redirect(url_segment, target)` is a real URL that immediately redirects.
- `pages` also accepts a path to a directory to auto-discover from.
