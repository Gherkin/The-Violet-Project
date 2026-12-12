//! Checks against real client files, which are not in the repository.
//!
//! Run with the folder that holds the 8.00 `Tibia.dat` and `Tibia.spr`:
//!
//! ```text
//! OT_CLIENT_DIR=/path/to/client cargo test -p otformats --test real_client -- --ignored --nocapture
//! ```

use std::path::{Path, PathBuf};

use otformats::client::Client;
use otformats::item::ItemType;
use otformats::otb;

#[test]
#[ignore = "needs OT_CLIENT_DIR with the client files"]
fn violet_otb_sprite_hashes_match_the_client() {
    let dir = PathBuf::from(std::env::var("OT_CLIENT_DIR").expect("set OT_CLIENT_DIR"));
    let client = Client::load(&dir).unwrap();
    println!(
        "{} from {} and {}",
        client.info.description,
        client.dat_path.display(),
        client.spr_path.display()
    );

    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../gameserver/data/items/items.otb");
    let list = otb::read(&std::fs::read(path).unwrap()).unwrap();

    let mut checked = 0;
    let mut same_hash = 0;
    let mut same_attrs = 0;
    for item in &list.items {
        if item.attrs.item_type == ItemType::Deprecated {
            continue;
        }
        let Some(hash) = client.sprite_hash(item.client_id) else {
            continue;
        };
        checked += 1;
        if item.sprite_hash == hash {
            same_hash += 1;
        }
        if client
            .item(item.client_id)
            .is_some_and(|c| c.attrs.matches(&item.attrs))
        {
            same_attrs += 1;
        }
    }
    println!(
        "{checked} items checked, {same_hash} with the same sprite hash, {same_attrs} with the same attributes"
    );
    assert!(checked > 0);
    assert!(
        same_hash * 10 >= checked * 9,
        "fewer than 90% of the sprite hashes match"
    );
}
