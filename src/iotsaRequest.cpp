#include "iotsaRequest.h"
#include <base64.h>
#ifdef ESP32
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#else
#include <ESP8266HTTPClient.h>
#endif

#define SSL_INFO_NAME "rootCA"

static uint32_t _maxFreeBlock() {
#ifdef ESP32
  return ESP.getMaxAllocHeap();
#else
  return ESP.getMaxFreeBlockSize();
#endif
}

#ifndef ESP32
// BearSSL::WiFiClientSecure defaults to a 16KB receive buffer, which alone
// can exceed all the free heap available on ESP8266 for many real-world
// requests (see cwi-dis/iotsa#198). So first connect with small buffers, asking
// the server for a max fragment length (MFLN) that fits them, and only if it
// doesn't agree connect again with the library's default. This is all before
// HTTPClient sends the request, so the request is never sent twice.
//
// Not with probeMaxFragmentLength(): that doesn't send the server's name (SNI),
// and a server that needs it then seems not to support MFLN (cwi-dis/iotsa#326).
class SmallBufferClient : public BearSSL::WiFiClientSecure {
public:
  using BearSSL::WiFiClientSecure::connect;
  int connect(const char *name, uint16_t port) override {
    setBufferSizes(512, 512);
    int ok = BearSSL::WiFiClientSecure::connect(name, port);
    if (ok && getMFLNStatus()) {
      smallBuffers = 1;
      return ok;
    }
    if (!ok) {
      // Larger buffers only help if the server sent more than fits, or refused
      // the request for small fragments. Not for a bad certificate or no network.
      char text[32] = "";
      int err = getLastSSLError(text, sizeof(text));
      bool refused = strncmp_P(text, PSTR("SSL received fatal alert"), 24) == 0;
      if (err != BR_ERR_TOO_LARGE && !refused) return ok;
    }
    smallBuffers = 0;
    stop();
    setBufferSizes(16384, 512);
    return BearSSL::WiFiClientSecure::connect(name, port);
  }
  int8_t smallBuffers = -1;  // as IotsaRequestResult::smallTlsBuffers
};
#endif

bool IotsaRequest::send(const char *query, String *responseBody) {
  bool rv = true;
  uint32_t startMillis = millis();
  lastResult = IotsaRequestResult();
  lastResult.valid = true;
  lastResult.systemTime = time(NULL);
  lastResult.freeHeapBefore = ESP.getFreeHeap();
  lastResult.maxBlockBefore = _maxFreeBlock();
  WiFiClient client;
#ifdef ESP32
  WiFiClientSecure secureClient;
#else
  SmallBufferClient *secureClientPtr = NULL;
  BearSSL::X509List *trustAnchorPtr = NULL;
#endif
  String _url = url;
  {
    // We start a new scope, because we want to delete the
    // HTTPClient before the client/secureClient/secureClientPtr
    // so we don't have a dangling reference.
    HTTPClient http;
    if (query != NULL && *query != '\0') {
      if (_url.indexOf('?') > 0) {
        _url = _url + "&" + query;
      } else {
        _url = _url + "?" + query;
      }
    }
    // A request line (debug) and a result line, like incoming requests (cwi-dis/iotsa#182).
    IOTSA_LOG_DEBUG("iotsaRequest", "GET %s -> ...", _url.c_str());
    if (_url.startsWith("https:")) {
#ifdef ESP32
      secureClient.setCACert(sslInfo.c_str());
      rv = http.begin(secureClient, _url);
#else
      secureClientPtr = new SmallBufferClient();
      trustAnchorPtr = new BearSSL::X509List(sslInfo.c_str());
      secureClientPtr->setTrustAnchors(trustAnchorPtr);
      rv = http.begin(*secureClientPtr, _url);
#endif
    } else {
      rv = http.begin(client, _url);  
    }
    if (!rv) {
      IOTSA_LOG("iotsaRequest", "GET %s -> begin failed", _url.c_str());
      lastResult.durationMillis = millis() - startMillis;
#ifndef ESP32
      if (secureClientPtr) delete secureClientPtr;
      if (trustAnchorPtr) delete trustAnchorPtr;
#endif
      return false;
    }
    // We are going to discard the http object anyway, so reuse is useless.
    http.setReuse(false);
    if (token != "") {
      http.addHeader("Authorization", "Bearer " + token);
    }

    if (credentials != "") {
      String cred64 = base64::encode(credentials);
      http.addHeader("Authorization", "Basic " + cred64);
    }
    int code = http.GET();
    lastResult.httpCode = code;
    lastResult.freeHeapAfter = ESP.getFreeHeap();
    lastResult.maxBlockAfter = _maxFreeBlock();
#ifndef ESP32
    if (secureClientPtr) lastResult.smallTlsBuffers = secureClientPtr->smallBuffers;
#endif
    if (code < 0 && _url.startsWith("https:")) {
      // Before http.end(), which discards the TLS state.
      char text[128] = "";
#ifdef ESP32
      lastResult.tlsError = secureClient.lastError(text, sizeof(text));
#else
      lastResult.tlsError = secureClientPtr->getLastSSLError(text, sizeof(text));
#endif
      if (lastResult.tlsError != 0) {
        lastResult.tlsErrorText = text;
        IOTSA_LOG("iotsaRequest", "TLS error %d: %s", lastResult.tlsError, text);
      }
    }
    if (code < 0) {
      // No HTTP status: the connection failed ("connection refused").
      IOTSA_LOG("iotsaRequest", "GET %s -> %s", _url.c_str(), HTTPClient::errorToString(code).c_str());
    } else {
      IOTSA_LOG("iotsaRequest", "GET %s -> %d", _url.c_str(), code);
    }
    if (code >= 200 && code <= 299) {
      if (responseBody != NULL) {
        *responseBody = http.getString();
      }
    } else {
      rv = false;
    }
    http.end();
  }
  lastResult.durationMillis = millis() - startMillis;
#ifndef ESP32
  if (secureClientPtr) delete secureClientPtr;
  if (trustAnchorPtr) delete trustAnchorPtr;
#endif
  return rv;
}

String IotsaRequest::lastError() {
  if (!lastResult.valid) return "";
  int code = lastResult.httpCode;
  if (code == 0) return "bad URL";
  if (code >= 200 && code <= 299) return "";
  if (code > 0) return "HTTP status " + String(code);
  String rv = HTTPClient::errorToString(code);
  if (lastResult.tlsError != 0) rv += ", TLS error " + String(lastResult.tlsError) + ": " + lastResult.tlsErrorText;
  return rv;
}

void IotsaRequest::showLastResult(JsonObject reply) {
  if (!lastResult.valid) return;
  reply["httpCode"] = lastResult.httpCode;
  if (lastResult.httpCode < 0) reply["httpError"] = HTTPClient::errorToString(lastResult.httpCode);
  if (lastResult.tlsError != 0) {
    reply["tlsError"] = lastResult.tlsError;
    reply["tlsErrorText"] = lastResult.tlsErrorText;
  }
  if (lastResult.smallTlsBuffers >= 0) reply["smallTlsBuffers"] = lastResult.smallTlsBuffers == 1;
  reply["freeHeapBefore"] = lastResult.freeHeapBefore;
  reply["maxBlockBefore"] = lastResult.maxBlockBefore;
  reply["freeHeapAfter"] = lastResult.freeHeapAfter;
  reply["maxBlockAfter"] = lastResult.maxBlockAfter;
  reply["durationMillis"] = lastResult.durationMillis;
  reply["systemTime"] = lastResult.systemTime;
}

bool IotsaRequest::configLoad(IotsaConfigFileLoad& cf, const String& f_name) {
    cf.get(f_name + ".url", url, "");
    cf.get(f_name + "." + SSL_INFO_NAME, sslInfo, "");
    cf.get(f_name + ".credentials", credentials, "");
    cf.get(f_name + ".token", token, "");
    return url != "";
}

void IotsaRequest::configSave(IotsaConfigFileSave& cf, const String& f_name) {
    cf.put(f_name + ".url", url);
    cf.put(f_name + "." + SSL_INFO_NAME, sslInfo);
    cf.put(f_name + ".credentials", credentials);
    cf.put(f_name + ".token", token);
}

void IotsaRequest::putHandler(IotsaApiContext& ctx) {
  ctx.arg("url", url, IotsaApiContext::Saved);
  ctx.argPassword(SSL_INFO_NAME, sslInfo, IotsaApiContext::Saved);
  ctx.argPassword("credentials", credentials, IotsaApiContext::Saved);
  ctx.argPassword("token", token, IotsaApiContext::Saved);
}

void IotsaRequest::getHandler(IotsaApiContext& ctx) {
  ctx.show("url", url);
  ctx.showsNeedRight(IOTSA_RIGHT_NEVER);
  ctx.show(SSL_INFO_NAME, sslInfo);
  ctx.show("credentials", credentials);
  ctx.show("token", token);
}

#ifdef IOTSA_WITH_WEB
void IotsaRequest::formHandler_args(IotsaWebContext& ctx) {
  ctx.arg("url", url, IotsaWebContext::Saved);
  ctx.argPassword(SSL_INFO_NAME, sslInfo, IotsaWebContext::Saved, false, true);
  ctx.argPassword("credentials", credentials, IotsaWebContext::Saved, false, true);
  ctx.argPassword("token", token, IotsaWebContext::Saved, false, true);
}

void IotsaRequest::formHandler_fields(IotsaWebContext& ctx) {
  ctx.showField("URL", "url", url, IotsaWebContext::Saved);
  ctx.showTextarea("Root CA certificate (https only, PEM)", SSL_INFO_NAME, IotsaWebContext::Saved, sslInfo == "" ? "not set" : "set, empty: unchanged", sslInfo != "");
  ctx.showPassword("Credentials (user:pass)", "credentials", IotsaWebContext::Saved, credentials == "" ? "optional" : "set, empty: unchanged", credentials != "");
  ctx.showPassword("Bearer token", "token", IotsaWebContext::Saved, token == "" ? "optional" : "set, empty: unchanged", token != "");
}

void IotsaRequest::formHandler_row(IotsaWebContext& ctx) {
  ctx.showCell("URL", url);
  ctx.showCell("Root CA", sslInfo, IotsaWebContext::Secret);
  ctx.showCell("Credentials", credentials, IotsaWebContext::Secret);
  ctx.showCell("Token", token, IotsaWebContext::Secret);
}
#endif // IOTSA_WITH_WEB
