#pragma once

#include <ArduinoJson.h>

// Identity + JSON builders shared by the HTTP API and the backend uploader.
String netmonDeviceId();
void buildTelemetry(JsonDocument &doc, bool include_devices);
void buildStatus(JsonDocument &doc);
