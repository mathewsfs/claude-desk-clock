#pragma once
#include <Arduino.h>

void net_begin();
void net_loop();
bool net_ap_active();
uint32_t net_reconnects();
bool net_save_wifi(const String& ssid, const String& pass);
