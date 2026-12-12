//! Reading and writing `items.otb`. Port of `OTLib/OTB/OtbReader.cs` and
//! `OtbWriter.cs`.

use std::collections::BTreeSet;

use crate::item::{ItemType, ServerItem, StackOrder};
use crate::node::{self, Node};
use crate::reader::Reader;
use crate::{Error, Result};

const ROOT_ATTR_VERSION: u8 = 0x01;
const VERSION_DATA_LEN: u16 = 140; // 4 + 4 + 4 + 128
const DESCRIPTION_LEN: usize = 128;

/// The lowest server id. Port of `ServerItemList.MinId`.
pub const MIN_ITEM_ID: u16 = 100;

/// Item group, the type byte of an item node. Port of `ServerItemGroup`.
mod group {
    pub const NONE: u8 = 0;
    pub const GROUND: u8 = 1;
    pub const CONTAINER: u8 = 2;
    pub const SPLASH: u8 = 11;
    pub const FLUID: u8 = 12;
    pub const DEPRECATED: u8 = 14;
}

/// Item flag bits. Port of `ServerItemFlag`.
pub mod flag {
    pub const UNPASSABLE: u32 = 1 << 0;
    pub const BLOCK_MISSILES: u32 = 1 << 1;
    pub const BLOCK_PATHFINDER: u32 = 1 << 2;
    pub const HAS_ELEVATION: u32 = 1 << 3;
    pub const MULTI_USE: u32 = 1 << 4;
    pub const PICKUPABLE: u32 = 1 << 5;
    pub const MOVABLE: u32 = 1 << 6;
    pub const STACKABLE: u32 = 1 << 7;
    pub const FLOOR_CHANGE_DOWN: u32 = 1 << 8;
    pub const FLOOR_CHANGE_NORTH: u32 = 1 << 9;
    pub const FLOOR_CHANGE_EAST: u32 = 1 << 10;
    pub const FLOOR_CHANGE_SOUTH: u32 = 1 << 11;
    pub const FLOOR_CHANGE_WEST: u32 = 1 << 12;
    pub const STACK_ORDER: u32 = 1 << 13;
    pub const READABLE: u32 = 1 << 14;
    pub const ROTATABLE: u32 = 1 << 15;
    pub const HANGABLE: u32 = 1 << 16;
    pub const HOOK_SOUTH: u32 = 1 << 17;
    pub const HOOK_EAST: u32 = 1 << 18;
    pub const CAN_NOT_DECAY: u32 = 1 << 19;
    pub const ALLOW_DISTANCE_READ: u32 = 1 << 20;
    pub const UNUSED: u32 = 1 << 21;
    pub const CLIENT_CHARGES: u32 = 1 << 22;
    pub const IGNORE_LOOK: u32 = 1 << 23;
    pub const IS_ANIMATION: u32 = 1 << 24;
    pub const FULL_GROUND: u32 = 1 << 25;
    pub const FORCE_USE: u32 = 1 << 26;
}

/// Item attribute ids. Port of `ServerItemAttribute`.
mod attr {
    pub const SERVER_ID: u8 = 0x10;
    pub const CLIENT_ID: u8 = 0x11;
    pub const NAME: u8 = 0x12;
    pub const GROUND_SPEED: u8 = 0x14;
    pub const SPRITE_HASH: u8 = 0x20;
    pub const MINIMAP_COLOR: u8 = 0x21;
    pub const MAX_READ_WRITE_CHARS: u8 = 0x22;
    pub const MAX_READ_CHARS: u8 = 0x23;
    pub const LIGHT: u8 = 0x2A;
    pub const STACK_ORDER: u8 = 0x2B;
    pub const TRADE_AS: u8 = 0x2D;
}

/// The contents of an `items.otb`. Port of `ServerItemList`.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct ItemList {
    /// File format version.
    pub major_version: u32,
    /// The client's OTB version, for example 7 for client 8.00.
    pub minor_version: u32,
    pub build_number: u32,
    /// The loaded client's version, for example 800. 0 when no client is
    /// loaded.
    pub client_version: u32,
    /// The 128-byte description string from the file, such as
    /// `OTB 2.7.2-8.0`, with its zero padding.
    pub description: Vec<u8>,
    pub items: Vec<ServerItem>,
}

impl ItemList {
    /// The highest server id, at least 100. Port of `ServerItemList.MaxId`.
    pub fn max_id(&self) -> u16 {
        self.items
            .iter()
            .map(|item| item.id)
            .fold(MIN_ITEM_ID, u16::max)
    }

    pub fn get(&self, id: u16) -> Option<&ServerItem> {
        self.items.iter().find(|item| item.id == id)
    }

    /// The description written to the file. The C# editor always writes
    /// `OTB major.minor.build-client`, built from the loaded client. When no
    /// client is loaded, this keeps the description that was read instead.
    pub fn description_to_write(&self) -> [u8; DESCRIPTION_LEN] {
        let mut out = [0u8; DESCRIPTION_LEN];
        if self.client_version != 0 {
            let text = format!(
                "OTB {}.{}.{}-{}.{}",
                self.major_version,
                self.minor_version,
                self.build_number,
                self.client_version / 100,
                self.client_version % 100
            );
            let bytes = text.as_bytes();
            let len = bytes.len().min(DESCRIPTION_LEN);
            out[..len].copy_from_slice(&bytes[..len]);
        } else {
            let len = self.description.len().min(DESCRIPTION_LEN);
            out[..len].copy_from_slice(&self.description[..len]);
        }
        out
    }

    /// The description as text, without the zero padding.
    pub fn description_text(&self) -> String {
        let end = self
            .description
            .iter()
            .position(|&b| b == 0)
            .unwrap_or(self.description.len());
        String::from_utf8_lossy(&self.description[..end]).into_owned()
    }
}

/// Flags that `read_item` keeps. `write_item` writes the same ones, except
/// that it sets `STACK_ORDER` from the stack order.
const KNOWN_FLAGS: u32 = flag::UNPASSABLE
    | flag::BLOCK_MISSILES
    | flag::BLOCK_PATHFINDER
    | flag::HAS_ELEVATION
    | flag::FORCE_USE
    | flag::MULTI_USE
    | flag::PICKUPABLE
    | flag::MOVABLE
    | flag::STACKABLE
    | flag::STACK_ORDER
    | flag::READABLE
    | flag::ROTATABLE
    | flag::HANGABLE
    | flag::HOOK_SOUTH
    | flag::HOOK_EAST
    | flag::ALLOW_DISTANCE_READ
    | flag::CLIENT_CHARGES
    | flag::IGNORE_LOOK
    | flag::FULL_GROUND
    | flag::IS_ANIMATION;

/// What an OTB holds that `write` would not write back as it was read.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Unsupported {
    /// Item groups that are read as `None`.
    pub groups: BTreeSet<u8>,
    /// Flag bits that are not read.
    pub flags: u32,
    /// Attribute ids that are not read.
    pub attrs: BTreeSet<u8>,
    /// Known attribute ids with a length other than the expected one.
    pub odd_lengths: BTreeSet<u8>,
    /// Number of names that are not valid UTF-8.
    pub bad_names: usize,
    /// Number of items that come back different after a write and a read.
    pub changed_items: usize,
    /// Root attribute ids other than the version header, which are not read.
    pub root_attrs: BTreeSet<u8>,
    /// Nonzero root flags, which are not read.
    pub root_flags: u32,
    /// Number of items that have child nodes, which are not read.
    pub items_with_children: usize,
}

impl Unsupported {
    pub fn is_empty(&self) -> bool {
        *self == Unsupported::default()
    }
}

impl std::fmt::Display for Unsupported {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let hex = |ids: &BTreeSet<u8>| {
            ids.iter()
                .map(|id| format!("0x{id:02X}"))
                .collect::<Vec<_>>()
                .join(", ")
        };
        let mut parts = Vec::new();
        if !self.groups.is_empty() {
            parts.push(format!("unknown item groups {}", hex(&self.groups)));
        }
        if self.flags != 0 {
            parts.push(format!("unknown flags 0x{:08X}", self.flags));
        }
        if !self.attrs.is_empty() {
            parts.push(format!("unknown attributes {}", hex(&self.attrs)));
        }
        if !self.odd_lengths.is_empty() {
            parts.push(format!(
                "attributes {} with an unexpected length",
                hex(&self.odd_lengths)
            ));
        }
        if self.bad_names > 0 {
            parts.push(format!("{} names that are not UTF-8", self.bad_names));
        }
        if self.changed_items > 0 {
            parts.push(format!(
                "{} items that change when written back",
                self.changed_items
            ));
        }
        if !self.root_attrs.is_empty() {
            parts.push(format!("unknown root attributes {}", hex(&self.root_attrs)));
        }
        if self.root_flags != 0 {
            parts.push(format!("unknown root flags 0x{:08X}", self.root_flags));
        }
        if self.items_with_children > 0 {
            parts.push(format!(
                "{} items with child nodes",
                self.items_with_children
            ));
        }
        write!(f, "{}", parts.join("; "))
    }
}

/// Reads an OTB and reports what `write` would lose or change.
pub fn read_checked(bytes: &[u8]) -> Result<(ItemList, Unsupported)> {
    let mut unsupported = Unsupported::default();
    let list = read_with(bytes, Some(&mut unsupported))?;
    unsupported.changed_items = match read(&write(&list)) {
        Ok(read_back) => list
            .items
            .iter()
            .zip(&read_back.items)
            .filter(|(before, after)| before != after)
            .count(),
        // The written bytes do not read back: treat every item as changed.
        Err(_) => list.items.len().max(1),
    };
    Ok((list, unsupported))
}

pub fn read(bytes: &[u8]) -> Result<ItemList> {
    read_with(bytes, None)
}

fn read_with(bytes: &[u8], mut unsupported: Option<&mut Unsupported>) -> Result<ItemList> {
    let (_identifier, root) = node::parse(bytes)?;
    let mut list = ItemList::default();

    let mut r = Reader::new(&root.data);
    let root_flags = r.u32()?; // unused
    if let Some(u) = unsupported.as_deref_mut() {
        u.root_flags = root_flags;
    }

    while !r.is_empty() {
        let id = r.u8()?;
        let len = r.u16()?;
        let mut value = Reader::new(r.take(len as usize)?);
        if id != ROOT_ATTR_VERSION
            && let Some(u) = unsupported.as_deref_mut()
        {
            u.root_attrs.insert(id);
        }
        if id == ROOT_ATTR_VERSION {
            if len != VERSION_DATA_LEN {
                return Err(Error::Format(format!(
                    "the version header is {len} bytes, expected {VERSION_DATA_LEN}"
                )));
            }
            list.major_version = value.u32()?;
            list.minor_version = value.u32()?;
            list.build_number = value.u32()?;
            list.description = value.take(DESCRIPTION_LEN)?.to_vec();
        }
    }

    for child in &root.children {
        list.items
            .push(read_item(child, unsupported.as_deref_mut())?);
    }
    Ok(list)
}

/// The length the writer gives a known attribute. `None` for any length.
fn expected_len(id: u8) -> Option<usize> {
    match id {
        attr::NAME => None,
        // The writer copies any sprite hash length back unchanged.
        attr::SPRITE_HASH => None,
        attr::LIGHT => Some(4),
        attr::STACK_ORDER => Some(1),
        _ => Some(2),
    }
}

fn read_item(node: &Node, mut unsupported: Option<&mut Unsupported>) -> Result<ServerItem> {
    let mut item = ServerItem::new(0);
    item.sprite_hash.clear();

    // Like the C# reader, groups other than these (weapon, armor, door and
    // so on) become `None`.
    item.attrs.item_type = match node.kind {
        group::GROUND => ItemType::Ground,
        group::CONTAINER => ItemType::Container,
        group::SPLASH => ItemType::Splash,
        group::FLUID => ItemType::Fluid,
        group::DEPRECATED => ItemType::Deprecated,
        _ => ItemType::None,
    };

    let mut r = Reader::new(&node.data);
    let flags = r.u32()?;

    if let Some(u) = unsupported.as_deref_mut() {
        if item.attrs.item_type == ItemType::None && node.kind != group::NONE {
            u.groups.insert(node.kind);
        }
        u.flags |= flags & !KNOWN_FLAGS;
        if !node.children.is_empty() {
            u.items_with_children += 1;
        }
    }

    let a = &mut item.attrs;
    let has = |bit: u32| flags & bit != 0;
    a.unpassable = has(flag::UNPASSABLE);
    a.block_missiles = has(flag::BLOCK_MISSILES);
    a.block_pathfinder = has(flag::BLOCK_PATHFINDER);
    a.has_elevation = has(flag::HAS_ELEVATION);
    a.force_use = has(flag::FORCE_USE);
    a.multi_use = has(flag::MULTI_USE);
    a.pickupable = has(flag::PICKUPABLE);
    a.movable = has(flag::MOVABLE);
    a.stackable = has(flag::STACKABLE);
    a.has_stack_order = has(flag::STACK_ORDER);
    a.readable = has(flag::READABLE);
    a.rotatable = has(flag::ROTATABLE);
    a.hangable = has(flag::HANGABLE);
    a.hook_south = has(flag::HOOK_SOUTH);
    a.hook_east = has(flag::HOOK_EAST);
    a.allow_distance_read = has(flag::ALLOW_DISTANCE_READ);
    a.has_charges = has(flag::CLIENT_CHARGES);
    a.ignore_look = has(flag::IGNORE_LOOK);
    a.full_ground = has(flag::FULL_GROUND);
    a.is_animation = has(flag::IS_ANIMATION);

    // The C# reader reads a fixed size for each known attribute and ignores
    // the stored length. This reads exactly the stored length, which gives
    // the same result for well-formed files. Unknown attributes are skipped,
    // as in the C# reader.
    while !r.is_empty() {
        let id = r.u8()?;
        let len = r.u16()? as usize;
        let data = r.take(len)?;
        let mut value = Reader::new(data);
        if let Some(u) = unsupported.as_deref_mut() {
            match id {
                attr::SERVER_ID
                | attr::CLIENT_ID
                | attr::GROUND_SPEED
                | attr::NAME
                | attr::SPRITE_HASH
                | attr::MINIMAP_COLOR
                | attr::MAX_READ_WRITE_CHARS
                | attr::MAX_READ_CHARS
                | attr::LIGHT
                | attr::STACK_ORDER
                | attr::TRADE_AS => {
                    if expected_len(id).is_some_and(|expected| expected != len) {
                        u.odd_lengths.insert(id);
                    }
                    if id == attr::NAME && std::str::from_utf8(data).is_err() {
                        u.bad_names += 1;
                    }
                }
                _ => {
                    u.attrs.insert(id);
                }
            }
        }
        match id {
            attr::SERVER_ID => item.id = value.u16()?,
            attr::CLIENT_ID => item.client_id = value.u16()?,
            attr::GROUND_SPEED => item.attrs.ground_speed = value.u16()?,
            attr::NAME => item.attrs.name = String::from_utf8_lossy(data).into_owned(),
            attr::SPRITE_HASH => item.sprite_hash = data.to_vec(),
            attr::MINIMAP_COLOR => item.attrs.minimap_color = value.u16()?,
            attr::MAX_READ_WRITE_CHARS => item.attrs.max_read_write_chars = value.u16()?,
            attr::MAX_READ_CHARS => item.attrs.max_read_chars = value.u16()?,
            attr::LIGHT => {
                item.attrs.light_level = value.u16()?;
                item.attrs.light_color = value.u16()?;
            }
            attr::STACK_ORDER => item.attrs.stack_order = StackOrder::from_u8(value.u8()?),
            attr::TRADE_AS => item.attrs.trade_as = value.u16()?,
            _ => {}
        }
    }

    if item.sprite_hash.is_empty() && item.attrs.item_type != ItemType::Deprecated {
        item.sprite_hash = vec![0; 16];
    }
    Ok(item)
}

pub fn write(list: &ItemList) -> Vec<u8> {
    let mut root = Node {
        kind: 0,
        data: Vec::new(),
        children: Vec::with_capacity(list.items.len()),
    };

    root.data.extend_from_slice(&0u32.to_le_bytes()); // flags, unused
    let mut version = Vec::with_capacity(VERSION_DATA_LEN as usize);
    version.extend_from_slice(&list.major_version.to_le_bytes());
    version.extend_from_slice(&list.minor_version.to_le_bytes());
    version.extend_from_slice(&list.build_number.to_le_bytes());
    version.extend_from_slice(&list.description_to_write());
    push_attr(&mut root.data, ROOT_ATTR_VERSION, &version);

    for item in &list.items {
        root.children.push(write_item(item));
    }

    node::write(0, &root)
}

fn push_attr(data: &mut Vec<u8>, id: u8, value: &[u8]) {
    data.push(id);
    data.extend_from_slice(&(value.len() as u16).to_le_bytes());
    data.extend_from_slice(value);
}

fn write_item(item: &ServerItem) -> Node {
    let a = &item.attrs;
    let kind = match a.item_type {
        ItemType::Container => group::CONTAINER,
        ItemType::Fluid => group::FLUID,
        ItemType::Ground => group::GROUND,
        ItemType::Splash => group::SPLASH,
        ItemType::Deprecated => group::DEPRECATED,
        ItemType::None => group::NONE,
    };

    let mut flags = 0u32;
    let mut set = |on: bool, bit: u32| {
        if on {
            flags |= bit;
        }
    };
    set(a.unpassable, flag::UNPASSABLE);
    set(a.block_missiles, flag::BLOCK_MISSILES);
    set(a.block_pathfinder, flag::BLOCK_PATHFINDER);
    set(a.has_elevation, flag::HAS_ELEVATION);
    set(a.force_use, flag::FORCE_USE);
    set(a.multi_use, flag::MULTI_USE);
    set(a.pickupable, flag::PICKUPABLE);
    set(a.movable, flag::MOVABLE);
    set(a.stackable, flag::STACKABLE);
    // The C# writer sets this flag from the stack order, not from
    // `has_stack_order`.
    set(a.stack_order != StackOrder::None, flag::STACK_ORDER);
    set(a.readable, flag::READABLE);
    set(a.rotatable, flag::ROTATABLE);
    set(a.hangable, flag::HANGABLE);
    set(a.hook_south, flag::HOOK_SOUTH);
    set(a.hook_east, flag::HOOK_EAST);
    set(a.has_charges, flag::CLIENT_CHARGES);
    set(a.ignore_look, flag::IGNORE_LOOK);
    set(a.allow_distance_read, flag::ALLOW_DISTANCE_READ);
    set(a.is_animation, flag::IS_ANIMATION);
    set(a.full_ground, flag::FULL_GROUND);

    let mut data = Vec::new();
    data.extend_from_slice(&flags.to_le_bytes());

    // Same attributes, in the same order, as the C# writer.
    push_attr(&mut data, attr::SERVER_ID, &item.id.to_le_bytes());
    if a.item_type != ItemType::Deprecated {
        push_attr(&mut data, attr::CLIENT_ID, &item.client_id.to_le_bytes());
        if item.sprite_hash.is_empty() {
            push_attr(&mut data, attr::SPRITE_HASH, &[0; 16]);
        } else {
            push_attr(&mut data, attr::SPRITE_HASH, &item.sprite_hash);
        }
        if a.minimap_color != 0 {
            push_attr(
                &mut data,
                attr::MINIMAP_COLOR,
                &a.minimap_color.to_le_bytes(),
            );
        }
        if a.max_read_write_chars != 0 {
            push_attr(
                &mut data,
                attr::MAX_READ_WRITE_CHARS,
                &a.max_read_write_chars.to_le_bytes(),
            );
        }
        if a.max_read_chars != 0 {
            push_attr(
                &mut data,
                attr::MAX_READ_CHARS,
                &a.max_read_chars.to_le_bytes(),
            );
        }
        if a.light_level != 0 || a.light_color != 0 {
            let mut light = Vec::with_capacity(4);
            light.extend_from_slice(&a.light_level.to_le_bytes());
            light.extend_from_slice(&a.light_color.to_le_bytes());
            push_attr(&mut data, attr::LIGHT, &light);
        }
        if a.item_type == ItemType::Ground {
            push_attr(&mut data, attr::GROUND_SPEED, &a.ground_speed.to_le_bytes());
        }
        if a.stack_order != StackOrder::None {
            push_attr(&mut data, attr::STACK_ORDER, &[a.stack_order.to_u8()]);
        }
        if a.trade_as != 0 {
            push_attr(&mut data, attr::TRADE_AS, &a.trade_as.to_le_bytes());
        }
        if !a.name.is_empty() {
            push_attr(&mut data, attr::NAME, a.name.as_bytes());
        }
    }

    Node {
        kind,
        data,
        children: Vec::new(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample() -> ItemList {
        let mut ground = ServerItem::new(100);
        ground.client_id = 100;
        ground.attrs.item_type = ItemType::Ground;
        ground.attrs.ground_speed = 150;
        ground.sprite_hash = (0..16).collect();

        let mut torch = ServerItem::new(101);
        torch.client_id = 0xFEFF; // needs escaping
        torch.attrs.light_level = 7;
        torch.attrs.light_color = 206;
        torch.attrs.stack_order = StackOrder::Top;
        torch.attrs.has_stack_order = true;
        torch.attrs.name = "torch \u{e9}".into();
        torch.attrs.pickupable = true;

        let mut old = ServerItem::new(102);
        old.attrs.item_type = ItemType::Deprecated;
        old.sprite_hash.clear();

        ItemList {
            major_version: 2,
            minor_version: 7,
            build_number: 2,
            client_version: 0,
            description: b"OTB 2.7.2-8.0".iter().copied().chain([0; 115]).collect(),
            items: vec![ground, torch, old],
        }
    }

    #[test]
    fn write_then_read_gives_the_same_items() {
        let list = sample();
        let read_back = read(&write(&list)).unwrap();
        assert_eq!(read_back, list);
    }

    #[test]
    fn description_is_rebuilt_from_the_client_version() {
        let mut list = sample();
        list.client_version = 800;
        let read_back = read(&write(&list)).unwrap();
        assert_eq!(read_back.description_text(), "OTB 2.7.2-8.0");
    }

    #[test]
    fn written_file_has_nothing_unsupported() {
        let (_, unsupported) = read_checked(&write(&sample())).unwrap();
        assert!(unsupported.is_empty(), "{unsupported}");
    }

    #[test]
    fn unsupported_data_is_reported() {
        let mut root = Node::default();
        root.data.extend_from_slice(&0u32.to_le_bytes());
        push_attr(&mut root.data, ROOT_ATTR_VERSION, &[0; 140]);

        let mut item = write_item(&ServerItem::new(100));
        item.kind = 9; // a group the editor does not know
        item.data[..4].copy_from_slice(&flag::FLOOR_CHANGE_DOWN.to_le_bytes());
        push_attr(&mut item.data, 0x13, &[1, 2]); // unknown attribute
        push_attr(&mut item.data, attr::TRADE_AS, &[1, 2, 3]); // odd length
        push_attr(&mut item.data, attr::NAME, b"caf\xE9"); // not UTF-8
        root.children.push(item);

        let (_, u) = read_checked(&node::write(0, &root)).unwrap();
        assert_eq!(u.groups, BTreeSet::from([9]));
        assert_eq!(u.flags, flag::FLOOR_CHANGE_DOWN);
        assert_eq!(u.attrs, BTreeSet::from([0x13]));
        assert_eq!(u.odd_lengths, BTreeSet::from([attr::TRADE_AS]));
        assert_eq!(u.bad_names, 1);
    }

    #[test]
    fn root_data_and_child_nodes_are_reported() {
        let mut root = Node::default();
        root.data.extend_from_slice(&1u32.to_le_bytes());
        push_attr(&mut root.data, ROOT_ATTR_VERSION, &[0; 140]);
        push_attr(&mut root.data, 0x02, &[7]);

        let mut item = write_item(&ServerItem::new(100));
        item.children.push(Node::default());
        root.children.push(item);

        let (_, u) = read_checked(&node::write(0, &root)).unwrap();
        assert_eq!(u.root_flags, 1);
        assert_eq!(u.root_attrs, BTreeSet::from([0x02]));
        assert_eq!(u.items_with_children, 1);
    }

    #[test]
    fn any_sprite_hash_length_is_kept() {
        let mut item = ServerItem::new(100);
        item.sprite_hash = vec![1, 2, 3];
        let mut list = ItemList::default();
        list.items.push(item);
        let (_, u) = read_checked(&write(&list)).unwrap();
        assert!(u.is_empty(), "{u}");
    }

    #[test]
    fn wrong_version_header_size_is_an_error() {
        let mut root = Node::default();
        root.data.extend_from_slice(&0u32.to_le_bytes());
        push_attr(&mut root.data, ROOT_ATTR_VERSION, &[0; 12]);
        let bytes = node::write(0, &root);
        assert!(read(&bytes).is_err());
    }
}
