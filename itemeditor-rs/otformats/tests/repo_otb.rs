//! Reads and writes every items.otb in the repository.

use std::path::{Path, PathBuf};

use otformats::item::StackOrder;
use otformats::otb;

fn repo_root() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .join("../..")
        .canonicalize()
        .unwrap()
}

fn otb_files() -> Vec<PathBuf> {
    let root = repo_root();
    let mut files = vec![root.join("gameserver/data/items/items.otb")];
    for entry in std::fs::read_dir(root.join("mapeditor/data")).unwrap() {
        let path = entry.unwrap().path().join("items.otb");
        if path.is_file() {
            files.push(path);
        }
    }
    files.sort();
    assert!(files.len() > 1, "no items.otb files found");
    files
}

/// Writing keeps everything the editor reads, with one exception it shares
/// with the C# writer: the stack-order flag is written only for items with a
/// stack order. Some old files (740, 760) set the flag without one.
///
/// What the editor does not read is not kept either, as in the C# editor:
/// the format-1 files (740, 760) and the 8.10 file use item groups, flags
/// and attributes it does not know. `otb::read_checked` reports these, and
/// the editor opens such files read-only. Format-3 files also come back with
/// other bytes when the tool that wrote them put the name before "trade as",
/// or wrote the light attribute twice. That changes no value.
#[test]
fn every_repo_otb_reads_and_writes_back_the_same_items() {
    for path in otb_files() {
        let bytes = std::fs::read(&path).unwrap();
        let mut list = otb::read(&bytes).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
        assert!(!list.items.is_empty(), "{}: no items", path.display());

        let written = otb::write(&list);
        let read_back = otb::read(&written).unwrap();

        for item in &mut list.items {
            item.attrs.has_stack_order = item.attrs.stack_order != StackOrder::None;
        }
        assert_eq!(read_back.items.len(), list.items.len());
        for (after, before) in read_back.items.iter().zip(&list.items) {
            assert_eq!(
                after,
                before,
                "{}: item differs after a write",
                path.display()
            );
        }
        assert_eq!(
            read_back,
            list,
            "{}: header differs after a write",
            path.display()
        );

        // Writing what was read again gives the same bytes.
        assert_eq!(
            otb::write(&read_back),
            written,
            "{}: second write differs",
            path.display()
        );
    }
}

#[test]
fn violet_items_xml_names_the_otb_items() {
    let dir = repo_root().join("gameserver/data/items");
    let names = otformats::items_xml::read_names(&dir.join("items.xml")).unwrap();
    assert_eq!(names.get(&100).map(String::as_str), Some("void"));
    let list = otb::read(&std::fs::read(dir.join("items.otb")).unwrap()).unwrap();
    let named = list
        .items
        .iter()
        .filter(|i| names.contains_key(&i.id))
        .count();
    assert!(
        named * 2 > list.items.len(),
        "only {named} items have a name"
    );
}

#[test]
fn lossy_repo_otbs_are_reported() {
    for path in otb_files() {
        let (_, unsupported) = otb::read_checked(&std::fs::read(&path).unwrap()).unwrap();
        println!("{}: {unsupported}", path.display());
        let violet = path.ends_with("gameserver/data/items/items.otb");
        let old = ["740", "760", "810"]
            .iter()
            .any(|v| path.ends_with(format!("{v}/items.otb")));
        if violet {
            assert!(unsupported.is_empty(), "{}: {unsupported}", path.display());
        }
        if old {
            assert!(
                !unsupported.is_empty(),
                "{}: nothing reported",
                path.display()
            );
        }
    }
}

#[test]
fn violet_otb_is_written_back_byte_for_byte() {
    let path = repo_root().join("gameserver/data/items/items.otb");
    let bytes = std::fs::read(&path).unwrap();
    let list = otb::read(&bytes).unwrap();
    assert_eq!(list.major_version, 2);
    assert_eq!(list.minor_version, 7);
    assert_eq!(list.description_text(), "OTB 2.7.2-8.0");
    assert!(
        otb::write(&list) == bytes,
        "the Violet items.otb changes when written back"
    );
}
