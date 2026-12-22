# PC Streaming in ZAKARIA VR — status, analysis, roadmap

This document records exactly what streams, how, and what was investigated
for the Moonlight/Sunshine path. Rule followed throughout: **no fake
streams** — a feature ships when its protocol is implemented and verified,
otherwise it is documented as not shipped.

##1. VNC / RFB — shipped and real

`vrcore/streaming/vnc/RfbClient.kt` + `ZRLE.kt` implement a complete
Remote Framebuffer client against the canonical rfbproto specification:

| Area | Implementation |
|---|---|
| Protocol versions |3.3 (server chooses),3.7,3.8 handshakes |
| Security | `None`(1) and `VNC-AUTH`(2): DES/ECB/NoPadding, key = first8 password bytes with each byte bit-reversed (parity handled by the DES implementation on both sides) |
| Client→server init | shared flag, then `SetPixelFormat`, `SetEncodings`, `FramebufferUpdateRequest` loop |
| Pixel format |32 bpp / depth24 / little-endian true-colour, shifts16/8/0 → wire bytes B,G,R,pad → `0xFFRRGGBB` ints |
| Encodings advertised | `0 raw`, `1 CopyRect`, `5 Hextile`, `16 ZRLE`, `221 DesktopSize`, `-224 LastRect` — Tight/JPEG deliberately **not** advertised so servers fall back to these |
| Server→client | FramebufferUpdate (incl. resize → bitmap reallocation), ColourMapEntries, Bell, ServerCutText (consumed), unknown-message safe-skip |
| ZRLE | one zlib stream per connection (Inflater reused, `reset()` per rect),64×64 tiles, sub-encodings raw / solid / packed palette (1/2/4 bits) / plain RLE / palette RLE, run-length255-continuation,3-byte CPIXEL — decoder extracted to pure `ZRLE.kt` and unit-tested with hand-encoded spec vectors |
| Delivery | reusable `IntArray` → ping-pong `Bitmap`s → `onFrame` → `BitmapTexture.submitShared` (upload/producer serialised, no per-frame allocations) |

**Verified by:** unit tests for the ZRLE decoder (raw/solid/palette/RLE/
tile-chain vectors built byte-by-byte from the spec), full compilation, and
the handshake layout review against rfbproto.rst. **Not verified against a
live server in this environment** (no VNC server reachable) — the on-device
checklist is in `TESTING.md`.

Known VNC-side gaps: no Tight/JPEG, no TLS/VeNCrypt/MSLogon, no reverse
connections, no clipboard/file transfer (cut-text is consumed only).

##2. GameStream (Sunshine / NVIDIA GameStream) — discovery & status only

What works today (`ConnectionManager`, `streaming/moonlight/GameStreamDiscovery`):

- UDP broadcast `DISCOVER` to ports47984/47998, answers parsed as XML
  (`hostname`, `uuid`, `mac`, `appcount`, `status_code` — accepted as an
  attribute or element); unit-tested with fixtures.
- Unicast probe of one host across the four GameStream service ports.
- Per-host port status (HTTPS47984 / RTSP47989 / control47990 /
  video47998) via TCP latency probes → shown in the UI diagnostics.

What is **not** shipped: pairing, app list, session launch, RTSP, control
channel, video receive. Analysis of why:

1. **Pairing is a PKI dance.** The client must generate an RSA keypair,
   fetch the server certificate over `https://host:47984`, derive a
   key from the on-screen PIN with the server's salt, exchange encrypted
   challenges, and pin the certificate. Field-level details live in the
   GPL client/server sources, not in a public wire-spec document.
2. **The stream is RTSP + UDP.** After `/launch`, the client negotiates
   RTP-ish video/audio/control channels over RTSP, then parses a
   proprietary UDP packet stream (FEC, retransmission requests, frame
   assembly) feeding MediaCodec.
3. **Nothing here can verify it.** There is no Sunshine/GFE host in this
   build environment, so any implementation would ship *untested crypto +
   untested transport* — precisely the “fake feature” this project refuses
   to ship. A broken pairing flow is worse than an honest “discovery only”.

**Roadmap (in dependency order):** certificate fetch + `/serverinfo`
parsing → pairing with on-device verification against Sunshine → app list →
RTSP launch → UDP video into `OesVideoTexture` via MediaCodec → control
channel input. Each step lands only with a green on-device test against a
real Sunshine host.

##3. What about games then?

Gaming mode today = **large curved virtual screen + Bluetooth controller +
a real stream of the PC desktop (VNC)**. For network-heavy games, VNC's
latency is higher than Moonlight's; that is stated in the UI rather than
papered over. When the Moonlight transport lands, Gaming picks it up as a
second source type.

##4. PS5 / console streaming — explicitly out of scope

- There is **no legitimate, technically supported connection method** from
  a phone app to a PS5's video stream. Sony's Remote Play uses proprietary
  authentication and platform services this project will not impersonate.
- Bypassing platform security or DRM is forbidden by the project rules —
  no PS5 compatibility is claimed anywhere in this repository.
- What a console user *can* do honestly: play on the TV, or stream a PC
  (VNC) — and future Sunshine work targets PC games only.

##5. Quality knobs

The Streaming section exposes bitrate + fps settings. They are persisted
(`Prefs.streamingBitrateKbps`, `streamingFps`) for the Moonlight transport;
the VNC path today follows the server's desktop size and chosen encoding,
and the RFB client requests incremental updates continuously.
