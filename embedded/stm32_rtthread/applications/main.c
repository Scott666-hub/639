/* Team 639 智慧物流 · STM32 + RT-Thread 车载/网关终端主程序 */
#include <rtthread.h>
#include <rtdevice.h>
#include "sensor.h"
#include "at_mqtt.h"

static team639_truck_frame_t g_frame;

static void sensor_thread_entry(void *param)
{
    while (1)
    {
        team639_stm32_sensor_read(&g_frame);
        rt_thread_mdelay(TEAM639_SAMPLE_MS);
    }
}

static void uplink_thread_entry(void *param)
{
    while (team639_at_init() != RT_EOK)
    {
        rt_thread_mdelay(3000);
    }
    while (1)
    {
        if (team639_at_publish(&g_frame) != RT_EOK)
        {
            rt_kprintf("[639] AT publish failed, retry init\n");
            team639_at_init();
        }
        rt_thread_mdelay(TEAM639_PUBLISH_MS);
    }
}

int main(void)
{
    rt_kprintf("\n=== Team 639 Smart Logistics STM32 Node (%s) ===\n", TEAM639_DEVICE_ID);
    team639_stm32_sensor_init();
    rt_thread_t sensor_tid = rt_thread_create("sensor", sensor_thread_entry, RT_NULL, 2048, 8, 10);
    rt_thread_t uplink_tid = rt_thread_create("uplink", uplink_thread_entry, RT_NULL, 2048, 12, 10);
    if (sensor_tid) rt_thread_startup(sensor_tid);
    if (uplink_tid) rt_thread_startup(uplink_tid);
    return 0;
}
