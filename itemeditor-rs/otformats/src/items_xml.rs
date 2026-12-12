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

/// A `<attribute key="" value="">` element. `field` attributes hold more of
/// them as children.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct XmlAttr {
    pub key: String,
    pub value: String,
    pub children: Vec<XmlAttr>,
}

impl XmlAttr {
    pub fn new(key: &str, value: &str) -> XmlAttr {
        XmlAttr {
            key: key.to_string(),
            value: value.to_string(),
            children: Vec::new(),
        }
    }
}

/// An `<item>` element: its own XML attributes (`id`, `name`, `article`
/// and so on, in file order) and its `<attribute>` children.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct XmlItem {
    pub props: Vec<(String, String)>,
    pub attributes: Vec<XmlAttr>,
}

impl XmlItem {
    pub fn new(id: u16, name: &str) -> XmlItem {
        XmlItem {
            props: vec![
                ("id".into(), id.to_string()),
                ("name".into(), name.to_string()),
            ],
            attributes: Vec::new(),
        }
    }

    pub fn prop(&self, name: &str) -> Option<&str> {
        self.props
            .iter()
            .find(|(k, _)| k == name)
            .map(|(_, v)| v.as_str())
    }

    /// Sets a property, or removes it when `value` is empty.
    pub fn set_prop(&mut self, name: &str, value: &str) {
        if value.is_empty() {
            self.props.retain(|(k, _)| k != name);
        } else if let Some((_, v)) = self.props.iter_mut().find(|(k, _)| k == name) {
            *v = value.to_string();
        } else {
            self.props.push((name.to_string(), value.to_string()));
        }
    }

    /// The server ids this element describes, as `id`, or `fromid` to
    /// `toid`.
    pub fn id_range(&self) -> Option<(u16, u16)> {
        let parse = |name| self.prop(name).and_then(|v| v.trim().parse::<u16>().ok());
        match parse("id") {
            Some(id) => Some((id, id)),
            None => Some((parse("fromid")?, parse("toid")?)),
        }
    }

    pub fn covers(&self, id: u16) -> bool {
        self.id_range()
            .is_some_and(|(from, to)| (from..=to).contains(&id))
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Entry {
    Comment(String),
    Item(XmlItem),
}

/// The whole `items.xml`, for editing and writing back. Blank lines and
/// indentation are not kept; the comments between items are.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ItemsXml {
    pub entries: Vec<Entry>,
    /// The file is ISO-8859-1, as the game server's is. Otherwise UTF-8.
    pub latin1: bool,
}

impl ItemsXml {
    pub fn read(path: &Path) -> Result<ItemsXml> {
        ItemsXml::parse(&std::fs::read(path)?)
    }

    /// Fails on an element that writing the file again would lose: one in
    /// `<items>` that is not an `<item>`, or in an `<item>` that is not an
    /// `<attribute>` with a key and a value. Also fails on a comment, an
    /// instruction or text inside an `<item>` or `<attribute>`, and on
    /// XML attributes on `<items>`.
    pub fn parse(bytes: &[u8]) -> Result<ItemsXml> {
        let latin1 = is_latin1(bytes);
        let text = decode(bytes);
        let doc = roxmltree::Document::parse(strip_declaration(&text))
            .map_err(|e| Error::Format(format!("items.xml: {e}")))?;
        let bad = |what: &str, node: roxmltree::Node| {
            Error::Format(format!(
                "items.xml line {}: {what}",
                doc.text_pos_at(node.range().start).row
            ))
        };

        if doc.root_element().attributes().count() > 0 {
            return Err(bad("XML attributes on <items>", doc.root_element()));
        }
        let mut entries = Vec::new();
        for node in doc.root_element().children() {
            if node.is_comment() {
                entries.push(Entry::Comment(node.text().unwrap_or("").to_string()));
            } else if node.is_element() {
                if !node.has_tag_name("item") {
                    return Err(bad("an element that is not <item>", node));
                }
                let props = node
                    .attributes()
                    .map(|a| (a.name().to_string(), a.value().to_string()))
                    .collect();
                let attributes = parse_attributes(node, &bad)?;
                entries.push(Entry::Item(XmlItem { props, attributes }));
            }
        }
        Ok(ItemsXml { entries, latin1 })
    }

    pub fn items(&self) -> impl Iterator<Item = &XmlItem> {
        self.entries.iter().filter_map(|e| match e {
            Entry::Item(item) => Some(item),
            Entry::Comment(_) => None,
        })
    }

    /// The index in `entries` of the element for a server id.
    pub fn find(&self, id: u16) -> Option<usize> {
        self.entries
            .iter()
            .position(|e| matches!(e, Entry::Item(item) if item.covers(id)))
    }

    pub fn item_mut(&mut self, index: usize) -> Option<&mut XmlItem> {
        match self.entries.get_mut(index)? {
            Entry::Item(item) => Some(item),
            Entry::Comment(_) => None,
        }
    }

    /// Adds an element after the last one with a lower id, so the file
    /// stays in id order. Returns its index in `entries`.
    pub fn insert(&mut self, item: XmlItem) -> usize {
        let id = item.id_range().map_or(u16::MAX, |(from, _)| from);
        let after = self.entries.iter().rposition(
            |e| matches!(e, Entry::Item(i) if i.id_range().is_some_and(|(f, _)| f < id)),
        );
        // If every id is higher, at the first element, which is after any
        // comment that heads the file.
        let first_item = self
            .entries
            .iter()
            .position(|e| matches!(e, Entry::Item(_)))
            .unwrap_or(self.entries.len());
        let at = after.map_or(first_item, |i| i + 1);
        self.entries.insert(at, Entry::Item(item));
        at
    }

    pub fn names(&self) -> HashMap<u16, String> {
        let mut names = HashMap::new();
        for item in self.items() {
            if let (Some(name), Some((from, to))) = (item.prop("name"), item.id_range()) {
                for id in from..=to {
                    names.insert(id, name.to_string());
                }
            }
        }
        names
    }

    /// The file as bytes. Fails if a character does not fit ISO-8859-1.
    pub fn to_bytes(&self) -> Result<Vec<u8>> {
        let mut out = String::new();
        let encoding = if self.latin1 { "iso-8859-1" } else { "utf-8" };
        out.push_str(&format!(
            "<?xml version=\"1.0\" encoding=\"{encoding}\"?>\n<items>\n"
        ));
        for entry in &self.entries {
            match entry {
                Entry::Comment(text) => out.push_str(&format!("\t<!--{text}-->\n")),
                Entry::Item(item) => write_item(&mut out, item),
            }
        }
        out.push_str("</items>\n");

        if !self.latin1 {
            return Ok(out.into_bytes());
        }
        out.chars()
            .map(|c| {
                u8::try_from(u32::from(c)).map_err(|_| {
                    Error::Format(format!("'{c}' cannot be written in an ISO-8859-1 file"))
                })
            })
            .collect()
    }
}

fn parse_attributes<'a>(
    parent: roxmltree::Node<'a, '_>,
    bad: &impl Fn(&str, roxmltree::Node<'a, '_>) -> Error,
) -> Result<Vec<XmlAttr>> {
    let mut list = Vec::new();
    for node in parent.children() {
        if node.is_comment() || node.is_pi() {
            return Err(bad("a comment or instruction inside an element", node));
        }
        if node.is_text() && !node.text().unwrap_or("").trim().is_empty() {
            return Err(bad("text inside an element", node));
        }
    }
    for node in parent.children().filter(|n| n.is_element()) {
        let (Some(key), Some(value)) = (node.attribute("key"), node.attribute("value")) else {
            return Err(bad("an element without key and value", node));
        };
        if !node.has_tag_name("attribute") || node.attributes().count() != 2 {
            return Err(bad("an <attribute> with other XML attributes", node));
        }
        list.push(XmlAttr {
            key: key.to_string(),
            value: value.to_string(),
            children: parse_attributes(node, bad)?,
        });
    }
    Ok(list)
}

fn escape(value: &str) -> String {
    value
        .replace('&', "&amp;")
        .replace('<', "&lt;")
        .replace('>', "&gt;")
        .replace('"', "&quot;")
        .replace('\n', "&#10;")
        .replace('\r', "&#13;")
        .replace('\t', "&#9;")
}

fn write_attr(out: &mut String, attr: &XmlAttr, depth: usize) {
    let tabs = "\t".repeat(depth);
    let open = format!(
        "{tabs}<attribute key=\"{}\" value=\"{}\"",
        escape(&attr.key),
        escape(&attr.value)
    );
    if attr.children.is_empty() {
        out.push_str(&format!("{open}/>\n"));
    } else {
        out.push_str(&format!("{open}>\n"));
        for child in &attr.children {
            write_attr(out, child, depth + 1);
        }
        out.push_str(&format!("{tabs}</attribute>\n"));
    }
}

fn write_item(out: &mut String, item: &XmlItem) {
    out.push_str("\t<item");
    for (name, value) in &item.props {
        out.push_str(&format!(" {name}=\"{}\"", escape(value)));
    }
    if item.attributes.is_empty() {
        out.push_str("/>\n");
        return;
    }
    out.push_str(">\n");
    for attr in &item.attributes {
        write_attr(out, attr, 2);
    }
    out.push_str("\t</item>\n");
}

fn is_latin1(bytes: &[u8]) -> bool {
    let head = &bytes[..bytes.len().min(200)];
    let head = String::from_utf8_lossy(head).to_ascii_lowercase();
    let declared = head.contains("iso-8859-1") || head.contains("latin1");
    declared || std::str::from_utf8(bytes).is_err()
}

/// The game server's `items.xml` is ISO-8859-1. Each byte of ISO-8859-1 is
/// the Unicode code point with the same number.
fn decode(bytes: &[u8]) -> String {
    if is_latin1(bytes) {
        bytes.iter().map(|&b| b as char).collect()
    } else {
        String::from_utf8_lossy(bytes).into_owned()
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

    fn violet_xml() -> Vec<u8> {
        std::fs::read(
            Path::new(env!("CARGO_MANIFEST_DIR")).join("../../gameserver/data/items/items.xml"),
        )
        .unwrap()
    }

    #[test]
    fn the_violet_file_survives_a_rewrite() {
        let bytes = violet_xml();
        let xml = ItemsXml::parse(&bytes).unwrap();
        assert!(xml.latin1);
        assert_eq!(xml.names(), parse_names(&bytes).unwrap());

        let written = xml.to_bytes().unwrap();
        let again = ItemsXml::parse(&written).unwrap();
        assert_eq!(xml, again);
        // A second rewrite changes nothing.
        assert_eq!(again.to_bytes().unwrap(), written);
    }

    #[test]
    fn writes_escaped_text_in_the_files_encoding() {
        let mut xml = ItemsXml::parse(b"<?xml version=\"1.0\" encoding=\"iso-8859-1\"?>\n<items>\n<!-- a -->\n<item id=\"1\" name=\"x\"/></items>").unwrap();
        let index = xml.find(1).unwrap();
        let item = xml.item_mut(index).unwrap();
        item.set_prop("name", "caf\u{e9} \"a\" & <b>");
        let mut field = XmlAttr::new("field", "fire");
        field.children.push(XmlAttr::new("cycles", "5"));
        item.attributes.push(field);

        let bytes = xml.to_bytes().unwrap();
        assert!(bytes.contains(&0xe9));
        assert_eq!(ItemsXml::parse(&bytes).unwrap(), xml);

        xml.item_mut(index).unwrap().set_prop("name", "\u{20ac}");
        assert!(xml.to_bytes().is_err());
    }

    #[test]
    fn refuses_what_a_rewrite_would_lose() {
        for bad in [
            "<items><other/></items>",
            "<items><item id=\"1\"><foo key=\"a\" value=\"b\"/></item></items>",
            "<items><item id=\"1\"><attribute key=\"a\"/></item></items>",
            "<items><item id=\"1\"><attribute key=\"a\" value=\"b\" x=\"y\"/></item></items>",
            "<items><item id=\"1\"><!-- <attribute key=\"a\" value=\"b\"/> --></item></items>",
            "<items><item id=\"1\"><attribute key=\"a\" value=\"b\"><!-- c --></attribute></item></items>",
            "<items><item id=\"1\">text</item></items>",
            "<items x=\"y\"><item id=\"1\"/></items>",
        ] {
            assert!(ItemsXml::parse(bad.as_bytes()).is_err(), "{bad}");
        }
    }

    #[test]
    fn keeps_whitespace_characters_in_values() {
        let xml = ItemsXml::parse(
            b"<items><item id=\"1\"><attribute key=\"description\" value=\"a&#10;b&#9;c\"/></item></items>",
        )
        .unwrap();
        let written = xml.to_bytes().unwrap();
        assert!(String::from_utf8_lossy(&written).contains("a&#10;b&#9;c"));
        assert_eq!(ItemsXml::parse(&written).unwrap(), xml);
    }

    #[test]
    fn inserts_in_id_order() {
        let mut xml =
            ItemsXml::parse(b"<items><!-- c --><item id=\"1\"/><item id=\"5\"/></items>").unwrap();
        let at = xml.insert(XmlItem::new(3, "mid"));
        assert_eq!(at, 2);
        assert_eq!(xml.find(3), Some(2));
        let first = xml.insert(XmlItem::new(0, "zero"));
        // After the comment, which is entry 0.
        assert_eq!(first, 1);
    }
}
