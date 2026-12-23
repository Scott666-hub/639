#include <rtthread.h>
#include <rtdevice.h>
#include <drv_gpio.h>
#include "led.h"

#ifndef LED_PIN
#define LED_PIN 2
#endif

static void led_thread_entry(void *param)
{
    while (1)
    {
        rt_pin_write(LED_PIN, PIN_HIGH);
        rt_thread_mdelay(500);
        rt_pin_write(LED_PIN, PIN_LOW);
        rt_thread_mdelay(500);
    }
}

int team639_led_init(void)
{
    rt_pin_mode(LED_PIN, PIN_MODE_OUTPUT);
    rt_thread_t tid = rt_thread_create("led", led_thread_entry, RT_NULL, 512, 20, 10);
    if (tid) rt_thread_startup(tid);
    return RT_EOK;
}
