/* Team 639 智慧物流 · ESP32 + RT-Thread 感知节点主程序
 * 线程划分：
 *   sensor  高优先级周期采集（500ms）
 *   mqtt    周期上报（5s，断线自动重连）
 *   led     运行状态指示
 */
#include <rtthread.h>
#include <rtdevice.h>
#include "sensor.h"
#include "mqtt_client.h"
#include "led.h"

static team639_telemetry_t g_latest;

static void sensor_thread_entry(void *param)
{
    while (1)
    {
        team639_sensor_read(&g_latest);
        rt_thread_mdelay(TEAM639_SAMPLE_MS);
    }
}

static void mqtt_thread_entry(void *param)
{
    while (team639_mqtt_init() != RT_EOK)
    {
        rt_thread_mdelay(3000);
    }
    while (1)
    {
        if (team639_mqtt_publish(&g_latest) != RT_EOK)
        {
            rt_kprintf("[639] publish failed, reconnecting...\n");
            team639_mqtt_init();
        }
        rt_thread_mdelay(TEAM639_PUBLISH_MS);
    }
}

int main(void)
{
    rt_kprintf("\n=== Team 639 Smart Logistics ESP32 Node (%s) ===\n", TEAM639_DEVICE_ID);
    team639_sensor_init();
    team639_network_init();
    team639_led_init();

    rt_thread_t sensor_tid = rt_thread_create("sensor", sensor_thread_entry, RT_NULL, 2048, 8, 10);
    rt_thread_t mqtt_tid   = rt_thread_create("mqtt",   mqtt_thread_entry,   RT_NULL, 4096, 12, 10);
    if (sensor_tid) rt_thread_startup(sensor_tid);
    if (mqtt_tid)   rt_thread_startup(mqtt_tid);

#ifdef RT_USING_WDT
    rt_watchdog_t wdt = (rt_watchdog_t)rt_device_find("wdt");
    if (wdt)
    {
        rt_device_open((rt_device_t)wdt, RT_DEVICE_OFLAG_WRONLY);
        while (1)
        {
            rt_device_control((rt_device_t)wdt, RT_DEVICE_CTRL_WDT_KEEPALIVE, RT_NULL);
            rt_thread_mdelay(1000);
        }
    }
#endif
    return 0;
}
