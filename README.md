# Image Optimize Skill · 图片批量优化

让 AI 帮你批量压缩商品图、统一尺寸、转换格式和整理文件名。使用本地 Python 和 Pillow，无需 API Key，图片不会上传到第三方。

## 对 AI 这样说

> 使用 image-optimize-skill，把 products 文件夹中的商品图统一成 1000×1000，转换成 WebP，每张尽量控制在 500KB 内，输出到 products-optimized。

> 把这批图片转成 JPEG，以 product 为前缀按序命名，保留原图。

## 安装到 Codex

需要 Python 3.10+。下载此仓库后，将整个 `image-optimize-skill` 文件夹放入 `~/.codex/skills/`（Windows 为 `%USERPROFILE%\.codex\skills\`），确保文件位于 `~/.codex/skills/image-optimize-skill/SKILL.md`。重新打开 Codex 后，在对话中使用 `$image-optimize-skill`。

安装依赖：

```bash
python -m pip install -r requirements.txt
```

在支持读取本地技能的其他 AI 编程工具中，可让 AI 读取本仓库 `SKILL.md` 后处理图片；自动发现和安装目录取决于具体工具。

## 直接运行

在仓库目录执行：

```bash
python scripts/optimize.py --input ./products --output ./products-optimized --format webp --size 1000x1000 --max-kb 500 --prefix product
```

| 参数 | 用途 |
| --- | --- |
| `--input` / `--output` | 输入目录 / 全新的输出目录 |
| `--format` | webp（默认）、jpeg、png |
| `--size` | 画布尺寸，如 1000x1000；不传则保留原尺寸 |
| `--quality` | 1–100，默认 85 |
| `--max-kb` | 目标体积，1KB = 1024 字节 |
| `--prefix` | 输出名称前缀；文件名始终包含唯一序号 |
| `--recursive` | 包含子目录 |

输出包含处理后的图片和 `report.json`，报告成功、跳过、失败、未达体积目标的文件及处理前后字节数。

## 行为与边界

- 保留原图；拒绝覆盖现有输出目录，也不允许输出到输入目录内部。
- 尺寸统一采用等比缩放和白色留边，不裁剪、不拉伸、不放大小图。JPEG 透明区域变为白色；未指定画布的 PNG/WebP 保留透明度。
- 自动校正 EXIF 旋转，移除 EXIF 元数据，保留 ICC 色彩配置。
- 体积上限为尽力目标；有损格式逐步降低质量至 35。PNG 使用无损编码，可能无法达标；转换格式或增加画布也可能使文件变大。
- 跳过 GIF、多帧图片及符号链接。损坏图片单独记录错误，其余文件继续处理。有失败时退出码为 1。
- 不包含抠图、AI 超分辨率、生成图片或画质修复。

## 验证

```bash
python -m unittest discover -s tests -v
```
