# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [3.0b1] - 2026-12-30

### Breaking changes

- Modules derive from `IotsaModule`, with new names and signatures for the API and web page handlers; a module no longer takes an authenticator, use `application.setAuth()` (#183, #206, #207, #210, #211, #213, #280, #284, #296)
- `iotsaConfig` is split into `iotsaConfig`, `iotsaStatus` and `iotsaController` (#106, #242, #243)
- Users, tokens and other lists have one new shape in the API, and users of the old single-user module have to be added again (#183, #217, #309)
- Several modules, examples and build options are renamed or gone (#182, #205, #225, #237, #272, #286, #294, #316)
- ESP32 builds use Arduino core 4, which needs `lib_ldf_mode = deep`; boards with 4 MB flash use the `min_spiffs.csv` partitions, so existing devices may need USB once (#245, #327)

### Deprecated

These still work in 3.0, but will be removed in a later version.

- `IotsaButtonMod`: it will be merged into `IotsaInputMod` (#160)
- Setting `requestedMode`, `reboot`, `wifiDisabled` and `bleDisabled` through `/api/config`: use `/api/runmode` (#106, #243)

### New

- Arduino core 4, and experimental support for the ESP32-C6 (#196, #327)
- Much less code for a module: iotsa builds the web pages, saves the settings, and creates the WiFi, OTA and status LED modules itself (#85, #183, #272, #292)
- API errors say what is wrong, on every transport, and booleans are accepted in both forms (#261, #280)
- Rights per field, the same for the web pages and the API, and secrets are never shown; more things need configuration mode or a login (#183, #284, #296, #300)
- BLE clients: one connection mechanism that shares the radio, and a manager for remembering and controlling other devices (#144, #170, #171, #263, #264, #274, #286)
- The status LED shows the mode and the WiFi state in colours, and `/api/status` and the home page say the same in words (#176, #256, #259)
- Finding out what went wrong: a watchdog that is always on, breadcrumbs that survive a crash, and one log line per request (#182, #244, #276, #285, #325)
- Command line tool: `dfu` can write a file system, restart a device and show its output; values with `=` or `:` work (#131, #155, #191)
- Examples and documentation rewritten, with one catalogue of boards (#156, #183, #209, #216, #222, #224, #226, #228, #229, #269, #313)

### Fixed

- HTTPS works better on devices with little memory (#293, #305, #326)
- WiFi: services start whenever the network comes up, and the ESP32-C3 connects better; a device without WiFi keeps its configuration (#167, #195, #238, #239)
- BLE handlers no longer run at the same time as `loop()`, and devices keep advertising when they should (#84, #113, #127, #236, #265, #277)
- Uploads and backups are complete, and settings survive saving (#51, #197, #306, #328)
- Time: right after a change of server or time zone, and after 49 days of uptime (#104, #235, #283)
- Known limitations: HTTPS together with BLE runs out of memory on the ESP32-C3, and touchpads need a newer core than 4.0.0 (#327, #337)
- Various minor bugs fixed (#39, #49, #122, #200, #330)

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
