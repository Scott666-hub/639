/* RT-Thread 配置片段（ESP32 感知节点）
 * 完整工程建议使用 RT-Thread Studio 创建 ESP32 开发板工程后合并本目录 applications/。
 */
#ifndef RT_CONFIG_H__
#define RT_CONFIG_H__

#define RT_NAME_MAX 8
#define RT_ALIGN_SIZE 4
#define RT_THREAD_PRIORITY_MAX 32
#define RT_TICK_PER_SECOND 1000
#define RT_USING_USER_MAIN
#define RT_MAIN_THREAD_STACK_SIZE 4096
#define RT_MAIN_THREAD_PRIORITY 10

#define RT_USING_DEVICE
#define RT_USING_SERIAL
#define RT_USING_PIN
#define RT_USING_I2C
#define RT_USING_ADC
#define RT_USING_WDT
#define RT_USING_TIMER_SOFT
#define RT_USING_HEAP
#define RT_USING_POSIX

/* 网络与 MQTT 组件 */
#define RT_USING_LWIP
#define RT_USING_SAL
#define RT_USING_NETDEV
#define PKG_USING_ESP32_WIFI
#define PKG_USING_NETUTILS
#define PKG_USING_PAHOMQTT
#define PKG_USING_CJSON

/* 业务参数 */
#define TEAM639_DEVICE_ID      "ESP32-WH01-A01"
#define TEAM639_MQTT_URI       "mqtt://127.0.0.1:1883"
#define TEAM639_TOPIC_PREFIX   "639/v1"
#define TEAM639_SAMPLE_MS      500
#define TEAM639_PUBLISH_MS     5000
#define TEAM639_WIFI_SSID      "CONFIG_WIFI_SSID"
#define TEAM639_WIFI_PASSWORD  "CONFIG_WIFI_PASSWORD"

#endif /* RT_CONFIG_H__ */
