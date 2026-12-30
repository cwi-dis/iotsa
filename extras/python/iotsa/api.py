import sys
import os
import subprocess
import copy
import time
import binascii
import urllib.request
import requests.exceptions
from typing import Any, Optional, Tuple, Union

from .consts import UserIntervention, IotsaError, CoapError, VERBOSE
from .dfu import DFU
from .ble import BLE
from .wifi import IotsaWifi
from .protocols import HandlerForProto, IotsaAbstractProtocolHandler
from .protocols.abstract import API_REDACTED_KEY, REDACTED_TEXT

# Marks "no default given" for IotsaEndpoint.get(); any real value, even the
# string "no default", is a legitimate default (cwi-dis/iotsa#122).
_NO_DEFAULT = object()


class IotsaEndpoint:
    """Class representing a iotsa (REST or COAP) endpoint.

    :param device: The iotsa device to which this endpoint belongs
    :param api: string used to address the endpoint within the device
    :param cache: if true allow values to be reused without contacting the device again
    """
    device : "IotsaDevice"
    endpoint : str
    status : dict[str, Any]
    settings : dict[str, Any]
    cache : bool
    didLoad : bool
    inTransaction : bool

    def __init__(self, device: "IotsaDevice", api: str, cache: bool = False):
        self.device = device
        self.endpoint = api
        self.status = {}
        self.redacted = []
        self.settings = {}
        self.cache = cache
        self.didLoad = False
        self.inTransaction = False

    def __repr__(self) -> str:
        return f"IotsaEndpoint(endpoint={repr(self.endpoint)},device={repr(self.device)})"
    def load(self) -> None:
        """Load all data from the endpoint (unless cached data is available)"""
        if self.didLoad and self.cache:
            return
        self.status = {}
        self.didLoad = False
        assert self.device.protocolHandler
        self.status = self.device.protocolHandler.get(self.endpoint)
        if self.status == "" or self.status == None:
            print(f"Warning: GET {self.endpoint} returned empty response")
            self.status = {}
        # Fields the device didn't show us (cwi-dis/iotsa#296): kept apart, so a
        # backup never contains a placeholder that a restore would write back.
        self.redacted = []
        if isinstance(self.status, dict):
            self.redacted = self.status.pop(API_REDACTED_KEY, [])
        self.didLoad = True

    def flush(self) -> None:
        """Clear all loaded data (so it will be reloaded even when caching)"""
        self.didLoad = False
        self.status = {}
        self.settings = {}

    def transaction(self) -> None:
        """Start set of updates that will be sent to the device atomically"""
        self.inTransaction = True

    def commit(self) -> None:
        """Send all updates since transaction() to the device"""
        assert self.device.protocolHandler
        settings = self.settings
        self.settings = {}
        self.inTransaction = False
        if settings:
            self.device.flush()
            reply = self.device.protocolHandler.put(self.endpoint, json=settings)
            if reply and reply.get("needsReboot"):
                if "requestedModeTimeout" in reply:
                    msg = "Reboot %s within %s seconds to activate mode %s" % (
                        self.device.ipAddress,
                        reply.get("requestedModeTimeout", "???"),
                        self.device.modeName(reply.get("requestedMode")),
                    )
                    raise UserIntervention(msg)
                if VERBOSE:
                    print("config: reboot to activate new setting")

    def get(self, name: str, default: Any = _NO_DEFAULT):
        """Get a named value from previous loaded (or set) data

        :param name: the name of the value to get
        :param default: optional default value, if not specified KeyError is raised
        """
        self.load()
        if default is _NO_DEFAULT:
            return self.status[name]
        return self.status.get(name, default)

    def __getattr__(self, name):
        return self.get(name)

    def getAll(self, withRedacted: bool = False) -> dict[str, Any]:
        """Return dictionary with all values

        :param withRedacted: also the fields the device didn't show, as "(redacted)" (for people, not for backups)
        """
        self.load()
        rv = copy.deepcopy(self.status)
        if withRedacted:
            for name in self.redacted:
                rv[name] = REDACTED_TEXT
        return rv

    def set(self, name: str, value: Any) -> None:
        """Set a value immedeately (if not in a transaction) or remember the set operation for the commit

        :param name: name to set
        :param value: the value
        """
        self.settings[name] = value
        if not self.inTransaction:
            self.commit()

    def printStatus(self) -> None:
        """Print all names and values previously loaded"""
        self.load()
        print("%s:" % self.device.ipAddress)
        print("  %s:" % self.endpoint)
        for k, v in list(self.getAll(withRedacted=True).items()):
            print("    %-16s %s" % (str(k) + ":", v))


def _toPem(data: Union[str, bytes], label: str) -> str:
    """PEM text as is; DER bytes wrapped as PEM with this label (what the device expects)"""
    if isinstance(data, str):
        return data
    b64 = binascii.b2a_base64(data, newline=False).decode("ascii")
    lines = [b64[i : i + 64] for i in range(0, len(b64), 64)]
    return "-----BEGIN %s-----\n%s\n-----END %s-----\n" % (label, "\n".join(lines), label)


class IotsaDevice:
    """Class representing a iotsa device

    :param ipAddress: hostname or ip address of iotsa device
    :param port: (optional) override of port implied by protocol
    :param protocol: (optional) protocol to contact device on, default is to sniff the device
    :param noverify: do not verify HTTPS certificates (debug only)
    :param bearer: (optional) Authorization bearer token
    :param auth: (optional) Anthentication tuple
    :param chunking: (HPS only) allow the chunked request/reply extension; disable when talking to pre-#139 iotsa firmware
    """
    ipAddress : str
    protocolHandler : Optional[IotsaAbstractProtocolHandler]
    auth : Optional[Tuple[str, str]]
    bearerToken : Optional[str]

    def __init__(
        self,
        ipAddress: str,
        port: Optional[int] = None,
        protocol: Optional[str] = None,
        noverify: bool = False,
        bearer: Optional[str] = None,
        auth: Optional[Tuple[str, str]] = None,
        chunking: bool = True,
    ):
        self.ipAddress = ipAddress
        if protocol == None:
            protocol, noverify = self._guessProtocol(ipAddress, port)
        url = "%s://%s" % (protocol, ipAddress)
        if port:
            url += ":%d" % port
        assert protocol
        try:
            HandlerClass = HandlerForProto[protocol]
        except KeyError:
            raise IotsaError(f"Unknown protocol: {protocol}")
        # chunking only means something to the HPS handler; other handlers' constructors
        # don't accept it, so only forward it there.
        extraKwargs = {}
        if protocol == "hps":
            extraKwargs["chunking"] = chunking
        self.protocolHandler = HandlerClass(
            url, noverify=noverify, bearer=bearer, auth=auth, **extraKwargs
        )
        self.config = IotsaEndpoint(self, "config", cache=True)
        self.auth = None
        self.bearerToken = None
        self.apis = {"config": self.config}

    _ProtocolCache: dict[Tuple[str, Optional[int]], Tuple[str, bool]] = {}

    @classmethod
    def _guessProtocol(klass, ipAddress: str, port: Optional[int]) -> Tuple[str, bool]:
        """Sniff device to guess supported protocol"""
        if (ipAddress, port) in klass._ProtocolCache:
            return klass._ProtocolCache[(ipAddress, port)]
        protocol = "https"
        noverify = False
        url = "%s://%s" % (protocol, ipAddress)
        if port:
            url += ":%d" % port
        HandlerClass = HandlerForProto[protocol]
        ph = HandlerClass(url, noverify=noverify)
        try:
            ph.request("GET", "config", retryCount=0)
        except requests.exceptions.SSLError:
            if VERBOSE:
                print("Using https protocol with --noverify")
            rv = ("https", True)
            klass._ProtocolCache[(ipAddress, port)] = rv
            return rv
        except:
            pass
        else:
            if VERBOSE:
                print("Using https protocol")
            rv = ("https", False)
            klass._ProtocolCache[(ipAddress, port)] = rv
            return rv
        finally:
            ph.close()  # don't keep its connection: the device may have room for one TLS session (cwi-dis/iotsa#293)

        protocol = "http"
        url = "%s://%s" % (protocol, ipAddress)
        if port:
            url += ":%d" % port
        HandlerClass = HandlerForProto[protocol]
        ph = HandlerClass(url, noverify=noverify)
        try:
            ph.request("GET", "config", retryCount=0)
        except:
            pass
        else:
            if VERBOSE:
                print("Using http protocol")
            rv = ("http", False)
            klass._ProtocolCache[(ipAddress, port)] = rv
            return rv
        finally:
            ph.close()

        protocol = "coap"
        noverify = True
        url = "%s://%s" % (protocol, ipAddress)
        if port:
            url += ":%d" % port
        HandlerClass = HandlerForProto[protocol]
        ph = HandlerClass(url, noverify=noverify)
        try:
            ph.get("config")
        except:
            pass
        else:
            if VERBOSE:
                print("Using coap protocol")
            rv = ("coap", False)
            klass._ProtocolCache[(ipAddress, port)] = rv
            return rv

        raise IotsaError(
            "Cannot determine protocol to use for {}, use --protocol".format(ipAddress)
        )

    def close(self) -> None:
        """Close connection to the iotsa device"""
        if self.protocolHandler:
            self.protocolHandler.close()
        self.protocolHandler = None
        self.apis = {}

    def flush(self) -> None:
        """Clear all endpoint caches"""
        for a in self.apis.values():
            a.flush()

    def setLogin(self, username: str, password: str) -> None:
        """Supply Basic authentication information"""
        self.auth = (username, password)

    def setBearerToken(self, token: str) -> None:
        """Supply Authorization bearer token"""
        self.bearerToken = token

    def getApi(self, api: str) -> IotsaEndpoint:
        """Return IotsaEndpoint for a given module within the device"""
        if not api in self.apis:
            self.apis[api] = IotsaEndpoint(self, api)
        return self.apis[api]

    def __getattr__(self, name):
        return self.getApi(name)

    def getAll(self, withRedacted: bool = False) -> dict[str, Any]:
        """Get dictionary of all modules (except config, which is already in self.config)

        :param withRedacted: also the fields the device didn't show, as "(redacted)" (for people, not for backups)
        """
        all = self.config.getAll(withRedacted)
        moduleNames = all.get("modules", [])
        modules = {}
        for m in moduleNames:
            if m == "config":
                continue
            api = self.getApi(m)
            modData = None
            try:
                modData = api.getAll(withRedacted)
            except (IotsaError, requests.exceptions.HTTPError) as arg:
                print(f"getAll: module {m}: {arg}", file=sys.stderr)
            modules[m] = modData
        all["modules"] = modules
        return all

    def printStatus(self):
        """Print all config settings and their values

        This is `iotsa info` == readConfig: it reads /api/config only. Runtime
        observations (uptime, bootCause, currentMode, ...) moved off /api/config
        in iotsa 3.0 (cwi-dis/iotsa#106/#243) -- use `iotsa xInfo runmode` /
        `iotsa xInfo status` / `iotsa allInfo` for those. The .pop() defaults
        below keep this working (with fewer lines) against 3.0+ firmware.
        """
        status = self.config.getAll(withRedacted=True)
        print("%s:" % self.ipAddress)
        print("  program:           ", status.pop("program", "unknown"))
        print("  last boot:         ", end=" ")
        lastboot = status.pop("uptime", None)
        if not lastboot:
            print("???", end=" ")
        else:
            if lastboot <= 60:
                print("%ds" % lastboot, end=" ")
            else:
                lastboot /= 60
                if lastboot <= 60:
                    print("%dm" % lastboot, end=" ")
                else:
                    lastboot /= 60
                    if lastboot <= 24:
                        print("%dh" % lastboot, end=" ")
                    else:
                        lastboot /= 24
                        print("%dd" % lastboot, end=" ")
        lastreason = status.pop("bootCause", None)
        if lastreason:
            print("(%s)" % lastreason, end=" ")
        print()
        if "currentMode" in status:
            # <3.0 firmware still mirrors mode state on /api/config; on 3.0+ it's
            # on /api/runmode (see `iotsa xInfo runmode`), so just omit the line.
            print(
                "  runmode:           ", self.modeName(status.pop("currentMode")), end=" "
            )
            timeout = status.pop("currentModeTimeout", None)
            if timeout:
                print("(%d seconds more)" % timeout, end=" ")
            print()
        if status.pop("privateWifi", False):
            print("     NOTE:         on private WiFi network")
        reqMode = status.pop("requestedMode", None)
        if reqMode:
            print("  requested mode:    ", self.modeName(reqMode), end=" ")
            timeout = status.pop("requestedModeTimeout", "???")
            if timeout:
                print("(needs reboot within %s seconds)" % timeout, end=" ")
            print()
        print("  hostName:          ", status.pop("hostName", ""))
        print("  modules:           ", end=" ")
        for m in status.pop("modules", ["???"]):
            print(m, end=" ")
        print()
        print("  modules (no API):  ", end=" ")
        for m in status.pop("modulesNoApi", ["???"]):
            print(m, end=" ")
        print()
        print("  features:          ", end=" ")
        for m in status.pop("features", ["???"]):
            print(m, end=" ")
        print()
        for k, v in list(status.items()):
            print("  %-19s %s" % (k + ":", v))

    def modeName(self, mode: int) -> str:
        """Convert iotsa runtime mode integer to descriptive string"""
        if mode is None:
            return "unknown"
        mode = int(mode)
        names = ["normal", "config", "ota", "factoryReset"]
        if mode >= 0 and mode < len(names):
            return names[mode]
        return "unknown-mode-%d" % mode

    def modeForName(self, name: str) -> int:
        """Convert iotsa runtime mode string to integer"""
        names = ["normal", "config", "ota", "factoryReset"]
        return names.index(name)

    def runmodeApi(self) -> IotsaEndpoint:
        """The endpoint for the runtime mode and rebooting.

        iotsa >= 3.0 (cwi-dis/iotsa#106) has these on /api/runmode; older
        firmware has them on /api/config. Decide from the advertised module
        list -- not by probing /api/runmode, because a doomed GET there
        destabilises iotsa's one-connection-at-a-time HTTPS server (#218) and
        breaks the /api/config read that follows.
        """
        cfg = self.config.getAll()
        if "runmode" in cfg.get("modules", []):
            return self.getApi("runmode")
        return self.config

    def modeState(self) -> dict[str, Any]:
        """Runtime mode state (currentMode / requestedMode / *Timeout)"""
        return self.runmodeApi().getAll()

    def gotoMode(
        self, modeName: str, wait: bool = False, verbose: bool = False
    ) -> None:
        """Ask iotsa device to switch runtime mode

        Note that mode switching may require user intervention, such as rebooting the device.

        :param modeName: the runtime mode wanted
        :param wait: (optional) if True wait for the mode change to have happened
        :param verbose: print what is happening, and prompt the user if action is required
        """
        mode = self.modeForName(modeName)
        if self.modeState().get("currentMode") == mode:
            if verbose:
                print(
                    "%s: target already in mode %s" % (sys.argv[0], self.modeName(mode))
                )
            return
        try:
            self.runmodeApi().set("requestedMode", mode)
        except UserIntervention as arg:
            if verbose:
                print("%s: %s" % (sys.argv[0], arg), file=sys.stderr)
            else:
                raise
        if not wait:
            return
        while True:
            time.sleep(5)
            self.flush()
            st = self.modeState()
            if st.get("currentMode") == mode:
                break
            reqMode = st.get("requestedMode", 0)
            if reqMode != mode:
                raise IotsaError(
                    "target now has requestedMode %s in stead of %s?"
                    % (self.modeName(reqMode), self.modeName(mode))
                )
            if verbose:
                print(
                    "%s: Reboot %s within %s seconds to activate mode %s"
                    % (
                        sys.argv[0],
                        self.ipAddress,
                        st.get("requestedModeTimeout", "???"),
                        self.modeName(reqMode),
                    ),
                    file=sys.stderr,
                )
        if verbose:
            print("%s: target is now in %s mode" % (sys.argv[0], self.modeName(mode)))

    def reboot(self):
        """Reboot the iotsa device"""
        self.runmodeApi().set("reboot", True)

    def _find_espota(self):
        if "ESPOTA" in os.environ:
            espota = os.environ["ESPOTA"]
            espota = os.path.expanduser(espota)
        else:
            candidates = [
                "~/.platformio/packages/tool-espotapy/espota.py",
                "~/.platformio/packages/framework-arduinoespressif8266/tools/espota.py",
            ]
            for path in candidates:
                espota = os.path.expanduser(path)
                if os.path.exists(espota):
                    break
        if not os.path.exists(espota):
            raise IotsaError(
                "Helper command not found: %s\nPlease install espota.py and optionally set ESPOTA environment variable"
                % (espota)
            )
        return espota

    def ota(self, filename: str) -> None:
        """Upload new firmware (Over The Air) to iotsa device

        Note that device must be in runtime mode ota for this call to succeed.
        """
        if not os.path.exists(filename):
            filename, _ = urllib.request.urlretrieve(filename)
        espota = self._find_espota()
        # cmd = ['python', espota, '-i', self.ipAddress, '-f', filename]
        cmd = 'python3 "%s" -i %s -f "%s"' % (espota, self.ipAddress, filename)
        status = subprocess.call(cmd, shell=True)
        if status != 0:
            raise IotsaError("OTA command %s failed" % (cmd))

    def uploadCertificate(
        self, keyData: Union[str, bytes], certificateData: Union[str, bytes]
    ) -> None:
        """Upload new SSL key and certificate to the device

        Both in one PUT on /api/config, in PEM, so the device checks them and
        saves them together. Note that device must be in mode config for this call to succeed
        """
        assert self.protocolHandler
        key = _toPem(keyData, "RSA PRIVATE KEY")
        certificate = _toPem(certificateData, "CERTIFICATE")
        self.flush()
        self.protocolHandler.put("config", json={"httpsKey": key, "httpsCertificate": certificate})
