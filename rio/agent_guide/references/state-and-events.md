# State, events and lifecycle

## Component fields

Rio components are dataclasses created by a metaclass. Declare state as annotated class variables:

```python
class Profile(rio.Component):
    name: str                              # positional constructor argument
    age: int = 0
    tags: list[str] = []                   # deep-copied per instance, so safe as a default

    _: rio.KW_ONLY                         # everything below is keyword-only
    on_save: rio.EventHandler[[]] = None

    _cache: dict[str, str] = rio.field(init=False, default_factory=dict)
```

- **Never define `__init__`.** Fields are the constructor. Use `__post_init__` for setup; the
  component is already associated with its session there.
- Fields declared before `_: rio.KW_ONLY` are positional. Base-class layout fields (`margin`,
  `key`, `min_width`, ...) are already keyword-only.
- `rio.field(init=False, ...)` keeps internal state out of the constructor. `rio.field` is just
  `dataclasses.field` re-exported.
- Don't subclass built-in Rio components; compose them in `build()`. Subclassing your own
  components is fine.
- `build()` should be pure. It may read state and create components, but not mutate state.

## What triggers a rebuild

Rio records which attributes each component's `build()` reads. Assigning any of them marks that
component (and only that component) for rebuild.

- Assignments inside event handlers take effect **immediately**, before the handler finishes.
- Session values read in `build()` also count: `window_width`, `active_page_url`,
  `session[SomeAttachment]`, `session.theme`, etc.
- `force_refresh()` exists as an escape hatch. It is synchronous; do not `await` it. Older
  examples call it after changing session state; that is no longer needed.

### Observable containers

Plain `list` / `dict` / `set` / objects do not notify Rio about in-place changes:

```python
self.items.append(x)       # no rebuild
self.items = [*self.items, x]   # rebuild (assignment)
```

Prefer the observable containers, which notify every component that read them:

```python
class TodoList(rio.Component):
    items: rio.List[str] = rio.List()
    by_id: rio.Dict[int, str] = rio.Dict()
    tags: rio.Set[str] = rio.Set()
```

They implement the normal mutable sequence/mapping/set interfaces, so `append`, `__setitem__`,
`add`, `remove`, etc. all work and trigger rebuilds.

For your own shared state objects, use `rio.Dataclass` instead of `dataclasses.dataclass`:

```python
class Employee(rio.Dataclass):
    name: str
    rank: int = 1


class Directory(rio.Component):
    employees: list[Employee] = []     # rio.Dataclass instances inside any container
```

`rio.Dataclass` attribute writes notify all components that read them, and the same instance can be
shared between components and sessions. You can also attach one to a session (see
`references/sessions-and-settings.md`).

If a third-party object cannot be made observable, reassign or call `self.force_refresh()` after
mutating it.

## Reconciliation (parent rebuilds)

When a parent rebuilds, `build()` returns **new** child objects. Rio matches them with the previous
tree (by `key` if given, otherwise by position and type) and keeps the old instances. For each
attribute:

- If the parent passes the attribute explicitly in the new `build()`, that value overwrites the
  child's current value.
- If the parent doesn't pass it, the child keeps whatever value it has now.

Consequences:

```python
class Child(rio.Component):
    value: int = 0

    def build(self):
        return rio.Button(str(self.value), on_press=lambda: setattr(self, "value", self.value + 1))


class Parent(rio.Component):
    def build(self):
        return Child(value=5)      # every parent rebuild resets the child's value to 5
```

Fix by using a binding (`Child(value=self.bind().child_value)`) or by keeping the state in the
parent and passing a handler down. Attributes the parent never passes (including purely internal
state) survive reconciliation.

Use `key=` for items that can be reordered or inserted, so state follows the item rather than the
position. Keys must be unique among siblings in one build.

## Attribute bindings

Bindings pass values from a child up to its parent, and keep them in sync both ways:

```python
class Settings(rio.Component):
    dark_mode: bool = False
    name: str = ""

    def build(self) -> rio.Component:
        return rio.Column(
            rio.Switch(is_on=self.bind().dark_mode),
            rio.TextInput(text=self.bind().name),
            rio.Text("dark" if self.dark_mode else "light"),
        )
```

- A binding is only valid as a **constructor argument inside `build()`**. Do not store it, do
  arithmetic with it, index it, or access attributes on it. Rio warns and raises if you try.
- The target attribute must exist, be writable, and be a normal component/dataclass field.
- Bindings chain: if a grandchild binds to a child's attribute that is itself bound to the parent,
  the write propagates all the way up.
- Many input components read their value through a binding (`Switch(is_on=)`, `TextInput(text=)`,
  `Dropdown(selected_value=)`, `Slider(value=)`, `Checkbox(is_on=)`, `DateInput(...)`, ...).
- The alternative is an event handler (`on_change=...`), which receives an event object such as
  `rio.TextInputChangeEvent` with `.text`.

## Custom events

Declare an event handler field and fire it with `call_event_handler`:

```python
@dataclasses.dataclass
class SelectionEvent:
    employee: Employee


class EmployeeList(rio.Component):
    employees: list[Employee] = []

    _: rio.KW_ONLY
    on_select: rio.EventHandler[SelectionEvent] = None

    async def _select(self, employee: Employee) -> None:
        await self.call_event_handler(self.on_select, SelectionEvent(employee))

    def build(self) -> rio.Component:
        return rio.Column(
            *[
                rio.Button(
                    employee.name,
                    on_press=functools.partial(self._select, employee),
                )
                for employee in self.employees
            ],
        )
```

- `rio.EventHandler[[]]` takes no arguments; `rio.EventHandler[SomeType]` takes one.
- `call_event_handler` accepts `None`, sync and async handlers, and logs exceptions instead of
  letting them kill the event loop.
- For per-item handlers use `functools.partial(self._handler, item)` (or a lambda with a default
  argument such as `lambda e, item=item: ...`). A plain lambda closing over the loop variable
  captures the last value.

## Lifecycle

All lifecycle decorators work on sync and async methods.

- `@rio.event.on_populate` — after creation **and after every reconciliation**. This is the usual
  "async init": fetch data and assign attributes. Because it can run repeatedly, guard against
  duplicate work (`if self._loaded: return`) or use `on_mount` for one-time setup.
- `@rio.event.on_mount` — when the component is added to the tree. Can fire again if it is removed
  and re-added.
- `@rio.event.on_unmount` — when removed from the tree. Can fire repeatedly.
- `@rio.event.on_page_change` — the session navigated to another page.
- `@rio.event.on_window_size_change` — window resized. Reading `session.window_width` in `build()`
  already triggers a rebuild; use this only to run side effects.
- `@rio.event.on_resize` — this component's size changed; receives `rio.ComponentResizeEvent`
  (`width`, `height`).
- `@rio.event.periodic(interval)` — repeats while the component exists, even while unmounted
  (experimental). `interval` is seconds (`float`) or `timedelta`; the next run starts only after the
  previous handler returns, so runs never overlap.

## Long-running work

Use `self.session.create_task(coro)` for background work. It keeps a strong reference and cancels
the task when the session closes; the alternative `asyncio.create_task` can be garbage-collected or
outlive the session.

```python
class Importer(rio.Component):
    progress: float = 0

    async def _start(self) -> None:
        self.session.create_task(self._run())

    async def _run(self) -> None:
        for i in range(10):
            await asyncio.sleep(0.1)
            self.progress = i / 10      # visible immediately, even though the handler is still running
```

Assignments from the task trigger rebuilds as usual. Don't block the event loop with synchronous
I/O; use `asyncio.to_thread` or an async client.

## `.bind()` and shared state: choosing a pattern

- **Parent owns the state** (most common): pass values down and handlers/bindings up. The parent is
  the single source of truth and rebuilds when the value changes.
- **Child owns the state**: don't pass that attribute from the parent. If the parent needs the
  value, bind it (`child_value=self.bind().child_value`).
- **Shared state across many components**: pass the same observable object (`rio.Dataclass`,
  `rio.List`, ...) to several components, or attach a `rio.Dataclass` to the session. Every reader
  updates.
- **Server data**: fetch it in `on_populate` (or `on_mount`) and store it in attributes. Keep a
  loading/error attribute so `build()` can render those states.
