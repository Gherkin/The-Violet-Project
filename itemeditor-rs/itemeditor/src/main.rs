//! Item editor for `items.otb`. A port of the C# item editor in
//! `itemeditor/src`.
//!
//! Usage: `itemeditor [path/to/items.otb]`

mod app;
mod model;
mod xml_fields;

use std::path::PathBuf;

use eframe::egui;

fn main() -> eframe::Result {
    let otb_path = std::env::args_os().nth(1).map(PathBuf::from);
    let options = eframe::NativeOptions {
        viewport: egui::ViewportBuilder::default()
            .with_title("Item Editor")
            .with_inner_size([1000.0, 720.0]),
        ..Default::default()
    };
    eframe::run_native(
        "itemeditor",
        options,
        Box::new(move |cc| Ok(Box::new(app::EditorApp::new(cc, otb_path)))),
    )
}
