#ifndef _IOTSAINPUT_H_
#define _IOTSAINPUT_H_
#include "iotsa.h"
#include "iotsaApi.h"
#include "iotsaRequest.h"

// IOTSA_INPUT_CAN_xxx are facts about what this specific chip variant's hardware
// supports, derived from the SDK's own SOC_xxx capability macros -- never set by a
// build config, unlike IOTSA_WITH_xxx/IOTSA_HAS_xxx (see cwi-dis/iotsa#205). Scoped
// to this module (not a top-level IOTSA_HAS_xxx) since nothing outside iotsaInput.*
// tests them.
#ifdef ESP32 // not #if: Arduino core 4 defines it as ESP32, which is false there (cwi-dis/iotsa#327)
#include <esp_idf_version.h>
#if ESP_IDF_VERSION >= ESP_IDF_VERSION_VAL(4, 0, 0)
// Jack _thinks_ that soc_caps.h was introduced in version 4.
//
// With the various variants of the esp32 SoCs we need more fine-grained tests than just ESP32
#include "soc/soc_caps.h"
// Check whether this SoC supports external wakeup from deep sleep
#if SOC_PM_SUPPORT_EXT_WAKEUP
#define IOTSA_INPUT_CAN_WAKEUP 1
#endif
// Check whether this SoC has touch sensors. ESP-IDF 6 dropped the first macro (cwi-dis/iotsa#327).
#if SOC_TOUCH_SENSOR_NUM > 0 || SOC_TOUCH_SENSOR_SUPPORTED
#define IOTSA_INPUT_CAN_TOUCH 1
#endif
// Check whether this variant supports the ESP32Encoder library (esp32c3 does not)
#if SOC_PCNT_SUPPORTED
#define IOTSA_INPUT_CAN_ENCODER_LIB 1
#endif
#else
// If we don't have soc_caps.h we need a different way to determine this.
// xxxjack to be determined.
#endif // ESP_IDF_VERSION
#endif // ESP32

//#define IOTSA_DEBUG_INPUT

typedef std::function<bool()> ActivationCallbackType;

class Input {
public:
  Input(bool _actOnPress, bool _actOnRelease, bool _wake=false);
  void setCallback(ActivationCallbackType callback);
  virtual void setup() = 0;
  virtual void loop() = 0;
protected:
  bool actOnPress;
  bool actOnRelease;
  bool wake;
  ActivationCallbackType activationCallback;
};

class Button : public Input {
public:
  Button(int _pin, bool _actOnPress, bool _actOnRelease, bool _wake=false);
  void setup() override;
  void loop() override;
  void setRepeat(uint32_t _firstRepeat, uint32_t _minRepeat);
  void bindVar(bool& _var, bool _toggle);
  bool pressed;
  uint32_t duration;
  int repeatCount;
protected:
  virtual bool _getState();
  int pin;
  bool debounceState;
  uint32_t debounceTime;   // millis() of the last raw change; elapsed-time rule (cwi-dis/iotsa#235)
  uint32_t lastChangeMillis;
  uint32_t firstRepeat;
  uint32_t minRepeat;
  uint32_t curRepeat;
  IotsaDeadline nextRepeat;
  bool *boolVar;
  bool toggle;
};

#if IOTSA_INPUT_CAN_TOUCH
class Touchpad : public Button {
public:
  Touchpad(int _pin, bool _actOnPress, bool _actOnRelease, bool _wake=false);
  void setup() override;
  // void loop() is used from Button
  bool pressed;
  uint32_t duration;
#ifdef IOTSA_DEBUG_INPUT
  uint16_t dbg_lastValue;
#endif
protected:
  virtual bool _getState() override;
#ifdef IOTSA_DEBUG_INPUT
public:
#endif
  uint16_t threshold;
};
#endif // IOTSA_INPUT_CAN_TOUCH

class ValueInput : public Input {
public:
  ValueInput();
  void bindVar(int& _var, int _min, int _max, int _stepSize);
  void bindVar(float& _var, float _min, float _max, float _stepSize);
  int value;
protected:
  bool _changeValue(int steps);
  int *intVar, intMin, intMax, intStep;
  float *floatVar, floatMin, floatMax, floatStep;
};


class ESP32Encoder;
class RotaryEncoder : public ValueInput {
public:
  RotaryEncoder(int _pinA, int _pinB);
  void setup() override;
  void loop() override;
  void setAcceleration(uint32_t _accelMillis);
  uint32_t duration;
protected:
#ifdef IOTSA_INPUT_CAN_ENCODER_LIB
  ESP32Encoder *_encoder;
  int64_t oldCount = 0;
#else
  int pinA;
  int pinB;
  bool pinAstate;
#endif
  uint32_t lastChangeMillis;
  uint32_t accelMillis;
};

class UpDownButtons : public ValueInput {
public:
  UpDownButtons(Button& _up, Button& _down, bool _useState=false);
  void setup() override;
  void loop() override;
  void bindStateVar(bool& _var);
  void setStateCallback(ActivationCallbackType callback);
  bool state;
protected:
  Button& up;
  Button& down;
  bool _upPressedCallback();
  bool _downPressedCallback();
  bool useState;
  bool *stateVar;
  ActivationCallbackType stateCallback;
};

class CyclingButton : public ValueInput {
public:
  CyclingButton(Button& _button);
  void setup() override;
  void loop() override;
  void bindStateVar(bool& _var);
  void setStateCallback(ActivationCallbackType callback);
  bool state;
protected:
  Button& button;
  bool _pressedCallback();
  bool *stateVar;
  int direction = 1;
  ActivationCallbackType stateCallback;
};

class IotsaInputMod : public IotsaBaseModule {
public:
  IotsaInputMod(IotsaApplication& app, Input **_inputs, int _nInput) : IotsaBaseModule(app), inputs(_inputs), nInput(_nInput) {}
  using IotsaBaseModule::IotsaBaseModule;
  void setup() override;
  void lateSetup() override;
  void loop() override;
#ifdef IOTSA_WITH_WEB
  String info() override { return ""; }
#endif
protected:
  Input **inputs;
  int nInput;

};

#endif
