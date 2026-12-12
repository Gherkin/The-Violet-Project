# Item editor (Rust)

A port of the C# item editor in `itemeditor/` to Rust. It runs on Linux and
macOS (Intel and Apple Silicon). See issue #4 for the plan and the features
that are not ported yet.

- `otformats/` reads and writes `items.otb`, and reads the client's `Tibia.dat`
  and `Tibia.spr` (clients 8.00 to 8.55) and `items.xml`.
- `itemeditor/` is the editor window, made with egui.

## Build and run

Install Rust with [rustup](https://rustup.rs). Then:

```sh
cd itemeditor-rs
cargo run --release -p itemeditor -- ../gameserver/data/items/items.otb
```

The OTB path is optional; File > Open does the same. To see sprites and compare
items with the client, choose File > Client folder and pick the folder with
`Tibia.dat` and `Tibia.spr`. The editor remembers that folder.

On Linux the editor needs X11 or Wayland and a Vulkan or OpenGL driver. The
file dialogs use the XDG desktop portal.

## macOS app bundle

CI builds `Violet Item Editor.app` for Intel and Apple Silicon and uploads it as
a zip. The script `packaging/macos/bundle-app.sh` makes the bundle and is meant
to be reused by the map editor. The icon is a placeholder
(`packaging/macos/placeholder-icon.png`).

The app is signed ad hoc and is not notarized. macOS shows a warning the first
time. To open it, right-click the app, choose Open, then Open again. On macOS 15
and later that may not work. Then open the app once, go to System Settings >
Privacy & Security and choose Open Anyway. Or run:

```sh
xattr -dr com.apple.quarantine "Violet Item Editor.app"
```

## Test

```sh
cargo test
```

The tests read every `items.otb` in the repository. One test needs a real
client and is skipped by default:

```sh
OT_CLIENT_DIR=/path/to/tibia-8.00 cargo test -p otformats --test real_client -- --ignored --nocapture
```

It checks that the sprite hashes in the Violet OTB match the client.
