# 微刻样例与图片署名

在工作台点「打开样例」即可载入 `example` 下的图片。公开仓库和便携包附以下四张原图。工作台截图中的缩略图按比例缩小，主图处理效果见[使用说明](../README.md)。

| 原图与来源 | 作者 | 图片许可 | 预期结果 |
|---|---|---|---|
| [Cu Catalyst](https://commons.wikimedia.org/wiki/File:Cu_Catalyst.jpg) | SvenOras | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 自动识别 5 µm |
| [Nanosigaret](https://commons.wikimedia.org/wiki/File:Nanosigaret.png) | Mikk Vahtrus | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | 自动识别 500 nm |
| [Aragonite layers in a blue mussel shell](https://commons.wikimedia.org/wiki/File:Aragonite_layers_in_a_blue_mussel_shell.jpg) | Glenn Elert | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) | 20 µm，需核对 |
| [Silver Nanowires](https://commons.wikimedia.org/wiki/File:Silver_Nanowires.jpg) | Maido Merisalu | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | 1 µm，需核对 |

图片许可独立于程序代码的 MIT 许可。请保留原始署名和来源，修改或再分发时遵循各自的许可条款。原图的 SHA-256、文件名和是否随包分发见 [SAMPLES.json](SAMPLES.json) 中的 `redistributable` 字段。

## 开发者本地评估集

完整评估目录有 10 类、14 张精选图像，其中包含上表四张。其余文件只用于本地验证。

| 文件夹 | 张数 | 代表情况 | 当前预期 |
|---|---:|---|---|
| `01_Zeiss_metadata` | 2 | 带元数据，2 µm / 10 µm，H 形端点刻线 | 自动 |
| `02_Zeiss_no_metadata` | 1 | 无元数据的 Zeiss 原标尺 | 自动 |
| `03_JEOL_solid` | 2 | 100 µm / 10 µm，实心条，右侧衬线字体 | 自动 |
| `04_FEI_split` | 2 | Helios 小字号 500 µm 网格信息栏。Nova 5 µm 中间文字分段线 | 自动 |
| `05_FEI_solid_overlay` | 1 | FEI Nova，图像左下 500 nm 白色实心条 | 自动 |
| `06_JEOL_NeoScope` | 1 | 下方横条，右侧 20 µm 小字 | 需核对 |
| `07_TESCAN_bracket` | 2 | 灰色信息栏右下 U 形线。图像左上 U 形线 | 需核对 |
| `08_light_background` | 1 | 浅色纹理上的白色标尺，下方 1 µm | 需核对 |
| `09_black_bar` | 1 | 白底框内黑色横条，50 µm，来自处理后面板截图 | 需核对 |
| `10_no_scale` | 1 | 没有可见标尺的 navcam 反例 | 不应推断尺度 |

预期合计为**8 张自动、5 张需核对、1 张无尺度**。因此直接批量导出全部时，未核对或无尺度的图片会被阻止添加标尺，这是预期行为。可先校准，或关闭添加标尺。

Helios 样例的主体已被上游测试集置黑，仅保留真实仪器信息栏。navcam 也是用于验证不猜尺度的反例。其余 SEM 样例包含实际图像内容。`09_black_bar` 是工具演示截图的裁剪面板，不当作原始仪器数据。
完整 TIFF 归档及额外的网络评估资源不随软件分发，详见[验证记录](../docs/validation.md)。
