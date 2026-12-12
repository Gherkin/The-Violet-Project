//! Reading the client `Tibia.dat` in the format of clients 8.00 to 8.55.
//! Port of `PluginOne/Plugin.cs` (`LoadDat`).

use crate::item::{ItemAttributes, ItemType, StackOrder};
use crate::reader::Reader;
use crate::{Error, Result};

/// The lowest client item id.
pub const MIN_CLIENT_ID: u16 = 100;

/// Dat flag bytes for clients 8.00 to 8.55. Port of `PluginOne.ItemFlag`.
mod dat_flag {
    pub const GROUND: u8 = 0x00;
    pub const GROUND_BORDER: u8 = 0x01;
    pub const ON_BOTTOM: u8 = 0x02;
    pub const ON_TOP: u8 = 0x03;
    pub const CONTAINER: u8 = 0x04;
    pub const STACKABLE: u8 = 0x05;
    pub const FORCE_USE: u8 = 0x06;
    pub const MULTI_USE: u8 = 0x07;
    pub const HAS_CHARGES: u8 = 0x08;
    pub const WRITABLE: u8 = 0x09;
    pub const WRITABLE_ONCE: u8 = 0x0A;
    pub const FLUID_CONTAINER: u8 = 0x0B;
    pub const FLUID: u8 = 0x0C;
    pub const UNPASSABLE: u8 = 0x0D;
    pub const UNMOVEABLE: u8 = 0x0E;
    pub const BLOCK_MISSILES: u8 = 0x0F;
    pub const BLOCK_PATHFINDER: u8 = 0x10;
    pub const PICKUPABLE: u8 = 0x11;
    pub const HANGABLE: u8 = 0x12;
    pub const HORIZONTAL: u8 = 0x13;
    pub const VERTICAL: u8 = 0x14;
    pub const ROTATABLE: u8 = 0x15;
    pub const HAS_LIGHT: u8 = 0x16;
    pub const DONT_HIDE: u8 = 0x17;
    pub const FLOOR_CHANGE: u8 = 0x18;
    pub const HAS_OFFSET: u8 = 0x19;
    pub const HAS_ELEVATION: u8 = 0x1A;
    pub const LYING: u8 = 0x1B;
    pub const ANIMATE_ALWAYS: u8 = 0x1C;
    pub const MINIMAP: u8 = 0x1D;
    pub const LENS_HELP: u8 = 0x1E;
    pub const FULL_GROUND: u8 = 0x1F;
    pub const IGNORE_LOOK: u8 = 0x20;
    pub const LAST: u8 = 0xFF;
}

/// An item from the dat. Port of `ClientItem`, without the sprite data.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ClientItem {
    pub id: u16,
    pub attrs: ItemAttributes,
    pub width: u8,
    pub height: u8,
    pub layers: u8,
    pub pattern_x: u8,
    pub pattern_y: u8,
    pub pattern_z: u8,
    pub frames: u8,
    pub sprite_ids: Vec<u32>,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DatFile {
    pub signature: u32,
    /// Items with ids from 100 up to and including this id.
    pub max_item_id: u16,
    pub items: Vec<ClientItem>,
}

impl DatFile {
    pub fn item(&self, id: u16) -> Option<&ClientItem> {
        let index = id.checked_sub(MIN_CLIENT_ID)? as usize;
        self.items.get(index)
    }

    /// Reads only the items. Outfits, effects and missiles are not read,
    /// as in the C# plugin.
    pub fn parse(bytes: &[u8]) -> Result<DatFile> {
        let mut r = Reader::new(bytes);
        let signature = r.u32()?;
        let max_item_id = r.u16()?;
        r.u16()?; // outfits
        r.u16()?; // effects
        r.u16()?; // missiles

        let mut items = Vec::new();
        let mut id = MIN_CLIENT_ID;
        while id <= max_item_id {
            items.push(read_item(&mut r, id)?);
            if id == u16::MAX {
                break;
            }
            id += 1;
        }

        Ok(DatFile {
            signature,
            max_item_id,
            items,
        })
    }
}

fn read_item(r: &mut Reader, id: u16) -> Result<ClientItem> {
    let mut a = ItemAttributes::default();

    loop {
        let flag = r.u8()?;
        match flag {
            dat_flag::GROUND => {
                a.item_type = ItemType::Ground;
                a.ground_speed = r.u16()?;
            }
            dat_flag::GROUND_BORDER => {
                a.has_stack_order = true;
                a.stack_order = StackOrder::Border;
            }
            dat_flag::ON_BOTTOM => {
                a.has_stack_order = true;
                a.stack_order = StackOrder::Bottom;
            }
            dat_flag::ON_TOP => {
                a.has_stack_order = true;
                a.stack_order = StackOrder::Top;
            }
            dat_flag::CONTAINER => a.item_type = ItemType::Container,
            dat_flag::STACKABLE => a.stackable = true,
            // The C# plugin ignores these two.
            dat_flag::FORCE_USE | dat_flag::HAS_CHARGES => {}
            dat_flag::MULTI_USE => a.multi_use = true,
            dat_flag::WRITABLE => {
                a.readable = true;
                a.max_read_write_chars = r.u16()?;
            }
            dat_flag::WRITABLE_ONCE => {
                a.readable = true;
                a.max_read_chars = r.u16()?;
            }
            dat_flag::FLUID_CONTAINER => a.item_type = ItemType::Fluid,
            dat_flag::FLUID => a.item_type = ItemType::Splash,
            dat_flag::UNPASSABLE => a.unpassable = true,
            dat_flag::UNMOVEABLE => a.movable = false,
            dat_flag::BLOCK_MISSILES => a.block_missiles = true,
            dat_flag::BLOCK_PATHFINDER => a.block_pathfinder = true,
            dat_flag::PICKUPABLE => a.pickupable = true,
            dat_flag::HANGABLE => a.hangable = true,
            dat_flag::HORIZONTAL => a.hook_east = true,
            dat_flag::VERTICAL => a.hook_south = true,
            dat_flag::ROTATABLE => a.rotatable = true,
            dat_flag::HAS_LIGHT => {
                a.light_level = r.u16()?;
                a.light_color = r.u16()?;
            }
            dat_flag::DONT_HIDE | dat_flag::FLOOR_CHANGE | dat_flag::LYING => {}
            dat_flag::ANIMATE_ALWAYS => {}
            dat_flag::HAS_OFFSET => {
                r.u16()?; // x
                r.u16()?; // y
            }
            dat_flag::HAS_ELEVATION => {
                a.has_elevation = true;
                r.u16()?; // height
            }
            dat_flag::MINIMAP => a.minimap_color = r.u16()?,
            dat_flag::LENS_HELP => {
                if r.u16()? == 1112 {
                    a.readable = true;
                }
            }
            // The C# plugin has `FullGround = true` commented out, so client
            // items never have it. Kept that way so the comparison with the
            // OTB gives the same result as in the C# editor.
            dat_flag::FULL_GROUND => {}
            dat_flag::IGNORE_LOOK => a.ignore_look = true,
            dat_flag::LAST => break,
            other => {
                return Err(Error::Format(format!(
                    "unknown dat flag 0x{other:02X} at client id {id}"
                )));
            }
        }
    }

    let width = r.u8()?;
    let height = r.u8()?;
    if width > 1 || height > 1 {
        r.u8()?; // exact size
    }
    let layers = r.u8()?;
    let pattern_x = r.u8()?;
    let pattern_y = r.u8()?;
    let pattern_z = r.u8()?;
    let frames = r.u8()?;
    a.is_animation = frames > 1;

    let count = width as usize
        * height as usize
        * layers as usize
        * pattern_x as usize
        * pattern_y as usize
        * pattern_z as usize
        * frames as usize;
    // No `with_capacity(count)`: in a corrupt file `count` can be up to
    // 255^7, and the reads below fail on the short data first.
    let mut sprite_ids = Vec::new();
    for _ in 0..count {
        sprite_ids.push(r.u16()? as u32);
    }

    Ok(ClientItem {
        id,
        attrs: a,
        width,
        height,
        layers,
        pattern_x,
        pattern_y,
        pattern_z,
        frames,
        sprite_ids,
    })
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// Builds a small dat with two items.
    pub fn sample_dat(signature: u32) -> Vec<u8> {
        let mut d = Vec::new();
        d.extend_from_slice(&signature.to_le_bytes());
        d.extend_from_slice(&101u16.to_le_bytes()); // max item id
        d.extend_from_slice(&[0, 0, 0, 0, 0, 0]); // outfits, effects, missiles

        // Item 100: ground, speed 150, minimap colour 24, one sprite.
        d.push(dat_flag::GROUND);
        d.extend_from_slice(&150u16.to_le_bytes());
        d.push(dat_flag::MINIMAP);
        d.extend_from_slice(&24u16.to_le_bytes());
        d.push(dat_flag::LAST);
        d.extend_from_slice(&[1, 1, 1, 1, 1, 1, 1]); // w h layers px py pz frames
        d.extend_from_slice(&1u16.to_le_bytes());

        // Item 101: 2x1, on top, light, unmoveable, two animation frames.
        d.push(dat_flag::ON_TOP);
        d.push(dat_flag::HAS_LIGHT);
        d.extend_from_slice(&7u16.to_le_bytes());
        d.extend_from_slice(&206u16.to_le_bytes());
        d.push(dat_flag::UNMOVEABLE);
        d.push(dat_flag::HAS_OFFSET);
        d.extend_from_slice(&[8, 0, 8, 0]);
        d.push(dat_flag::LAST);
        d.extend_from_slice(&[2, 1, 64, 1, 1, 1, 1, 2]); // w h exact layers px py pz frames
        for sprite in [2u16, 3, 0, 0] {
            d.extend_from_slice(&sprite.to_le_bytes());
        }
        d
    }

    #[test]
    fn reads_items_and_attributes() {
        let dat = DatFile::parse(&sample_dat(0x467FD7E6)).unwrap();
        assert_eq!(dat.signature, 0x467FD7E6);
        assert_eq!(dat.items.len(), 2);

        let ground = dat.item(100).unwrap();
        assert_eq!(ground.attrs.item_type, ItemType::Ground);
        assert_eq!(ground.attrs.ground_speed, 150);
        assert_eq!(ground.attrs.minimap_color, 24);
        assert!(ground.attrs.movable);
        assert_eq!(ground.sprite_ids, vec![1]);

        let torch = dat.item(101).unwrap();
        assert_eq!(torch.attrs.stack_order, StackOrder::Top);
        assert_eq!((torch.attrs.light_level, torch.attrs.light_color), (7, 206));
        assert!(!torch.attrs.movable);
        assert!(torch.attrs.is_animation);
        assert_eq!((torch.width, torch.height, torch.frames), (2, 1, 2));
        assert_eq!(torch.sprite_ids, vec![2, 3, 0, 0]);

        assert!(dat.item(99).is_none());
        assert!(dat.item(102).is_none());
    }

    #[test]
    fn unknown_flag_is_an_error() {
        let mut d = sample_dat(1);
        d[12] = 0x40; // first flag of item 100
        assert!(DatFile::parse(&d).is_err());
    }

    #[test]
    fn huge_sprite_count_is_an_error_not_an_abort() {
        let mut d = sample_dat(1);
        // Item 100: w h exact layers px py pz frames all 0xFF.
        d[19..27].fill(0xFF);
        assert!(DatFile::parse(&d).is_err());
    }
}
