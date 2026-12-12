//! Item attributes shared by server items (from the OTB) and client items
//! (from the dat). Port of `PluginInterface/Item.cs` and
//! `OTLib/Server/Items/ServerItem.cs`.

/// The item type the editor works with. Port of `ServerItemType`.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Hash)]
pub enum ItemType {
    #[default]
    None,
    Ground,
    Container,
    Fluid,
    Splash,
    Deprecated,
}

impl ItemType {
    pub const ALL: [ItemType; 6] = [
        ItemType::None,
        ItemType::Ground,
        ItemType::Container,
        ItemType::Fluid,
        ItemType::Splash,
        ItemType::Deprecated,
    ];

    pub fn name(self) -> &'static str {
        match self {
            ItemType::None => "None",
            ItemType::Ground => "Ground",
            ItemType::Container => "Container",
            ItemType::Fluid => "Fluid",
            ItemType::Splash => "Splash",
            ItemType::Deprecated => "Deprecated",
        }
    }
}

/// Port of `TileStackOrder`.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Hash)]
pub enum StackOrder {
    #[default]
    None,
    Border,
    Bottom,
    Top,
}

impl StackOrder {
    pub const ALL: [StackOrder; 4] = [
        StackOrder::None,
        StackOrder::Border,
        StackOrder::Bottom,
        StackOrder::Top,
    ];

    pub fn name(self) -> &'static str {
        match self {
            StackOrder::None => "None",
            StackOrder::Border => "Border",
            StackOrder::Bottom => "Bottom",
            StackOrder::Top => "Top",
        }
    }

    pub fn from_u8(value: u8) -> StackOrder {
        match value {
            1 => StackOrder::Border,
            2 => StackOrder::Bottom,
            3 => StackOrder::Top,
            _ => StackOrder::None,
        }
    }

    pub fn to_u8(self) -> u8 {
        match self {
            StackOrder::None => 0,
            StackOrder::Border => 1,
            StackOrder::Bottom => 2,
            StackOrder::Top => 3,
        }
    }
}

/// The attributes of an item. Port of the C# `Item` base class.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ItemAttributes {
    pub item_type: ItemType,
    pub has_stack_order: bool,
    pub stack_order: StackOrder,
    pub unpassable: bool,
    pub block_missiles: bool,
    pub block_pathfinder: bool,
    pub has_elevation: bool,
    pub force_use: bool,
    pub multi_use: bool,
    pub pickupable: bool,
    pub movable: bool,
    pub stackable: bool,
    pub readable: bool,
    pub rotatable: bool,
    pub hangable: bool,
    pub hook_south: bool,
    pub hook_east: bool,
    pub has_charges: bool,
    pub ignore_look: bool,
    pub full_ground: bool,
    pub allow_distance_read: bool,
    pub is_animation: bool,
    pub ground_speed: u16,
    pub light_level: u16,
    pub light_color: u16,
    pub max_read_chars: u16,
    pub max_read_write_chars: u16,
    pub minimap_color: u16,
    pub trade_as: u16,
    pub name: String,
}

impl Default for ItemAttributes {
    /// As in the C# `Item` constructor, a new item is movable.
    fn default() -> Self {
        ItemAttributes {
            item_type: ItemType::None,
            has_stack_order: false,
            stack_order: StackOrder::None,
            unpassable: false,
            block_missiles: false,
            block_pathfinder: false,
            has_elevation: false,
            force_use: false,
            multi_use: false,
            pickupable: false,
            movable: true,
            stackable: false,
            readable: false,
            rotatable: false,
            hangable: false,
            hook_south: false,
            hook_east: false,
            has_charges: false,
            ignore_look: false,
            full_ground: false,
            allow_distance_read: false,
            is_animation: false,
            ground_speed: 0,
            light_level: 0,
            light_color: 0,
            max_read_chars: 0,
            max_read_write_chars: 0,
            minimap_color: 0,
            trade_as: 0,
            name: String::new(),
        }
    }
}

impl ItemAttributes {
    /// Port of `Item.Equals(Item)`, which the C# editor uses to compare a
    /// server item with its client item. Like the C# code, it does not
    /// compare `has_stack_order`, `has_charges` and `allow_distance_read`.
    pub fn matches(&self, other: &ItemAttributes) -> bool {
        self.item_type == other.item_type
            && self.stack_order == other.stack_order
            && self.unpassable == other.unpassable
            && self.block_missiles == other.block_missiles
            && self.block_pathfinder == other.block_pathfinder
            && self.has_elevation == other.has_elevation
            && self.force_use == other.force_use
            && self.multi_use == other.multi_use
            && self.pickupable == other.pickupable
            && self.movable == other.movable
            && self.stackable == other.stackable
            && self.readable == other.readable
            && self.rotatable == other.rotatable
            && self.hangable == other.hangable
            && self.hook_south == other.hook_south
            && self.hook_east == other.hook_east
            && self.ignore_look == other.ignore_look
            && self.full_ground == other.full_ground
            && self.is_animation == other.is_animation
            && self.ground_speed == other.ground_speed
            && self.light_level == other.light_level
            && self.light_color == other.light_color
            && self.max_read_chars == other.max_read_chars
            && self.max_read_write_chars == other.max_read_write_chars
            && self.minimap_color == other.minimap_color
            && self.trade_as == other.trade_as
            && self.name == other.name
    }
}

/// An item in `items.otb`. Port of `ServerItem`.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ServerItem {
    pub id: u16,
    pub client_id: u16,
    pub attrs: ItemAttributes,
    /// MD5 hash of the item's sprite, as stored in the OTB. Empty for a
    /// deprecated item without a hash.
    pub sprite_hash: Vec<u8>,
    /// Name from `items.xml`. Not stored in the OTB.
    pub name_xml: Option<String>,
    /// Created in the editor without a client item to copy from.
    pub custom_created: bool,
}

impl ServerItem {
    pub fn new(id: u16) -> Self {
        ServerItem {
            id,
            client_id: 0,
            attrs: ItemAttributes::default(),
            sprite_hash: vec![0; 16],
            name_xml: None,
            custom_created: false,
        }
    }

    /// The text shown in the item list. Port of `ServerItem.ToString`.
    pub fn label(&self) -> String {
        match &self.name_xml {
            Some(name) if !name.is_empty() => format!("{} - {}", self.id, name),
            _ if !self.attrs.name.is_empty() => format!("{} - {}", self.id, self.attrs.name),
            _ => self.id.to_string(),
        }
    }
}
