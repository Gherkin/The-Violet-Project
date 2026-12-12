//! A loaded client: its dat, its spr, and the sprite hash of every item.

use std::path::{Path, PathBuf};

use md5::{Digest, Md5};

use crate::clients::{self, SupportedClient};
use crate::dat::{ClientItem, DatFile, MIN_CLIENT_ID};
use crate::spr::{PIXELS, SPRITE_SIZE, SpriteFile};
use crate::{Error, Result};

pub struct Client {
    pub info: &'static SupportedClient,
    pub dat_path: PathBuf,
    pub spr_path: PathBuf,
    pub dat: DatFile,
    pub sprites: SpriteFile,
    hashes: Vec<[u8; 16]>,
}

impl Client {
    /// Finds the dat and spr in a folder, checks that their signatures
    /// belong to a supported client, and reads them.
    pub fn load(folder: &Path) -> Result<Client> {
        let dat_path = find_client_file(folder, "dat")
            .ok_or_else(|| Error::Format(format!("no .dat file in {}", folder.display())))?;
        let spr_path = find_client_file(folder, "spr")
            .ok_or_else(|| Error::Format(format!("no .spr file in {}", folder.display())))?;

        let dat_bytes = std::fs::read(&dat_path)?;
        let spr_bytes = std::fs::read(&spr_path)?;
        let dat_signature = signature(&dat_bytes)?;
        let spr_signature = signature(&spr_bytes)?;
        let info = clients::by_signatures(dat_signature, spr_signature).ok_or_else(|| {
            Error::Format(format!(
                "unsupported client: dat signature {dat_signature:X}, spr signature {spr_signature:X}"
            ))
        })?;

        Client::from_parts(info, dat_path, spr_path, &dat_bytes, spr_bytes)
    }

    pub fn from_parts(
        info: &'static SupportedClient,
        dat_path: PathBuf,
        spr_path: PathBuf,
        dat_bytes: &[u8],
        spr_bytes: Vec<u8>,
    ) -> Result<Client> {
        let dat = DatFile::parse(dat_bytes)?;
        let sprites = SpriteFile::parse(spr_bytes)?;
        let hashes = dat
            .items
            .iter()
            .map(|item| sprite_hash(item, &sprites))
            .collect();
        Ok(Client {
            info,
            dat_path,
            spr_path,
            dat,
            sprites,
            hashes,
        })
    }

    pub fn item(&self, id: u16) -> Option<&ClientItem> {
        self.dat.item(id)
    }

    pub fn sprite_hash(&self, id: u16) -> Option<&[u8; 16]> {
        let index = id.checked_sub(MIN_CLIENT_ID)? as usize;
        self.hashes.get(index)
    }

    /// The first frame of an item as an RGBA image, `width * 32` by
    /// `height * 32` pixels. Returns the image and its size in pixels.
    ///
    /// The C# editor copies each layer over the previous one, transparent
    /// pixels included. Here a layer is drawn over the previous one.
    pub fn item_image(&self, id: u16) -> Option<(Vec<u8>, [usize; 2])> {
        let item = self.item(id)?;
        let w = item.width.max(1) as usize;
        let h = item.height.max(1) as usize;
        let size = [w * SPRITE_SIZE, h * SPRITE_SIZE];
        let mut image = vec![0u8; size[0] * size[1] * 4];

        for l in 0..item.layers as usize {
            for tw in 0..w {
                for th in 0..h {
                    let index = tw + th * w + l * w * h;
                    let Some(&sprite_id) = item.sprite_ids.get(index) else {
                        continue;
                    };
                    let Some(rgba) = self.sprites.rgba(sprite_id) else {
                        continue;
                    };
                    // Tiles are counted from the bottom right.
                    let px = (w - tw - 1) * SPRITE_SIZE;
                    let py = (h - th - 1) * SPRITE_SIZE;
                    for y in 0..SPRITE_SIZE {
                        for x in 0..SPRITE_SIZE {
                            let src = (y * SPRITE_SIZE + x) * 4;
                            if rgba[src + 3] == 0 {
                                continue;
                            }
                            let dst = ((py + y) * size[0] + px + x) * 4;
                            image[dst..dst + 4].copy_from_slice(&rgba[src..src + 4]);
                        }
                    }
                }
            }
        }
        Some((image, size))
    }
}

fn signature(bytes: &[u8]) -> Result<u32> {
    let b = bytes.get(0..4).ok_or(Error::UnexpectedEnd)?;
    Ok(u32::from_le_bytes([b[0], b[1], b[2], b[3]]))
}

/// `Tibia.<ext>` if it exists, else the first file with that extension.
/// Port of `Utils.FindClientFile`; the extension is compared without regard
/// to case here.
pub fn find_client_file(folder: &Path, extension: &str) -> Option<PathBuf> {
    let preferred = folder.join(format!("Tibia.{extension}"));
    if preferred.is_file() {
        return Some(preferred);
    }
    let mut candidates: Vec<PathBuf> = std::fs::read_dir(folder)
        .ok()?
        .filter_map(|entry| entry.ok().map(|e| e.path()))
        .filter(|path| {
            path.is_file()
                && path
                    .extension()
                    .is_some_and(|e| e.eq_ignore_ascii_case(extension))
        })
        .collect();
    candidates.sort();
    candidates.into_iter().next()
}

/// The MD5 hash the OTB stores for an item. Port of
/// `ClientItem.SpriteHash`: the first frame's sprites, each turned upside
/// down, as blue, green, red and a zero byte per pixel.
pub fn sprite_hash(item: &ClientItem, sprites: &SpriteFile) -> [u8; 16] {
    let mut md5 = Md5::new();
    let w = item.width as usize;
    let h = item.height as usize;
    let mut buffer = vec![0u8; PIXELS * 4];

    for l in 0..item.layers as usize {
        for th in 0..h {
            for tw in 0..w {
                let index = tw + th * w + l * w * h;
                let sprite_id = item.sprite_ids.get(index).copied().unwrap_or(0);
                let rgb = sprites.rgb_for_hash(sprite_id);
                for y in 0..SPRITE_SIZE {
                    for x in 0..SPRITE_SIZE {
                        let src = (SPRITE_SIZE - y - 1) * SPRITE_SIZE * 3 + x * 3;
                        let dst = y * SPRITE_SIZE * 4 + x * 4;
                        buffer[dst] = rgb[src + 2];
                        buffer[dst + 1] = rgb[src + 1];
                        buffer[dst + 2] = rgb[src];
                        buffer[dst + 3] = 0;
                    }
                }
                md5.update(&buffer);
            }
        }
    }

    let digest = md5.finalize();
    let mut out = [0u8; 16];
    out.copy_from_slice(&digest);
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::dat::tests::sample_dat;
    use crate::spr::tests::{red_dot, sample_spr};

    fn sample_client() -> Client {
        let info = &clients::CLIENTS[0];
        let dat = sample_dat(info.dat_signature);
        let spr = sample_spr(
            info.spr_signature,
            &[Some(red_dot()), None, Some(red_dot())],
        );
        Client::from_parts(info, PathBuf::new(), PathBuf::new(), &dat, spr).unwrap()
    }

    #[test]
    fn hash_puts_the_top_row_last() {
        // The red dot is in the top row, third pixel. In the hash buffer the
        // rows are upside down, so it lands in the last row, as B G R 0.
        let client = sample_client();
        let mut buffer: Vec<u8> = [0x11u8, 0x11, 0x11, 0x00]
            .iter()
            .copied()
            .cycle()
            .take(PIXELS * 4)
            .collect();
        let dst = 31 * 128 + 2 * 4;
        buffer[dst..dst + 4].copy_from_slice(&[0, 0, 0xFF, 0]);
        let mut md5 = Md5::new();
        md5.update(&buffer);
        let expected: [u8; 16] = md5.finalize().into();
        assert_eq!(client.sprite_hash(100).unwrap(), &expected);
    }

    #[test]
    fn item_image_places_tiles_from_the_bottom_right() {
        let client = sample_client();
        // Item 101 is 2x1. Tile 0 (sprite 2, empty) goes right, tile 1
        // (sprite 3, red dot) goes left.
        let (image, size) = client.item_image(101).unwrap();
        assert_eq!(size, [64, 32]);
        let red = (2 * 4) as usize; // row 0, x 2, in the left tile
        assert_eq!(&image[red..red + 4], &[0xFF, 0, 0, 0xFF]);
        let right = ((32 + 2) * 4) as usize;
        assert_eq!(&image[right..right + 4], &[0, 0, 0, 0]);
    }
}
