/* STM32 通过 AT 模组（ESP32-AT / 4G Cat.1）转发 MQTT 报文
 * 使用标准 AT+MQTTUSERCFG / AT+MQTTCONN / AT+MQTTPUBRAW 指令集，
 * 与 ESP32 原生节点共用同一套 639/v1 主题与 JSON 载荷规范。
 */
#include <rtthread.h>
#include <rtdevice.h>
#include <stdlib.h>
#include "at_mqtt.h"

static rt_device_t g_at_dev;
static rt_bool_t g_ready = RT_FALSE;

static rt_err_t at_send(const char *cmd)
{
    if (!g_at_dev) return -RT_ERROR;
    rt_size_t len = rt_device_write(g_at_dev, 0, cmd, rt_strlen(cmd));
    return (len == rt_strlen(cmd)) ? RT_EOK : -RT_ERROR;
}

int team639_at_init(void)
{
    g_at_dev = rt_device_find(TEAM639_AT_UART);
    if (!g_at_dev)
    {
        rt_kprintf("[639] AT uart %s not found\n", TEAM639_AT_UART);
        return -RT_ERROR;
    }
    rt_device_open(g_at_dev, RT_DEVICE_OFLAG_RDWR | RT_DEVICE_FLAG_INT_RX);
    at_send("ATE0\r\n");
    rt_thread_mdelay(200);
    at_send("AT+MQTTUSERCFG=0,1,\"" TEAM639_DEVICE_ID "\",\"\",\"\",0,0,\"\"\r\n");
    rt_thread_mdelay(300);
    at_send("AT+MQTTCONN=0,\"" TEAM639_MQTT_HOST "\",1883,1\r\n");
    rt_thread_mdelay(500);
    g_ready = RT_TRUE;
    rt_kprintf("[639] STM32 AT MQTT init done\n");
    return RT_EOK;
}

int team639_at_publish(const team639_truck_frame_t *frame)
{
    if (!frame || !g_ready) return -RT_ERROR;
    char topic[96], payload[256], cmd[420];
    rt_snprintf(topic, sizeof(topic), "%s/devices/%s/telemetry", TEAM639_TOPIC_PREFIX, frame->device_id);
    rt_snprintf(payload, sizeof(payload),
                "{\"device_id\":\"%s\",\"temperature\":%.2f,\"humidity\":%.2f,\"battery\":%.2f,"
                "\"vibration\":%.2f,\"latitude\":%.6f,\"longitude\":%.6f,\"rssi\":%d,\"cargo_status\":\"%s\"}",
                frame->device_id, frame->temperature, frame->humidity, frame->battery,
                frame->vibration, frame->latitude, frame->longitude, frame->rssi,
                frame->vibration > 3.0f ? "shock" : "moving");
    /* AT+MQTTPUBRAW=<linkID>,<topic>,<length>,0,0 */
    rt_snprintf(cmd, sizeof(cmd), "AT+MQTTPUBRAW=0,%s,%d,0,0\r\n", topic, rt_strlen(payload));
    if (at_send(cmd) != RT_EOK) return -RT_ERROR;
    rt_thread_mdelay(100);
    return at_send(payload);
}
