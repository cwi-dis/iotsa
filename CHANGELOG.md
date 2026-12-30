# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- ESP32 builds use Arduino core 4 (`espressif32@9.0.0`); applications need `lib_ldf_mode = deep` instead of `deep+` (#327)
- Experimental support for the ESP32-C6 (#196, #327)
- Known limitation: HTTPS together with BLE runs out of memory on the ESP32-C3 (#327)
- Triggers: `addTrigger("ring", handler)` gives a module a plain URL for curl or another device; the Ringer example rings on `/ring?alarm=20`, so Button and Ringer make a doorbell again (#183)
- LedBattery example: the Led example on a battery, with sleep and configuration mode over BLE; Led itself is now only about the LED (#183)
- Blink example: Arduino's Blink without `delay()`, interval settable over web and REST (#183)
- Web pages: `IotsaWebContext` and a default `webHandler()`; a module writes `formHandler_args(ctx)`/`formHandler_fields(ctx)`, the framework builds the page and saves the settings. NTP and Runmode use it (#183, #292)
- Right `none` (`IOTSA_RIGHT_NONE`): always granted, without logging in (#284)
- BLE client manager lists the 32 most recent named BLE devices its filter turned down (`unrecognized`: address, name, RSSI, seconds ago), e.g. a device on old firmware (#286)
- API errors say why: handlers `return apiError(status, "why")` (404, 409 not in configuration mode, ...), replies `{"iotsa_api_error": ...}` over REST/HPS/CoAP; unused fields are reported as `iotsa_api_ignored`, the CLI prints both (#280)
- `IotsaConfigFileLoad::get()` returns whether the key was present (#39)
- Breadcrumbs: what the device was doing before a watchdog reset, crash or reboot survives in RTC memory and shows on `/api/status` (#276)
- `IotsaRequest::lastError()` and `showLastResult()`: why the last outgoing request failed (HTTP and TLS error, free heap), for a module's API reply (#325)
- A log line when the time has first been synchronized over NTP, and `IotsaNtpMod::timeIsSet()`
- `tests/Fault`: a test sketch whose module deliberately blocks `loop()`, a handler or a BLE callback, sends huge replies or crashes, on request (#285)
- `iotsaLog.h`: `IOTSA_LOG`, `IOTSA_LOG_DEBUG` and per-subsystem `IOTSA_LOG_DEBUG_<X>` macros; debug logging can be switched off per device (`debugLog` on `/api/runmode`) (#182)
- `iotsa dfu installfs <dir>`: build a LittleFS image from a directory (sized from the live partition table) and flash it to the spiffs partition -- the write half of `dfu extractfs` (#191)
- `iotsa dfu restart [seconds]`: reset the USB-attached device via the DTR/RTS auto-reset lines and boot from flash (no bootloader entry), optionally streaming the boot log
- `iotsa dfu ports`: list candidate serial ports, USB-attached ones first
- `iotsa dfu monitor [seconds]`: stream the device serial output without resetting it
- `IotsaLedMod` registers a default `identify()` handler (two flashes) (#176)
- Boot now always prints `iotsa <version> / <programName> <programVersion>` (not gated behind debug)
- BLE client devices get one generic connection state machine (`requestWork()`/`doWork()`, asynchronous connect, keep-open); `IotsaRunmodeBLEClient` and BLEButton use it (#263, #144)

### Fixed

- Touchpads: no crash on boot with Arduino core versions after 4.0.0; with 4.0.0 itself touch doesn't work, a bug in the core (#337)
- Touchpads: keep the right threshold when a touch wakes the device from deep sleep (#337)
- Board `esp32c3lcd` (ESP32-C3 with 0.42" OLED) has 4 MB flash, not 2 MB: OTA works, and its status LED too. Existing devices need USB once
- Crash at startup with `IotsaLoggerMod`, depending on the link order (#330)
- A file upload that is cut off no longer leaves the file open, or half a file on the device (#328)
- ESP8266: https requests to servers that need the server name (SNI) ran out of memory (#326)
- Timers survive `millis()` wrapping after 49.7 days of uptime; the mode countdown no longer shows ~4294967 s at expiry (#235)
- Config values with a newline (a PEM root CA) were cut off at the first newline; values are now escaped in the file. An existing value with a literal `\\` or `\n` reads back changed once (#197)
- Web page forms are always POST: over HTTPS a form with more than a few fields failed with 431 (#305)
- ESP32-C3: reduced WiFi TX power is now really the default, and applies to the configuration access point too (#167)
- `/backup.tar` was empty on ESP32 and left out subdirectories (`/config/`); the `/data` listing had broken links (#306)
- `/backup.tar` holds every secret on the device, so it now needs configuration mode (#300)
- `IotsaConfigFileSave::put()` saved a `const char *` value as `1` (it went to the `bool` overload)
- Web pages showed float settings with 2 decimals, and saving the form wrote the rounded value back (#183)
- Web pages are sent in pieces, so a page with a long list isn't in memory twice (cwi-dis/iotsaDoorOpener#1)
- `PUT /api/users` compared the old password before checking rights and configuration mode (#296)
- HTTPS on memory-tight ESP32s: the files, upload, backup, logger and simple-module pages, and not-found answers (a browser's favicon request), now also answer `Connection: close`, so they no longer hold the only TLS session for 20 s (#293)
- Buttons: on a fresh device the constructor's "send on press/release" was ignored, so a button sent nothing until configured (#183)
- Led example: built with BLE, the LED was never started and identify() had no handler (#183)
- Temperature example: never read the sensor (`dht.begin()` was missing) (#183)
- Web pages showed the credentials and token of outgoing requests (buttons), which REST already hid (#183)
- Changing usernames and passwords on the web page needs configuration mode, as over REST: anyone on the network could set the password of a fresh device (#183)
- HTTPS on a memory-tight ESP32 (C3 with BLE): every second request failed, the server kept an idle connection's TLS session for 20 s; iotsa now answers `Connection: close` (#293)
- Web pages accept POST over HTTPS too (the compat server registered GET only, jackjansen/esp32_idf5_https_server_compat#6)
- KitchenSink and the DateTime example: the RTC only on the classic ESP32; on the C3 its clock pin was the console's TX pin (garbled console)
- Web pages: multi-user "Change" added a duplicate user (and could wipe the password), edits were lost, and `/api/users/N` never matched; checkboxes for `wifiPowerReduction`, `wifiDisabledOnBoot`/`bleDisabledOnBoot` and BLE `isEnabled` could only be set one way; any WiFi form submit cleared the WiFi password (#183)
- BLE client manager: devices added with `add` are remembered across reboots, and saving no longer wipes the scan and connect settings (#286)
- A PUT that changed nothing answered 400; setting `scan_interval`/`scan_window` over REST set them to 0; BLE could not be re-enabled over REST (`isEnabled`) (#280)
- BLE handlers (including the whole REST API over HPS), scan results and notifications ran on the NimBLE task, racing with `loop()`; they now run in the loop task (`IotsaApplication::postToLoop()`/`runInLoop()`) (#236)
- BLE client links use a 7.5-15 ms connection interval instead of 30-50 ms: `doWork()` holds `loop()` about 3x shorter (#274)
- The status LED froze during an OTA transfer; it now shows solid cyan for the whole transfer (`IotsaApplication::aboutToBlock()`) (#259)
- ESP32: the watchdog is now always on (ESP-IDF task watchdog on the loop task, 15 s); it used to be off unless `watchdogDuration` was set, and reset via the interrupt watchdog. `watchdogDuration` is removed; opt out with `IOTSA_WITHOUT_WATCHDOG` (#244)
- The watchdog stayed paused after a sleep that first had to switch WiFi off (#244)
- `/api/runmode` (reboot, radios, sleep settings) was unprotected in every app; it now uses the application's authenticator, with reads, `identify`, `postponeSleep` and `requestedMode` open (#284)
- The CoAP server and its endpoints work when WiFi comes up after boot (e.g. `wifiDisabledOnBoot`), instead of never; HTTP, CoAP and OTA start once the network stack is up, not on a boot-time guess (#238, #239)
- Changing the NTP server takes effect immediately instead of after a reboot (#283)
- `IotsaRtcMod` seeds the system clock correctly regardless of timezone or declaration order relative to `IotsaNtpMod`; `isoTime()` now marks its UTC value with `Z` (#104)
- `iotsa-board-traits.ini`: ESP32 envs no longer silently drop the app's `[common]` build_flags (regression in v3.0a8 from the NimBLE stack flag, #127)
- Boolean API fields accept both JSON `true`/`false` and `1`/`0` everywhere; `int:` values were silently ignored for some (e.g. `wifiPowerReduction`, lissabon's `isOn`), JSON bools for others (#261)
- `iotsa dfu otaset` no longer crashes with `AttributeError` on esptool v5 (raw bytes now passed to `write_flash`, not a bare `BytesIO`)
- The Python tool now declares its `littlefs-python` (and `pyserial`) dependency, so `dfu lsfs`/`extractfs`/`installfs`/`monitor` work on a fresh install without a manual `pip install`
- Defining `IOTSA_WITH_BLE` no longer requires also declaring `IotsaBLEServerMod` in the sketch for HPS (or any BLE service) to actually advertise (#84)
- Board traits pin `espressif32@7.1.3` (fork platforms like pioarduino/Tasmota no longer get picked silently) and set `board_build.filesystem = littlefs` (#269)
- A WiFi-less build (`IOTSA_WITHOUT_WIFI`, BLE-only devices) keeps `IotsaConfigMod` -- hostname, TLS certs, configuration-mode handling, `/api/config` -- instead of losing it entirely (#195)
- ESP32-C3 builds with sleep support compile again under the Arduino toolchain (ESP-IDF 5) (#200)
- The HTTP-to-HTTPS redirect now keeps the query string (#49)
- `/backup.tar` no longer hangs (until the watchdog fires) on a short file read, and yields while streaming (#51)
- BLE client: advertised device names padded with NUL bytes are cleaned up, and now match known devices (#170)
- PlatformIO and Arduino CI builds for ESP32 now set `CONFIG_BT_NIMBLE_HOST_TASK_STACK_SIZE=8192`, so HPS PUTs no longer overflow the NimBLE host task stack (#127)
- `IotsaEndpoint`: a failed `load()` no longer leaves an empty status marked as cached, and `get(name, default)` accepts any default (#122)
- `config`/`wifiConfig`/`xConfig`: values containing `=` or `:` (e.g. URLs) no longer crash, `bool:false` is false, and `json:` sets arrays and objects (#155)
- `ble name=type:value` accepts the same type prefix as `config`, and a bad value gives a clear error instead of a traceback (#131)
- BLE server drops a client connection that has been idle for `idle_timeout` seconds (default 60), so a misbehaving central can no longer keep a device from advertising; `/api/bleserver` also reports `connected_peers` and `advertising` (#265)
- BLE client: typed `get()` read freed memory (removed `getAsBuffer()`)
- BLE advertising no longer restarts after light sleep, a scan or a config change when BLE is off by policy (#263)
- Toplevel PlatformIO envs no longer compile a leftover `.pio/` from a standalone example build
- BLE client now scans for known devices only when they have work pending, by default (#263, #171)
- BLE client collection: REST/web add/remove by name go through overridable hooks, so a subclass's own device type gets registered instead of a plain client (#264)
- BLE: only services marked as advertised go in the advertisement/scan response (HPS no longer is), and a service or name that doesn't fit is logged instead of silently dropped (#277)
- CLI: `--target <name>` over BLE finds devices by their advertised name, like `bleTargets` does, instead of the OS's cached name (which can be missing on macOS)

### Changed

- `IotsaWebVector` is subclassed instead of given lambdas: a module names its list `<Element>List` and overrides `key()`/`accept()` (`IotsaUserList`, `IotsaStaticTokenList`) (#183, #309)
- Rights: a change that names no right is open to everyone on the network, the REST rule and the right `api` are gone; a module can name rights for all its reads and changes (`readsNeedRight()`, `changesNeedRight()`), and web pages hide what the caller may not read, or ask for a login; BLE client management, the remote runmode commands and the buttons need `bleclient` and `buttons`, the BLE server and battery settings `config` (#183)
- API handlers get a request context, shared with web pages: the same rights per field on every transport, reads open, secrets write-only (`iotsa_api_redacted`), the first error stops the request (#296)
- README: the design and API sections describe the current interfaces (`IotsaModule`, `api.setup()`, web pages, triggers); the examples come in two strands; how to add a standard module (#183)
- README and docs checked against the code and corrected; module categories rewritten, controller, logging, run mode and the status LED colours added; `docs/architecture.md` describes the layers (#209, #313)
- Input example is now a dimmer: a button and a rotary encoder dim an LED through `bindVar()`, shown on `/dimmer`; pins per chip (#183)
- BLEButton, BLERinger and BLEManager examples: modules in their own files; the button calls its module directly, and `/ring` rings like the button (#183)
- Ringer example: PUT `/api/alarm` takes only `{"alarm": n}`, no bare number; the pin comes from the main file (#183)
- The transport build matrix (`tests/Led`) is now `tests/Transports`, built from `sandbox/Infra`, so the Led example carries no test machinery (#183)
- Hello examples: the name to greet is `personName` (was `greeting`, also in `/api/hello`) and starts as "human"; HelloIotsa and the auth examples keep it over reboots (#183)
- `IotsaUserMod` is the former `IotsaMultiUserMod`: several users with rights, add and remove on the web page, users addressed by username in REST (`PUT /api/users`); stored users of the old single-user module are not read, re-add them (#183, #217)
- `IotsaAuthMod` is an `IotsaModule`: `users` and `capabilities` are listed as modules with an API, so backups include them (restoring an older backup needs `--force` or a fresh backup) (#183)
- CLI: one HTTP(S) session per device (reuses the connection when the device allows keep-alive) and retries a TLS handshake the device broke off (#293)
- BLE client devices report `presence` (unknown, searching, notFound, remembered, seen) instead of `found`, which said "not found" for a device nobody had looked for yet (#286)
- `IotsaBLEClientCollectionMod` is now `IotsaBLEClientManagerMod` (`iotsaBLEClientManager.h`), the example `BLEController` is now `BLEManager`; the device registry no longer creates or owns devices (#286)
- `IotsaApiModObject` handlers have the module handlers' shape: `bool getHandler(reply)`, `bool putHandler(request, reply, bool *changed = nullptr)`; module `put`/`postHandler` also get the optional `changed` output (hard break) (#280)
- `IOTSA_WIFI_DEBUG` is now `IOTSA_DEBUG_WIFI` (#182)
- Collections (users, tokens) have one API shape: `"users": [...]` in GET and to replace all (so restore works), `"users": {"jack": {...}}` to change or add, `null` to remove (#309)
- A BLE client may confirm a requested mode switch on every BLE device: `promoteAllowed` on `/api/bleserver`, default on (#316)
- One log line per request, the same for REST, web pages, CoAP, HPS and BLE writes (`iotsaApi: rest: PUT /api/runmode -> ok, saved`), and for outgoing HTTP requests and BLE client jobs; `IOTSA_DEBUG_API` shows request and reply bodies (#182)
- All of iotsa logs through `iotsaLog.h`: one line per event, tagged with the source file (`iotsaRunmode: ...`); `IOTSA_BLE_DEBUG` is now `IOTSA_DEBUG_BLE`, new `IOTSA_DEBUG_SLEEP`; on ESP8266 log strings stay in flash (#182)
- The status LED is created automatically from the board definition (`IOTSA_PIN_LED`, `IOTSA_LED_NEOPIXEL`, `IOTSA_LED_ACTIVE_LOW`, replacing `IOTSA_PIN_NEOPIXEL`), and can be a plain LED; `-DIOTSA_WITHOUT_STATUS_LED` opts out (#272)
- The WiFi and OTA modules are created automatically; sketches no longer need to declare them. `-DIOTSA_WITHOUT_OTA` leaves OTA out (#85)
- **Breaking:** modules no longer take an authenticator argument; an application sets one with `application.setAuth()`, used by every module (#284)
- The HTTP-to-HTTPS forwarder redirects to the host name or address the client used, instead of guessing between `hostname.local` and `192.168.4.1` (#237)
- `min_spiffs.csv` is now the default partition layout for all 4MB ESP32 boards (esp32thing, esp32dev, pico32, esp32c3devkit); deployed devices on `default.csv` need one USB reflash to adopt it (#245)
- The `IotsaConfig` god-object is split into three framework globals: `iotsaConfig` (persisted identity + knobs), `iotsaStatus` (runtime observations), and `iotsaController` (the mode/radio/sleep policy coordinator, composed of `IotsaModeMachine` + `IotsaRadioPolicy` + `IotsaSleepPolicy`). New core-tier `IotsaRunmodeMod` owns the mode-request / reboot / runtime-radio-toggle / sleep / identify control surface -- `/api/runmode`, a `/runmode` page, and a `6E5D…` BLE control service. `IotsaBatteryMod` shrinks to voltage/USB ADC. New read-only `/api/status`. Sleep/wake execution is gated by a new derived `IOTSA_HAS_SLEEP` flag (default on for BLE builds). Sleep config, `watchdogDuration` and the every-tick status keys moved between REST modules -- `iotsa restore` of a pre-upgrade backup drops the relocated keys (#242) (#106)
- Post-#106 API-surface cleanup: the C++ `iotsaConfig.*` `[[deprecated]]` forwarders are removed now (clean rename + one downstream C++ sweep, not staged); `/api/config` GET no longer mirrors the runtime mode/status keys (PUT still accepts and forwards them, for old CLIs); `/api/status` is listed in the module list so `iotsa allInfo` finds it; the Python CLI reads mode state from `/api/runmode`, falling back to `/api/config` for pre-3.0 devices; `iotsaConfig.getStatusColor()` moved to `iotsaStatus.statusColor()` (downstream: rename the call) and `IotsaConfig` shed 4 stale `friend` grants, leaving it with no dependency on `IotsaController` (#243)
- Infrastructural single-instance modules now share one `IotsaSingletonModule<>` get-or-create mechanism, replacing three hand-rolled copies (HTTP/CoAP/HPS transports migrated; #85)
- `IotsaStatus::statusColor()` reworked into a breathe/blink two-slot mode+wifi cycle plus a `setStatusPulse()` transient-pulse channel, on top of a renderer-agnostic `IotsaStatusSignal` semantic layer for future non-LED consumers (#176)
- `/api/status` is now grouped by subject (`system`, `mode`, `wifi`, `fs`) and gains `wifi.apInUse`, `wifi.hunting`, `system.onUsbPower`, `mode.currentName` and a nullable `notice` (why the status LED is overriding its normal display). Breaking for any reader of the old flat keys; `/api/runmode` is unchanged (#176)
- Web home page starts with a one-line `Status:` summary (mode and time left, station and config-network state, pending request or current notice); the raw WiFi enum line and the mDNS note are gone from the WiFi module's info (#176)

### Deprecated

- `IotsaButtonMod`: will be merged into `IotsaInputMod` and removed (#160)

### Removed

- `IotsaModObject`: the old String-based `formHandler_fields()`, `formHandler_TD()` and `formHandler_args()`; objects use the request-context versions (#183)
- `/configupload`: `iotsa certificate` sends key and certificate in one PUT on `/api/config` (#296)
- Skeleton, DateTime and FileShare examples: HelloIotsa is the starting point, and the README lists the standard modules you can add (#183)
- The Log example: using the logger is one line, see the README; an example comes with the new logger (#183, #294)
- The HelloRights example: HelloUser now shows rights (#183)
- `IotsaMultiUserMod` (`iotsaMultiUser.h`): use `IotsaUserMod` (#183)
- Per-item REST paths `/api/users/N` and `/api/buttons/N`: `PUT /api/buttons` takes the array, `null` leaves a button alone (#217)
- `IOTSA_WITHOUT_API` (now an `#error`): API handlers are always compiled; leave out a transport with `IOTSA_WITHOUT_REST`/`IOTSA_WITHOUT_HPS` instead (#225)
- `iotsaStatus.mdnsEnabled` and the `mdns` entry in `/api/config`'s `features` (#237)
- `IotsaNtpMod`: the dead pre-libc NTP client, `IOTSA_WITHOUT_TIMEZONE`, the always-zero `minutesWest` API field, and `localTime()` (which returned UTC) (#283)
- `IotsaRtcMod::localSeconds/Minutes/Hours/Hours12/IsPM()`: they returned UTC; use `IotsaNtpMod` for local time (#104)
- `IotsaStatusInterface` / `IotsaApplication::status` (push-based status notification) -- `IotsaLedMod` now polls `iotsaStatus.statusColor()` every `loop()` instead. Breaking for any other implementor (e.g. iotsaNeoClock) (#176)
- `IotsaLedMod::set()`/`showStatus()` and its pattern-in-flight state -- an app-level side-channel that predates and bypassed the status-pulse precedence chain. Anything that wants to override the pixel temporarily (the default `identify()` handler, `examples/Led`'s `IotsaLedControlMod`) now calls `iotsaStatus.setStatusPulse()` like any other transient signal. Breaking for any downstream app calling `ledMod.set()`/`showStatus()` directly -- use `iotsaStatus.setStatusPulse(rgb, onDuration, offDuration, durationMs, reason)` instead (#256)
- `IFDEBUG`/`IFDEBUGX`: use `IOTSA_LOG_DEBUG` (#182)
- `IOTSA_DEBUG_BLE_PRINT_ALL_CLIENTS` (#182)
- `IotsaWebCollection`/`IotsaWebVector`: now `IotsaCollection`/`IotsaVector` in `iotsaCollection.h`, with the collection's name as first constructor argument (#309)
- The old users API shapes: `{"username": ..., "remove": true}` and a POST of a bare user (#309)
- `IotsaRunmodeMod::allowBLEModeSwitch()`: the BLE server's `promoteAllowed` setting replaces it (#316)
- `IotsaBatteryMod::setPinDisableSleep()`/`allowBLEConfigModeSwitch()`: use `IotsaRunmodeMod`'s `setPinDisableSleep()`/`allowBLEModeSwitch()` (#106)

## [3.0a2] - 2026-08-31

`v3.0a1` was tagged without a changelog section, so this covers everything since 2.9.2.

### Added

- `iotsa-board.json` -- toplevel single source of truth for the board catalogue: the build fields (`pio_board`/`fqbn`/`trait`/`partitions`/...) that were a dict in `gen_build_matrix.py`, plus human-facing fields (`display_name`/`description`/`chip`/`reference`/`provenance`/`best_example`/`constraints`/`status`). `docs/boards.md` is generated from it (`--format=boards-md`) as a board reference for outside developers; CI staleness-checks it (#224)

### Fixed

- `iotsa-board-defs.ini` `[lolin32]` now maps to `board = lolin32_lite` -- the full LOLIN32 is not owned or tested anywhere (#228); `[crowpanel128]` gained `board_build.partitions = min_spiffs.csv` (default.csv's app0 overflows a full C3 app) (#226); new `[lolin32_oled]` board for the Wemos LOLIN32 OLED (#229)
- `-Wreorder` in `IotsaApiServiceWeb`'s constructor (init-list order didn't match declaration order; cosmetic, but fired on every downstream compile) -- new on `develop` from the #211/#213 work
- BLE advertising could start before every module had registered its characteristics; CoAP/HPS companion modules depended on construction order to exist at all (#113)
- `IOTSA_WITHOUT_API` combined with auth (`IotsaUserMod`/`IotsaMultiUserMod`/`IotsaCapabilityMod`) failed to build (#206)
- `api.setup()` no longer registers a redundant, byte-identical web page per collection item (`IotsaButtonMod`/`IotsaMultiUserMod`/`IotsaUserMod`'s `name/N` sub-paths) (#217)
- `IOTSA_HAS_COAPSERVER` now actually respects `IOTSA_WITHOUT_API` (the guard was dead code); `IOTSA_HAS_HPSSERVER` now also requires `IOTSA_WITH_API`, matching what its own comment always claimed (#205)
- A REST-only, no-web-UI build (`IOTSA_WITH_API` on, `IOTSA_WITH_WEB` off) no longer silently loses `IotsaConfigMod`'s cert upload, `IotsaFilesUploadMod`, `IotsaFilesMod`, or `IotsaFilesBackupMod` -- the original motivating bug for #205, fixed alongside two more bugs it exposed once actually build-tested: `IotsaBaseModule::info()`/`htmlEncode()`/`percentDecode()` were needlessly `IOTSA_WITH_WEB`-gated (#206 already meant these to be unconditional), and `IotsaBLEClientMod::formHandler_fields()`/`formHandler_field_perdevice()` were declared unconditionally but only ever defined under `IOTSA_WITH_WEB`, a latent link error
- CI and standalone `examples/*/platformio.ini` builds for esp32c3/esp32s3 boards were silently missing their board's own `build_flags` (`-DESP32C3`, native-USB-CDC serial flags) and, for `lolin32`/`esp32c3supermini`/`esp32s3supermini`, their partition scheme/flash size -- only a local `pio run` against the toplevel `platformio.ini` picked these up, via `extends` inheritance the other two build paths never went through (#222)
- `-DESP32S3` was never injected for esp32s3 boards, unlike the equivalent `-DESP32C3` for esp32c3 -- the exact inconsistency #222 named as an example of accumulated board-section drift; nothing currently reads it (code uses the ESP-IDF-provided `CONFIG_IDF_TARGET_ESP32S3` instead), but it's now there for anyone following the existing `#ifdef ESP32C3` convention (#222)

### Changed

- Every module now always implements the REST/CoAP/HPS and BLE provider interfaces (harmless no-op defaults when unused), removing the `IotsaXxxModBaseMod` macro dance across 10 modules (#206)
- Renamed `IotsaMod`→`IotsaBaseModule`, `IotsaApiMod`→`IotsaModule`, merging the old `IotsaBaseMod`/`IotsaMod` split into one lenient base class (#206). **Breaking**: any app code deriving directly from `IotsaMod`/`IotsaApiMod` needs updating.
- `IotsaApiService` now chains its REST/CoAP/HPS transport services instead of composing them via nine duplicated `#ifdef` blocks (#213)
- `api.setup()` callers now pass a bare path segment instead of one already carrying the `/api/` prefix; each transport decides its own final path (#213). **Breaking**: any app module calling `api.setup("/api/...")` needs updating to drop the prefix.
- Web pages now register as a link in the same `IotsaApiService` transport chain as REST/CoAP/HPS -- a single `api.setup()` call also registers the module's page, instead of each module manually calling `server->on()`; module page logic moves from `handler()` to `webHandler()` (#213)
- CI now runs a minimal-coverage build (just `KitchenSink` + a handful of examples not otherwise covered) on `develop` pushes and PRs, reserving the full example/test matrix for `master`/tag pushes and PRs by default; opt into minimal on a PR with the `ci-minimal` label (#216)
- `IotsaBatteryMod`/`IotsaHpsServiceMod` now register their BLE characteristics from `lateSetup()` instead of `setup()`, consistent with how REST/CoAP/Web register (#210)
- Introduced an `IOTSA_HAS_xxx` naming family for build-flag facts computed from other flags, as opposed to `IOTSA_WITH_xxx`/`IOTSA_WITHOUT_xxx`, which are the only macros a build config ever sets directly: `IOTSA_WITH_HTTP_OR_HTTPS`→`IOTSA_HAS_WEBSERVER`, `IOTSA_WITH_REST`→`IOTSA_HAS_RESTSERVER`, `IOTSA_WITH_HPS`→`IOTSA_HAS_HPSSERVER`, plus new `IOTSA_HAS_COAPSERVER`/`IOTSA_HAS_FORWARDING_WEBSERVER` (#205). Purely internal to iotsa's own source -- none of these were ever set directly by a build config, so no app repo should be affected.
- Same for chip/hardware capability facts, under a module-scoped `IOTSA_<MODULE>_CAN_xxx` family instead: `IotsaInputMod`'s `IOTSA_WITH_TOUCH_SUPPORT`/`WAKEUP_SUPPORT`/`ESP32ENCODER_LIB`→`IOTSA_INPUT_CAN_TOUCH`/`CAN_WAKEUP`/`CAN_ENCODER_LIB`, plus a newly-named `IOTSA_BATTERY_CAN_RTC_MEM_POWER_DOMAINS` for a previously-inline chip-exclusion check in `IotsaBatteryMod`'s hibernate sleep (#205). **Breaking in principle** (public macro names any app could in theory have tested), though a check against lissabon found no actual usage.
- Removed `IOTSA_WITH_LEGACY_SPIFFS`, dead code since nothing ever defined it -- LittleFS is now unconditionally the only filesystem (#205)
- `IotsaBLEClientMod`'s `DEBUG_PRINT_ALL_CLIENTS` debug flag renamed to `IOTSA_DEBUG_BLE_PRINT_ALL_CLIENTS` -- a core-framework flag with no `IOTSA_` namespacing, real collision risk (#205)
- `NEOPIXEL_PIN`/`PIN_VBAT`/`PIN_VUSB`/`PIN_DISABLESLEEP` (shared across `Led`/`BLELed`/`Button`/`KitchenSink`) renamed to `IOTSA_PIN_NEOPIXEL`/`IOTSA_PIN_VBAT`/`IOTSA_PIN_VUSB`/`IOTSA_PIN_DISABLESLEEP`; `WITHOUT_VOLTAGE` removed in favor of gating `IOTSA_PIN_VBAT`/`IOTSA_PIN_VUSB` directly on `CONFIG_IDF_TARGET_ESP32C3`/`ESP32S3` (#205)
- Removed `IOTSA_WEBSERVER` (a debug-only string identifying which underlying WebServer implementation got selected -- useful during past implementation migrations, not since) and `IOTSA_WITH_SETRSACERT` (inlined at its one use site as the `!ESP32 && IOTSA_WITH_HTTPS` condition it was already equivalent to) (#205)
- `iotsaBuildOptions.h` restructured into 6 explicit stages (plain-value defaults, default-on `WITH`, default-off `WITH` listed, sanity checks on raw input, derived `HAS_` values, sanity checks on derived values) instead of one undifferentiated pile (#205)
- The HTTP(S) web server is now a peer service module (`IotsaHttpServiceMod`) instead of infrastructure privileged via `IotsaApplication` inheritance, the same tier as the CoAP/HPS companion mods; `IotsaApiServiceWeb`/`IotsaApiServiceRest` now share one server instance through it instead of each holding their own copy (#207)
- Renamed `serverSetup()`→`lateSetup()` across the framework, and removed `IotsaBaseModule`'s per-module `server` field -- API-having modules reach the shared server through their own `IotsaApiServiceWeb` link, everyone else through `IotsaApplication::server` (#211). **Breaking**: any app module overriding `serverSetup()` needs renaming to `lateSetup()`; a module reading `this->server` directly needs updating to one of the above.
- `KitchenSink`'s rotary encoder/pushbutton pins are now `IOTSA_PIN_ENCODER_A`/`IOTSA_PIN_ENCODER_B`/`IOTSA_PIN_BUTTON` defines instead of hardwired constants; the button now fires an `IotsaRequest` self-loopback GET against `/api/nothing` on press, the only exercise of `IotsaRequest` anywhere in `examples/`/`tests/` (#222)
- New `sandbox/` toplevel, for sketches under active development that build on every push but aren't held to `examples/`'s doc-grade/full-board-coverage bar; `BLEClient` is the first tenant, moved out of `examples/` (#222)
- `Led` and `BLELed` folded into one example: BLELed had drifted into a simplified static-color-only implementation by accident (a stale 2019 copy never resynced with Led's own flash-pattern feature work), not by design -- merged `Led` now has full flash-pattern control (color/duration/repeat count) *and* BLELed's BLE characteristic (solid-color-only over BLE) *and* its battery/sleep reference wiring, in one example (#222)
- `tests/Led`'s variant matrix rebuilt from 16 accumulated (and partly duplicate) rows down to 11 deliberate ones: one `all` (every optional transport this board supports) per chip family, `onlycoap`/`onlyhttps`/`nonetworking` on `vanilla_esp8266`+`vanilla_esp32`, and `onlyble` on `vanilla_esp32s3` (#222)
- `Led`/`BLELed`'s example gained an opt-in startup blink (`-DIOTSA_STARTUP_BLINK_COUNT=<n>`, enabled on the new `nonetworking` variant) as the only way to visually confirm a build with zero network connectivity actually booted (#222)
- `platformio.ini` board definitions restructured into three explicit layers (`vanilla_*` role aliases → boards we actually use → leading-underscore processor/USB-wiring traits); `nodemcuv2` renamed `iotsa_v4`, redundant `esp32` pass-through trait dropped (#222)
- `tests/Led`/`tests/KitchenSink`, and now every `examples/*/iotsa-build.json` too, reference `vanilla_*` role aliases instead of hardcoding a specific board for each chip family, so repointing a family's default board only touches the alias, not every entry (no effect on generated output -- aliases resolve before any file is generated); each also dropped `lolin32` as a redundant second classic-ESP32 board (no build-relevant difference from `esp32thing`, unlike e.g. `esp32c3devkit`/`esp32c3supermini` which genuinely differ) -- `lolin32` stays covered via `sandbox/BLEClient` (#222)
- Generated env/job names reordered `name-kind-label-board` (was `board-kind-name`, e.g. `Led-test-all-esp32c3devkit` not `esp32c3devkit-test-Led-all`): name+kind+label together identify *what* is being built, board trails as a "compile for this target" qualifier; `tests`/`sandbox` load ahead of `examples` too, so a foundational break surfaces on an early CI job instead of waiting behind the much longer examples/ tail (#222)
- Board definitions split out of `platformio.ini` into `iotsa-board-traits.ini` (hand-authored layer 3) and generated `iotsa-board-defs.ini` (layers 1-2, new `--format=board-defs-ini`); `BOARD_INFO` in `gen_build_matrix.py` now also carries each board's own `build_flags`/`partitions`/`mcu`/`flash_size`, the single source both the CI matrix and standalone per-example `platformio.ini` now pull from (see Fixed above) (#222)

### Removed

- `IotsaRestApiMod`/`IotsaCoapApiMod`, unused example/template classes (every handler a no-op `return false`) never instantiated anywhere in iotsa or any sibling repo -- the underlying `IotsaApiServiceRest`/`IotsaApiServiceCoap` they wrapped are still exercised by every real `IotsaModule`-derived module, so nothing loses coverage (#222)
- `tests/Skeleton` (the `lolin32`+BLE coverage variant): its board/flag combination was already exercised harder by `KitchenSink`/`sandbox/BLEClient`, and its own history traced back to an unexplained carry-over from #156's matrix consolidation rather than a documented reason (#222)
- `examples/BLELed`/`tests/BLELed`, folded into `Led` (see Changed above) (#222)

## [2.9.2] - 2026-08-22

### Added

- ESP32-S3 SuperMini board support (`esp32s3supermini`), covered by CI (#194)

### Fixed

- `gen_build_matrix.py`: an example's own `build_flags` silently overwrote its board's inherited ones instead of merging (#194)
- `IotsaBatteryMod` hibernate sleep failed to build on ESP32-S3/-C3 (Arduino IDE only) -- those chips lack the RTC slow/fast memory power domains it unconditionally referenced (#194)
- `esp32s3supermini` Arduino IDE builds could exceed the default 1.2MB partition scheme (e.g. the Button example); 14 examples were missing the same `min_spiffs.csv` override their `esp32thing` variant already needed (#194)
- `IOTSA_WITH_BLE` combined with `IOTSA_WITHOUT_WEB` failed to build: `IotsaBLEClientMod`/`IotsaBLEServerMod`/`IotsaHpsServiceMod` declared web-only members without the `IOTSA_WITH_WEB` guard their base class uses, and the API-support consistency check didn't recognize HPS as a valid transport alongside REST/COAP (#194)
- Fix NTP time never syncing on ESP32 (timezone was set but SNTP was never actually started)
- `IotsaRequest::send()` can now return the HTTP response body via an optional out-param (#193)
- `IotsaRequest::send()` HTTPS on ESP8266 now probes for a small MFLN buffer size before connecting, instead of always allocating BearSSL's 16KB default -- was OOM-crashing the device outright on real-world heap budgets (#198)
- `IotsaRequest::send()` HTTPS on ESP8266 now pins the issuing root CA (`sslInfo`) like ESP32, instead of the exact leaf certificate's fingerprint -- the fingerprint broke on every certificate renewal, not just a CA change

## [2.9.1] - 2026-08-14

### Changed

- Version number in `library.json`/`library.properties` was not bumped for 2.9. Fixed.

## [2.9] - 2026-08-14

## added

- Added FileShare example: upload a file over HTTP and fetch it back (#156)
- Added BLEClient module (#145)
- iotsa command line tool commands added: dfu, backup, restore)
- Requests/replies larger than 512 bytes with HPS over BLE (#139)

## changed

- Fix ESP8266 builds broken by unguarded ESP32-only battery/WiFi calls (#135)
- Many BLE-related fixes/changes/extensions (#146, #147, #165, #130, #171, #172, #164)
- Dependencies updated and fixed (#149)
- Rationalized building with iotsa-config.json (#156)
- fixes to iotsa command line tool, Python package (#126, #129, #97, #111, #103)
- fixes for esp32c3 (#99)
- version strings unified (#169)
- Various REST structures rationalized (#173, #164)

## removed

- ESP8266 HTTPS support (#159)
- BLE support without NimBLE (#150)

## [2.8.1] - 2025-05-04

### Changed

- Version file was generated incorrectly. Fixed.

## [2.8] - 2025-05-03

### Changed

- Use platform espressif32@6.9
- Use platform espressif8266@4.0
- Use arduino framework v2 (known as framework-arduinoespressif32 v3.2 under platformio, sigh)
- Use esp32_idf_5_https_server and esp32_idf_5_https_server_compat
- Https key size upped to 2048 bits
- LittleFS is now the standard filesystem
- ArduinoJson version upped to 7.2
- Use arduino-cli for Arduino builds
- Use bleaktyped python package in stead of bleak

## [2.7] - 2023-06-03

### Added

- Added support for esp32c3
- Added support for HPS (HTTP Proxy Service) over BLE, which allows making API calls over Bluetooth.

### Changed

- Added support for esp32c3
- Added support for HPS (HTTP Proxy Service) over BLE, which allows making API calls over Bluetooth.
- Power management and enabling and disabling of wifi and ble redesigned
- Added more versioning information to /api/config

## [2.6] - 2022-10-07

### Added

- Added API for per-module objects.
- Added IotsaRtcMod to control ds1302 realtime clock module.

### Changed

- Various changes to configuration mode: can now be enabled (by the iotsa program) with other
  interaction than reboot. AP enabled while in configuration mode.
- iotsaBatteryMod sleep modes rationalized. Added various features for postponing sleep.
- Python iotsa package, including iotsa (formerly iotsaConfig) as a script entry point.
- Prefer libc timezone handling over Timezone library.
- Handle JSON buffer overflow, added jsonBufSize URL parameter.
- Moved to Arduino framework 3.0.
- Switched to ArduinoNimble for BLE support.
- Use ESP32Encoder library to handle rotary encoders in iotsaInput module.
- iotsa Python module and iotsaControl have support for BLE through commands bleTargets and ble.
- Python 2 support dropped, and type annotations added to Python module.
- LittleFS is now default filesystem (but SPIFFS can be selected with a define).

## [2.4.1] - 2020-04-23

### Changed

- Version number reported was wrong. Fixed.

## [2.4] - 2020-04-18

### Added

- Added BLE support (esp32 only): iotsa devices can now be a Bluetooth LE server.
- Added IotsaBatteryMod which enables power-saving for battery-operated devices.
- Added IotsaInput module for handling buttons, touchpads (esp32 only) and rotary encoders.

### Changed

- Fixed building of iotsa without WiFi support.
- Refactored various classes to enable wifi-less operation and different webserver implementations.
- Allow use of esp32_https_server_compat as http or https server (esp32 only). Enabled by default.
- WiFi can now switch between AP en STAtion mode on the fly, and is handled in loop() so
  boot is much faster.
- Versioning scheme changed: even minor numbers are stable, odd numbers are work-in-progress.

## [2.2] - 2019-12-03

### Changed

- Updated to PlatformIO 4
- newer version of esp8266 and esp32 Arduino frameworks
- new ArduinoJson API
- Rationalized PlatformIO/Arduino support
- Backups and file listing implemented on esp32

## [2.1] - 2019-06-02

### Changed

- Got rid of default password, it provides no extra security.
- Allow uploading of certificate/key as DER with POST requests.
- Write-only REST attributes now always have a "has_" boolean in the read interface to signal that they exist and are set.
- REST read interface was made more consistent.

## [2.0.1] - 2018-07-01

### Changed

- Various changes to make https (server side) more usable, such as
  interfacing to the Igor Certificate Authority, and forwarding http
  requests to https. Added some scripts to help create certificates.
- Bug fixes for some security issues (which allowed config changes when not in config mode)

## [2.0] - 2018-05-31

### Changed

- The API has changed in an incompatible way: you no longer need to create the IotsaWebServer object
  yourself. The IotsaApplication constructor does this, if needed.
- The server by-reference instance variable of application and module objects is now a pointer.
- There are a number of compile-time flags in iotsaBuildOptions.h that enable and disable
  various features such as REST api access, normal web access and more.
- COAP is supported (as an alternative to, or in addition to, REST access).
- HTTPS is supported, as an alternative to HTTP.

## [1.8.1] - 2018-05-18

### Changed

- Fixed issue with platformio not finding ESP8266HttpClient.h

## [1.8] - 2018-04-25

### Changed

- IotsaRequest and IotsaButton modules added.

## [1.7.2] - 2018-04-08

### Changed

- Enabled (experimental) esp32 support again.
- Various fixes to iotsaControl and how it interfaces to iotsa boards

## [1.7.1] - 2018-03-30

### Changed

- Added iotsaControl module and program to allow programmatic configuration of iotsa devices.
- Added more variables to /api/config for iotsaControl.
- Fixed case error in Esp.h include which stopped travis builds from working.
- Added iotsaVersion.h and return version info in config api.

## [1.6] - 2018-03-26

### Changed

- WiFi config and general config have been split into two modules (listening on /wifi and /config, and the
  respective /api endpoints). All general configuration parameters are now in a global iotsaConfig structure.
  The iotsaConfig module does not have to be instantiated, this happens automatically.
- Configuration mode can now be active on the normal WiFi network. The special private network is only used when
  no WiFi network is configured or the configured network is not available. Private network no longer implies
  configuration mode.
- All web form argument handling has been converted to no longer using looping over the arguments.
- Default timeouts for reprogramming and configuration mode and such set to 5 minutes.

## [1.5] - 2018-03-08

### Changed

- Added support for capability-based access to resources.

## [1.4] - 2018-03-06

### Changed

- Fixed serious issue in design of access control.

### Changed

## [1.2.1] - 2018-03-05

### Changed

- Fixed typo in ArduinoJson dependency

## [1.2.0] - 2018-02-28

### Changed

- Added unified REST access through IotsaApiMod.
- Adadpted IotsaAuthMode to allow fine-grained access control over API methods.

## [1.1.0] - 2018-01-29

### Changed

- Ported to platformIO (in addition to Arduino IDE)

## [1.0.1] - 2017-07-17

### Changed

- Added IotsaMod::htmlEncode() method to help escaping strings embedded in the HTML.
- Documentation updates

## [1.0] - 2017-04-01

### Changed

- Initial github release.
