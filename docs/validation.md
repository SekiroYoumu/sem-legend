# 尺度识别与验证记录

[返回使用说明](../README.md) · [标尺兼容表](../README.md#实测兼容的标尺种类) · [样例清单](../example/SAMPLES.json)

优先使用 Zeiss TIFF 的 `Image Pixel Size` 或 FEI TIFF 的 `PixelWidth`。图像带有可读标尺时，再独立识别文字和横线，核对两种结果。无元数据的图像也可通过原标尺校准。

## 识别方法与限制

原标尺文字使用系统字体生成的数字、单位模板识别，不从样例图片提取模板、不读取文件名猜尺度，不下载模型。支持 Arial、Courier、Tahoma 等系统字体，扩展了小字号和大字号模板。对粘连字符尝试切分，检测居中文字的两段横线、带端点细线与实心条，并同时检查白字和黑字。字符匹配使用 NumPy 批量计算，保持 Pillow + NumPy 的依赖规模。

识别使用两种二值化阈值保留缩放后的小字笔画，浅色背景采用更高阈值。检查最低字符形状分数和次选差值。不同高匹配结果冲突时不自动接受。**匹配分数不是统计准确率。** 分数不足但文字格式有效时只给建议值，必须人工核对。系统 OCR 作为后备也只给需核对结果，不会擅自改写数字或物理单位。

元数据和光学尺度不一致时保留两种依据，要求核对，不静默选择其中之一。交叉核对容差为 `max(3%, 1.5 / 原标尺像素长度)`，用于容纳短标尺的像素量化误差。只有原标尺时，像素尺寸为「物理长度 / 两端刻线中心距离」。原标尺很短时会有相应的测量误差。

高位深 TIFF 会映射到 8 位显示范围，记录中注明。这个工具用于制图导出，定量分析应保留并使用原始文件。多页 TIFF 目前处理第一页。

没有信息栏的嵌入式原标尺不会自动被擦除，也不会凭空修补标尺遮挡的样品区域。需要避免新旧标尺重复时，可用框选裁剪去掉旧标尺。灰色栏裁剪和小字号线长测量仍应通过原图对比检查。

## 兼容性验证与样例来源

此前的兼容性回归将 14 张本地样例和 11 张网络样例另存为不带元数据的 PNG。18 张自动通过，7 张给出需核对的建议，标尺文字均与人工读取一致。另外 3 张无可见标尺的 navcam 反例均未被赋予尺度。它们并非 25 个独立仪器场景。Helios 两张为同内容不同位深，MIRA 三张为同一对象的不同处理版本，另有两张裁自工具截图。这个小样本回归结果不能当作全厂商准确率或泛化保证。

Zeiss 有元数据的 10 张图，原标尺光学尺度与元数据差异小于 0.5%。Helios 测试图约 1.16%，包含小图上刻线端点的像素量化误差。其余无独立元数据的样例验证了文字与横线定位，不能据此宣称绝对尺度误差小于某个百分比。

网络样例作为本机评估资料与程序运行依赖分开保存。本地精选副本在 `example`，完整网络资源在被忽略的 `validation_output`。公开包仅含上文列出的 4 张允许再分发的图片。来源、作者、许可、下载地址与 SHA-256 保存在 `tests/compatibility_sources.json`，精选副本另见 `example/SAMPLES.json`。重新运行完整回归需要归档和这些可选资源。

- [RosettaSciIO FEI TIFF 测试集](https://github.com/hyperspy/rosettasciio/blob/main/rsciio/tests/test_tiff.py)：Helios E-beam 8/16 位及无可见标尺的 navcam 反例。E-beam 图的样品区域已置黑，仅仪器信息栏可用于本次识别验证。
- [EMScaleBarTools](https://github.com/lukmuk/em-scalebartools)：原图和处理结果截图各裁一个图像面板，裁剪坐标记录在来源清单中，不把截图当作原始 TIFF。
- [Cu Catalyst](https://commons.wikimedia.org/wiki/File:Cu_Catalyst.jpg)：SvenOras，CC BY 4.0。
- [Nanosigaret](https://commons.wikimedia.org/wiki/File:Nanosigaret.png)：Mikk Vahtrus，CC BY 4.0，来源说明为 FEI Nova NanoSEM 450。
- [Silver Nanowires](https://commons.wikimedia.org/wiki/File:Silver_Nanowires.jpg)：Maido Merisalu，CC BY-SA 4.0。
- [Aragonite layers in a blue mussel shell](https://commons.wikimedia.org/wiki/File:Aragonite_layers_in_a_blue_mussel_shell.jpg)：Glenn Elert，CC BY-SA 3.0，JEOL JCM-5000。
- [Jeremy Poole 的 TESCAN MIRA 图库](https://www.jeremypoolesem.org.uk/miragalleries.html)：Jeremy Poole，作者版权，下载仅用于本地兼容性评估，不随软件分发。

`tools/benchmark_compatibility.py` 输出逐图 CSV、识别依据 JSON、去元数据输入、自动通过的处理结果和标尺对照图。`tools/benchmark_recognition.py` 另外测试 JPEG 质量 85 与 1.5 倍缩放。这类变换测试不能增加独立样本数。
