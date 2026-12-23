#ifndef _IOTSAREQUEST_H_
#define _IOTSAREQUEST_H_
#include "iotsa.h"
#include "iotsaApi.h"
#include "iotsaConfigFile.h"

// How the last IotsaRequest::send() went, to find out why a request fails on a
// device without a serial console. Holds no URL, credentials or reply body.
struct IotsaRequestResult {
  bool valid = false;           // false: no request sent yet
  int httpCode = 0;             // HTTP status, or HTTPClient's error (negative); 0: not sent, bad URL
  int tlsError = 0;             // BearSSL's (ESP8266; -1000: out of memory) or mbedTLS's (ESP32) error, 0: none
  String tlsErrorText;
  int8_t smallTlsBuffers = -1;  // ESP8266: 1 the server agreed to them, 0 it didn't and large ones were tried, -1 not known
  uint32_t freeHeapBefore = 0;
  uint32_t maxBlockBefore = 0;  // largest free block
  uint32_t freeHeapAfter = 0;   // after the reply or the error, with the connection's memory still in use
  uint32_t maxBlockAfter = 0;
  uint32_t durationMillis = 0;
  uint32_t systemTime = 0;      // at the start: BearSSL checks certificate dates
};

class IotsaRequest : public IotsaApiModObject {
public:
  IotsaRequest() : url(""), sslInfo(""), credentials(""), token("") {}
  // responseBody, if non-NULL, is filled in with the HTTP response body on a successful GET.
  //
  // Synchronous: blocks loop() until the reply is in. Only for servers that are
  // expected to answer quickly (e.g. another iotsa device). HTTPClient's default
  // timeouts apply, 5 s for the connect and 5 s without data, so a dead or slow
  // server costs up to about 10 s, and a server that trickles data can hold
  // loop() indefinitely. Calls that may legitimately take long need an
  // asynchronous variant (start the request, callbacks for reply and error),
  // which doesn't exist yet (cwi-dis/iotsa#279).
  bool send(const char *query=NULL, String *responseBody=NULL);
  // Adds how the last send() went to reply, for a module's getHandler().
  // Nothing if there was none.
  void showLastResult(JsonObject reply);
  // Why the last send() failed, in one line for people. "" if it didn't.
  String lastError();
  IotsaRequestResult lastResult;
  bool configLoad(IotsaConfigFileLoad& cf, const String& f_name) override;
  void configSave(IotsaConfigFileSave& cf, const String& f_name) override;
  // Credentials, token and the root CA are write-only: redacted when set,
  // and an empty string empties them.
  void putHandler(IotsaApiContext& ctx) override;
  void getHandler(IotsaApiContext& ctx) override;
#ifdef IOTSA_WITH_WEB
  // The same on the web page: never shown, empty leaves them unchanged, a
  // "clear" checkbox empties them. The root CA is a textarea.
  void formHandler_args(IotsaWebContext& ctx) override;
  void formHandler_fields(IotsaWebContext& ctx) override;
  void formHandler_row(IotsaWebContext& ctx) override;
#endif
  String url;
  String sslInfo; // PEM root CA cert for https:// urls (both ESP32 and ESP8266)
  String credentials;
  String token;
};

#endif // _IOTSAREQUEST_H_