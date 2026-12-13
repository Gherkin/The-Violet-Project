//! A small blocking client for the `/api/v1` endpoints.

use serde::{Serialize, de::DeserializeOwned};
use tvp_core::dto::ErrorBody;
use ureq::{Agent, Body, http::Response};

pub struct Client {
    agent: Agent,
    base: String,
    token: String,
}

impl Client {
    pub fn new(base: &str, token: String) -> Self {
        let config = Agent::config_builder()
            // Read error bodies instead of turning 4xx/5xx into ureq errors.
            .http_status_as_error(false)
            .build();
        Self {
            agent: Agent::new_with_config(config),
            base: base.trim_end_matches('/').to_string(),
            token,
        }
    }

    fn url(&self, path: &str) -> String {
        format!("{}/api/v1{}", self.base, path)
    }

    fn auth(&self) -> String {
        format!("Bearer {}", self.token)
    }

    pub fn get<T: DeserializeOwned>(
        &self,
        path: &str,
        query: &[(&str, String)],
    ) -> Result<T, String> {
        let mut req = self
            .agent
            .get(self.url(path))
            .header("Authorization", self.auth());
        for (k, v) in query {
            req = req.query(*k, v);
        }
        let resp = req.call().map_err(|e| self.transport_error(e))?;
        read(resp)
    }

    pub fn post<B: Serialize, T: DeserializeOwned>(
        &self,
        path: &str,
        body: &B,
    ) -> Result<T, String> {
        let resp = self
            .agent
            .post(self.url(path))
            .header("Authorization", self.auth())
            .send_json(body)
            .map_err(|e| self.transport_error(e))?;
        read(resp)
    }

    pub fn patch<B: Serialize, T: DeserializeOwned>(
        &self,
        path: &str,
        body: &B,
    ) -> Result<T, String> {
        let resp = self
            .agent
            .patch(self.url(path))
            .header("Authorization", self.auth())
            .send_json(body)
            .map_err(|e| self.transport_error(e))?;
        read(resp)
    }

    fn transport_error(&self, e: ureq::Error) -> String {
        format!("cannot reach the API at {}: {e}", self.base)
    }
}

fn read<T: DeserializeOwned>(mut resp: Response<Body>) -> Result<T, String> {
    let status = resp.status();
    let text = resp
        .body_mut()
        .read_to_string()
        .map_err(|e| format!("cannot read the response: {e}"))?;
    if status.is_success() {
        return serde_json::from_str(&text)
            .map_err(|e| format!("unexpected response ({e}): {text}"));
    }
    match serde_json::from_str::<ErrorBody>(&text) {
        Ok(err) => Err(err.message),
        Err(_) => Err(format!("HTTP {status}: {text}")),
    }
}

/// Percent-encodes one path segment (a player name may contain spaces).
pub fn segment(s: &str) -> String {
    let mut out = String::with_capacity(s.len());
    for b in s.bytes() {
        if b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.' | b'~') {
            out.push(char::from(b));
        } else {
            out.push_str(&format!("%{b:02X}"));
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::segment;

    #[test]
    fn encodes_spaces_and_slashes() {
        assert_eq!(segment("Foo Bar"), "Foo%20Bar");
        assert_eq!(segment("a/b"), "a%2Fb");
    }
}
