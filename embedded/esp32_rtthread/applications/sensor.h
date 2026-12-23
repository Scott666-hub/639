#ifndef TEAM639_SENSOR_H__
#define TEAM639_SENSOR_H__

#include <stdint.h>

/* 一帧货物环境遥测数据，与后端 TelemetryIngest 字段一一对应 */
typedef struct
{
    char device_id[32];
    float temperature;   /* °C，BME280 / DHT22 */
    float humidity;      /* %RH */
    float battery;       /* %，ADC 分压换算 */
    float vibration;     /* g，MPU6050 / 震动开关积分 */
    float light;         /* lux，BH1750 */
    int   rssi;          /* dBm，WiFi 信号强度 */
    int   shock_flag;    /* 1 = 检测到冲击 */
} team639_telemetry_t;

int  team639_sensor_init(void);
int  team639_sensor_read(team639_telemetry_t *out);

#endif /* TEAM639_SENSOR_H__ */
