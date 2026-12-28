# 开发与验证

[返回使用说明](../README.md) · [识别验证记录](validation.md)

## 项目结构

| 路径 | 职责 |
|---|---|
| `app.py`、`batch.py` | 桌面程序及命令行入口 |
| `semlegend/gui.py` | 图像队列、异步预览与批处理 |
| `semlegend/panels.py`、`theme.py`、`workspace.py` | 面板布局、主题及画布交互 |
| `semlegend/core.py` | 校准、裁剪、灰度映射、标注图层与导出 |
| `semlegend/detection.py`、`recognition.py` | 原标尺和信息栏检测、文字识别 |
| `example/` | 公开样例和来源清单 |
| `tests/`、`tools/` | 自动化测试、兼容性验证与打包工具 |

项目保留 `semlegend` 包名、原命令行入口和旧版 JSON 预设。标注位置按图层在成图内可移动的范围归一化，缩放和平移只影响屏幕显示。手动校准、裁剪和图注按原图路径分别记录。

## 在 Windows 上运行

建议使用带 Tkinter 的 64 位 Python 3.12。开发依赖包括 pytest 和 PyInstaller。以下命令从项目根目录执行。

```powershell
python -m venv .build/venv
.build/venv/Scripts/python.exe -m pip install -r requirements-dev.txt
.build/venv/Scripts/python.exe app.py
```

## 验证

```powershell
.build/venv/Scripts/python.exe -m pytest -q
.build/venv/Scripts/python.exe app.py --self-test .build/selftest.json
```

公开仓库包含四张样例。自检会在实际 Tk 窗口中验证拖放组件、调色控件、预览像素变化和样例识别。pytest 在缺少可选测试图片时跳过相关用例，不自动联网。GitHub 的 Windows CI 也执行这两项检查。

完整回归还需要本地 TIFF 归档和额外评估样例。已准备好这些文件的开发者可以运行以下命令。

```powershell
.build/venv/Scripts/python.exe tools/benchmark_compatibility.py
.build/venv/Scripts/python.exe tools/smoke_gui.py
```

GUI 回归验证拖入、滑块点击与拖动、框选裁剪、画线校准、图注定位、切图和撤销，并对照预览、传给剪贴板的图像和批量导出结果。测试替换系统剪贴板写入函数，保留用户原有内容。

## 构建 Windows 便携版

```powershell
.build/venv/Scripts/python.exe tools/build_release.py
```

版本号来自 `semlegend/__init__.py`。构建脚本核对可再分发样例的 SHA-256，生成源码包并运行实际 EXE 的自检。便携版带有第三方许可和构建版本信息。只生成源码时加 `--source-only`。

发布文件写入 `dist/`，包括源码 ZIP、Windows x64 便携 ZIP 和带版本号的 SHA-256 校验文件。发布前请核对归档清单和 Git 跟踪文件。工作目录中的 `.vendor/`、`.build/`、`example_archive/`、`validation_output/` 和处理结果都留在本地。
