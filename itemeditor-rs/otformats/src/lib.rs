//! File formats used by the item editor.
//!
//! This is a port of the file-format code of the C# item editor in
//! `itemeditor/src` (OTLib, `Sprite.cs` and `PluginOne`). Where this code
//! behaves differently from the C# code, a comment says so.

pub mod client;
pub mod clients;
pub mod dat;
mod error;
pub mod item;
pub mod items_xml;
pub mod node;
pub mod otb;
mod reader;
pub mod spr;

pub use error::{Error, Result};
