//! Types and game rules shared by `tvp-api` and `tvpctl`.
//!
//! The request and response types in [`dto`] are the JSON contract of the
//! HTTP API. The game rules in [`game`] mirror the C++ game server, and each
//! rule names the source it copies.

pub mod dto;
pub mod game;
pub mod validate;
