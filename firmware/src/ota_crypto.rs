//! Utilitas kriptografi dan pengkodean `#![no_std]` bebas heap untuk OTA (Chapter 10):
//! 1. **SHA-256** sesuai standar FIPS 180-4 (streaming chunk maupun seluruh binary firmware).
//! 2. **Hexadecimal** 64-karakter (`[u8; 32]` <-> `&str`).
//! 3. **Base64** decoder sesuai RFC 4648 untuk muatan `ota/chunk` (`chunk_encoding: "base64"`).

/// Galat penguraian Hex atau Base64 pada paket OTA.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CryptoParseError {
    PanjangHexTidakValid,
    KarakterHexTidakValid,
    PanjangBase64TidakValid,
    KarakterBase64TidakValid,
    BufferKeluaranTerlaluKecil,
}

const K_SHA256: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

const H0_SHA256: [u32; 8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
];

/// Penghitung hash streaming SHA-256 (FIPS 180-4) murni `#![no_std]` tanpa alokasi heap.
#[derive(Clone)]
pub struct Sha256Hasher {
    state: [u32; 8],
    blok: [u8; 64],
    pos_blok: usize,
    total_len_bytes: u64,
}

impl Sha256Hasher {
    pub const fn baru() -> Self {
        Self {
            state: H0_SHA256,
            blok: [0; 64],
            pos_blok: 0,
            total_len_bytes: 0,
        }
    }

    /// Menambahkan potongan data ke dalam perhitungan hash SHA-256.
    pub fn perbarui(&mut self, mut data: &[u8]) {
        self.total_len_bytes = self.total_len_bytes.wrapping_add(data.len() as u64);

        if self.pos_blok > 0 {
            let ruang = 64 - self.pos_blok;
            if data.len() < ruang {
                self.blok[self.pos_blok..self.pos_blok + data.len()].copy_from_slice(data);
                self.pos_blok += data.len();
                return;
            }
            self.blok[self.pos_blok..64].copy_from_slice(&data[..ruang]);
            let blok_penuh = self.blok;
            self.proses_blok(&blok_penuh);
            self.pos_blok = 0;
            data = &data[ruang..];
        }

        while data.len() >= 64 {
            let mut b = [0_u8; 64];
            b.copy_from_slice(&data[..64]);
            self.proses_blok(&b);
            data = &data[64..];
        }

        if !data.is_empty() {
            self.blok[..data.len()].copy_from_slice(data);
            self.pos_blok = data.len();
        }
    }

    /// Menyelesaikan padding FIPS 180-4 dan menghasilkan digest 32-byte.
    pub fn selesaikan(mut self) -> [u8; 32] {
        let total_bits = self.total_len_bytes.wrapping_mul(8);
        self.blok[self.pos_blok] = 0x80;
        self.pos_blok += 1;

        if self.pos_blok > 56 {
            for b in &mut self.blok[self.pos_blok..64] {
                *b = 0;
            }
            let blok_awal = self.blok;
            self.proses_blok(&blok_awal);
            self.pos_blok = 0;
        }

        for b in &mut self.blok[self.pos_blok..56] {
            *b = 0;
        }
        self.blok[56..64].copy_from_slice(&total_bits.to_be_bytes());
        let blok_akhir = self.blok;
        self.proses_blok(&blok_akhir);

        let mut out = [0_u8; 32];
        for (i, &kata) in self.state.iter().enumerate() {
            out[i * 4..(i + 1) * 4].copy_from_slice(&kata.to_be_bytes());
        }
        out
    }

    fn proses_blok(&mut self, blok: &[u8; 64]) {
        let mut w = [0_u32; 64];
        for i in 0..16 {
            let off = i * 4;
            w[i] = u32::from_be_bytes([blok[off], blok[off + 1], blok[off + 2], blok[off + 3]]);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }

        let mut a = self.state[0];
        let mut b = self.state[1];
        let mut c = self.state[2];
        let mut d = self.state[3];
        let mut e = self.state[4];
        let mut f = self.state[5];
        let mut g = self.state[6];
        let mut h = self.state[7];

        for i in 0..64 {
            let s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ ((!e) & g);
            let temp1 = h
                .wrapping_add(s1)
                .wrapping_add(ch)
                .wrapping_add(K_SHA256[i])
                .wrapping_add(w[i]);
            let s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let temp2 = s0.wrapping_add(maj);

            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(temp1);
            d = c;
            c = b;
            b = a;
            a = temp1.wrapping_add(temp2);
        }

        self.state[0] = self.state[0].wrapping_add(a);
        self.state[1] = self.state[1].wrapping_add(b);
        self.state[2] = self.state[2].wrapping_add(c);
        self.state[3] = self.state[3].wrapping_add(d);
        self.state[4] = self.state[4].wrapping_add(e);
        self.state[5] = self.state[5].wrapping_add(f);
        self.state[6] = self.state[6].wrapping_add(g);
        self.state[7] = self.state[7].wrapping_add(h);
    }
}

impl Default for Sha256Hasher {
    fn default() -> Self {
        Self::baru()
    }
}

/// Menghitung digest SHA-256 langsung untuk satu slice byte.
pub fn hitung_sha256(data: &[u8]) -> [u8; 32] {
    let mut h = Sha256Hasher::baru();
    h.perbarui(data);
    h.selesaikan()
}

/// Mengurai string heksadesimal 64-karakter menjadi digest `[u8; 32]`.
pub fn urai_sha256_hex(hex_str: &str) -> Result<[u8; 32], CryptoParseError> {
    let bersih = hex_str.trim();
    if bersih.len() != 64 {
        return Err(CryptoParseError::PanjangHexTidakValid);
    }
    let bytes = bersih.as_bytes();
    let mut out = [0_u8; 32];
    for i in 0..32 {
        let hi = nilai_nibble_hex(bytes[i * 2])?;
        let lo = nilai_nibble_hex(bytes[i * 2 + 1])?;
        out[i] = (hi << 4) | lo;
    }
    Ok(out)
}

#[inline]
fn nilai_nibble_hex(b: u8) -> Result<u8, CryptoParseError> {
    match b {
        b'0'..=b'9' => Ok(b - b'0'),
        b'a'..=b'f' => Ok(b - b'a' + 10),
        b'A'..=b'F' => Ok(b - b'A' + 10),
        _ => Err(CryptoParseError::KarakterHexTidakValid),
    }
}

#[inline]
fn nilai_sextet_b64(b: u8) -> Result<u8, CryptoParseError> {
    match b {
        b'A'..=b'Z' => Ok(b - b'A'),
        b'a'..=b'z' => Ok(b - b'a' + 26),
        b'0'..=b'9' => Ok(b - b'0' + 52),
        b'+' => Ok(62),
        b'/' => Ok(63),
        _ => Err(CryptoParseError::KarakterBase64TidakValid),
    }
}

/// Mendekode string Base64 standar (RFC 4648) ke dalam `out_buf` tanpa alokasi heap.
/// Mengembalikan jumlah byte biner hasil dekode.
pub fn dekode_base64(b64_str: &str, out_buf: &mut [u8]) -> Result<usize, CryptoParseError> {
    let bersih = b64_str.trim().as_bytes();
    if bersih.is_empty() {
        return Ok(0);
    }
    if bersih.len() % 4 != 0 {
        return Err(CryptoParseError::PanjangBase64TidakValid);
    }

    let jumlah_kuartet = bersih.len() / 4;
    let pad = if bersih[bersih.len() - 2] == b'=' && bersih[bersih.len() - 1] == b'=' {
        2
    } else if bersih[bersih.len() - 1] == b'=' {
        1
    } else {
        0
    };

    let perkiraan_out = jumlah_kuartet * 3 - pad;
    if out_buf.len() < perkiraan_out {
        return Err(CryptoParseError::BufferKeluaranTerlaluKecil);
    }

    let mut pos_out = 0usize;
    for (idx_q, k) in bersih.chunks_exact(4).enumerate() {
        let kuartet_terakhir = idx_q + 1 == jumlah_kuartet;
        if !kuartet_terakhir && (k[0] == b'=' || k[1] == b'=' || k[2] == b'=' || k[3] == b'=') {
            return Err(CryptoParseError::KarakterBase64TidakValid);
        }
        if k[0] == b'=' || k[1] == b'=' {
            return Err(CryptoParseError::KarakterBase64TidakValid);
        }

        let v0 = nilai_sextet_b64(k[0])? as u32;
        let v1 = nilai_sextet_b64(k[1])? as u32;
        let v2 = if k[2] == b'=' {
            if k[3] != b'=' {
                return Err(CryptoParseError::KarakterBase64TidakValid);
            }
            0
        } else {
            nilai_sextet_b64(k[2])? as u32
        };
        let v3 = if k[3] == b'=' {
            0
        } else {
            nilai_sextet_b64(k[3])? as u32
        };

        let triple = (v0 << 18) | (v1 << 12) | (v2 << 6) | v3;
        out_buf[pos_out] = ((triple >> 16) & 0xFF) as u8;
        pos_out += 1;

        if k[2] != b'=' {
            out_buf[pos_out] = ((triple >> 8) & 0xFF) as u8;
            pos_out += 1;
        }
        if k[3] != b'=' {
            out_buf[pos_out] = (triple & 0xFF) as u8;
            pos_out += 1;
        }
    }

    Ok(pos_out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn vektor_nist_sha256_kosong_dan_abc() {
        let kosong = hitung_sha256(b"");
        let diharapkan_kosong =
            urai_sha256_hex("e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")
                .unwrap();
        assert_eq!(kosong, diharapkan_kosong);

        let abc = hitung_sha256(b"abc");
        let diharapkan_abc =
            urai_sha256_hex("ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
                .unwrap();
        assert_eq!(abc, diharapkan_abc);

        // Uji streaming multi-blok (> 64 byte)
        let pesan_panjang = b"abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq";
        let mut h = Sha256Hasher::baru();
        h.perbarui(&pesan_panjang[..13]);
        h.perbarui(&pesan_panjang[13..41]);
        h.perbarui(&pesan_panjang[41..]);
        let diharapkan_panjang =
            urai_sha256_hex("248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1")
                .unwrap();
        assert_eq!(h.selesaikan(), diharapkan_panjang);
    }

    #[test]
    fn vektor_rfc4648_base64() {
        let mut buf = [0_u8; 32];
        let n1 = dekode_base64("Zg==", &mut buf).unwrap();
        assert_eq!(&buf[..n1], b"f");

        let n2 = dekode_base64("Zm8=", &mut buf).unwrap();
        assert_eq!(&buf[..n2], b"fo");

        let n3 = dekode_base64("Zm9vYmFy", &mut buf).unwrap();
        assert_eq!(&buf[..n3], b"foobar");

        assert_eq!(
            dekode_base64("abc", &mut buf),
            Err(CryptoParseError::PanjangBase64TidakValid)
        );
    }
}
