#ifndef TEAM639_STM32_AT_MQTT_H__
#define TEAM639_STM32_AT_MQTT_H__
#include "sensor.h"
int team639_at_init(void);
int team639_at_publish(const team639_truck_frame_t *frame);
#endif
