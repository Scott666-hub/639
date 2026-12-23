/* RT-Thread 配置片段（STM32 网关/车载终端） */
#ifndef RT_CONFIG_H__
#define RT_CONFIG_H__

#define RT_NAME_MAX 8
#define RT_ALIGN_SIZE 4
#define RT_THREAD_PRIORITY_MAX 32
#define RT_TICK_PER_SECOND 1000
#define RT_USING_USER_MAIN
#define RT_MAIN_THREAD_STACK_SIZE 4096
#define RT_USING_DEVICE
#define RT_USING_SERIAL
#define RT_USING_UART1
#define RT_USING_UART2
#define RT_USING_PIN
#define RT_USING_ADC
#define RT_USING_I2C
#define RT_USING_WDT
#define RT_USING_HEAP
#define RT_USING_AT

#define TEAM639_DEVICE_ID    "STM32-TRK-B01"
#define TEAM639_TOPIC_PREFIX "639/v1"
#define TEAM639_MQTT_HOST    "127.0.0.1"
#define TEAM639_SAMPLE_MS    1000
#define TEAM639_PUBLISH_MS   5000
#define TEAM639_AT_UART      "uart2"   /* 连接 ESP32-AT / 4G Cat.1 模组 */

#endif /* RT_CONFIG_H__ */
