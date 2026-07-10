import io
import os
from pathlib import Path
import sys

import requests
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(__file__).resolve().parent
base = os.environ.get("FANTASYCUBE_TEST_BASE", "http://127.0.0.1:8082")
td = ROOT / "test-pdfs"


def require_ok(response, label):
    if response.status_code != 200:
        raise SystemExit(f"{label} failed: {response.status_code} {response.text[:200]}")

# 1. Merge
print("=== 1. 合并 PDF ===")
with open(td / "test1.pdf","rb") as f1, open(td / "test2.pdf","rb") as f2:
    r = requests.post(f"{base}/api/v1/general/merge-pdfs",
        files=[("fileInput",("test1.pdf",f1,"application/pdf")),
               ("fileInput",("test2.pdf",f2,"application/pdf"))])
print(f"  状态:{r.status_code} 大小:{len(r.content)} bytes")
require_ok(r, "merge")
if r.status_code==200:
    open(td / "merged.pdf","wb").write(r.content)
    print("  [OK] -> merged.pdf")

# 2. Compress
print("=== 2. 压缩 PDF ===")
with open(td / "merged.pdf","rb") as f:
    r = requests.post(f"{base}/api/v1/misc/compress-pdf",
        files={"fileInput":("merged.pdf",f,"application/pdf")},
        data={"optimizeLevel": "2"})
print(f"  状态:{r.status_code} 大小:{len(r.content)} bytes")
require_ok(r, "compress")
if r.status_code==200:
    open(td / "compressed.pdf","wb").write(r.content)
    print("  [OK] -> compressed.pdf")

# 3. Watermark
print("=== 3. 加水印 ===")
with open(td / "test1.pdf","rb") as f:
    r = requests.post(f"{base}/api/v1/security/add-watermark",
        files={"fileInput":("test1.pdf",f,"application/pdf")},
        data={"watermarkType":"text","watermarkText":"CONFIDENTIAL","fontSize":"30","opacity":"0.3","rotation":"45","color":"#ff0000"})
print(f"  状态:{r.status_code} 大小:{len(r.content)} bytes")
require_ok(r, "watermark")
if r.status_code==200:
    open(td / "watermarked.pdf","wb").write(r.content)
    print("  [OK] -> watermarked.pdf")
else:
    print(f"  [FAIL] {r.text[:200]}")

# 4. PDF to Image
print("=== 4. PDF转图片 ===")
with open(td / "test1.pdf","rb") as f:
    r = requests.post(f"{base}/api/v1/convert/pdf/img",
        files={"fileInput":("test1.pdf",f,"application/pdf")},
        data={"imageFormat":"png","colorType":"color","dpi":"150"})
ct = r.headers.get("Content-Type","?")
print(f"  状态:{r.status_code} 大小:{len(r.content)} bytes ct:{ct}")
require_ok(r, "pdf to image")
if r.status_code==200:
    if "zip" in ct:
        open(td / "images.zip","wb").write(r.content)
        print("  [OK] -> images.zip")
    elif "image" in ct:
        open(td / "page1.png","wb").write(r.content)
        print("  [OK] -> page1.png")
    else:
        open(td / "convert_output","wb").write(r.content)
        print("  [OK] -> convert_output")
else:
    print(f"  [FAIL] {r.text[:200]}")

print("=== 全部完成 ===")
