# Layout and sizing

## Units are font heights, not pixels

Every layout number in Rio (margins, spacing, `min_width`, `min_height`, `corner_radius`, ...) is
measured in **font heights** — roughly one line of text, about `1rem`. `margin=1`, `spacing=0.5`,
`min_width=40` are normal values. `min_width=300` would be enormous (≈ 4800px).

## Who gets the space

- A component **fills the space its parent gives it by default**.
- `align_x` / `align_y` (0 = start, 0.5 = center, 1 = end) make a component shrink to its content
  and position it inside the available space. Setting either also makes a `Row` / `Column` shrink
  to fit its content instead of expanding. Centered fixed-width content:
  `rio.Column(..., min_width=40, align_x=0.5)`.
- `grow_x` (in a `Row`) / `grow_y` (in a `Column`) mark which children receive leftover space.
  Mark **only** the child that should expand — typically one child per container, often a
  `rio.PageView`, a list, or a text area. If none is marked, `Row` and `Column` split the extra
  space evenly among *all* children, which is a common cause of "why is this so big?". Don't add
  `grow_x`/`grow_y` to every child "just in case". Pair `grow_*` with `max_width`/`max_height`
  when you want a component to expand but not beyond a certain size (e.g. keeping line lengths
  readable on wide screens).
- Rule of thumb: use `align_x`/`align_y` to shrink-to-fit and position; use `grow_x`/`grow_y` to
  expand and absorb leftover space; use `max_width`/`max_height` to cap that expansion. These
  serve different purposes, so combining `align_*` and `grow_*` on the same child is usually
  meaningless.
- `min_width` / `min_height` set a minimum; `max_width` / `max_height` set a maximum. Rio has no
  `width`/`height` — combine minimums and maximums with `grow_*` and alignment. Use `rio.Spacer()`
  to absorb space (it grows in both directions by default).
- `proportions` on `Row` / `Column` sets relative sizes: `proportions=[1, 2]` makes the second child
  twice as wide/high as the first; `proportions="homogeneous"` makes all equal.

Margins: `margin` (all sides), `margin_x` / `margin_y`, or individually `margin_left`,
`margin_top`, `margin_right`, `margin_bottom`.

## Containers

- `rio.Row(*children, spacing=0, proportions=None)` — horizontal. Children fill the full height
  unless aligned.
- `rio.Column(*children, spacing=0, proportions=None)` — vertical.
- `rio.Stack(*children)` — children overlap (Z order), first at the bottom. Position each child with
  its own `align_x` / `align_y`.
- `rio.Grid(*rows, row_spacing=0, column_spacing=0)` — rows can be components or iterables, e.g.
  `rio.Grid([a, b], [c, d])`. Also `grid.add(child, row, column, width=1, height=1)` for spanning.
- `rio.FlowContainer(*children, spacing=, row_spacing=, column_spacing=, justify=...)` — wraps
  children onto new lines; `justify` accepts `"left"`, `"center"`, `"right"`, `"justify"`, `"grow"`.
- `rio.ScrollContainer(content, scroll_x="auto", scroll_y="auto")` — **required** for scrolling.
  Content that overflows a normal container is clipped, not scrollable. Also has `sticky_bottom`
  and `reserve_space_y`.
- `rio.Card(content, color="neutral", corner_radius=, on_press=, ...)` — elevated surface.
- `rio.Rectangle(*children, fill=, stroke_width=, stroke_color=, corner_radius=, shadow_*=,
  hover_fill=, hover_stroke_*=, ...)` — custom backgrounds and hover styling. `fill` accepts a
  `rio.Color` or a fill object (`SolidFill`, `LinearGradientFill`, `RadialGradientFill`,
  `ImageFill`, `FrostedGlassFill`); `rio.Color.TRANSPARENT` is the default.
- `rio.Separator()` — divider line.
- `rio.ListView(*children, selection_mode="none"|"single"|"multiple", selected_items=,
  on_selection_change=)` — styled vertical list with optional selection. Items are
  `rio.SimpleListItem` / `rio.CustomListItem` (see `references/components.md`).

Overlays and floating UI:

- `rio.Popup(anchor, content, is_open=, modal=, user_closable=, position=...)` — anchored floating
  panel. Prefer this over `Session.show_custom_dialog` when the content belongs in `build()`.
- `rio.Tooltip(anchor, tip, position="auto"|"left"|"top"|"right"|"bottom", gap=)` — hover tooltip.
- `rio.Revealer(header, content, is_open=, on_change=)` — collapsible section.
- `rio.Drawer(anchor, content, side="left"|..., is_open=, is_modal=, color=)` — slide-out panel.
- `rio.Overlay(content)` — content above everything, exempt from layout, sized to the whole screen.
  Position the child with `align_x` / `align_y`.
- `rio.Switcher(content, show_content=, transition_time=)` — animated show/hide.
- `rio.Drawer` / `rio.Overlay` are for structural UI; `Session.show_custom_dialog` is for
  interaction from event handlers (see `references/sessions-and-settings.md`).

Tabs and carousels:

```python
rio.Tabs(
    rio.TabItem("Overview", overview_content, icon="material/home"),
    rio.TabItem("Settings", settings_content),
    active_tab_index=0,
)

rio.SwitcherBar(
    ["home", "settings"],                 # or [rio.SwitcherBarItem(value, name=, icon=), ...]
    names=["Home", "Settings"],
    icons=["material/home", "material/settings"],
    selected_value=self.bind().tab,
    orientation="horizontal",             # or "vertical"
)
```

`Tabs` is experimental. `rio.Slideshow(*children, linger_time=10, pause_on_hover=True)` cycles
children automatically.

## Text and overflow

- `rio.Text(..., overflow="nowrap")` is the default: long text does **not** wrap and can overflow.
  Use `overflow="wrap"` or `"ellipsize"` (or wrap it in a `ScrollContainer`).
- `justify` controls alignment within each line: `"left"`, `"right"`, `"center"`, `"justify"`.
- `selectable=True` by default; set `selectable=False` for labels the user shouldn't select.
- `rio.Markdown(...)` wraps by default (`overflow="wrap"`), so it behaves differently from `Text`.
- `rio.CodeBlock` can scroll horizontally; `Table` has its own `scroll_x`/`scroll_y`.

## Responsive layouts

`self.session.window_width` / `window_height` are available in `build()` and rebuild automatically
when they change. `self.session.screen_width` / `screen_height` describe the device screen.

```python
def build(self) -> rio.Component:
    if self.session.window_width < 60:
        return self._build_mobile()
    return self._build_desktop()
```

Use `@rio.event.on_window_size_change` only if you need to *run code* on resize; reading
`window_width` in `build()` is enough to rebuild. `@rio.event.on_resize` receives a
`rio.ComponentResizeEvent` with `width` and `height` for a specific component.

## Common layout mistakes

- Content is cut off → add a `ScrollContainer` or make the text wrap.
- A component is unexpectedly huge → it is filling the parent; set `align_x` / `align_y`.
- A page/content area collapses to its content instead of filling the screen → give the
  `rio.PageView` (or the content child) `grow_x=True` and/or `grow_y=True`.
- Everything is stretched weirdly → you probably put `grow_x`/`grow_y` on too many children; mark
  only the one child that should absorb extra space.
- A `Row`/`Column` won't shrink → set its `align_x` / `align_y`, and check `min_width` on children.
- Pixel-sized numbers → convert to font heights (divide by roughly 16).
- Forgetting `spacing` → children touch; the default is `0`.
