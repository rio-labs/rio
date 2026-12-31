# Changelog

## unreleased

- Add `max_width` and `max_height` parameters to all components. Many thanks to
  Yevhen Bondarenko for contributing this feature!
- Fix streamed files (such as a playing video) staying open after the client
  disconnects: they are now closed right away instead of whenever the response
  is garbage collected. On Windows this kept the file from being renamed or
  deleted.
- Fix clients failing to reconnect to their session after losing the connection
  when using uvicorn 0.53 or newer
- Rio now requires uvicorn 0.36 or newer

## 0.12.5

### Improvements

- The app icon is now converted to `.ico` for webview backends that require it
- Assets are now served with `X-Content-Type-Options: nosniff`, a content type
  fallback and a sandbox

### Bugfixes

- Fix path traversal when serving assets: URL-encoded `..` segments (e.g.
  `%2e%2e/`, `..%2f`, `..%5c`) could escape the assets directory and serve
  arbitrary files
- Assets served in different ways now get their own URLs, and asset IDs are
  kept secret
- Sessions now only hand their http-only cookies to their own page
- Block navigation to `javascript:` URLs
- Add another layer of link protection to the PDF viewer

## 0.12.4

### Improvements

- `NewType` is now supported for URL parameters
- Drop support for EOL Python 3.10
- Renamed the "Dashboard Better Name" template to "Admin Panel", and gave it
  its own README, summary and thumbnail

### Bugfixes

- Fix `rioSendMessage` in inline `rio.Webview`s being shared by all Webviews on
  the page (last script to run won), which misrouted messages sent from
  deferred callbacks (event listeners, `IntersectionObserver`s, `setTimeout`s,
  …) to the wrong Webview. The binding is now scoped per script.
  Backwards-incompatible details: top-level `let`/`const`/`class` declarations
  are no longer shared across `<script>` tags; `window.rioSendMessage` no
  longer exists (use the bare `rioSendMessage` inside the script); a
  `'use strict'` directive is only honored as the first statement, optionally
  preceded by whitespace and `//` / `/* */` comments.
- Fix a traceback (and `on_app_close` handlers running late) that sometimes
  appeared when closing an app window, caused by uvicorn crashing during
  shutdown
- Fix `Tabs` crashing when reconciled
- Fix fresh pages being attached to existing sessions, leaving them without a
  theme or fonts
- Fix `ScrollContainer` content not filling the container

## 0.12.3

### Improvements

- Initial support for displaying notifications via `rio.Session.show_notification()`
- Added `on_message` to `rio.Webview`, allowing communication between JavaScript
  and Python
- Added "material/single_twinkle" icon
- `rio.FilePickerArea` now reports clicks on uploaded files, so they can e.g. be
  used to download them again
- Multiline text input now supports switching between enter & shift+enter for
  newlines
- Improved media player controls, particularly on mobile
- Improved docs around `base_url`
- Favicon is now cached

### Bugfixes

- Fix `rio.Image` bleeding out of parent container
- Fix button text not being used as `accessibility_label`
- Avoid crash in `repr(rio.Session)` in windowed mode
- Fix `url_relative_to_base` sometimes returning leading slash
- Fix deadlock in session close
- Hold strong references to running asyncio tasks to prevent GC

## 0.12.2

- fix `underlined` and `strikethrough` parameters of `Text` not working reliably

## 0.12.1

- Support python 3.14
- Avoid adding a stack frame to user crashes
- add workaround for Tabs not updating its content in some cases
- Tables can scroll, `backend` parameter
- more defensive data ingestion for tables
- NumberInput now increments/decrements its value on uparrow/downarrow press
- dev tools improvements
- fix `Text` ignoring strikethrough and underline from its `TextStyle`
- fix: restrict allowed URL schemes to http and https
- fix: improve path safety in icon registry
- fix Cards not reacting to corner radius changes
- fix crash caused by incorrect import
- fix image not using all available space while loading
- fix MediaPlayer reporting error on destruction
- fix matplotlib plots being too large

## 0.12

Changes:

- Components that depend on session attributes (like `active_page_url`) or
  session attachments are now automatically rebuilt when those values change
- Components are now rebuilt immediately after a state change, not just after
  event handlers
- `TextStyle` no longer has default values, omitted values are left unchanged
  instead

Deprecations:

- The `CursorStyle` enum is deprecated in favor of string literals

Bugfixes:

- Fix `rio.Revealer` not stretching its child
- Fix various components propagating click events

Additions:

- `NumberInput` can now evaluate math expressions
- `PointerEventListener` can now listen to only specific button events
- `PointerEventListener` and `KeyEventListener` now support the `event_order`
  parameter to control whether events are handled before or after child
  components
- `KeyEventListener` can now listen to only specifc hotkeys
- `Calendar` now has a `is_sensitive` parameter
- New component: `rio.PdfViewer`
- `rio.Image` now has a loading animation
- Added `accessibility_role` parameter to all components
- Added 'accessibility_relationship' parameter to `Link` component
- Added `auto_focus` parameter to input components
- Added `Session.pick_folder`
- Added `Font.from_google_fonts` and `Font.from_css_file`
- Added `rio.HttpOnly`
- Added `text_style` parameter to `rio.TextInput`
- Experimental additions:
    - `rio.List`
    - `rio.Dict`
    - `rio.Set`
    - `rio.Dataclass`

## 0.11

- Added `tile` fill mode to `rio.ImageFill`
- `Component.force_refresh` is now synchronous
- Added `tile` fill mode to `rio.ImageFill`
- Colors now use Oklab instead of RGB
- Breaking: `rio.Color.hex` now returns a 6-digit hex code instead of an
  8-digit one. Use `rio.Color.hexa` to get the old behavior.
- Dialogs now apply a style by default
- `rio.Drawer` now sizes itself to not only fit the anchor, but also the
  drawer content
- `rio.Popup` now accepts `user_closable` and `modal`, just like dialogs
- more styling options for cells in `rio.Table`

- Expose additional platform information:
    - `rio.Session.screen_width`
    - `rio.Session.screen_height`
    - `rio.Session.pixels_per_font_height`
    - `rio.Session.scroll_bar_size`
    - `rio.Session.primary_pointer_type`

- Themes now take an additional `header_font` parameter

- Breaking: Gradient stops can now be specified just as colors and Rio will
  infer their position (breaking, because the stops must be ordered now)

- add icons for common brands

## ???

- New styles for input boxes: "rounded" and "pill"
- Improved mobile support: Dragging is now much smoother
- Improved tables
- `rio run` now also works when using `as_fastapi`

## 0.10

- `rio.Dropdown` will now open a fullscreen popup on mobile devices
- `rio.MediaPlayer` now also triggers the `on_playback_end` event when the
  video loops
- experimental support for base-URL
- dialogs!
- dialogs can now store a result value similar to futures
- `rio.Text.wrap` is now `rio.Text.overflow`. Same for markdown.
- removed `rio.Popup.on_open_or_close`. This event never actually fired.
- `rio.Link` can now optionally display an icon
- Rio will automatically create basic navigation for you, if your app has more
  than one page
- Updated button styles: Added `colored-text` and renamed `plain` ->
  `plain-text`
- Methods for creating dialogs are now in `rio.Session` rather than
  `rio.Component`.
- Page rework
    - Add `rio.Redirect`
    - Still missing automatic page scan
- New experimental `rio.FilePickerArea` component

## 0.9.2

- restyled `rio.Switch`
- New ~~experimental~~ broken component `AspectRatioContainer`

## 0.9.1

- added gain_focus / lose_focus events to TextInput and NumberInput
- `.rioignore` has been superseeded by the new `project-files` setting in
  `rio.toml`
- values in `rio.toml` are now written in kebab-case instead of
  all_lower_case. Rio will still recognize the old names and automatically fix
  them for you.
- deprecated `light` parameter of `Theme.from_color`, has been superseded by
  `mode`
- Tooltips now default to `position="auto"`
- Icons now use `_` instead of `-` in their names. This brings them more in line
  with Python naming conventions
- Checkbox restyling

## 0.9

- Buttons now have a smaller minimum size when using a `rio.Component` as
  content
- `FrostedGlassFill` added (Contributed by MiniTT)
- added `@rio.event.on_window_size_change`
- popups now default to the "hud" color
- popups and tooltips are no longer cut off by other components
- Add HTML meta tags
- Add functions for reading and writing clipboard contents to the `Session`
  (Contributed by MiniTT)
- The color of drawers is now configurable, and also sets the theme context
- added `Calendar` component
- added `DateInput` component
- massive dev-tools overhaul
- new (but experimental) `Switcher` component
- TextInputs now update their text in real-time
- `rio run` no longer opens a browser
- `rio.HTML` components now execute embedded `<script>` nodes
- added `Checkbox` Component
- `FlowContainer` now has a convenience `spacing` parameter which controls both
  `row_spacing` and `column_spacing` at the same time

deprecations:

- `rio.Fill` and `rio.FillLike` deprecated. Most components only support
  specific fills, so these have no purpose any more
- `display_controls` parameter of `CodeBlock` component renamed to
  `show_controls`

breaking:

- `Text.justify` now defaults to `"left"`
- `FlowContainer.justify` now defaults to `"left"`
- `rio.Theme` is no longer frozen, and can now be modified. This is breaking,
  because the `replace` method has been removed

## 0.8

- Rectangles now honor the theme's shadow color
- Renamed `Banner.markup` to `Banner.markdown`
- Removed the "multiline" style from Banners
- Removed `Button.initially_disabled_for`
- Added a `text_color` parameter to `Theme.from_colors` and
  `Theme.pair_from_colors`
- `rio run` now checks that the installed version of Rio is up-to-date

## 0.7

- New example: multi-page website
- New component: CodeBlock
- UserSettings can now have mutable default values
- Removed "undefined space"
