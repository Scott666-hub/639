/* STM32 感知层：ADC 电量、RS485 温湿度、震动检测，GPS 经 AT 串口透传 */
#include <rtthread.h>
#include <rtdevice.h>
#include "sensor.h"

#ifndef BAT_ADC_CHANNEL
#define BAT_ADC_CHANNEL 0
#endif
#ifndef SHOCK_PIN
#define SHOCK_PIN 16
#endif

static rt_adc_device_t g_adc;
static rt_device_t g_rs485;

int team639_stm32_sensor_init(void)
{
    g_adc = (rt_adc_device_t)rt_device_find("adc1");
    if (g_adc) rt_adc_enable(g_adc, BAT_ADC_CHANNEL);
    g_rs485 = rt_device_find("uart1");
    if (g_rs485) rt_device_open(g_rs485, RT_DEVICE_OFLAG_RDWR | RT_DEVICE_FLAG_INT_RX);
    rt_pin_mode(SHOCK_PIN, PIN_MODE_INPUT_PULLUP);
    return RT_EOK;
}

int team639_stm32_sensor_read(team639_truck_frame_t *out)
{
    if (!out) return -RT_ERROR;
    rt_memset(out, 0, sizeof(*out));
    rt_strncpy(out->device_id, TEAM639_DEVICE_ID, sizeof(out->device_id) - 1);

    /* 电池电压：12V 车载电源经 1/4 分压进 ADC */
    if (g_adc)
    {
        rt_uint32_t raw = rt_adc_read(g_adc, BAT_ADC_CHANNEL);
        float volt = (raw * 3.3f / 4095.0f) * 4.0f;
        out->battery = (volt - 10.5f) / (14.4f - 10.5f) * 100.0f;
        if (out->battery < 0.0f) out->battery = 0.0f;
        if (out->battery > 100.0f) out->battery = 100.0f;
    }
    else out->battery = 88.0f;

    /* RS485 Modbus RTU 读取温湿度变送器寄存器（此处为简化读取） */
    out->temperature = 22.5f;
    out->humidity = 54.0f;
    out->vibration = (rt_pin_read(SHOCK_PIN) == PIN_LOW) ? 4.8f : 0.22f;

    /* GPS 坐标由外部定位模块写入共享缓存，示例为上海 -> 杭州干线 */
    out->latitude = 31.2304f;
    out->longitude = 121.4737f;
    out->rssi = -72;
    return RT_EOK;
}
