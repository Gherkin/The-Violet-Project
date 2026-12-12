//! Reading the client `Tibia.spr` and decoding sprites. Port of `Sprite.cs`.
//!
//! The file is a signature, a sprite count (u16 for these clients), and one
//! u32 file offset per sprite. Sprite ids start at 1. At an offset are three
//! bytes of colour key, a u16 size, and the compressed pixels: pairs of a u16
//! count of transparent pixels and a u16 count of coloured pixels, each
//! coloured pixel as red, green, blue.

use crate::reader::Reader;
use crate::{Error, Result};

pub const SPRITE_SIZE: usize = 32;
pub const PIXELS: usize = SPRITE_SIZE * SPRITE_SIZE;

/// The colour the C# editor gives transparent pixels when it computes the
/// sprite hash.
const HASH_TRANSPARENT: u8 = 0x11;

pub struct SpriteFile {
    pub signature: u32,
    data: Vec<u8>,
    offsets: Vec<u32>,
}

impl SpriteFile {
    pub fn parse(data: Vec<u8>) -> Result<SpriteFile> {
        let mut r = Reader::new(&data);
        let signature = r.u32()?;
        let count = r.u16()? as usize;
        let mut offsets = Vec::with_capacity(count);
        for _ in 0..count {
            offsets.push(r.u32()?);
        }
        Ok(SpriteFile {
            signature,
            data,
            offsets,
        })
    }

    pub fn count(&self) -> usize {
        self.offsets.len()
    }

    /// The compressed pixels of a sprite, or `None` for an empty sprite.
    ///
    /// The C# code reads offset 0 as if it pointed into the file header.
    /// Here offset 0 means an empty sprite, as in the map editor.
    pub fn compressed(&self, id: u32) -> Option<&[u8]> {
        let index = (id as usize).checked_sub(1)?;
        let offset = *self.offsets.get(index)? as usize;
        if offset == 0 {
            return None;
        }
        let mut r = Reader::new(self.data.get(offset.checked_add(3)?..)?);
        let size = r.u16().ok()? as usize;
        if size == 0 {
            return None;
        }
        r.take(size).ok()
    }

    /// The sprite as RGBA, row by row from the top. Transparent pixels have
    /// alpha 0. `None` for an empty sprite. Port of `Sprite.GetPixels`.
    pub fn rgba(&self, id: u32) -> Option<Vec<u8>> {
        let compressed = self.compressed(id)?;
        let mut out = vec![0u8; PIXELS * 4];
        let mut pixel = 0usize;
        decode(compressed, |colour| {
            if pixel < PIXELS
                && let Some([r, g, b]) = colour
            {
                out[pixel * 4..pixel * 4 + 4].copy_from_slice(&[r, g, b, 0xFF]);
            }
            pixel += 1;
        })
        .ok()?;
        Some(out)
    }

    /// The sprite as RGB with transparent pixels as 0x111111, the way the C#
    /// editor decodes it to compute the sprite hash (`Sprite.GetRGBData`).
    /// An empty or broken sprite is all 0x11.
    pub fn rgb_for_hash(&self, id: u32) -> Vec<u8> {
        let blank = vec![HASH_TRANSPARENT; PIXELS * 3];
        let Some(compressed) = self.compressed(id) else {
            return blank;
        };
        let mut out = vec![HASH_TRANSPARENT; PIXELS * 3];
        let mut pixel = 0usize;
        let mut overflow = false;
        let result = decode(compressed, |colour| {
            if pixel >= PIXELS {
                overflow = true;
            } else if let Some([r, g, b]) = colour {
                out[pixel * 3..pixel * 3 + 3].copy_from_slice(&[r, g, b]);
            }
            pixel += 1;
        });
        // The C# code throws on data that runs past the sprite, and then
        // returns the blank sprite.
        if result.is_err() || overflow {
            return blank;
        }
        out
    }
}

/// Calls `put` once per decoded pixel: `None` for transparent, or the colour.
fn decode(compressed: &[u8], mut put: impl FnMut(Option<[u8; 3]>)) -> Result<()> {
    let mut r = Reader::new(compressed);
    while !r.is_empty() {
        let transparent = r.u16()?;
        for _ in 0..transparent {
            put(None);
        }
        if r.is_empty() {
            break;
        }
        let coloured = r.u16()?;
        for _ in 0..coloured {
            let rgb = r.take(3).map_err(|_| {
                Error::Format(format!(
                    "sprite data ends inside a pixel at byte {}",
                    r.position()
                ))
            })?;
            put(Some([rgb[0], rgb[1], rgb[2]]));
        }
    }
    Ok(())
}

#[cfg(test)]
pub(crate) mod tests {
    use super::*;

    /// Builds a sprite file. Each entry is the compressed pixels of one
    /// sprite, or `None` for an empty sprite (offset 0).
    pub fn sample_spr(signature: u32, sprites: &[Option<Vec<u8>>]) -> Vec<u8> {
        let mut d = Vec::new();
        d.extend_from_slice(&signature.to_le_bytes());
        d.extend_from_slice(&(sprites.len() as u16).to_le_bytes());
        let table_start = d.len();
        d.resize(table_start + sprites.len() * 4, 0);
        for (i, sprite) in sprites.iter().enumerate() {
            if let Some(pixels) = sprite {
                let offset = d.len() as u32;
                d[table_start + i * 4..table_start + i * 4 + 4]
                    .copy_from_slice(&offset.to_le_bytes());
                d.extend_from_slice(&[0xFF, 0x00, 0xFF]); // colour key
                d.extend_from_slice(&(pixels.len() as u16).to_le_bytes());
                d.extend_from_slice(pixels);
            }
        }
        d
    }

    /// 2 transparent pixels, then 1 red pixel.
    pub fn red_dot() -> Vec<u8> {
        vec![2, 0, 1, 0, 0xFF, 0, 0]
    }

    #[test]
    fn decodes_rgba() {
        let spr = SpriteFile::parse(sample_spr(7, &[Some(red_dot()), None])).unwrap();
        assert_eq!(spr.count(), 2);
        let rgba = spr.rgba(1).unwrap();
        assert_eq!(&rgba[0..12], &[0, 0, 0, 0, 0, 0, 0, 0, 0xFF, 0, 0, 0xFF]);
        assert!(rgba[12..].iter().all(|&b| b == 0));
        assert!(spr.rgba(2).is_none());
        assert!(spr.rgba(3).is_none());
        assert!(spr.rgba(0).is_none());
    }

    #[test]
    fn decodes_for_hash_with_0x11_as_transparent() {
        let spr = SpriteFile::parse(sample_spr(7, &[Some(red_dot()), None])).unwrap();
        let rgb = spr.rgb_for_hash(1);
        assert_eq!(
            &rgb[0..9],
            &[0x11, 0x11, 0x11, 0x11, 0x11, 0x11, 0xFF, 0, 0]
        );
        assert!(rgb[9..].iter().all(|&b| b == 0x11));
        assert!(spr.rgb_for_hash(2).iter().all(|&b| b == 0x11));
    }

    #[test]
    fn too_many_pixels_gives_blank_hash_data() {
        let spr = SpriteFile::parse(sample_spr(7, &[Some(vec![0x01, 0x04, 0, 0])])).unwrap();
        assert!(spr.rgb_for_hash(1).iter().all(|&b| b == 0x11));
    }
}
