//! The editor's state without any UI: the open OTB file and the operations
//! on it. Ports the non-UI parts of `MainForm.cs`.

use std::path::{Path, PathBuf};

use otformats::client::Client;
use otformats::item::{ItemType, ServerItem};
use otformats::otb::{self, ItemList, MIN_ITEM_ID};
use otformats::{Error, Result, items_xml};

pub struct Document {
    pub path: PathBuf,
    pub list: ItemList,
    /// Changed since it was opened or saved.
    pub dirty: bool,
    /// Number of items that got a name from items.xml, if it was found.
    pub xml_names: Option<usize>,
    /// Why the file cannot be saved: it holds data that saving would lose
    /// or change. `None` when it can be saved.
    pub read_only: Option<String>,
}

impl Document {
    /// Reads an OTB, and the item names from `items.xml` in the same folder
    /// if there is one.
    pub fn open(path: &Path) -> Result<Document> {
        let bytes = std::fs::read(path)?;
        let (mut list, unsupported) = otb::read_checked(&bytes)?;
        let read_only = (!unsupported.is_empty())
            .then(|| format!("saving would lose or change data: {unsupported}"));

        let xml_path = path.with_file_name("items.xml");
        let xml_names = if xml_path.is_file() {
            let names = items_xml::read_names(&xml_path)?;
            let mut count = 0;
            for item in &mut list.items {
                if let Some(name) = names.get(&item.id) {
                    item.name_xml = Some(name.clone());
                    count += 1;
                }
            }
            Some(count)
        } else {
            None
        };

        Ok(Document {
            path: path.to_path_buf(),
            list,
            dirty: false,
            xml_names,
            read_only,
        })
    }

    /// Uses the client for this document if it belongs to the OTB's
    /// version. Returns whether it does. The C# editor refuses to open an
    /// OTB without the matching client; this editor opens it and leaves out
    /// sprites and the comparison with the client.
    pub fn attach_client(&mut self, client: Option<&Client>) -> bool {
        match client {
            Some(c) if client_matches(c, &self.list) => {
                self.list.client_version = c.info.version;
                true
            }
            _ => {
                self.list.client_version = 0;
                false
            }
        }
    }

    pub fn save(&mut self) -> Result<()> {
        let path = self.path.clone();
        self.save_as(&path)
    }

    /// Refuses to write a read-only document, to any path.
    pub fn save_as(&mut self, path: &Path) -> Result<()> {
        if let Some(reason) = &self.read_only {
            return Err(Error::Format(format!("the file is read-only: {reason}")));
        }
        write_file(path, &otb::write(&self.list))?;
        self.path = path.to_path_buf();
        self.dirty = false;
        Ok(())
    }

    /// Adds an empty item after the highest id. Port of
    /// `MainForm.AddNewItem` and `CreateItem`. Returns its index.
    pub fn new_item(&mut self) -> usize {
        let mut item = ServerItem::new(self.next_id());
        item.client_id = MIN_ITEM_ID;
        item.custom_created = true;
        self.list.items.push(item);
        self.dirty = true;
        self.list.items.len() - 1
    }

    /// Adds a copy of an item after the highest id. Port of
    /// `MainForm.DuplicateItem`. Returns the new item's index.
    pub fn duplicate_item(&mut self, index: usize) -> Option<usize> {
        let mut copy = self.list.items.get(index)?.clone();
        copy.id = self.next_id();
        self.list.items.push(copy);
        self.dirty = true;
        Some(self.list.items.len() - 1)
    }

    fn next_id(&self) -> u16 {
        self.list.max_id().saturating_add(1)
    }

    /// The indexes of the items to list. Like the C# editor, either the
    /// deprecated items or all other items are listed. The filter matches
    /// the start of the server id or any part of the name, without regard
    /// to case.
    pub fn visible_items(&self, filter: &str, deprecated: bool) -> Vec<usize> {
        let filter = filter.trim().to_lowercase();
        self.list
            .items
            .iter()
            .enumerate()
            .filter(|(_, item)| (item.attrs.item_type == ItemType::Deprecated) == deprecated)
            .filter(|(_, item)| filter.is_empty() || item_matches(item, &filter))
            .map(|(index, _)| index)
            .collect()
    }
}

fn item_matches(item: &ServerItem, filter: &str) -> bool {
    if item.id.to_string().starts_with(filter) {
        return true;
    }
    let contains = |name: &str| name.to_lowercase().contains(filter);
    item.name_xml.as_deref().is_some_and(contains) || contains(&item.attrs.name)
}

/// Whether a client belongs to an OTB: its OTB version is the OTB's minor
/// version.
pub fn client_matches(client: &Client, list: &ItemList) -> bool {
    client.info.otb_version == list.minor_version
}

/// Whether the item's stored sprite hash matches the client's. `None` when
/// there is no client item to compare with, or for an item created in the
/// editor, as in `MainForm.EditItem`.
pub fn sprite_matches(item: &ServerItem, client: &Client) -> Option<bool> {
    if item.custom_created {
        return None;
    }
    let hash = client.sprite_hash(item.client_id)?;
    Some(item.sprite_hash == hash)
}

/// Writes to a temporary file next to the target, then renames it, so a
/// failed write does not leave a half-written OTB.
fn write_file(path: &Path, bytes: &[u8]) -> Result<()> {
    let name = path
        .file_name()
        .map(|n| n.to_string_lossy().into_owned())
        .unwrap_or_else(|| "items.otb".into());
    let tmp = path.with_file_name(format!(".{name}.tmp"));
    std::fs::write(&tmp, bytes)?;
    if let Err(error) = std::fs::rename(&tmp, path) {
        let _ = std::fs::remove_file(&tmp);
        return Err(error.into());
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn repo_items_dir() -> PathBuf {
        Path::new(env!("CARGO_MANIFEST_DIR")).join("../../gameserver/data/items")
    }

    /// A copy of the Violet items.otb and items.xml in a fresh folder.
    fn copy_of_violet() -> (PathBuf, PathBuf) {
        let dir = std::env::temp_dir().join(format!(
            "itemeditor-test-{}-{}",
            std::process::id(),
            std::time::SystemTime::now()
                .duration_since(std::time::UNIX_EPOCH)
                .unwrap()
                .as_nanos()
        ));
        std::fs::create_dir_all(&dir).unwrap();
        for name in ["items.otb", "items.xml"] {
            std::fs::copy(repo_items_dir().join(name), dir.join(name)).unwrap();
        }
        (dir.join("items.otb"), dir)
    }

    #[test]
    fn opens_the_violet_otb_with_names() {
        let doc = Document::open(&repo_items_dir().join("items.otb")).unwrap();
        assert!(doc.xml_names.unwrap() > 0);
        let void = doc.list.get(100).unwrap();
        assert_eq!(void.label(), "100 - void");
        assert!(!doc.dirty);
    }

    #[test]
    fn filter_by_id_and_name() {
        let doc = Document::open(&repo_items_dir().join("items.otb")).unwrap();
        let by_id = doc.visible_items("100", false);
        assert!(
            by_id
                .iter()
                .all(|&i| doc.list.items[i].id.to_string().starts_with("100"))
        );
        assert!(!by_id.is_empty());

        let by_name = doc.visible_items("VOID", false);
        assert!(by_name.iter().any(|&i| doc.list.items[i].id == 100));

        let all = doc.visible_items("", false);
        let deprecated = doc.visible_items("", true);
        assert_eq!(all.len() + deprecated.len(), doc.list.items.len());
    }

    #[test]
    fn new_and_duplicated_items_get_the_next_ids() {
        let mut doc = Document::open(&repo_items_dir().join("items.otb")).unwrap();
        let max = doc.list.max_id();

        let new = doc.new_item();
        let item = &doc.list.items[new];
        assert_eq!(item.id, max + 1);
        assert_eq!(item.client_id, 100);
        assert!(item.custom_created);
        assert!(doc.dirty);

        let source = doc.list.items.iter().position(|i| i.id == 100).unwrap();
        let copy = doc.duplicate_item(source).unwrap();
        assert_eq!(doc.list.items[copy].id, max + 2);
        assert_eq!(doc.list.items[copy].attrs, doc.list.items[source].attrs);
        assert_eq!(
            doc.list.items[copy].client_id,
            doc.list.items[source].client_id
        );
    }

    #[test]
    fn save_writes_the_edit_and_nothing_else() {
        let (path, dir) = copy_of_violet();
        let original = std::fs::read(&path).unwrap();

        let mut doc = Document::open(&path).unwrap();
        doc.save().unwrap();
        assert_eq!(std::fs::read(&path).unwrap(), original);

        let index = doc.list.items.iter().position(|i| i.id == 100).unwrap();
        doc.list.items[index].attrs.name = "edited".into();
        doc.dirty = true;
        doc.save().unwrap();
        assert!(!doc.dirty);

        let reread = Document::open(&path).unwrap();
        assert_eq!(reread.list.get(100).unwrap().attrs.name, "edited");
        assert_eq!(reread.list.items.len(), doc.list.items.len());

        let other = dir.join("copy.otb");
        doc.save_as(&other).unwrap();
        assert_eq!(doc.path, other);
        assert_eq!(
            std::fs::read(&other).unwrap(),
            std::fs::read(&path).unwrap()
        );

        std::fs::remove_dir_all(dir).unwrap();
    }

    #[test]
    fn an_otb_that_saving_would_change_is_read_only() {
        let violet = Document::open(&repo_items_dir().join("items.otb")).unwrap();
        assert_eq!(violet.read_only, None);

        let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../mapeditor/data/740/items.otb");
        let mut doc = Document::open(&path).unwrap();
        assert!(doc.read_only.is_some());

        let (_, dir) = copy_of_violet();
        let target = dir.join("740.otb");
        assert!(doc.save_as(&target).is_err());
        assert!(!target.exists());
        assert_eq!(doc.path, path);
        std::fs::remove_dir_all(dir).unwrap();
    }
}
