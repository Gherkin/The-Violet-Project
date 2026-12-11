//! The node tree format that OTB (and OTBM) files use.
//!
//! A file starts with a 4-byte identifier, followed by one root node. A node
//! is `NODE_START`, a type byte, the node's data, its child nodes, and
//! `NODE_END`. Inside a node, a data byte equal to one of the three special
//! bytes is written with `ESCAPE` in front of it.
//!
//! Port of `OTLib/Utils/BinaryTreeReader.cs` and `BinaryTreeWriter.cs`.

use crate::{Error, Result};

pub const NODE_START: u8 = 0xFE;
pub const NODE_END: u8 = 0xFF;
pub const ESCAPE: u8 = 0xFD;

#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Node {
    /// The type byte that follows `NODE_START`.
    pub kind: u8,
    /// The node's own data, unescaped. Data that comes after a child node is
    /// appended here too.
    pub data: Vec<u8>,
    pub children: Vec<Node>,
}

/// Parses a whole file. Returns the 4-byte identifier and the root node.
pub fn parse(bytes: &[u8]) -> Result<(u32, Node)> {
    let header = bytes.get(0..4).ok_or(Error::UnexpectedEnd)?;
    let identifier = u32::from_le_bytes([header[0], header[1], header[2], header[3]]);

    let mut pos = 4;
    if bytes.get(pos) != Some(&NODE_START) {
        return Err(Error::Format("the root node is missing".into()));
    }
    let root = parse_node(bytes, &mut pos)?;
    Ok((identifier, root))
}

/// Parses the node that starts at `bytes[*pos]`, which must be `NODE_START`.
fn parse_node(bytes: &[u8], pos: &mut usize) -> Result<Node> {
    *pos += 1;
    let kind = read_data_byte(bytes, pos)?;
    let mut node = Node {
        kind,
        ..Node::default()
    };

    loop {
        match *bytes.get(*pos).ok_or(Error::UnexpectedEnd)? {
            NODE_START => node.children.push(parse_node(bytes, pos)?),
            NODE_END => {
                *pos += 1;
                return Ok(node);
            }
            _ => node.data.push(read_data_byte(bytes, pos)?),
        }
    }
}

fn read_data_byte(bytes: &[u8], pos: &mut usize) -> Result<u8> {
    let mut byte = *bytes.get(*pos).ok_or(Error::UnexpectedEnd)?;
    *pos += 1;
    if byte == ESCAPE {
        byte = *bytes.get(*pos).ok_or(Error::UnexpectedEnd)?;
        *pos += 1;
    }
    Ok(byte)
}

/// Writes a whole file: the identifier, then the root node.
pub fn write(identifier: u32, root: &Node) -> Vec<u8> {
    let mut out = Vec::new();
    out.extend_from_slice(&identifier.to_le_bytes());
    write_node(&mut out, root);
    out
}

fn write_node(out: &mut Vec<u8>, node: &Node) {
    out.push(NODE_START);
    write_escaped(out, &[node.kind]);
    write_escaped(out, &node.data);
    for child in &node.children {
        write_node(out, child);
    }
    out.push(NODE_END);
}

fn write_escaped(out: &mut Vec<u8>, bytes: &[u8]) {
    for &byte in bytes {
        if matches!(byte, NODE_START | NODE_END | ESCAPE) {
            out.push(ESCAPE);
        }
        out.push(byte);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn special_bytes_are_escaped_and_read_back() {
        let root = Node {
            kind: 0,
            data: vec![1, NODE_START, 2, NODE_END, ESCAPE],
            children: vec![Node {
                kind: NODE_END,
                data: vec![ESCAPE, ESCAPE],
                children: vec![],
            }],
        };
        let bytes = write(0, &root);
        assert_eq!(
            bytes,
            vec![
                0, 0, 0, 0, // identifier
                NODE_START, 0, 1, ESCAPE, NODE_START, 2, ESCAPE, NODE_END, ESCAPE, ESCAPE,
                NODE_START, ESCAPE, NODE_END, ESCAPE, ESCAPE, ESCAPE, ESCAPE, NODE_END, //
                NODE_END,
            ]
        );
        assert_eq!(parse(&bytes).unwrap(), (0, root));
    }

    #[test]
    fn truncated_file_is_an_error() {
        let bytes = [0, 0, 0, 0, NODE_START, 0, 1, 2];
        assert!(matches!(parse(&bytes), Err(Error::UnexpectedEnd)));
    }
}
