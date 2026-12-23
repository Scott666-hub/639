# 感知层（嵌入式端）

基于 RT-Thread 实时操作系统，包含两类节点与一个桌面模拟器：

| 目录 | 平台 | 职责 |
| --- | --- | --- |
| `esp32_rtthread/` | ESP32 + RT-Thread | 仓储/末端配送温湿度、冲击、光照、电量采集，WiFi + MQTT 直连 |
| `stm32_rtthread/` | STM32 + RT-Thread | 干线运输车载终端，RS485/ADC 采集，经 AT 模组 MQTT 上报 |
| `simulator/` | Python | 无硬件时的联调设备模拟器，支持 HTTP 与 MQTT 两种上报模式 |

三者共用 `docs/MQTT_PROTOCOL.md` 定义的话题与 JSON 载荷规范。
