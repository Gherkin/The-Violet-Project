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
