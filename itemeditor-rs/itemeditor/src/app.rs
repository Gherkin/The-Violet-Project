//! The editor window. Ports the UI of `MainForm.cs` in a minimal form.

use std::collections::HashMap;
use std::path::{Path, PathBuf};

use eframe::egui::{self, Color32, RichText, TextureHandle};
use otformats::client::Client;
use otformats::item::{ItemType, StackOrder};
use otformats::items_xml::{XmlAttr, XmlItem};

use crate::model::{self, Document};
use crate::xml_fields::{self, Field, Kind};

const CLIENT_DIR_KEY: &str = "client_dir";
const MISMATCH: Color32 = Color32::from_rgb(235, 90, 90);
const ROW_HEIGHT: f32 = 32.0;
const PREVIEW_SIZE: f32 = 64.0;

/// What the user asked for from a menu, a button or a key.
enum Action {
    Open,
    Save,
    SaveAs,
    ClientFolder,
    Quit,
    NewItem,
    DuplicateItem,
    Select(usize),
}

/// An action that waits for the answer to "save the changes?".
#[derive(Clone, Copy)]
enum Pending {
    Open,
    Quit,
}

enum Answer {
    Save,
    Discard,
    Cancel,
}

pub struct EditorApp {
    client_dir: Option<PathBuf>,
    client: Option<Client>,
    doc: Option<Document>,
    /// The client belongs to the open OTB's version.
    client_matches: bool,
    filter: String,
    show_deprecated: bool,
    /// Indexes into the document's items, in list order.
    visible: Vec<usize>,
    visible_stale: bool,
    selected: Option<usize>,
    scroll_to_selected: bool,
    /// Item images by client id. `None` when the client has no image.
    textures: HashMap<u16, Option<TextureHandle>>,
    status: String,
    status_is_error: bool,
    pending: Option<Pending>,
    allow_close: bool,
    title: String,
}

impl EditorApp {
    pub fn new(cc: &eframe::CreationContext<'_>, otb_path: Option<PathBuf>) -> Self {
        let mut app = EditorApp {
            client_dir: None,
            client: None,
            doc: None,
            client_matches: false,
            filter: String::new(),
            show_deprecated: false,
            visible: Vec::new(),
            visible_stale: true,
            selected: None,
            scroll_to_selected: false,
            textures: HashMap::new(),
            status: "Open an items.otb with File > Open.".into(),
            status_is_error: false,
            pending: None,
            allow_close: false,
            title: String::new(),
        };

        let saved_dir = cc
            .storage
            .and_then(|s| s.get_string(CLIENT_DIR_KEY))
            .filter(|s| !s.is_empty())
            .map(PathBuf::from);
        if let Some(dir) = saved_dir {
            app.load_client(&dir);
        }
        if let Some(path) = otb_path {
            app.open_path(&path);
        }
        app
    }

    fn set_status(&mut self, text: impl Into<String>) {
        self.status = text.into();
        self.status_is_error = false;
    }

    fn set_error(&mut self, text: impl Into<String>) {
        self.status = text.into();
        self.status_is_error = true;
    }

    fn load_client(&mut self, dir: &Path) {
        match Client::load(dir) {
            Ok(client) => {
                self.set_status(format!(
                    "Loaded {} ({} items, {} sprites) from {}.",
                    client.info.description,
                    client.dat.items.len(),
                    client.sprites.count(),
                    dir.display()
                ));
                self.client = Some(client);
                self.client_dir = Some(dir.to_path_buf());
            }
            Err(error) => {
                self.set_error(format!(
                    "Could not load the client in {}: {error}",
                    dir.display()
                ));
                self.client = None;
                self.client_dir = Some(dir.to_path_buf());
            }
        }
        self.textures.clear();
        self.attach_client();
    }

    fn attach_client(&mut self) {
        self.client_matches = match &mut self.doc {
            Some(doc) => doc.attach_client(self.client.as_ref()),
            None => false,
        };
    }

    fn open_dialog(&mut self) {
        let mut dialog = rfd::FileDialog::new()
            .set_title("Open OTB file")
            .add_filter("OTB files", &["otb"]);
        if let Some(dir) = self.doc.as_ref().and_then(|d| d.path.parent()) {
            dialog = dialog.set_directory(dir);
        }
        if let Some(path) = dialog.pick_file() {
            self.open_path(&path);
        }
    }

    fn open_path(&mut self, path: &Path) {
        let doc = match Document::open(path) {
            Ok(doc) => doc,
            Err(error) => {
                self.set_error(format!("Could not open {}: {error}", path.display()));
                return;
            }
        };
        let list = &doc.list;
        let mut text = format!(
            "Opened {}: {} items, OTB {}.{}.{}.",
            path.display(),
            list.items.len(),
            list.major_version,
            list.minor_version,
            list.build_number
        );
        match doc.xml_names {
            Some(count) => text.push_str(&format!(" {count} names from items.xml.")),
            None => text.push_str(" No items.xml next to it."),
        }
        if let Some(reason) = &doc.read_only {
            text.push_str(&format!(" Read-only: {reason}."));
        }

        self.doc = Some(doc);
        self.selected = None;
        self.visible_stale = true;
        self.attach_client();

        match &self.client {
            None => text.push_str(" No client loaded: choose File > Client folder to see sprites."),
            Some(client) if !self.client_matches => text.push_str(&format!(
                " The loaded {} is not for this OTB, so sprites are not shown.",
                client.info.description
            )),
            Some(_) => {}
        }
        self.set_status(text);
    }

    fn save(&mut self) {
        let Some(doc) = &mut self.doc else { return };
        match doc.save() {
            Ok(()) => {
                let text = format!("Saved {}.", doc.path.display());
                self.set_status(text);
            }
            Err(error) => {
                let text = format!("Could not save {}: {error}", doc.path.display());
                self.set_error(text);
            }
        }
    }

    fn save_as(&mut self) {
        let Some(doc) = &mut self.doc else { return };
        let mut dialog = rfd::FileDialog::new()
            .set_title("Save OTB file")
            .add_filter("OTB files", &["otb"]);
        if let Some(dir) = doc.path.parent() {
            dialog = dialog.set_directory(dir);
        }
        if let Some(name) = doc.path.file_name() {
            dialog = dialog.set_file_name(name.to_string_lossy());
        }
        let Some(path) = dialog.save_file() else {
            return;
        };
        match doc.save_as(&path) {
            Ok(()) => self.set_status(format!("Saved {}.", path.display())),
            Err(error) => self.set_error(format!("Could not save {}: {error}", path.display())),
        }
    }

    fn choose_client_folder(&mut self) {
        let mut dialog = rfd::FileDialog::new().set_title("Folder with Tibia.dat and Tibia.spr");
        if let Some(dir) = &self.client_dir {
            dialog = dialog.set_directory(dir);
        }
        if let Some(dir) = dialog.pick_folder() {
            self.load_client(&dir);
        }
    }

    /// A document is open and it can be saved.
    fn is_editable(&self) -> bool {
        self.doc.as_ref().is_some_and(|d| d.read_only.is_none())
    }

    fn is_dirty(&self) -> bool {
        self.doc.as_ref().is_some_and(|d| d.dirty)
    }

    /// Runs an action that would throw away unsaved changes, or asks first.
    fn guarded(&mut self, pending: Pending, ctx: &egui::Context) {
        if self.is_dirty() {
            self.pending = Some(pending);
        } else {
            self.continue_pending(pending, ctx);
        }
    }

    fn continue_pending(&mut self, pending: Pending, ctx: &egui::Context) {
        match pending {
            Pending::Open => self.open_dialog(),
            Pending::Quit => {
                self.allow_close = true;
                ctx.send_viewport_cmd(egui::ViewportCommand::Close);
            }
        }
    }

    fn run(&mut self, action: Action, ctx: &egui::Context) {
        match action {
            Action::Open => self.guarded(Pending::Open, ctx),
            Action::Save => self.save(),
            Action::SaveAs => self.save_as(),
            Action::ClientFolder => self.choose_client_folder(),
            Action::Quit => self.guarded(Pending::Quit, ctx),
            Action::NewItem => {
                if let Some(doc) = &mut self.doc {
                    let index = doc.new_item();
                    self.select_new(index);
                }
            }
            Action::DuplicateItem => {
                if let (Some(doc), Some(selected)) = (&mut self.doc, self.selected)
                    && let Some(index) = doc.duplicate_item(selected)
                {
                    self.select_new(index);
                }
            }
            Action::Select(index) => self.selected = Some(index),
        }
    }

    /// Selects an item that was just added, and makes sure the list shows it.
    fn select_new(&mut self, index: usize) {
        if let Some(doc) = &self.doc {
            let item = &doc.list.items[index];
            let text = format!("Created item {}.", item.id);
            // A new item is never deprecated, so leave the deprecated view.
            self.show_deprecated = item.attrs.item_type == ItemType::Deprecated;
            self.filter.clear();
            self.set_status(text);
        }
        self.selected = Some(index);
        self.visible_stale = true;
        self.scroll_to_selected = true;
    }

    fn update_title(&mut self, ctx: &egui::Context) {
        let title = match &self.doc {
            Some(doc) => format!(
                "{}{}{} - Item Editor",
                doc.path.display(),
                if doc.dirty { " *" } else { "" },
                if doc.read_only.is_some() {
                    " (read-only)"
                } else {
                    ""
                }
            ),
            None => "Item Editor".into(),
        };
        if title != self.title {
            ctx.send_viewport_cmd(egui::ViewportCommand::Title(title.clone()));
            self.title = title;
        }
    }

    fn menu_bar(&self, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
        let editable = self.is_editable();
        let has_selection = editable && self.selected.is_some();
        egui::Panel::top("menu").show(ui, |ui| {
            egui::MenuBar::new().ui(ui, |ui| {
                ui.menu_button("File", |ui| {
                    if ui.button("Open…").clicked() {
                        actions.push(Action::Open);
                        ui.close();
                    }
                    if ui
                        .add_enabled(editable, egui::Button::new("Save"))
                        .clicked()
                    {
                        actions.push(Action::Save);
                        ui.close();
                    }
                    if ui
                        .add_enabled(editable, egui::Button::new("Save as…"))
                        .clicked()
                    {
                        actions.push(Action::SaveAs);
                        ui.close();
                    }
                    ui.separator();
                    if ui.button("Client folder…").clicked() {
                        actions.push(Action::ClientFolder);
                        ui.close();
                    }
                    ui.separator();
                    if ui.button("Quit").clicked() {
                        actions.push(Action::Quit);
                        ui.close();
                    }
                });
                ui.menu_button("Edit", |ui| {
                    if ui
                        .add_enabled(editable, egui::Button::new("New item"))
                        .clicked()
                    {
                        actions.push(Action::NewItem);
                        ui.close();
                    }
                    if ui
                        .add_enabled(has_selection, egui::Button::new("Duplicate item"))
                        .clicked()
                    {
                        actions.push(Action::DuplicateItem);
                        ui.close();
                    }
                });
            });
        });
    }

    fn status_bar(&self, ui: &mut egui::Ui) {
        egui::Panel::bottom("status").show(ui, |ui| {
            ui.horizontal(|ui| {
                let client = match &self.client {
                    Some(c) if self.client_matches || self.doc.is_none() => {
                        c.info.description.to_string()
                    }
                    Some(c) => format!("{} (not for this OTB)", c.info.description),
                    None => "No client".into(),
                };
                ui.label(client);
                ui.separator();
                if self.status_is_error {
                    ui.colored_label(MISMATCH, &self.status);
                } else {
                    ui.label(&self.status);
                }
            });
        });
    }

    fn item_list(&mut self, ui: &mut egui::Ui, actions: &mut Vec<Action>) {
        let ctx = ui.ctx().clone();
        let client = if self.client_matches {
            self.client.as_ref()
        } else {
            None
        };
        let Self {
            doc,
            filter,
            show_deprecated,
            visible,
            visible_stale,
            selected,
            scroll_to_selected,
            textures,
            ..
        } = self;

        egui::Panel::left("items")
            .default_size(320.0)
            .show(ui, |ui| {
                let Some(doc) = doc else {
                    ui.label("No OTB file open.");
                    return;
                };

                ui.horizontal(|ui| {
                    let edit = egui::TextEdit::singleline(filter)
                        .hint_text("Filter by id or name")
                        .desired_width(160.0);
                    if ui.add(edit).changed() {
                        *visible_stale = true;
                    }
                    if ui.checkbox(show_deprecated, "Deprecated").changed() {
                        *visible_stale = true;
                    }
                });
                if *visible_stale {
                    *visible = doc.visible_items(filter, *show_deprecated);
                    *visible_stale = false;
                }
                let editable = doc.read_only.is_none();
                ui.horizontal(|ui| {
                    ui.label(format!("{} items", visible.len()));
                    if ui
                        .add_enabled(editable, egui::Button::new("New"))
                        .on_hover_text("Create a new item")
                        .clicked()
                    {
                        actions.push(Action::NewItem);
                    }
                    if ui
                        .add_enabled(
                            editable && selected.is_some(),
                            egui::Button::new("Duplicate"),
                        )
                        .on_hover_text("Duplicate the selected item")
                        .clicked()
                    {
                        actions.push(Action::DuplicateItem);
                    }
                });
                ui.separator();

                let mut area = egui::ScrollArea::vertical().auto_shrink(false);
                if *scroll_to_selected {
                    if let Some(row) = selected.and_then(|s| visible.iter().position(|&i| i == s)) {
                        let row_with_spacing = ROW_HEIGHT + ui.spacing().item_spacing.y;
                        area = area.vertical_scroll_offset(row as f32 * row_with_spacing);
                    }
                    *scroll_to_selected = false;
                }
                area.show_rows(ui, ROW_HEIGHT, visible.len(), |ui, rows| {
                    for row in rows {
                        let index = visible[row];
                        let item = &doc.list.items[index];
                        ui.horizontal(|ui| {
                            ui.set_height(ROW_HEIGHT);
                            sprite(ui, &ctx, textures, client, item.client_id, ROW_HEIGHT);
                            let label = ui.selectable_label(*selected == Some(index), item.label());
                            if label.clicked() {
                                actions.push(Action::Select(index));
                            }
                        });
                    }
                });
            });
    }

    fn item_editor(&mut self, ui: &mut egui::Ui) {
        let ctx = ui.ctx().clone();
        let client = if self.client_matches {
            self.client.as_ref()
        } else {
            None
        };
        let Self {
            doc,
            selected,
            textures,
            visible_stale,
            ..
        } = self;

        egui::CentralPanel::default().show(ui, |ui| {
            if let Some(reason) = doc.as_ref().and_then(|d| d.read_only.as_ref()) {
                ui.colored_label(MISMATCH, format!("Read-only: {reason}."));
                ui.disable();
            }
            let (Some(doc), Some(index)) = (doc.as_mut(), *selected) else {
                ui.label("Select an item in the list.");
                return;
            };
            if index >= doc.list.items.len() {
                return;
            }
            egui::ScrollArea::vertical()
                .auto_shrink(false)
                .show(ui, |ui| {
                    let item = &mut doc.list.items[index];
                    let before = item.clone();
                    let client_item = client.and_then(|c| c.item(item.client_id));
                    let theirs = client_item.map(|c| &c.attrs);

                    ui.heading(item.label());
                    ui.add_space(4.0);

                    ui.horizontal(|ui| {
                        let sprite_ok = client.and_then(|c| model::sprite_matches(item, c));
                        let fill = if sprite_ok == Some(false) {
                            MISMATCH
                        } else {
                            ui.visuals().extreme_bg_color
                        };
                        egui::Frame::new()
                            .fill(fill)
                            .inner_margin(4.0)
                            .show(ui, |ui| {
                                sprite(ui, &ctx, textures, client, item.client_id, PREVIEW_SIZE);
                            })
                            .response
                            .on_hover_text(match sprite_ok {
                                Some(true) => "The sprite hash matches the client.",
                                Some(false) => "The sprite hash differs from the client.",
                                None => "No sprite hash to compare.",
                            });

                        ui.vertical(|ui| {
                            ui.label(format!("Server id: {}", item.id));
                            ui.horizontal(|ui| {
                                ui.label("Client id:");
                                let range = match client {
                                    Some(c) => 100..=c.dat.max_item_id.max(100),
                                    None => 0..=u16::MAX,
                                };
                                let mut client_id = item.client_id;
                                if ui
                                    .add(
                                        // Do not change a client id outside the range
                                        // (0 for a deprecated item) just by showing it.
                                        egui::DragValue::new(&mut client_id)
                                            .range(range)
                                            .clamp_existing_to_range(false),
                                    )
                                    .changed()
                                    && (client.is_none()
                                        || client.is_some_and(|c| c.item(client_id).is_some()))
                                {
                                    item.client_id = client_id;
                                }
                            });
                            if client.is_some() && client_item.is_none() {
                                ui.colored_label(MISMATCH, "The client has no item with this id.");
                            }
                        });
                    });
                    ui.separator();

                    egui::Grid::new("kind")
                        .num_columns(2)
                        .spacing([12.0, 6.0])
                        .show(ui, |ui| {
                            field_label(
                                ui,
                                "Type",
                                item.attrs.item_type,
                                theirs.map(|t| t.item_type),
                                |t| t.name().to_string(),
                            );
                            egui::ComboBox::from_id_salt("type")
                                .selected_text(item.attrs.item_type.name())
                                .show_ui(ui, |ui| {
                                    for t in ItemType::ALL {
                                        ui.selectable_value(&mut item.attrs.item_type, t, t.name());
                                    }
                                });
                            ui.end_row();

                            field_label(
                                ui,
                                "Stack order",
                                item.attrs.stack_order,
                                theirs.map(|t| t.stack_order),
                                |s| s.name().to_string(),
                            );
                            let mut order = item.attrs.stack_order;
                            egui::ComboBox::from_id_salt("stack_order")
                                .selected_text(order.name())
                                .show_ui(ui, |ui| {
                                    for s in StackOrder::ALL {
                                        ui.selectable_value(&mut order, s, s.name());
                                    }
                                });
                            if order != item.attrs.stack_order {
                                // As in `MainForm.StackOrderComboBox_SelectedIndexChanged`.
                                item.attrs.stack_order = order;
                                item.attrs.has_stack_order = order != StackOrder::None;
                            }
                            ui.end_row();
                        });
                    ui.separator();

                    ui.label(RichText::new("Flags").strong());
                    let a = &mut item.attrs;
                    egui::Grid::new("flags")
                        .num_columns(2)
                        .spacing([24.0, 4.0])
                        .show(ui, |ui| {
                            flag(
                                ui,
                                "Unpassable",
                                &mut a.unpassable,
                                theirs.map(|t| t.unpassable),
                            );
                            flag(ui, "Movable", &mut a.movable, theirs.map(|t| t.movable));
                            ui.end_row();
                            flag(
                                ui,
                                "Block missiles",
                                &mut a.block_missiles,
                                theirs.map(|t| t.block_missiles),
                            );
                            flag(
                                ui,
                                "Block pathfinder",
                                &mut a.block_pathfinder,
                                theirs.map(|t| t.block_pathfinder),
                            );
                            ui.end_row();
                            flag(
                                ui,
                                "Force use",
                                &mut a.force_use,
                                theirs.map(|t| t.force_use),
                            );
                            flag(
                                ui,
                                "Multi use",
                                &mut a.multi_use,
                                theirs.map(|t| t.multi_use),
                            );
                            ui.end_row();
                            flag(
                                ui,
                                "Pickupable",
                                &mut a.pickupable,
                                theirs.map(|t| t.pickupable),
                            );
                            flag(
                                ui,
                                "Stackable",
                                &mut a.stackable,
                                theirs.map(|t| t.stackable),
                            );
                            ui.end_row();
                            flag(ui, "Readable", &mut a.readable, theirs.map(|t| t.readable));
                            flag(
                                ui,
                                "Rotatable",
                                &mut a.rotatable,
                                theirs.map(|t| t.rotatable),
                            );
                            ui.end_row();
                            flag(ui, "Hangable", &mut a.hangable, theirs.map(|t| t.hangable));
                            flag(
                                ui,
                                "Hook south",
                                &mut a.hook_south,
                                theirs.map(|t| t.hook_south),
                            );
                            ui.end_row();
                            flag(
                                ui,
                                "Hook east",
                                &mut a.hook_east,
                                theirs.map(|t| t.hook_east),
                            );
                            flag(
                                ui,
                                "Has elevation",
                                &mut a.has_elevation,
                                theirs.map(|t| t.has_elevation),
                            );
                            ui.end_row();
                            flag(
                                ui,
                                "Ignore look",
                                &mut a.ignore_look,
                                theirs.map(|t| t.ignore_look),
                            );
                            flag(
                                ui,
                                "Full ground",
                                &mut a.full_ground,
                                theirs.map(|t| t.full_ground),
                            );
                            ui.end_row();
                        });
                    ui.separator();

                    ui.label(RichText::new("Attributes").strong());
                    egui::Grid::new("attributes")
                        .num_columns(2)
                        .spacing([12.0, 4.0])
                        .show(ui, |ui| {
                            number(
                                ui,
                                "Ground speed",
                                &mut a.ground_speed,
                                theirs.map(|t| t.ground_speed),
                            );
                            number(
                                ui,
                                "Light level",
                                &mut a.light_level,
                                theirs.map(|t| t.light_level),
                            );
                            number(
                                ui,
                                "Light colour",
                                &mut a.light_color,
                                theirs.map(|t| t.light_color),
                            );
                            number(
                                ui,
                                "Minimap colour",
                                &mut a.minimap_color,
                                theirs.map(|t| t.minimap_color),
                            );
                            number(
                                ui,
                                "Max read chars",
                                &mut a.max_read_chars,
                                theirs.map(|t| t.max_read_chars),
                            );
                            number(
                                ui,
                                "Max read/write chars",
                                &mut a.max_read_write_chars,
                                theirs.map(|t| t.max_read_write_chars),
                            );
                            number(ui, "Trade as", &mut a.trade_as, theirs.map(|t| t.trade_as));

                            let their_name = theirs.map(|t| t.name.clone());
                            field_label(ui, "Name", a.name.clone(), their_name, |n| {
                                format!("\"{n}\"")
                            });
                            ui.text_edit_singleline(&mut a.name);
                            ui.end_row();
                        });

                    if *item != before {
                        doc.dirty = true;
                        if item.attrs.name != before.attrs.name
                            || item.attrs.item_type != before.attrs.item_type
                        {
                            *visible_stale = true;
                        }
                    }

                    let id = item.id;
                    ui.separator();
                    let name_before = doc.list.get(id).and_then(|i| i.name_xml.clone());
                    xml_section(ui, doc, id);
                    if doc.list.get(id).and_then(|i| i.name_xml.clone()) != name_before {
                        *visible_stale = true;
                    }
                });
        });
    }

    fn unsaved_dialog(&mut self, ctx: &egui::Context) {
        let Some(pending) = self.pending else { return };
        let mut answer = None;
        egui::Modal::new(egui::Id::unique("unsaved")).show(ctx, |ui| {
            ui.heading("Unsaved changes");
            ui.label("Do you want to save the changes?");
            ui.add_space(8.0);
            ui.horizontal(|ui| {
                if ui.button("Save").clicked() {
                    answer = Some(Answer::Save);
                }
                if ui.button("Don't save").clicked() {
                    answer = Some(Answer::Discard);
                }
                if ui.button("Cancel").clicked() {
                    answer = Some(Answer::Cancel);
                }
            });
        });
        match answer {
            Some(Answer::Save) => {
                self.pending = None;
                self.save();
                if !self.is_dirty() {
                    self.continue_pending(pending, ctx);
                }
            }
            Some(Answer::Discard) => {
                // The document stays marked as changed: if the user cancels
                // the file dialog after this, the edits are still there.
                self.pending = None;
                self.continue_pending(pending, ctx);
            }
            Some(Answer::Cancel) => self.pending = None,
            None => {}
        }
    }
}

impl eframe::App for EditorApp {
    fn ui(&mut self, ui: &mut egui::Ui, _frame: &mut eframe::Frame) {
        let ctx = ui.ctx().clone();
        let mut actions = Vec::new();

        if ctx.input(|i| i.viewport().close_requested()) && !self.allow_close && self.is_dirty() {
            ctx.send_viewport_cmd(egui::ViewportCommand::CancelClose);
            self.pending = Some(Pending::Quit);
        }
        if self.pending.is_none() {
            if ctx.input_mut(|i| i.consume_key(egui::Modifiers::COMMAND, egui::Key::S))
                && self.is_editable()
            {
                actions.push(Action::Save);
            }
            if ctx.input_mut(|i| i.consume_key(egui::Modifiers::COMMAND, egui::Key::O)) {
                actions.push(Action::Open);
            }
        }

        self.menu_bar(ui, &mut actions);
        self.status_bar(ui);
        self.item_list(ui, &mut actions);
        self.item_editor(ui);
        self.unsaved_dialog(&ctx);

        for action in actions {
            self.run(action, &ctx);
        }
        self.update_title(&ctx);
    }

    fn save(&mut self, storage: &mut dyn eframe::Storage) {
        let dir = self
            .client_dir
            .as_ref()
            .map(|d| d.to_string_lossy().into_owned())
            .unwrap_or_default();
        storage.set_string(CLIENT_DIR_KEY, dir);
    }
}

/// Draws the item's first frame, scaled to fit a square of `size` points.
fn sprite(
    ui: &mut egui::Ui,
    ctx: &egui::Context,
    textures: &mut HashMap<u16, Option<TextureHandle>>,
    client: Option<&Client>,
    client_id: u16,
    size: f32,
) {
    let (rect, _) = ui.allocate_exact_size(egui::vec2(size, size), egui::Sense::hover());
    let Some(client) = client else { return };
    let texture = textures.entry(client_id).or_insert_with(|| {
        let (rgba, pixels) = client.item_image(client_id)?;
        let image = egui::ColorImage::from_rgba_unmultiplied(pixels, &rgba);
        Some(ctx.load_texture(
            format!("item-{client_id}"),
            image,
            egui::TextureOptions::NEAREST,
        ))
    });
    if let Some(texture) = texture {
        let image = egui::Image::from_texture(&*texture).fit_to_exact_size(rect.size());
        ui.put(rect, image);
    }
}

/// A grid label, red with the client's value as a tooltip when it differs.
fn field_label<T: PartialEq>(
    ui: &mut egui::Ui,
    text: &str,
    ours: T,
    theirs: Option<T>,
    show: impl Fn(&T) -> String,
) {
    match theirs {
        Some(theirs) if theirs != ours => {
            ui.label(RichText::new(text).color(MISMATCH))
                .on_hover_text(format!("Client: {}", show(&theirs)));
        }
        _ => {
            ui.label(text);
        }
    }
}

fn flag(ui: &mut egui::Ui, text: &str, value: &mut bool, theirs: Option<bool>) {
    let differs = theirs.is_some_and(|t| t != *value);
    let label = if differs {
        RichText::new(text).color(MISMATCH)
    } else {
        RichText::new(text)
    };
    let response = ui.checkbox(value, label);
    if differs {
        response.on_hover_text(format!(
            "Client: {}",
            if theirs == Some(true) { "yes" } else { "no" }
        ));
    }
}

fn number(ui: &mut egui::Ui, text: &str, value: &mut u16, theirs: Option<u16>) {
    field_label(ui, text, *value, theirs, |v| v.to_string());
    ui.add(egui::DragValue::new(value).range(0..=u16::MAX));
    ui.end_row();
}

/// The `items.xml` part of the editor: the item's flags and values in
/// that file.
fn xml_section(ui: &mut egui::Ui, doc: &mut Document, id: u16) {
    ui.label(RichText::new("items.xml").strong());
    if let Some(error) = &doc.xml_error {
        ui.colored_label(
            MISMATCH,
            format!("items.xml cannot be edited here: {error}"),
        );
        return;
    }
    if doc.xml.is_none() {
        ui.label("There is no items.xml next to the OTB file.");
        return;
    }
    let Some(index) = doc.xml_entry(id) else {
        ui.label("This item has no entry in items.xml.");
        if ui.button("Add entry").clicked() {
            doc.add_xml_entry(id);
        }
        return;
    };
    let Some(item) = doc.xml.as_mut().and_then(|x| x.item_mut(index)) else {
        return;
    };
    let before = item.clone();
    xml_item(ui, item);
    if *item != before {
        doc.xml_changed(id);
    }
}

fn xml_item(ui: &mut egui::Ui, item: &mut XmlItem) {
    if let Some((from, to)) = item.id_range()
        && from != to
    {
        ui.colored_label(
            MISMATCH,
            format!("This entry is shared by the ids {from} to {to}. A change applies to all."),
        );
    }

    egui::Grid::new("xml_props")
        .num_columns(2)
        .spacing([12.0, 4.0])
        .show(ui, |ui| {
            for (name, label) in [
                ("name", "Name"),
                ("article", "Article"),
                ("plural", "Plural"),
                ("editorsuffix", "Editor suffix"),
            ] {
                ui.label(label);
                let mut text = item.prop(name).unwrap_or("").to_string();
                if ui.text_edit_singleline(&mut text).changed() {
                    item.set_prop(name, &text);
                }
                ui.end_row();
            }
        });

    for group in xml_fields::GROUPS {
        let set = group
            .fields
            .iter()
            .filter(|f| xml_fields::find(&item.attributes, f).is_some())
            .count();
        egui::CollapsingHeader::new(format!("{} ({set})", group.name))
            .id_salt(group.name)
            .show(ui, |ui| {
                egui::Grid::new(group.name)
                    .num_columns(2)
                    .spacing([12.0, 4.0])
                    .show(ui, |ui| {
                        for field in group.fields {
                            xml_field(ui, &mut item.attributes, field);
                        }
                    });
            });
    }

    let field_set = xml_fields::find(&item.attributes, &xml_fields::FIELD).is_some();
    egui::CollapsingHeader::new(format!("Field damage ({})", u8::from(field_set)))
        .id_salt("field")
        .show(ui, |ui| {
            egui::Grid::new("field")
                .num_columns(2)
                .spacing([12.0, 4.0])
                .show(ui, |ui| {
                    xml_field(ui, &mut item.attributes, &xml_fields::FIELD);
                    if let Some(children) = xml_fields::field_children_mut(&mut item.attributes) {
                        for (key, label) in xml_fields::FIELD_CHILDREN {
                            let field = xml_fields::field_child(key, label);
                            xml_field(ui, children, &field);
                        }
                    }
                });
        });

    let unknown = xml_fields::unknown_keys(item);
    if !unknown.is_empty() {
        ui.label(format!(
            "Other keys, kept as they are: {}",
            unknown.join(", ")
        ));
    }
}

/// One row: the label, and a control that fits the kind of value.
fn xml_field(ui: &mut egui::Ui, attrs: &mut Vec<XmlAttr>, field: &Field) {
    ui.label(field.label).on_hover_text(field.key);
    match field.kind {
        Kind::Bool => {
            let mut on = xml_fields::bool_value(attrs, field);
            if ui.checkbox(&mut on, "").changed() {
                xml_fields::set_bool(attrs, field, on);
            }
        }
        Kind::Int => {
            let current = xml_fields::value(attrs, field).map(str::to_string);
            ui.horizontal(|ui| {
                let mut set = current.is_some();
                if ui.checkbox(&mut set, "").changed() {
                    xml_fields::set_value(attrs, field, if set { "0" } else { "" });
                }
                match current.as_deref().map(|v| v.trim().parse::<i64>()) {
                    Some(Ok(mut number)) => {
                        if ui.add(egui::DragValue::new(&mut number)).changed() {
                            xml_fields::set_value(attrs, field, &number.to_string());
                        }
                    }
                    Some(Err(_)) => {
                        // Not a number: show the text so it can be fixed.
                        let mut text = current.clone().unwrap_or_default();
                        let edit = egui::TextEdit::singleline(&mut text)
                            .text_color(MISMATCH)
                            .desired_width(80.0);
                        if ui.add(edit).changed() {
                            xml_fields::set_value(attrs, field, &text);
                        }
                    }
                    None => {}
                }
            });
        }
        Kind::Text => {
            let mut text = xml_fields::value(attrs, field).unwrap_or("").to_string();
            if ui.text_edit_singleline(&mut text).changed() {
                xml_fields::set_value(attrs, field, &text);
            }
        }
        Kind::Choice(options) => {
            let current = xml_fields::value(attrs, field).map(str::to_string);
            let mut chosen = current.clone();
            egui::ComboBox::from_id_salt(field.key)
                .selected_text(current.as_deref().unwrap_or("(not set)"))
                .show_ui(ui, |ui| {
                    ui.selectable_value(&mut chosen, None, "(not set)");
                    for option in options {
                        ui.selectable_value(&mut chosen, Some(option.to_string()), *option);
                    }
                });
            if chosen != current {
                xml_fields::set_value(attrs, field, chosen.as_deref().unwrap_or(""));
            }
        }
        Kind::Flags(options) => {
            ui.horizontal_wrapped(|ui| {
                let set = xml_fields::flags(attrs, field);
                for option in options {
                    let mut on = set.iter().any(|v| v == option);
                    if ui.checkbox(&mut on, *option).changed() {
                        xml_fields::set_flag(attrs, field, option, on);
                    }
                }
            });
        }
    }
    ui.end_row();
}

#[cfg(test)]
mod tests {
    use super::*;
    use eframe::App as _;
    use otformats::clients;

    fn violet_otb() -> PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../gameserver/data/items/items.otb")
    }

    /// A client for OTB version 7 with items 100 to 102 and one sprite.
    fn small_client() -> Client {
        let info = &clients::CLIENTS[0];
        let mut dat = Vec::new();
        dat.extend_from_slice(&info.dat_signature.to_le_bytes());
        dat.extend_from_slice(&102u16.to_le_bytes());
        dat.extend_from_slice(&[0; 6]);
        for _ in 100..=102 {
            dat.extend_from_slice(&[0x00, 150, 0, 0xFF]); // ground, speed 150
            dat.extend_from_slice(&[1, 1, 1, 1, 1, 1, 1]);
            dat.extend_from_slice(&1u16.to_le_bytes());
        }

        let mut spr = Vec::new();
        spr.extend_from_slice(&info.spr_signature.to_le_bytes());
        spr.extend_from_slice(&1u16.to_le_bytes());
        spr.extend_from_slice(&10u32.to_le_bytes());
        spr.extend_from_slice(&[0xFF, 0, 0xFF]);
        let pixels = [0u8, 0, 1, 0, 0xFF, 0, 0];
        spr.extend_from_slice(&(pixels.len() as u16).to_le_bytes());
        spr.extend_from_slice(&pixels);

        Client::from_parts(info, PathBuf::new(), PathBuf::new(), &dat, spr).unwrap()
    }

    fn run_frames(app: &mut EditorApp, ctx: &egui::Context, frames: usize) {
        let mut frame = eframe::Frame::_new_kittest();
        for _ in 0..frames {
            let input = egui::RawInput {
                screen_rect: Some(egui::Rect::from_min_size(
                    egui::Pos2::ZERO,
                    egui::vec2(1000.0, 700.0),
                )),
                ..Default::default()
            };
            let mut output = ctx.run_ui(input, |ui| app.ui(ui, &mut frame));
            // No renderer in the test, so drop the texture updates.
            output.textures_delta.clear();
        }
    }

    #[test]
    fn shows_the_violet_otb_without_and_with_a_client() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut app = EditorApp::new(&cc, Some(violet_otb()));
        assert!(!app.status_is_error, "{}", app.status);
        run_frames(&mut app, &ctx, 2);
        assert!(!app.visible.is_empty());

        app.selected = Some(app.visible[0]);
        run_frames(&mut app, &ctx, 2);

        app.client = Some(small_client());
        app.textures.clear();
        app.attach_client();
        assert!(app.client_matches);
        run_frames(&mut app, &ctx, 2);
        assert!(app.textures.get(&100).is_some_and(Option::is_some));

        // Showing an item does not change it, also when its client id is
        // outside the client's range: a deprecated item, and an item the
        // small client does not have.
        assert!(!app.is_dirty());
        // The Violet OTB has no deprecated items, so make one.
        let doc = app.doc.as_mut().unwrap();
        let deprecated = 1;
        doc.list.items[deprecated].attrs.item_type = ItemType::Deprecated;
        doc.list.items[deprecated].client_id = 0;
        let unknown = doc
            .list
            .items
            .iter()
            .position(|i| i.client_id > 102)
            .unwrap();
        for index in [deprecated, unknown] {
            app.selected = Some(index);
            run_frames(&mut app, &ctx, 2);
            assert!(!app.is_dirty(), "showing item {index} changed it");
        }

        app.run(Action::NewItem, &ctx);
        run_frames(&mut app, &ctx, 2);
        assert!(app.is_dirty());
        let doc = app.doc.as_ref().unwrap();
        assert_eq!(app.selected, Some(doc.list.items.len() - 1));
        assert!(app.visible.contains(&app.selected.unwrap()));
    }

    #[test]
    fn showing_the_xml_part_of_items_does_not_change_them() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut app = EditorApp::new(&cc, Some(violet_otb()));
        let doc = app.doc.as_ref().unwrap();
        assert!(doc.xml.is_some(), "{:?}", doc.xml_error);

        // Every seventh item, which draws choices, flags, numbers, fields
        // and keys that are not known.
        let indexes: Vec<usize> = (0..doc.list.items.len()).step_by(7).collect();
        for index in indexes {
            app.selected = Some(index);
            run_frames(&mut app, &ctx, 2);
            assert!(!app.is_dirty(), "showing item index {index} changed it");
        }
        assert!(!app.doc.as_ref().unwrap().xml_dirty);
    }

    #[test]
    fn quitting_with_changes_asks_first() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut app = EditorApp::new(&cc, Some(violet_otb()));
        app.run(Action::NewItem, &ctx);
        app.run(Action::Quit, &ctx);
        assert!(matches!(app.pending, Some(Pending::Quit)));
        assert!(!app.allow_close);
        run_frames(&mut app, &ctx, 1);
    }

    #[test]
    fn unknown_client_folder_is_reported() {
        let ctx = egui::Context::default();
        let cc = eframe::CreationContext::_new_kittest(ctx.clone());
        let mut app = EditorApp::new(&cc, None);
        app.load_client(Path::new("/nonexistent-client-folder"));
        assert!(app.status_is_error);
        assert!(app.client.is_none());
    }
}
