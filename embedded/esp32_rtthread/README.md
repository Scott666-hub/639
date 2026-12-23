# ESP32 + RT-Thread 感知节点

负责采集货物环境（温湿度、冲击震动、光照、电量）并通过 MQTT 上报至平台。

## 硬件接线

| 外设 | 接口 | 引脚 |
| --- | --- | --- |
| BME280 / DHT22 温湿度 | I2C0 | SDA=GPIO21, SCL=GPIO22 |
| BH1750 光照 | I2C0 | 同上 |
| 震动/冲击开关 | GPIO 输入 | GPIO34 |
| 电池电压分压 | ADC1_CH0 | GPIO36 |
| 状态 LED | GPIO 输出 | GPIO2 |

## 构建与烧录

1. 使用 RT-Thread Studio 创建 ESP32 开发板工程（RT-Thread 4.1+ / 5.x）。
2. 在 Env 工具中开启组件：`WiFi`、`LWIP`、`SAL`、`paho-mqtt`、`cJSON`。
3. 将本目录 `applications/` 下源文件或 `SConscript` 合并到工程，并按实际网络修改 `rtconfig.h` 中的 `TEAM639_WIFI_SSID`、`TEAM639_WIFI_PASSWORD`、`TEAM639_MQTT_URI`、`TEAM639_DEVICE_ID`。
4. `scons` 编译后烧录，串口 115200 查看日志。

> 注意：Wi-Fi 账号密码不写入仓库，烧录时通过本地 `rtconfig.h` 或 `wifi` 命令配置。

## 上报样例

主题：`639/v1/devices/ESP32-WH01-A01/telemetry`

```json
{"device_id":"ESP32-WH01-A01","temperature":4.6,"humidity":56.2,"battery":92.0,"vibration":0.18,"light":320.0,"rssi":-65,"cargo_status":"normal"}
```
