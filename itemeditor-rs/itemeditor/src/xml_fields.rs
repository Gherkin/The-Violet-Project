//! The `<attribute>` keys of `items.xml` that the game server reads, and
//! how to read and change them in an item. No UI here.
//!
//! The list comes from `ItemParseAttributesMap` in
//! `gameserver/src/items.cpp`. Keys that are not in it are left as they are.

use otformats::items_xml::{XmlAttr, XmlItem};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    /// A checkbox. The server reads the value with pugixml's `as_bool`.
    Bool,
    /// A whole number.
    Int,
    Text,
    /// One of a fixed set of words.
    Choice(&'static [&'static str]),
    /// Any of a fixed set of words, each in an `<attribute>` of its own.
    Flags(&'static [&'static str]),
}

#[derive(Clone, Copy, Debug)]
pub struct Field {
    /// The key written to the file.
    pub key: &'static str,
    /// Other keys the server accepts for the same thing.
    pub aliases: &'static [&'static str],
    pub label: &'static str,
    pub kind: Kind,
}

const fn f(key: &'static str, label: &'static str, kind: Kind) -> Field {
    Field {
        key,
        aliases: &[],
        label,
        kind,
    }
}

const fn alias(
    key: &'static str,
    aliases: &'static [&'static str],
    label: &'static str,
    kind: Kind,
) -> Field {
    Field {
        key,
        aliases,
        label,
        kind,
    }
}

use Kind::{Bool, Choice, Flags, Int, Text};

pub const ITEM_TYPES: &[&str] = &[
    "key",
    "magicfield",
    "container",
    "depot",
    "mailbox",
    "trashholder",
    "teleport",
    "door",
    "bed",
    "rune",
];
pub const FLOOR_CHANGES: &[&str] = &[
    "down", "north", "south", "southalt", "west", "east", "eastalt",
];
pub const SLOT_TYPES: &[&str] = &[
    "head",
    "body",
    "legs",
    "feet",
    "backpack",
    "two-handed",
    "right-hand",
    "left-hand",
    "necklace",
    "ring",
    "ammo",
    "hand",
];
pub const WEAPON_TYPES: &[&str] = &[
    "sword",
    "club",
    "axe",
    "shield",
    "distance",
    "wand",
    "ammunition",
];
pub const CORPSE_TYPES: &[&str] = &["venom", "blood", "undead", "fire", "energy"];
pub const FLUID_TYPES: &[&str] = &[
    "water", "blood", "beer", "slime", "lemonade", "milk", "mana", "life", "oil", "urine", "wine",
    "mud",
];
pub const DIRECTIONS: &[&str] = &["north", "east", "south", "west"];
/// The values of the `field` attribute.
pub const FIELD_TYPES: &[&str] = &["fire", "energy", "poison", "physical"];
/// The keys inside a `field` attribute.
pub const FIELD_CHILDREN: &[(&str, &str)] = &[
    ("initdamage", "Initial damage"),
    ("ticks", "Ticks"),
    ("count", "Count"),
    ("start", "Start"),
    ("damage", "Damage"),
    ("cycles", "Cycles"),
];

pub struct Group {
    pub name: &'static str,
    pub fields: &'static [Field],
}

pub const GROUPS: &[Group] = &[
    Group {
        name: "General",
        fields: &[
            f("type", "Type", Choice(ITEM_TYPES)),
            f("description", "Description", Text),
            f("weight", "Weight", Int),
            alias("moveable", &["movable"], "Movable", Bool),
            alias("pickupable", &["allowpickupable"], "Pickupable", Bool),
            f("unlay", "Cannot be picked up (unlay)", Bool),
            f("blockprojectile", "Block projectile", Bool),
            f("blocking", "Blocking", Bool),
            f("blockpathfind", "Block pathfinding", Bool),
            f("specialfieldblockpath", "Special field blocks path", Bool),
            f("replaceable", "Replaceable", Bool),
            f("showcount", "Show count", Bool),
            alias("forceserialize", &["forcesave"], "Force save", Bool),
            f("forceuse", "Force use", Bool),
            f("floorchange", "Floor change", Flags(FLOOR_CHANGES)),
            f("corpsetype", "Corpse type", Choice(CORPSE_TYPES)),
            f("effect", "Effect", Text),
            f("containersize", "Container size", Int),
            f("fluidsource", "Fluid source", Choice(FLUID_TYPES)),
        ],
    },
    Group {
        name: "Text and doors",
        fields: &[
            f("readable", "Readable", Bool),
            f("writeable", "Writeable", Bool),
            f("maxtextlen", "Max text length", Int),
            f("writeonceitemid", "Write once item id", Int),
            f("allowdistread", "Readable from a distance", Bool),
            f("leveldoor", "Door level", Int),
            f(
                "partnerdirection",
                "Bed partner direction",
                Choice(DIRECTIONS),
            ),
            alias("maletransformto", &["malesleeper"], "Male sleeper id", Int),
            alias(
                "femaletransformto",
                &["femalesleeper"],
                "Female sleeper id",
                Int,
            ),
            f("rotateto", "Rotate to", Int),
        ],
    },
    Group {
        name: "Decay and transform",
        fields: &[
            f("decayto", "Decay to", Int),
            f("duration", "Duration", Int),
            f("showduration", "Show duration", Bool),
            f("stopduration", "Stop duration", Bool),
            f("transformto", "Transform to", Int),
            f("transformequipto", "Transform on equip to", Int),
            f("transformdeequipto", "Transform on de-equip to", Int),
            f("destroyto", "Destroy to", Int),
            f("charges", "Charges", Int),
            f("showcharges", "Show charges", Bool),
            f("runespellname", "Rune spell name", Text),
        ],
    },
    Group {
        name: "Weapons and armour",
        fields: &[
            f("weapontype", "Weapon type", Choice(WEAPON_TYPES)),
            f("slottype", "Slot", Flags(SLOT_TYPES)),
            f("ammotype", "Ammo type", Text),
            f("shoottype", "Shoot type", Text),
            f("range", "Range", Int),
            f("attack", "Attack", Int),
            f("attackspeed", "Attack speed", Int),
            f("defense", "Defense", Int),
            f("extradef", "Extra defense", Int),
            f("armor", "Armor", Int),
            f("hitchance", "Hit chance", Int),
            f("showattributes", "Show attributes", Bool),
            f("elementearth", "Earth damage", Int),
            f("elementfire", "Fire damage", Int),
            f("elementenergy", "Energy damage", Int),
        ],
    },
    Group {
        name: "Stats and skills",
        fields: &[
            f("speed", "Speed", Int),
            f("invisible", "Invisible", Bool),
            f("manashield", "Mana shield", Bool),
            f("healthgain", "Health gain", Int),
            f("healthticks", "Health ticks", Int),
            f("managain", "Mana gain", Int),
            f("manaticks", "Mana ticks", Int),
            f("skillsword", "Sword skill", Int),
            f("skillaxe", "Axe skill", Int),
            f("skillclub", "Club skill", Int),
            f("skilldist", "Distance skill", Int),
            f("skillfish", "Fishing skill", Int),
            f("skillshield", "Shield skill", Int),
            f("skillfist", "Fist skill", Int),
            f("maxhitpoints", "Max hit points", Int),
            f("maxhitpointspercent", "Max hit points %", Int),
            f("maxmanapoints", "Max mana points", Int),
            f("maxmanapointspercent", "Max mana points %", Int),
            alias("magicpoints", &["magiclevelpoints"], "Magic level", Int),
            f("magicpointspercent", "Magic level %", Int),
            f("criticalhitchance", "Critical hit chance", Int),
            f("criticalhitamount", "Critical hit amount", Int),
            f("lifeleechchance", "Life leech chance", Int),
            f("lifeleechamount", "Life leech amount", Int),
            f("manaleechchance", "Mana leech chance", Int),
            f("manaleechamount", "Mana leech amount", Int),
        ],
    },
    Group {
        name: "Absorb and suppress",
        fields: &[
            alias(
                "absorbpercentall",
                &["absorbpercentallelements"],
                "Absorb all %",
                Int,
            ),
            f("absorbpercentelements", "Absorb elements %", Int),
            f("absorbpercentmagic", "Absorb magic %", Int),
            f("absorbpercentenergy", "Absorb energy %", Int),
            f("absorbpercentfire", "Absorb fire %", Int),
            alias(
                "absorbpercentpoison",
                &["absorbpercentearth"],
                "Absorb earth %",
                Int,
            ),
            f("absorbpercentlifedrain", "Absorb life drain %", Int),
            f("absorbpercentmanadrain", "Absorb mana drain %", Int),
            f("absorbpercentphysical", "Absorb physical %", Int),
            f("absorbpercenthealing", "Absorb healing %", Int),
            f("absorbpercentundefined", "Absorb undefined %", Int),
            f("fieldabsorbpercentenergy", "Field absorb energy %", Int),
            f("fieldabsorbpercentfire", "Field absorb fire %", Int),
            alias(
                "fieldabsorbpercentpoison",
                &["fieldabsorbpercentearth"],
                "Field absorb earth %",
                Int,
            ),
            f("suppressdrunk", "Suppress drunk", Bool),
            f("suppressenergy", "Suppress energy", Bool),
            f("suppressfire", "Suppress fire", Bool),
            f("suppresspoison", "Suppress poison", Bool),
            f("suppressphysical", "Suppress physical", Bool),
            f("poisondamagecycles", "Poison damage cycles", Int),
            f("replacemagicfields", "Replace magic fields", Bool),
        ],
    },
];

fn matches(attr: &XmlAttr, field: &Field) -> bool {
    let key = attr.key.to_ascii_lowercase();
    key == field.key || field.aliases.contains(&key.as_str())
}

pub fn find<'a>(attrs: &'a [XmlAttr], field: &Field) -> Option<&'a XmlAttr> {
    attrs.iter().find(|a| matches(a, field))
}

fn find_mut<'a>(attrs: &'a mut [XmlAttr], field: &Field) -> Option<&'a mut XmlAttr> {
    attrs.iter_mut().find(|a| matches(a, field))
}

/// The value, if the item sets it.
pub fn value<'a>(attrs: &'a [XmlAttr], field: &Field) -> Option<&'a str> {
    find(attrs, field).map(|a| a.value.as_str())
}

/// Sets the value, in the existing `<attribute>` if there is one. An empty
/// value removes the attribute.
pub fn set_value(attrs: &mut Vec<XmlAttr>, field: &Field, value: &str) {
    if value.is_empty() {
        attrs.retain(|a| !matches(a, field));
    } else if let Some(attr) = find_mut(attrs, field) {
        attr.value = value.to_string();
    } else {
        attrs.push(XmlAttr::new(field.key, value));
    }
}

/// How pugixml's `as_bool` reads a value: true if it starts with one of
/// `1`, `t`, `T`, `y`, `Y`.
pub fn is_true(value: &str) -> bool {
    value.starts_with(['1', 't', 'T', 'y', 'Y'])
}

pub fn bool_value(attrs: &[XmlAttr], field: &Field) -> bool {
    value(attrs, field).is_some_and(is_true)
}

/// Turns a flag on or off. An attribute that is there stays there, with
/// the value changed in the style it already has (`1`/`0` or
/// `true`/`false`): `replaceable` off is not the same as no `replaceable`.
/// Switching off an attribute that is not there does nothing.
pub fn set_bool(attrs: &mut Vec<XmlAttr>, field: &Field, on: bool) {
    match find_mut(attrs, field) {
        Some(attr) => {
            let numeric = matches!(attr.value.as_str(), "0" | "1");
            attr.value = match (on, numeric) {
                (true, true) => "1",
                (false, true) => "0",
                (true, false) => "true",
                (false, false) => "false",
            }
            .to_string();
        }
        None if on => attrs.push(XmlAttr::new(field.key, "true")),
        None => {}
    }
}

/// The values of a `Flags` field, lower case, in file order.
pub fn flags(attrs: &[XmlAttr], field: &Field) -> Vec<String> {
    attrs
        .iter()
        .filter(|a| matches(a, field))
        .map(|a| a.value.to_ascii_lowercase())
        .collect()
}

pub fn set_flag(attrs: &mut Vec<XmlAttr>, field: &Field, flag: &str, on: bool) {
    let present = flags(attrs, field).iter().any(|v| v == flag);
    if on && !present {
        attrs.push(XmlAttr::new(field.key, flag));
    } else if !on {
        attrs.retain(|a| !(matches(a, field) && a.value.eq_ignore_ascii_case(flag)));
    }
}

/// The `field` attribute of the item, with the damage values inside it.
pub const FIELD: Field = f("field", "Field", Choice(FIELD_TYPES));

/// A key inside the `field` attribute, as a field of its own.
pub fn field_child(key: &'static str, label: &'static str) -> Field {
    f(key, label, Int)
}

/// The children of the item's `field` attribute, if it has one.
pub fn field_children_mut(attrs: &mut [XmlAttr]) -> Option<&mut Vec<XmlAttr>> {
    find_mut(attrs, &FIELD).map(|a| &mut a.children)
}

/// Keys of the item that are not covered by any field here. They are
/// kept, but only shown by name.
pub fn unknown_keys(item: &XmlItem) -> Vec<&str> {
    let known = |key: &str| {
        let key = key.to_ascii_lowercase();
        key == FIELD.key
            || GROUPS
                .iter()
                .flat_map(|g| g.fields)
                .any(|f| f.key == key || f.aliases.contains(&key.as_str()))
    };
    item.attributes
        .iter()
        .map(|a| a.key.as_str())
        .filter(|k| !known(k))
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    fn field(key: &str) -> &'static Field {
        GROUPS
            .iter()
            .flat_map(|g| g.fields)
            .find(|f| f.key == key)
            .unwrap()
    }

    #[test]
    fn every_key_is_listed_once() {
        let mut keys: Vec<&str> = GROUPS
            .iter()
            .flat_map(|g| g.fields)
            .flat_map(|f| std::iter::once(f.key).chain(f.aliases.iter().copied()))
            .collect();
        let count = keys.len();
        keys.sort_unstable();
        keys.dedup();
        assert_eq!(keys.len(), count);
    }

    #[test]
    fn the_schema_has_every_key_the_server_reads() {
        let source = std::fs::read_to_string(
            std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../gameserver/src/items.cpp"),
        )
        .unwrap();
        let map = source
            .split("ItemParseAttributesMap")
            .nth(1)
            .and_then(|s| s.split("};").next())
            .unwrap();
        let server: Vec<&str> = map
            .lines()
            .filter_map(|l| l.trim().strip_prefix("{\""))
            .filter_map(|l| l.split('"').next())
            .collect();
        assert!(server.len() > 90, "found only {}", server.len());

        let ours: Vec<&str> = GROUPS
            .iter()
            .flat_map(|g| g.fields)
            .flat_map(|f| std::iter::once(f.key).chain(f.aliases.iter().copied()))
            .chain([FIELD.key])
            .collect();
        for key in &server {
            assert!(ours.contains(key), "missing key {key}");
        }
        for key in &ours {
            assert!(server.contains(key), "unknown key {key}");
        }
    }

    #[test]
    fn bools_keep_their_style_and_their_presence() {
        let f = field("moveable");
        let mut attrs = vec![XmlAttr::new("movable", "0")];
        assert!(!bool_value(&attrs, f));
        set_bool(&mut attrs, f, true);
        assert_eq!(attrs, vec![XmlAttr::new("movable", "1")]);
        set_bool(&mut attrs, f, false);
        assert_eq!(attrs, vec![XmlAttr::new("movable", "0")]);

        let mut attrs = vec![XmlAttr::new("moveable", "true")];
        set_bool(&mut attrs, f, false);
        assert_eq!(attrs, vec![XmlAttr::new("moveable", "false")]);

        let mut none = Vec::new();
        set_bool(&mut none, f, false);
        assert!(none.is_empty());
        set_bool(&mut none, f, true);
        assert_eq!(none, vec![XmlAttr::new("moveable", "true")]);
    }

    #[test]
    fn values_are_set_and_removed() {
        let f = field("weight");
        let mut attrs = Vec::new();
        set_value(&mut attrs, f, "10");
        set_value(&mut attrs, f, "20");
        assert_eq!(attrs, vec![XmlAttr::new("weight", "20")]);
        set_value(&mut attrs, f, "");
        assert!(attrs.is_empty());
    }

    #[test]
    fn flags_are_added_and_removed_one_by_one() {
        let f = field("floorchange");
        let mut attrs = vec![
            XmlAttr::new("floorchange", "North"),
            XmlAttr::new("weight", "1"),
        ];
        set_flag(&mut attrs, f, "east", true);
        set_flag(&mut attrs, f, "east", true);
        assert_eq!(flags(&attrs, f), ["north", "east"]);
        set_flag(&mut attrs, f, "north", false);
        assert_eq!(flags(&attrs, f), ["east"]);
        assert_eq!(attrs.len(), 2);
    }

    #[test]
    fn unknown_keys_are_reported() {
        let mut item = XmlItem::new(1, "x");
        item.attributes.push(XmlAttr::new("movable", "1"));
        item.attributes.push(XmlAttr::new("field", "fire"));
        item.attributes.push(XmlAttr::new("madeup", "1"));
        assert_eq!(unknown_keys(&item), ["madeup"]);
    }
}
