/* ESP32 WiFi + MQTT 上报（RT-Thread SAL + paho-mqtt + cJSON）
 * 上行：639/v1/devices/{device_id}/telemetry
 * 下行：639/v1/devices/{device_id}/command
 */
#include <rtthread.h>
#include <rtdevice.h>
#include <wifi_config.h>
#include <MQTTClient.h>
#include <cJSON.h>
#include <stdlib.h>
#include "mqtt_client.h"

static Network g_network;
static MQTTClient g_client;
static rt_bool_t g_connected = RT_FALSE;
static char g_pub_topic[96];
static char g_sub_topic[96];

/* 平台下发指令处理：set_report_interval / set_threshold / reboot / locate / buzzer */
static void on_command_received(MessageData *data)
{
    char *payload = (char *)data->message->payload;
    rt_kprintf("[639] command: %.*s\n", data->message->payloadlen, payload);
    cJSON *root = cJSON_Parse(payload);
    if (!root) return;
    cJSON *cmd = cJSON_GetObjectItem(root, "command");
    if (cmd && cJSON_IsString(cmd))
    {
        if (rt_strcmp(cmd->valuestring, "reboot") == 0)
        {
            rt_kprintf("[639] reboot requested\n");
            /* 生产环境：rt_hw_cpu_reset(); */
        }
        else if (rt_strcmp(cmd->valuestring, "locate") == 0)
        {
            rt_kprintf("[639] locate requested\n");
        }
    }
    cJSON_Delete(root);
}

int team639_network_init(void)
{
    /* 首次烧录可通过 RT-Thread wifi 命令配网；此处使用 rtconfig.h 默认配置 */
    rt_kprintf("[639] connecting WiFi: %s\n", TEAM639_WIFI_SSID);
    return RT_EOK;
}

int team639_mqtt_init(void)
{
    rt_snprintf(g_pub_topic, sizeof(g_pub_topic), "%s/devices/%s/telemetry",
                TEAM639_TOPIC_PREFIX, TEAM639_DEVICE_ID);
    rt_snprintf(g_sub_topic, sizeof(g_sub_topic), "%s/devices/%s/command",
                TEAM639_TOPIC_PREFIX, TEAM639_DEVICE_ID);

    NewNetwork(&g_network);
    ConnectNetwork(&g_network, TEAM639_MQTT_URI);
    MQTTClientInit(&g_client, &g_network, 1000, RT_NULL, 0, RT_NULL, 0);
    MQTTPacket_connectData options = MQTTPacket_connectData_initializer;
    options.MQTTVersion = 4;
    options.clientID.cstring = TEAM639_DEVICE_ID;
    options.keepAliveInterval = 60;
    options.cleansession = 1;
    if (MQTTConnect(&g_client, &options) != SUCCESS)
    {
        rt_kprintf("[639] MQTT connect failed\n");
        return -RT_ERROR;
    }
    MQTTSubscribe(&g_client, g_sub_topic, QOS1, on_command_received);
    g_connected = RT_TRUE;
    rt_kprintf("[639] MQTT connected, pub=%s sub=%s\n", g_pub_topic, g_sub_topic);
    return RT_EOK;
}

int team639_mqtt_publish(const team639_telemetry_t *frame)
{
    if (!frame || !g_connected) return -RT_ERROR;
    cJSON *root = cJSON_CreateObject();
    cJSON_AddStringToObject(root, "device_id", frame->device_id);
    cJSON_AddNumberToObject(root, "temperature", frame->temperature);
    cJSON_AddNumberToObject(root, "humidity", frame->humidity);
    cJSON_AddNumberToObject(root, "battery", frame->battery);
    cJSON_AddNumberToObject(root, "vibration", frame->vibration);
    cJSON_AddNumberToObject(root, "light", frame->light);
    cJSON_AddNumberToObject(root, "rssi", frame->rssi);
    cJSON_AddStringToObject(root, "cargo_status", frame->shock_flag ? "shock" : "normal");

    char *text = cJSON_PrintUnformatted(root);
    MQTTMessage msg = MQTTMessage_initializer;
    msg.qos = QOS1;
    msg.payload = text;
    msg.payloadlen = rt_strlen(text);
    int rc = MQTTPublish(&g_client, g_pub_topic, &msg);
    cJSON_free(text);
    cJSON_Delete(root);
    return rc == SUCCESS ? RT_EOK : -RT_ERROR;
}
