# Built-in components

Every component also accepts the layout kwargs (`margin`, `min_width`, `min_height`, `grow_x`,
`grow_y`, `align_x`, `align_y`, `key`); they are not repeated below. See `references/layout.md`
for the containers (`Row`, `Column`, `Stack`, `Grid`, `FlowContainer`, `ScrollContainer`, `Card`,
`Rectangle`, `Popup`, `Tooltip`, `Revealer`, `Drawer`, `Overlay`, `Switcher`, `Tabs`,
`SwitcherBar`, `Slideshow`, `Separator`).

This is a starting catalog, not an exhaustive API list. Browse `rio/components/` or
<https://rio-ui.dev/docs/api> for the rest.

## Text and display

- `rio.Text(text, style="heading1"|"heading2"|"heading3"|"text"|"dim"|TextStyle, justify=,
  overflow="nowrap"|"wrap"|"ellipsize", selectable=True, fill=)`
- `rio.Markdown(text, overflow="wrap", justify=, selectable=)` — headings, lists, code, links.
- `rio.Icon(icon, fill="keep"|Color)` — `"set/name"` or `"set/name:variant"`.
- `rio.Image(image, fill_mode="fit"|"stretch"|"zoom", corner_radius=, on_error=)` —
  `image` is a path, URL, bytes, or PIL image. Default minimum size is 2×2.
- `rio.CodeBlock(code, language=, show_controls=True, scroll_code_x/y=)`.
- `rio.Separator(color=)`.
- `rio.ProgressBar(progress: float | None, color=, rounded=True)` — `None` shows an indeterminate
  bar.
- `rio.ProgressCircle(progress: float | None, color=, min_size=3.5)`.
- `rio.Banner(text, style="info"|"success"|"warning"|"danger", markdown=False, icon=)`.
- `rio.Calendar(value: date, on_change=)` — month view; event has `.value`.
- `rio.ScrollTarget(id, content, copy_button_content=...)` — URL-fragment anchor (`#id`).

## Buttons, links and inputs

- `rio.Button(content, icon=, style="major"|"minor"|"colored-text"|"plain-text"|"plain", color=,
  shape="pill"|"rounded"|"rectangle", is_sensitive=, is_loading=, on_press=)`.
- `rio.IconButton(icon, style=..., color=, min_size=3.7, is_sensitive=, on_press=)`.
- `rio.Link(content, target_url, icon=, open_in_new_tab=False)` — real anchor; content may be a
  component.
- `rio.TextInput(text="", label=, style="underlined"|"rounded"|"pill", is_secret=,
  prefix_text=, suffix_text=, is_valid=, on_change=, on_confirm=)` — change event has `.text`.
- `rio.MultiLineTextInput(text="", label=, auto_adjust_height=True, confirm_mode=, on_change=,
  on_confirm=)`.
- `rio.NumberInput(value=0, minimum=, maximum=, decimals=2, prefix_text=, suffix_text=,
  on_change=, on_confirm=)`.
- `rio.Dropdown(options={label: value} | [values...], selected_value=, label=, style=,
  on_change=)` — change event has `.value`.
- `rio.Checkbox(is_on=False, is_sensitive=, on_change=)` / `rio.Switch(is_on=False, ...)` — event
  has `.is_on`.
- `rio.Slider(minimum=0, maximum=1, step=0, value=0.5, show_values=False, on_change=)` — event has
  `.value`.
- `rio.DateInput(value: date, label=, style=, on_change=, on_confirm=)`.
- `rio.ColorPicker(color, pick_opacity=False, on_change=)` — event has `.color`.
- `rio.FilePickerArea(file_types=[...], multiple=False, files=, on_pick_file=, on_remove_file=)` —
  drag-and-drop area; events carry a `rio.FileInfo`. A file-open dialog is
  `await session.pick_file()` (see `references/sessions-and-settings.md`).

Inputs mostly support bindings: `TextInput(text=self.bind().name)`,
`Dropdown(selected_value=self.bind().choice)`, `Switch(is_on=self.bind().enabled)`,
`Slider(value=self.bind().volume)`, etc.

## Collections

- `rio.ListView(*children, selection_mode="none"|"single"|"multiple", selected_items=,
  on_selection_change=)` — styled vertical list with optional selection. Children are usually
  `rio.SimpleListItem(text, secondary_text=, left_child=, right_child=, on_press=)` or
  `rio.CustomListItem(content, on_press=)`. Also `rio.HeadingListItem` and
  `rio.SeparatorListItem`.
- `rio.Table(data, show_row_numbers=True, scroll_x="never"|"auto"|"always", scroll_y=...,
  on_press=)` — accepts dicts, lists of lists, pandas/polars/pyarrow/NumPy data. Indexing styles
  cells (`table[1:3, 1:3].style(font_weight="bold")`). Experimental.
- `rio.TreeView(root_items, selection_mode=, selected_items=, on_selection_change=)` — items are
  `rio.CustomTreeItem(content, children=, is_expanded=, on_press=, on_expansion_change=)`.
- `rio.Tabs(*rio.TabItem(title, content, icon=), active_tab_index=0)`.
- `rio.SwitcherBar(values | [SwitcherBarItem(...)], names=, icons=, selected_value=,
  orientation="horizontal"|"vertical", allow_none=False, on_change=)`.

## Media and embedded content

- `rio.Plot(figure, background=, corner_radius=)` — matplotlib, seaborn or plotly; plotly is
  interactive and recommended. Plots default to 0 size, so set `min_width`/`min_height`.
- `rio.MediaPlayer(media: Path | URL | bytes, media_type=, controls=True, autoplay=, loop=,
  muted=, volume=1.0, on_playback_end=, on_error=)`.
- `rio.PdfViewer(pdf: Path | URL | bytes)` — unlike most components, it does not update when `pdf`
  changes.
- `rio.Webview(content: URL | str, enable_pointer_events=True, resize_to_fit_content=True,
  on_message=)` — embeds a web page/HTML. `rio.Html` and `rio.Website` are deprecated in favor of
  it.
- `rio.KeyEventListener(...)`, `rio.MouseEventListener(...)`, `rio.PointerEventListener(...)` —
  raw keyboard/mouse events for custom interactions (advanced).

## Things that are not public

`rio.AutoForm`, `rio.FormBuilder`, `rio.GraphEditor`, `rio.NodeInput`/`NodeOutput`,
`rio.CodeExplorer`, and the `rio.components.*` helpers marked `public: False` are unfinished
internal components. Don't build app code on them unless the user asks for that specific feature.

## Icons and colors

See `references/theming.md`: icon names are `"set/name"` (Material by default), colors are a
`rio.Color` or a theme name such as `"primary"`, `"secondary"`, `"neutral"`, `"success"`,
`"danger"`, `"keep"`.
