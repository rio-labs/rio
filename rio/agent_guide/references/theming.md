# Theming and colors

## Creating a theme

`rio.Theme.from_colors` derives a full theme from a handful of colors. It is the recommended way:

```python
theme = rio.Theme.from_colors(
    primary_color=rio.Color.from_hex("#01dffd"),
    secondary_color=rio.Color.from_hex("#ff4d6d"),
    background_color=rio.Color.from_hex("#ffffff"),
    neutral_color=rio.Color.from_hex("#f2f2f2"),
    mode="light",                       # or "dark"
    font=rio.Font.from_google_fonts("Inter"),
    corner_radius_small=0.4,
    corner_radius_medium=0.8,
    corner_radius_large=1.8,
)

app = rio.App(theme=theme, ...)
```

All color arguments default to values derived from `primary_color`. Also available:
`hud_color`, `disabled_color`, `success_color`, `warning_color`, `danger_color`, `text_color`,
`heading_font`, `monospace_font`, and `heading_fill` (`"auto"`, `"primary"`, `"plain"`).

For light+dark support, use `pair_from_colors`, which returns two themes and follows the user's
system preference:

```python
app = rio.App(theme=rio.Theme.pair_from_colors(primary_color=...), ...)
```

Changing the theme for one session at runtime: `self.session.theme = other_theme`.

## Colors

```python
rio.Color.from_hex("#01dffd")       # or "01dffd"
rio.Color.from_rgb(0.1, 0.8, 1.0)   # components in 0..1
rio.Color.from_hsv(h, s, v)
rio.Color.from_oklab(l, a, b)
rio.Color.from_grey(0.5)
```

Useful methods and properties: `.brighter(x)`, `.darker(x)`, `.desaturated(x)`, `.blend(other,
factor)`, `.replace(...)`, `.rgb`, `.rgba`, `.hsv`, `.hex`,
`.hexa`, `.perceived_brightness`. `rio.Color.TRANSPARENT` is predefined.

Most components accept a `rio.ColorSet`, which is either a `rio.Color` or a **theme color name**:

| Name | Meaning |
| --- | --- |
| `"primary"` | main accent color |
| `"secondary"` | complementary accent |
| `"background"` | large background areas |
| `"neutral"` | alternate background/surface |
| `"hud"` | elements floating above content |
| `"success"`, `"warning"`, `"danger"` | semantic feedback |
| `"keep"` | inherit the current color context (default on many components) |

Prefer theme names over hard-coded colors so the app adapts to light/dark themes.

## Color contexts

`rio.ThemeContextSwitcher(content, color="primary")` switches the active color context for a
subtree — for example a colored sidebar. Children using `"keep"` pick up that color.

## Text styles and fonts

`rio.Text(style=...)` accepts the built-in styles `"heading1"`, `"heading2"`, `"heading3"`,
`"text"`, `"dim"`, or a `rio.TextStyle`:

```python
rio.TextStyle(
    font_size=1.2,
    font_weight="bold",             # "normal" | "bold"
    italic=True,
    underlined=False,
    strikethrough=False,
    all_caps=False,
    fill="primary",                 # or a color/gradient
)
```

Fonts come from the theme (`font`, `heading_font`, `monospace_font`) or a `rio.Font`:

```python
rio.Font.from_google_fonts("Open Sans")   # downloaded and rehosted by the Rio server
```

The font is downloaded only when first used; a misspelled name prints an error to stderr.

## Fills

`Rectangle.fill`, `Text.fill`, plot backgrounds and similar accept a fill. Besides plain colors:

- `rio.SolidFill(color)`
- `rio.LinearGradientFill(*stops, angle_degrees=0)` — each stop is a color or a `(color, position)`
  tuple
- `rio.RadialGradientFill(*stops, center_x=0.5, center_y=0.5)`
- `rio.ImageFill(image, fill_mode="fit"|"stretch"|"zoom"|"tile", tile_size=(10, 10))`
- `rio.FrostedGlassFill(color, blur_size=0.3)`

See `rio/fills.py` for the exact parameters.

## Icons

Icons are named `"set/name"` or `"set/name:variant"`:

```python
rio.Icon("material/home")
rio.Icon("material/star:fill", fill=rio.Color.from_hex("#ffcc00"))
```

The default set is Material. Register custom icons:

```python
rio.Icon.register_single_icon(path, "my_set", "logo")
rio.Icon.register_icon_set("my_set", path_to_archive)
```

Icon paths are relative to the project's `assets/` directory when using `rio add` conventions.
`Button(icon=...)`, `Link(icon=...)`, page `icon=`, and `SwitcherBar(icons=...)` all use the same
icon names.
