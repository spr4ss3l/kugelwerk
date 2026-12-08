# How the DIY film upload works (Govee H6850, Bluetooth LE and Wi-Fi)

Everything here was worked out on a real **H6850** pair of ball lights (December 2026). Other models
may use the same scheme with a different image size – untested.

## 1. Connection

| | UUID |
|---|---|
| Service | `00010203-0405-0607-0809-0a0b0c0d1910` |
| Write | `00010203-0405-0607-0809-0a0b0c0d2b11` |
| Notify (answers) | `00010203-0405-0607-0809-0a0b0c0d2b10` |
| Version | `00010203-0405-0607-0809-0a0b0c0d2b12` – byte 1 = `02` → encrypted protocol v2 |

Advertised names start with `ihoment`, `Govee`, `GBK` or `GVH`.

### Protocol v2 (encrypted)

The H6850 drops plain-text packets. The handshake and the per-packet encryption follow
[lasswellt/govee-homeassistant](https://github.com/lasswellt/govee-homeassistant) (`api/ble_crypto.py`, MIT),
which also publishes the two fixed keys shipped inside the Govee app:

- handshake key `fc03783c7c42cb83e202a1643648aff6`
- device key `ae028b630bae6ecc4bff1b249e22f955`

1. Send `e7 11 01 <12-byte IV> 10` + AES-GCM(handshake key, IV, 8 random bytes `tx`, AAD = those 16 header bytes).
2. The lamp answers `e7 11 00 <12-byte IV> …`; decrypt with the same key (AAD = the first 15 bytes) →
   `rx` (8 bytes) + device info (the first 5 bytes are the model, e.g. `H6850`).
3. Session key = AES-ECB(device key, first 16 bytes of the device info).
4. Every following packet: `<counter u32 BE>` + AES-GCM(session key, IV = `tx` + counter, plain packet, AAD = counter).
   Answers are decrypted the same way with `rx`.

A keepalive `aa 01` (padded, see below) every 2 s keeps the link open.

## 2. Packets

Short commands are 20 bytes: up to 19 data bytes, zero padded, then an XOR of the 19 bytes.

| Command | Meaning |
|---|---|
| `aa 01` | keepalive |
| `33 05 0a fe` | show the uploaded DIY scene |

## 3. The film ("scene parameter")

```
50 5e 02 01 01 01 0d 01 <n>          head, n = number of frames (max 10)
then for every frame:
  <size u16 LE> 00 <png length u16 LE> <PNG> <9-byte tail>
     size = 3 + png length + 9
  tail = 00 <transition> 64 01 ff <duration ms u16 LE> 00 00
     transition 00 = hard cut, 32 = soft fade
```

- PNG: **28 × 10, 8-bit RGB, no alpha**. Columns 0–13 are ball 1, columns 14–27 ball 2. Each column is
  one vertical stripe around the ball, rows run top to bottom.
- **At most 10 frames.** 14 frames were acknowledged but the lamp showed nothing.
- A single frame is sent as a film of two identical frames.
- Head byte 7: `01` = film (frames one after another). `00` would be the layered format of Govee's own
  scenes (every layer with its own built-in effect).

## 4. Upload (command A4 / 58)

The effect bytes = the scene parameter **without the leading `50`**, plus one trailing `00`. They are cut into packets:

```
first:   a4 00 00 01 <packet count u16 LE> 58 <12 bytes> <xor>
middle:  a4 <index u16 LE> <16 bytes> <xor>
last:    a4 ff ff <rest> <xor>              (may be shorter than 20 bytes)
```

Send with ~60 ms between packets. The lamp answers `a4 58 00` (accepted) or `a4 58 01` (refused).
Wait ~600 ms, then send `33 05 0a fe`; the lamp answers `33 05 00` and starts the film. It keeps playing
on its own, also after the phone disconnects.

**Note:** there is only one slot. The film replaces the scene stored on the lamp. Picking a scene in the
Govee app uploads it again.

## 5. Over Wi-Fi (Govee LAN API)

Works since December 2026: the **same A4/58 packets** go through the LAN API. Turn on "LAN Control" for the lamp
in the Govee app; commands go as UDP JSON to port **4003** of the lamp:

```
{"msg":{"cmd":"ptReal","data":{"command":["<base64 of a 20-byte packet>", ...]}}}
```

What matters:

- **Pad every packet to 20 bytes**, also the short last one (`a4 ff ff <rest> 00 … <xor>`, XOR over the 19 bytes).
- **Small messages.** One message with 20 packets (≈ 630 bytes) arrives, 40 packets (≈ 1.3 KB) do not.
  Big films with 20 per message lost parts: the lamp stopped its old film but never showed the new one.
  **10 packets per message, 150 ms apart**, worked every time, also for the largest film (10 frames, ~250 packets).
- After the last upload message wait ~600 ms, then send `33 05 0a fe` in its own message.
- A lamp that is switched off shows nothing – send `{"msg":{"cmd":"turn","data":{"value":1}}}` first.
- No answer comes back over Wi-Fi; after about 5 seconds the ball plays the film.

`kugelwerk.py --wifi <ip>` does exactly this (`wifi_messages()`).

## 6. What did *not* work

- Uploading a whole *scene* through Wi-Fi with the `a3` scene upload: the lamp only takes the scene *code* and
  plays the scene it already has stored; our data is ignored. (The A4/58 DIY upload above is the way.)
- Sending our own data with the `a3` scene upload (the one govee2mqtt uses for stored scenes): acknowledged,
  but nothing visible changes.
- Plain-text BLE packets on the H6850: the lamp disconnects at once.

## Credits

- [smokkelaar/govee-individual-led-control](https://github.com/smokkelaar/govee-individual-led-control) (MIT) –
  showed that the H70B3 curtain takes its own images through `A4`/`58` packets; that was the key idea.
- [lasswellt/govee-homeassistant](https://github.com/lasswellt/govee-homeassistant) (MIT) – encrypted BLE protocol v2.
- [wez/govee2mqtt](https://github.com/wez/govee2mqtt) (MIT) – scene packet layout (`a3`), XOR checksum.
