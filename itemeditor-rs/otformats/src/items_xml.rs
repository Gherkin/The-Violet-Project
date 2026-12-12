//! Item names from `items.xml`. Port of `ItemsXmlReader.cs`.

use std::collections::HashMap;
use std::path::Path;

use crate::{Error, Result};

/// Reads the `name` of every `<item>` in `items.xml`, by server id. Entries
/// with `fromid` and `toid` give the name to each id in the range.
///
/// The C# reader stops at the first id it cannot parse. This one skips that
/// entry and goes on.
pub fn read_names(path: &Path) -> Result<HashMap<u16, String>> {
    let bytes = std::fs::read(path)?;
    parse_names(&bytes)
}

pub fn parse_names(bytes: &[u8]) -> Result<HashMap<u16, String>> {
    let text = decode(bytes);
    // roxmltree only reads UTF-8 text and does not accept an encoding
    // other than UTF-8 in the declaration, so drop the declaration.
    let text = strip_declaration(&text);
    let doc =
        roxmltree::Document::parse(text).map_err(|e| Error::Format(format!("items.xml: {e}")))?;

    let mut names = HashMap::new();
    for item in doc
        .root_element()
        .children()
        .filter(|n| n.has_tag_name("item"))
    {
        let Some(name) = item.attribute("name") else {
            continue;
        };
        let parse = |attr: &str| {
            item.attribute(attr)
                .and_then(|v| v.trim().parse::<u16>().ok())
        };
        if let Some(id) = parse("id") {
            names.insert(id, name.to_string());
        } else if let (Some(from), Some(to)) = (parse("fromid"), parse("toid")) {
            for id in from..=to {
                names.insert(id, name.to_string());
            }
        }
    }
    Ok(names)
}

/// The game server's `items.xml` is ISO-8859-1. Each byte of ISO-8859-1 is
/// the Unicode code point with the same number.
fn decode(bytes: &[u8]) -> String {
    let head = &bytes[..bytes.len().min(200)];
    let head = String::from_utf8_lossy(head).to_ascii_lowercase();
    let latin1 = head.contains("iso-8859-1") || head.contains("latin1");
    match std::str::from_utf8(bytes) {
        Ok(text) if !latin1 => text.to_string(),
        _ => bytes.iter().map(|&b| b as char).collect(),
    }
}

fn strip_declaration(text: &str) -> &str {
    let trimmed = text.trim_start_matches('\u{feff}').trim_start();
    if trimmed.starts_with("<?xml")
        && let Some(end) = trimmed.find("?>")
    {
        return &trimmed[end + 2..];
    }
    trimmed
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_ids_ranges_and_latin1() {
        let mut xml = b"<?xml version=\"1.0\" encoding=\"iso-8859-1\"?>\n<items>\n".to_vec();
        xml.extend_from_slice(b"<item id=\"100\" name=\"void\"/>\n");
        xml.extend_from_slice(b"<item fromid=\"101\" toid=\"103\" name=\"earth\"/>\n");
        xml.extend_from_slice(b"<item id=\"104\" name=\"caf\xe9\"><attribute key=\"x\"/></item>\n");
        xml.extend_from_slice(b"<item id=\"bad\" name=\"skipped\"/>\n");
        xml.extend_from_slice(b"<item id=\"105\"/>\n</items>\n");

        let names = parse_names(&xml).unwrap();
        assert_eq!(names.get(&100).map(String::as_str), Some("void"));
        assert_eq!(names.get(&102).map(String::as_str), Some("earth"));
        assert_eq!(names.get(&103).map(String::as_str), Some("earth"));
        assert_eq!(names.get(&104).map(String::as_str), Some("caf\u{e9}"));
        assert!(!names.contains_key(&105));
        assert_eq!(names.len(), 5);
    }
}
