"""Batch image optimization. Originals are never modified."""
import argparse
import io
import json
import re
from pathlib import Path

from PIL import Image, ImageOps


def dimensions(value):
    match = re.fullmatch(r"([1-9]\d*)x([1-9]\d*)", value)
    if not match:
        raise argparse.ArgumentTypeError("size must be WIDTHxHEIGHT")
    size = tuple(map(int, match.groups()))
    if size[0] * size[1] > 40_000_000:
        raise argparse.ArgumentTypeError("canvas exceeds 40 million pixels")
    return size


def encode(image, fmt, quality, icc):
    buffer = io.BytesIO()
    options = {"icc_profile": icc} if icc else {}
    if fmt == "jpeg":
        options.update(quality=quality, optimize=True)
    elif fmt == "webp":
        options.update(quality=quality, method=6)
    else:
        options.update(optimize=True)
    image.save(buffer, format=fmt.upper(), **options)
    return buffer.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--format", choices=["webp", "jpeg", "png"], default="webp")
    parser.add_argument("--quality", type=int, default=85)
    parser.add_argument("--size", type=dimensions)
    parser.add_argument("--max-kb", type=int)
    parser.add_argument("--prefix")
    parser.add_argument("--recursive", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.quality <= 100:
        parser.error("quality must be between 1 and 100")
    if args.max_kb is not None and args.max_kb <= 0:
        parser.error("max-kb must be positive")
    if args.prefix and not re.fullmatch(r"[\w-]+", args.prefix):
        parser.error("prefix may contain letters, numbers, underscores and hyphens")
    source = args.input.resolve()
    target = args.output.resolve()
    if not source.is_dir():
        parser.error("input must be an existing directory")
    if target == source or source in target.parents:
        parser.error("output must be outside the input directory")
    if target.exists():
        parser.error("output already exists; choose a new directory")
    files = sorted(source.rglob("*") if args.recursive else source.iterdir())
    # Path.rglob does not recurse through symlink directories by default.
    candidates = [p for p in files if p.suffix.lower() in
                  {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff", ".gif"}]
    target.mkdir(parents=True, exist_ok=False)
    records = []
    for number, path in enumerate(candidates, 1):
        record = {"input": str(path.relative_to(source))}
        try:
            if path.is_symlink() or not path.is_file():
                record.update(status="skipped", reason="symlink or non-file")
                records.append(record)
                continue
            with Image.open(path) as original:
                if getattr(original, "n_frames", 1) > 1 or original.format == "GIF":
                    record.update(status="skipped", reason="GIF or multi-frame image")
                    records.append(record)
                    continue
                icc = original.info.get("icc_profile")
                image = ImageOps.exif_transpose(original).convert("RGBA")
                if args.size:
                    image.thumbnail(args.size, Image.Resampling.LANCZOS)
                    canvas = Image.new("RGBA", args.size, "white")
                    canvas.alpha_composite(image, ((args.size[0]-image.width)//2,
                                                   (args.size[1]-image.height)//2))
                    image = canvas
                if args.format == "jpeg":
                    canvas = Image.new("RGBA", image.size, "white")
                    canvas.alpha_composite(image)
                    image = canvas.convert("RGB")
                quality = args.quality
                data = encode(image, args.format, quality, icc)
                limit = args.max_kb * 1024 if args.max_kb else None
                while limit and len(data) > limit and args.format != "png" and quality > 35:
                    quality = max(35, quality - 5)
                    candidate = encode(image, args.format, quality, icc)
                    if len(candidate) < len(data):
                        data = candidate
                # A numeric prefix prevents collisions between equal source stems.
                stem = args.prefix or path.stem
                suffix = "jpg" if args.format == "jpeg" else args.format
                destination = target / f"{number:04d}-{stem}.{suffix}"
                with destination.open("xb") as output:
                    output.write(data)
                record.update(status="ok", output=destination.name,
                              input_bytes=path.stat().st_size, output_bytes=len(data),
                              size=list(image.size), within_limit=not limit or len(data) <= limit)
        except Exception as error:
            record.update(status="error", reason=str(error))
        records.append(record)
    good = [r for r in records if r["status"] == "ok"]
    summary = {"success": len(good),
               "skipped": sum(r["status"] == "skipped" for r in records),
               "failed": sum(r["status"] == "error" for r in records),
               "over_limit": sum(not r["within_limit"] for r in good),
               "input_bytes": sum(r["input_bytes"] for r in good),
               "output_bytes": sum(r["output_bytes"] for r in good)}
    report = {"summary": summary, "files": records}
    (target / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
