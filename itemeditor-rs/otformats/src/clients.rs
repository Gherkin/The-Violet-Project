//! The client versions the editor can read. Port of
//! `itemeditor/Plugins/PluginOne.xml`, the clients with the 8.00 to 8.55
//! dat format.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct SupportedClient {
    /// For example 800 for client 8.00.
    pub version: u32,
    pub description: &'static str,
    /// The OTB minor version that belongs to this client.
    pub otb_version: u32,
    pub dat_signature: u32,
    pub spr_signature: u32,
}

const fn client(
    version: u32,
    description: &'static str,
    otb_version: u32,
    dat_signature: u32,
    spr_signature: u32,
) -> SupportedClient {
    SupportedClient {
        version,
        description,
        otb_version,
        dat_signature,
        spr_signature,
    }
}

pub const CLIENTS: &[SupportedClient] = &[
    client(800, "Client 8.00", 7, 0x467FD7E6, 0x467F9E74),
    client(810, "Client 8.10", 8, 0x475D3747, 0x475D0B01),
    client(811, "Client 8.11", 9, 0x47F60E37, 0x47EBB9B2),
    client(820, "Client 8.20", 10, 0x486905AA, 0x4868ECC9),
    client(830, "Client 8.30", 11, 0x48DA1FB6, 0x48C8E712),
    client(840, "Client 8.40", 12, 0x493D607A, 0x493D4E7C),
    client(841, "Client 8.41", 13, 0x49B7CC19, 0x49B140EA),
    client(842, "Client 8.42", 14, 0x49C233C9, 0x49B140EA),
    client(850, "Client 8.50 v1", 15, 0x4A49C5EB, 0x4A44FD4E),
    client(850, "Client 8.50 v2", 15, 0x4A4CC0DC, 0x4A44FD4E),
    client(850, "Client 8.50 v3", 15, 0x4AE97492, 0x4ACB5230),
    client(854, "Client 8.54 v1", 16, 0x4B1E2CAA, 0x4B1E2C87),
    client(854, "Client 8.54 v2", 16, 0x4B0D46A9, 0x4B0D3AFF),
    client(854, "Client 8.54 v3", 17, 0x4B28B89E, 0x4B1E2C87),
    client(855, "Client 8.55", 18, 0x4B98FF53, 0x4B913871),
];

pub fn by_signatures(dat_signature: u32, spr_signature: u32) -> Option<&'static SupportedClient> {
    CLIENTS
        .iter()
        .find(|c| c.dat_signature == dat_signature && c.spr_signature == spr_signature)
}

/// The first client for an OTB minor version, as the C# editor picks it.
pub fn by_otb_version(otb_version: u32) -> Option<&'static SupportedClient> {
    CLIENTS.iter().find(|c| c.otb_version == otb_version)
}
