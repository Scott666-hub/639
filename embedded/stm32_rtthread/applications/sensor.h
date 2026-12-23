#ifndef TEAM639_STM32_SENSOR_H__
#define TEAM639_STM32_SENSOR_H__

#include <stdint.h>

typedef struct
{
    char device_id[32];
    float temperature;
    float humidity;
    float battery;
    float vibration;
    float latitude;
    float longitude;
    int   rssi;
} team639_truck_frame_t;

int team639_stm32_sensor_init(void);
int team639_stm32_sensor_read(team639_truck_frame_t *out);

#endif
