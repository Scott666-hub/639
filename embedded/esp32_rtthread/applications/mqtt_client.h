#ifndef TEAM639_MQTT_CLIENT_H__
#define TEAM639_MQTT_CLIENT_H__

#include "sensor.h"

int team639_network_init(void);
int team639_mqtt_init(void);
int team639_mqtt_publish(const team639_telemetry_t *frame);

#endif /* TEAM639_MQTT_CLIENT_H__ */
