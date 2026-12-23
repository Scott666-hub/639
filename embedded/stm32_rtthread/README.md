# STM32 + RT-Thread 车载/网关终端

面向干线运输场景：通过 RS485/ADC 采集车厢环境与供电状态，借助 ESP32-AT 或 4G Cat.1 模组接入 MQTT。

## 硬件资源

| 外设 | 接口 | 说明 |
| --- | --- | --- |
| 温湿度变送器 | USART1 (RS485 Modbus RTU) | 车厢环境采集 |
| 车载电源检测 | ADC1_CH0 | 12V 分压 1/4 |
| 冲击开关 | GPIO16 | 异常震动检测 |
| 通信模组 | USART2 (AT 指令) | ESP32-AT / 4G Cat.1 |
| GPS 定位 | 模组透明传输 | 经纬度上报 |

## 构建

1. RT-Thread Studio / Env 创建 STM32F103/F407 工程，开启 `AT` 组件与 UART1/UART2/ADC1。
2. 合并 `applications/` 到工程；在 `rtconfig.h` 中设置 `TEAM639_MQTT_HOST` 与 `TEAM639_DEVICE_ID`。
3. `scons` 编译烧录。

## 上报样例

主题：`639/v1/devices/STM32-TRK-B01/telemetry`

```json
{"device_id":"STM32-TRK-B01","temperature":22.5,"humidity":54.0,"battery":88.0,"vibration":0.22,"latitude":31.2304,"longitude":121.4737,"rssi":-72,"cargo_status":"moving"}
```
