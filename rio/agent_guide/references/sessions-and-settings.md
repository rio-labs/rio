# Sessions, attachments and user settings

## App, Session, Component

- `rio.App` is created once and shared by every client. Put configuration (theme, pages, DB pool,
  handlers) here, never per-user data.
- `rio.Session` exists once per connected client: one per browser tab, or the single window of a
  windowed app. This is where per-user state belongs (`self.session` in a component).
- Components belong to exactly one session while they are alive.

Session lifecycle callbacks are passed to the App:

```python
def on_session_start(sess: rio.Session) -> None:
    sess.attach(CurrentUser.load(sess))     # runs for each new client


app = rio.App(
    ...
    on_session_start=on_session_start,
    on_session_close=on_session_close,
)
```

`on_session_start` does not block session creation; the session is not fully initialized yet (in
particular `active_page_url` is the requested URL, before guards redirect). `on_app_start` /
`on_app_close` are app-wide and do block startup/shutdown, so use them for resources like DB
connections.

## Attachments

Attachments are a type-keyed store on the session for objects that many components need: the
current user, a database handle, a loaded document, a shared `rio.Dataclass`.

```python
self.session.attach(user)          # add/replace by type
user = self.session[User]          # raises KeyError if nothing of that type is attached
self.session.detach(User)
```

- The **type is the key**, so a session can hold at most one attachment of a given type. Use a
  wrapper class if you need several values of the same type.
- `rio.App(default_attachments=[...])` attaches the given **instances** to every new session. The
  same objects are shared by all sessions (except `UserSettings`), so don't mutate them per user.
  Pass instances, not classes — Rio raises a `TypeError` for classes.
- `session.attach` can be called at any time to make something available to the whole session.
- Because attachments are read via `self.session[T]` in `build()`, changing an attachment with
  `attach` triggers rebuilds of components that read it.

## Persistent settings

`rio.UserSettings` is a `rio.Dataclass` that Rio persists per user: browser local storage (plus
http-only cookies for `rio.HttpOnly` fields) in website mode, a settings file in windowed mode.

```python
class MySettings(rio.UserSettings):
    language: str = "en"
    recent_files: rio.List[str] = rio.List()
    session_token: rio.HttpOnly[str | None] = None   # http-only cookie


app = rio.App(..., default_attachments=[MySettings()])
```

Read and update it through the session:

```python
settings = self.session[MySettings]
settings.language = "de"
self.session.attach(settings)       # re-attach after every change to persist it
```

- Attach the settings again after modifying them; otherwise the change is not reliably saved.
- `UserSettings` are unique per session (loaded from the client's device), unlike other default
  attachments.
- Settings live on the client: never trust them. Validate before use, and don't store secrets in
  normal fields. `rio.HttpOnly[...]` protects a value from JavaScript, but browsers limit cookies
  to roughly 4 kB, so don't overuse it.
- `section_name` (a `ClassVar[str]`) groups settings in the settings file for windowed apps.

## Dialogs

Dialogs are spawned from event handlers; they are not part of `build()`.

```python
async def _confirm(self) -> None:
    answer = await self.session.show_yes_no_dialog(
        text="Delete this file?",
        title="Confirm",
        default=False,
    )
    if answer:                       # True, False, or None if closed without choosing
        self._delete()


async def _pick(self) -> None:
    chosen = await self.session.show_simple_dialog(   # experimental
        title="Choose",
        content="Which flavour?",
        options=["Vanilla", "Chocolate"],
    )
```

For full control, `show_custom_dialog` returns a `rio.Dialog`:

```python
async def _edit(self) -> None:
    dialog = await self.session.show_custom_dialog(
        lambda: EditForm(),            # a component class/callable, not an instance
        modal=True,
        user_closable=True,
        owning_component=self,         # close automatically when this component dies
    )
    result = await dialog.wait_for_close()
    ...


await dialog.close(result)             # from inside the dialog's handlers
```

- `show_yes_no_dialog` returns `bool | None`; `show_simple_dialog` is experimental and returns the
  selected value.
- `dialog.wait_for_close()` blocks until closed and returns the result passed to `close()`.
- `on_close=` is **not** called when you close the dialog explicitly with `close()`.
- A custom dialog's content covers the screen; align it (`align_x=0.5`, `align_y=0.5`) or use
  `style="custom"`.
- Prefer `rio.Popup` when the content belongs in `build()`; dialogs are for interaction triggered
  from handlers. Spawning many dialogs is cheaper than many `Popup`s, because dialog content is
  built only when opened.

## Files, clipboard, notifications

```python
info = await self.session.pick_file(file_types=["pdf", "*.png"], multiple=False)
data = await info.read_bytes()

await self.session.save_file(data, "report.pdf", media_type="application/pdf")

folder = await self.session.pick_folder()        # windowed apps only
```

- `pick_file` returns a `rio.FileInfo` (`name`, `size_in_bytes`, `media_type`, plus
  `read_bytes()`, `read_text()`, `open()`), or a list when `multiple=True`. It raises
  `rio.NoFileSelectedError` if the user cancels. File-type filters are hints, not security: users
  can upload anything.
- `save_file` accepts `pathlib.Path`, `str`, or `bytes`; `file_name` is only the default name.
- `pick_folder` only works in windowed apps and raises `rio.NoFolderSelectedError` on cancel.
- `session.assets` is the absolute path of the assets directory;
  `session.url_for_asset(pathlib.Path(...))` gives a browser URL for a file inside it.
- `await self.session.set_clipboard(text)` / `await self.session.get_clipboard()` (`str | None`).
- `await self.session.set_title("...")` changes the browser-tab/window title.
- `self.session.open_url_in_browser(url)` opens a URL in the user's browser (not the server's).
- `await self.session.show_notification(title=..., body=...)` shows a transient toast
  (experimental).
- `self.session.close()` ends the session and closes the tab/window.

## Session properties

Useful in `build()` (reading them makes the component rebuild when they change) or in handlers:

- `window_width`, `window_height` — current viewport/window size (layout units).
- `screen_width`, `screen_height` — device screen.
- `timezone` — `tzinfo`; `preferred_languages` — sequence of BCP-47 tags.
- `theme` — the active `rio.Theme` (assign to override it for this session).
- `running_in_window` / `running_as_website` — which mode the app is in.
- `base_url` — public base URL of the app.
- `active_page_url`, `active_page_instances` — current routing state.
- `client_ip` / `client_port` (website only), `user_agent` — request metadata.
- `app` — the `rio.App`; `assets` — assets directory path.

## Background work

`self.session.create_task(coro)` is the supported way to run background work. The task is held
strongly (no garbage collection) and cancelled when the session ends. Assigning component
attributes from the task updates the UI immediately.
