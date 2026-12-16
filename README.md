# claude-desk-clock

**Custom firmware that turns a cheap ESP8266 "smart weather clock" into a desk status screen for Claude Code.**

[Leia em português](README.pt-BR.md)

While Claude Code works, the clock shows a live card for each terminal:
- what each session is doing (editing a file, running a command, thinking);
- which one is waiting for you, and for how long;
- your weekly usage.

Between calls it is a desk clock: one of 5 clock faces or your GIFs, all set from a small web page the clock serves itself.

> Unofficial community project. Not affiliated with or endorsed by Anthropic.

![Configuration page served by the clock](docs/img/page.png)

![The five clock faces](docs/img/faces.png)

## What you get

- **Claude Code status card.** Each session gets a coloured dot and a name, plus what it is doing and for how long. When a session needs you, a big "needs you" card appears with the reason and the command it wants to run. Sessions are listed in this order: waiting, running, done, idle.
- **Choose the main screen.** Five modes:
  - "Clock only" and "GIF only" never show the card;
  - "Claude only" shows the card all the time;
  - "GIF + Claude" and "Clock + Claude" show your GIFs or the clock, and the card only when a session is waiting for you.
- **Five clock faces:**
  - Classic: time, date, temperature and weather;
  - Giant: huge hours and minutes;
  - Analog: with a seconds hand;
  - Retro: amber 7-segment LED;
  - Words: the time written out in Portuguese ("são cinco e vinte e sete da tarde").
- **GIF library.**
  - Upload GIFs by drag and drop. Anything larger than 240×240 is shrunk in the browser before it is sent; `clock_api.py gif add` does the same on the PC.
  - Alternate a list of GIFs, with seconds per item, or keep one GIF fixed. Both are kept in flash. A GIF uploaded from the page joins the list, and deleting it takes it out.
- **Configuration page served by the clock.** One HTML file stored in its flash, with nothing loaded from the internet.
  - It follows your system's light or dark theme and works on phone and desktop.
  - Settings: brightness, night mode, city and gamma.
- **Safe by design.**
  - Firmware and page updates need a password; everything else is open on your LAN.
  - Uploads are written to a temp file and only replace the old one when complete and valid.
  - A crash loop (for example a corrupt GIF) boots into a safe mode.
  - With no Wi-Fi for 3 minutes, the clock opens a rescue access point where you can change Wi-Fi or upload firmware.

## Hardware

The "Smart Weather Clock" sold online under several names. This project was built and tested on **one unit**: the JUZIPi **"SD Pro"**, running factory firmware **V1.0.6**.

| Item | Value |
|---|---|
| Chip | ESP8266 (ESP-12F), 4 MB flash (DIO, 40 MHz). The USB port is **power only** |
| Display | ST7789 240×240, no CS pin, SPI mode 3 |
| Pins | CLK 14, MOSI 13, DC 0, RST 2, backlight PWM on GPIO 5 (inverted) |

If your clock is a different model, or runs another factory version, the pins or the factory update route may differ. Read the warnings below before flashing.

## How it works

```
Claude Code hooks ──> hook_state.py ──> ~/.local/state/smart-clock/sessions/*.json
                                                   │
statusline (optional) ──> usage.json ──────────────┤
                                                   ▼
                        claude_status_daemon.py (systemd user service, 1 s loop)
                          renders a 240×240 GIF with Pillow (render.py)
                                                   │  HTTP POST /card (TTL 3 min, renewed every 1 min)
                                                   ▼
                        ESP8266 clock (firmware/): card on top, or GIFs + clock faces
```

- If the PC turns off, the card expires by itself and the clock goes back to the clock face or the GIFs, according to the mode.
- The daemon reads the mode every 30 s. In "Claude only" the card stays; in the "+ Claude" modes it is sent only while a session waits for you; in "Clock only" and "GIF only" it is never sent.

## Requirements

- **The clock**, on the same LAN as your PC.
- **A Linux PC.** The daemon uses `/proc` to tell when a Claude Code process exits, plus `systemd --user`, `notify-send`, and `pw-play` for sounds (optional). It has only been run on Fedora.
- **Python 3** with **Pillow**.
- **PlatformIO** (`pio`), to build the firmware. It downloads the pinned toolchain and libraries itself.
- **Claude Code.**
- **A free OpenWeatherMap API key**, for the weather. The factory firmware already has one if you set it up in the vendor app.
- Optional: Fira Code installed, used for the card font. It falls back to Noto Sans Mono, DejaVu Sans Mono or Liberation Mono.

## Setup, step by step

### 1. Find the clock and check the factory firmware

Find the clock's IP in your router, then:

```bash
export CLOCK_HOST=192.168.1.50          # your clock's IP; clock_api.py and the daemon read this
curl http://$CLOCK_HOST/config          # factory firmware: returns its settings as JSON
```

The factory firmware answers `/config` with the Wi-Fi name and password, and the weather key, **in plain text, with no password**. Its update route has no password either. That is one of the reasons to replace it, and it is also what makes the next step possible.

### 2. Create `firmware/include/secrets.h`

Either generate it from the factory `/config` (nothing is printed):

```bash
python3 tools/make_secrets.py $CLOCK_HOST
```

or copy `firmware/include/secrets.example.h` to `firmware/include/secrets.h` and fill it in by hand.

`secrets.h` holds:
- your Wi-Fi;
- the **OTA user and password**, used for every later update and for uploading the page;
- the rescue access point name and password;
- the weather key and city.

It is ignored by git. Keep a copy somewhere safe.

The time zone is fixed in the firmware at **UTC-3** (Brasília, no daylight saving time). Change `configTime(-3 * 3600, ...)` in `firmware/src/weather.cpp` for your zone.

### 3. Build and test

```bash
cd firmware
pio test -e native      # pure logic: network policy, card/rotation, night mode, validation, words, 7-segment
pio run -e relogio      # builds .pio/build/relogio/firmware.bin
```

The image **must be ≤ 491,520 bytes (480 KB)**. An OTA update needs the new image to fit next to the running one (the factory image is ~489 KB). Library versions are pinned in `platformio.ini`; the memory figures below assume them.

### 4. First flash: through the factory update route

The factory V1.0.6 accepts a firmware upload at `/update_ota`:
- as multipart field `update`;
- with no password;
- **the file name must start with `SDP`**.

```bash
cp .pio/build/relogio/firmware.bin /tmp/SDP_custom.bin
curl -m 120 -F "update=@/tmp/SDP_custom.bin" -w "%{http_code}\n" http://$CLOCK_HOST/update_ota
# wait up to 90 s
curl http://$CLOCK_HOST/status          # {"version":"0.5.1", ...}
```

From now on, updates go through **our** OTA, which needs the password from `secrets.h`:

```bash
python3 ../clock_api.py ota .pio/build/relogio/firmware.bin
```

> **Read before flashing.**
> - There is no undo button.
> - We could not try the factory route on other models or versions.
> - If a build of yours hangs before Wi-Fi comes up, the only way back is to open the case and flash over serial: a 3.3 V USB-serial adapter, with GPIO0 to GND at power-up.
> - Test every change with `pio test` first. Make your second flash the same base with the version bumped, to prove OTA works before adding features.

### 5. Upload the configuration page

```bash
python3 clock_api.py www firmware/www/index.html     # same OTA password, 64 KB max
```

Open `http://<clock-ip>/`. Without the page, the clock serves a minimal built-in one.

### 6. Mascot GIFs (optional)

See [`assets/clawd/CREDITS.md`](assets/clawd/CREDITS.md). They are not redistributed here; without them the card simply has no mascot.

### 7. Claude Code hooks

Add to `~/.claude/settings.json`, with your own path to `hook_state.py`:

```json
{
  "hooks": {
    "SessionStart":       [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py SessionStart", "timeout": 5, "async": true}]}],
    "UserPromptSubmit":   [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py UserPromptSubmit", "timeout": 5, "async": true}]}],
    "PreToolUse":         [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py PreToolUse", "timeout": 5, "async": true}]}],
    "PostToolUse":        [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py PostToolUse", "timeout": 5, "async": true}]}],
    "PostToolUseFailure": [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py PostToolUseFailure", "timeout": 5, "async": true}]}],
    "PermissionRequest":  [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py PermissionRequest", "timeout": 5, "async": true}]}],
    "Stop":               [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py Stop", "timeout": 5, "async": true}]}],
    "Notification":       [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py Notification", "timeout": 5, "async": true}]}],
    "SessionEnd":         [{"hooks": [{"type": "command", "command": "python3 -I /path/to/claude-desk-clock/hook_state.py SessionEnd", "timeout": 5, "async": true}]}]
  }
}
```

- The hook never fails: any error exits 0.
- It writes one JSON file per session. Each holds:
  - the tool in use, with a short summary of its input;
  - the prompt (first 80 characters);
  - the turn start time;
  - the PID of the `claude` process.
- Nothing leaves your PC except what is drawn on the clock.

### 8. Weekly usage (optional)

The top bar shows your weekly limit. The cheapest source is Claude Code's status line, which receives `rate_limits` on every refresh. Add this to your status line script (it reads the JSON from stdin, needs `jq`):

```bash
input=$(cat)
pct=$(jq -r '.rate_limits.seven_day.used_percentage // empty' <<<"$input")
reset=$(jq -r '.rate_limits.seven_day.resets_at // "null"' <<<"$input")
dir="$HOME/.local/state/smart-clock"
if [ -n "$pct" ] && [ -d "$dir" ]; then
  printf '{"fetched_at": %s, "source": "statusline", "usage": {"seven_day": {"pct": %.0f, "resets_at": %s}}}' \
    "$(date +%s)" "$pct" "$reset" > "$dir/usage.json.$$" && mv -f "$dir/usage.json.$$" "$dir/usage.json"
fi
```

If nothing updates that file for 30 min, the daemon asks `api.anthropic.com/api/oauth/usage` directly, using the token in `~/.claude/.credentials.json`. That API often answers 429, so the daemon backs off after a failure, up to 1 h.

### 9. Run the daemon as a user service

`~/.config/systemd/user/smart-clock-status.service`:

```ini
[Unit]
Description=Claude Code status on the desk clock
After=network-online.target

[Service]
Type=simple
Environment=CLOCK_HOST=192.168.1.50
WorkingDirectory=/path/to/claude-desk-clock
ExecStart=/usr/bin/python3 /path/to/claude-desk-clock/claude_status_daemon.py
Restart=always
RestartSec=10

[Install]
WantedBy=default.target
```

```bash
systemctl --user daemon-reload
systemctl --user enable --now smart-clock-status
journalctl --user -u smart-clock-status -f
```

- **Sounds.** The daemon plays a sound when a session starts waiting for you and when a running one finishes. Add `Environment=SMART_CLOCK_SOUND=0` to turn them off.
- **Desktop notification.** If the clock stops answering for 10 min you get a desktop notification, and another one when it comes back.

## The status card

- **List mode** (normal).
  - The top bar shows weekly usage and when it resets.
  - Each terminal gets one line with:
    - a dot in its state colour (yellow waiting, orange running, green done, grey idle);
    - the session name;
    - how long it has been in that state;
    - what it is doing.
  - The bottom bar shows a summary ("2 RODANDO · 1 PRONTO", 2 running and 1 done) and the time.
- **Card mode** (when a session needs you). It shows:
  - "PRECISA DE VOCÊ" (needs you) and the session name, large;
  - the reason ("Pediu permissão", asked for permission);
  - a chip with the tool and command;
  - how long it has been waiting.
- **Activity.** Examples: "Editando Hero.tsx" (editing), "Bash · npm test", "Pensando" (thinking), "Pronto" (done).
- **Session name.** The name you gave it with `/rename`; otherwise the title Claude Code generated; otherwise the folder name. Long names shrink, then drop filler words, and only then get cut.
- **Esc and denied permissions.** Claude Code fires no "stop" event in these cases, but it writes "[Request interrupted by user]" to the transcript. The daemon reads it, so the terminal shows "Interrompido" (interrupted) instead of hanging in "waiting".

The card's text is in Portuguese, the author's language. The strings are in `render.py` and `status.py`, if you want to translate them.

## Configuration page and API

The page at `http://<clock-ip>/` has four tabs:
- **Status:** what is on screen, with a live miniature, and the **main screen** mode.
- **Rotation:** alternate the list (order, seconds per item, add and remove) or keep one GIF fixed.
- **GIFs:** upload by drag and drop (larger GIFs are shrunk in the browser), and delete.
- **Settings:** clock face, brightness, night mode, city and gamma.

The clock serves one client at a time, so the page sends its requests one by one.

HTTP API (port 80). Errors come back as HTTP error codes with a short message:
- 400: invalid input;
- 401: password;
- 404: not found;
- 413: GIF over 240×240 or page over 64 KB;
- 507: no space.

| Route | What it does |
|---|---|
| `GET /status` | version, free heap and flash, Wi-Fi signal, reconnects, current screen (`card`, `gif:<name>`, `weather`), card expiry, gamma, safe mode, `mode`, `face`, `gif_fixed`, `temp`, `weather_desc` |
| `POST /card?ttl=S&urgent=0\|1` (multipart `file`) | stores the card GIF for S seconds (1–3600); it shows according to `mode` |
| `GET /card/keep?ttl=S` | renews it; 404 if it already expired |
| `GET /card/clear`, `GET /card/file` | removes the card / returns it |
| `POST /gif/upload` (multipart `file`, `?name=`) | stores a GIF up to 240×240 in `/gifs/`; keeps 64 KB free |
| `GET /gif/list`, `GET /gif/delete?name=`, `GET /gif/file?name=` | the library |
| `GET /rotation`, `POST /rotation` (JSON) | `[{"type":"gif","name":"x.gif","seconds":60}]`, up to 16; `weather` items from older versions are accepted and skipped; empty = clock in the GIF modes |
| `GET /settings` | current settings (no secrets) |
| `GET /set?brightness=&night_brightness=&night_start=&night_end=&city=&gamma=&mode=&face=&gif_fixed=` | brightness 0–100; night hours 0–23 (may cross midnight); weather city; gamma 1/2/4/8; `mode` 0 clock only, 1 GIF only, 2 Claude only, 3 GIF + Claude when it needs you, 4 clock + Claude when it needs you; `face` 0 Classic, 1 Giant, 2 Analog, 3 Retro, 4 Words; `gif_fixed` a GIF from the library to keep on screen, empty to alternate the list (404 if it does not exist; deleting that GIF goes back to alternating) |
| `POST /www/upload` (user + password, multipart `file`) | replaces the page (up to 64 KB) |
| `POST /update` (user + password) | firmware OTA; `GET /restart` reboots |

The same things from the command line:

```bash
python3 clock_api.py status
python3 clock_api.py gif add ~/Downloads/something.gif nice.gif     # resizes to fit 240×240
python3 clock_api.py rotation set '[{"type":"gif","name":"nice.gif","seconds":120},{"type":"gif","name":"other.gif","seconds":60}]'
python3 clock_api.py set mode=3 face=3 brightness=40
python3 clock_api.py set gif_fixed=nice.gif                                # gif_fixed= goes back to alternating
python3 push_card.py "Title" "line 1" "line 2"                     # a 60 s notice on top of everything
```

## Recovery

- **Safe mode.** If the clock reboots because of a crash (exception or watchdog), it boots ignoring the saved rotation and shows the clock only. `/status` then shows `"safe_mode":true`. To leave it, delete the suspect GIF and save the rotation again (or pick the mode again); the page's "Save" button stays enabled in safe mode for this.
- **Rescue access point.** If Wi-Fi does not connect within 3 min of power-up, the clock opens the network from `AP_SSID`/`AP_PASS` and says so on screen. At `http://192.168.4.1/` you can change the Wi-Fi or upload firmware.
- **Wi-Fi drops.** The clock reconnects by itself, and reboots after 10 min disconnected.
- **Back to factory.** The vendor publishes firmware at github.com/JUZIPi-tech/SD_PRO (V1.1.8; we never ran it). Flash it with `clock_api.py ota`. Expect the vendor's setup access point, because the file system changes.

## Numbers and limits

- **GIF space.** The library holds about 1.8 MB (64 KB stay free as a reserve). A 480×480 GIF of about 100 frames shrinks to 0.7–1.1 MB, so expect two or three of those. The page shrinks GIFs of up to 300 frames; longer ones go through `clock_api.py gif add`.
- **Memory.** Measured on 0.5.0: ~40 KB free heap on a clock face and ~16.5 KB with a GIF or the card playing. OTA works in both cases (tested on 0.4.1, which uses the same RAM). On the ESP8266, string literals and libm's `sinf`/`cosf` tables (~1 KB) live in RAM, so the analog face uses its own small sine approximation.
- **Flash wear.** The card is rewritten to flash on every change (at least 5 s apart, 20 s if only the tool changed), always to the same file. LittleFS spreads the wear.
- **No password on most of the API.** Only the OTA and the page upload ask for one. Keep the clock on a network you trust.
- **One client at a time.** That is how `ESP8266WebServer` works.
- **Sources.** Weather comes from OpenWeatherMap every 10 min. Time comes over NTP (`pool.ntp.org`).

## How it was built

The whole project was designed and built with Claude Code in pair-programming sessions. It follows a short design doc, then a plan, then test-first execution, then an independent review. The design documents and plans are in `docs/` (in Portuguese). They record every decision, including the ones that went wrong, such as the factory display calibration that turned orange into blue, or the browser GIF decoder that only exists on HTTPS pages (the clock serves plain HTTP, so the page now reads GIFs with its own code).

Tests:

```bash
cd firmware && pio test -e native            # firmware logic
python3 -m unittest discover -s tests        # PC side (the page's GIF tests need Node; skipped without it)
```

## License

MIT, for the code and docs in this repository. It does not cover the Claude mascot (Anthropic's character), nor the vendor's firmware, manual or web interface, none of which are included.
